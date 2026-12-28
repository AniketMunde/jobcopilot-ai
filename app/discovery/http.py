"""GET-only bounded transport for approved public job interfaces.

Cache files contain public listing responses only. No CV, search text or credentials are accepted.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import hashlib
import json
from pathlib import Path
import random
import threading
import time
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser
from collections import defaultdict

import requests

USER_AGENT = "JobCopilot/0.2 (+https://github.com/AniketMunde/jobcopilot-ai; local job discovery)"
ALLOWED_HOSTS = {"boards-api.greenhouse.io", "api.lever.co", "api.eu.lever.co",
                 "www.arbeitnow.com", "remotive.com", "jobicy.com", "weworkremotely.com"}
MAX_RESPONSE_BYTES = 20 * 1024 * 1024
_ROBOTS_LOCKS = defaultdict(threading.Lock)


class RetrievalError(Exception):
    def __init__(self, status, reason, retry_after=None):
        super().__init__(reason)
        self.status, self.reason, self.retry_after = status, reason, retry_after


@dataclass
class Payload:
    data: object
    fetched_at: datetime
    cached: bool


class RequestBudget:
    def __init__(self, max_requests, deadline_seconds, clock=time.monotonic, max_bytes=64*1024*1024):
        self.clock = clock
        self.deadline = clock() + deadline_seconds
        self.remaining = max_requests
        self.lock = threading.Lock()
        self.stopped = threading.Event()
        self.remaining_bytes = max_bytes

    def seconds_left(self):
        return max(0.0, self.deadline - self.clock())

    def claim(self):
        with self.lock:
            if self.stopped.is_set() or self.seconds_left() <= 0:
                raise RetrievalError("timeout", "global_deadline")
            if self.remaining <= 0:
                raise RetrievalError("partial", "request_budget_exhausted")
            self.remaining -= 1

    def claim_bytes(self, count):
        with self.lock:
            if count > self.remaining_bytes:
                raise RetrievalError("partial","response_byte_budget")
            self.remaining_bytes -= count


class PublicClient:
    def __init__(self, budget, cache_dir, options, *, session=None, sleep=time.sleep, jitter=None):
        self.budget, self.cache_dir, self.options = budget, Path(cache_dir), options
        self.session = session or requests.Session()
        self.session.trust_env = False
        self.sleep = sleep
        self.jitter = jitter or (lambda: random.uniform(0, 0.2))
        self.requests = self.cache_hits = 0
        self.network_fetches = 0
        self.network_ms = self.json_decode_ms = 0.0

    def _cache_path(self, url):
        return self.cache_dir / (hashlib.sha256(url.encode()).hexdigest() + ".json")

    def get_json(self, url, *, minimum_interval=0, response_format="json"):
        self._validate(url)
        path = self._cache_path(url)
        now = time.time()
        cooldown = self._cache_path("cooldown:" + (urlsplit(url).hostname or ""))
        try:
            size = path.stat().st_size
            if size > MAX_RESPONSE_BYTES*8:
                raise RetrievalError("partial","cached_response_size_limit")
            self.budget.claim_bytes(size)
            entry = json.loads(path.read_text(encoding="utf-8"))
            if now < entry["expires_at"]:
                self.cache_hits += 1
                return Payload(entry["data"], datetime.fromtimestamp(entry["fetched_epoch"], timezone.utc), True)
            if now < entry["fetched_epoch"] + minimum_interval:
                raise RetrievalError("skipped", "provider_refresh_interval")
        except (OSError, ValueError, KeyError, TypeError):
            pass
        try:
            remaining = json.loads(cooldown.read_text())["until"] - now
            if remaining > 0:
                raise RetrievalError("rate_limited", "provider_cooldown", remaining)
        except (OSError, ValueError, KeyError, TypeError):
            pass
        refresh_path = self._cache_path("last_fetch:" + url)
        if minimum_interval:
            try:
                if now < json.loads(refresh_path.read_text())["fetched_epoch"] + minimum_interval:
                    raise RetrievalError("skipped", "provider_refresh_interval")
            except (OSError, ValueError, KeyError, TypeError):
                pass
        for attempt in range(self.options.max_retries + 1):
            self._pace(url)
            self.budget.claim()
            self.requests += 1
            timeout = min(self.options.timeout_seconds, self.budget.seconds_left())
            if timeout <= 0:
                raise RetrievalError("timeout", "global_deadline")
            request_started = time.perf_counter()
            network_recorded = False
            try:
                with self.session.get(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
                                      timeout=(timeout, timeout), allow_redirects=False, stream=True) as response:
                    if response.status_code == 429:
                        delay = self.retry_after(response.headers.get("Retry-After"), attempt)
                        try:
                            self.cache_dir.mkdir(parents=True, exist_ok=True)
                            cooldown.write_text(json.dumps({"until": time.time() + delay}))
                        except OSError:
                            pass
                        if attempt == self.options.max_retries or delay >= self.budget.seconds_left():
                            raise RetrievalError("rate_limited", "http_429", delay)
                    elif response.status_code in {401, 403}:
                        raise RetrievalError("restricted", f"http_{response.status_code}")
                    elif 300 <= response.status_code < 400:
                        raise RetrievalError("restricted", "redirect_not_followed")
                    elif response.status_code in {404, 410}:
                        # Board-level failure is not evidence that individual jobs have closed.
                        raise RetrievalError("unavailable", f"http_{response.status_code}")
                    elif response.status_code >= 500:
                        delay = 0.5 * (2 ** attempt) + self.jitter()
                        if attempt == self.options.max_retries or delay >= self.budget.seconds_left():
                            raise RetrievalError("failed", f"http_{response.status_code}")
                    elif response.status_code != 200:
                        raise RetrievalError("failed", f"http_{response.status_code}")
                    else:
                        body = bytearray()
                        for chunk in response.iter_content(chunk_size=65536):
                            if self.budget.seconds_left() <= 0 or self.budget.stopped.is_set():
                                raise RetrievalError("timeout", "global_deadline")
                            self.budget.claim_bytes(len(chunk))
                            body.extend(chunk)
                            if len(body) > MAX_RESPONSE_BYTES:
                                raise RetrievalError("partial", "response_size_limit")
                        self.network_ms += (time.perf_counter()-request_started)*1000
                        network_recorded = True
                        decode_started = time.perf_counter()
                        try:
                            data = {"xml":body.decode("utf-8-sig")} if response_format == "xml" else json.loads(body)
                        except (ValueError, UnicodeError):
                            raise RetrievalError("failed", "invalid_json") from None
                        finally:
                            self.json_decode_ms += (time.perf_counter()-decode_started)*1000
                        self.network_fetches += 1
                        fetched = datetime.now(timezone.utc)
                        if minimum_interval:
                            try:
                                self.cache_dir.mkdir(parents=True, exist_ok=True)
                                refresh_path.write_text(json.dumps({"fetched_epoch": fetched.timestamp()}))
                            except OSError:
                                pass
                        cache_control = response.headers.get("Cache-Control", "").lower()
                        if not any(directive in cache_control for directive in ("no-store", "no-cache", "private")):
                            ttl = max(self.options.cache_ttl_seconds, minimum_interval)
                            import re
                            match = re.search(r"max-age=(\d+)", cache_control)
                            if match:
                                ttl = min(ttl, int(match.group(1)))
                            entry = {"data": data, "fetched_epoch": fetched.timestamp(),
                                     "expires_at": fetched.timestamp() + ttl, "url": url}
                            # Cache errors must not discard a valid response. Unique temp names avoid races.
                            temporary = None
                            try:
                                import tempfile
                                self.cache_dir.mkdir(parents=True, exist_ok=True)
                                with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.cache_dir,
                                                                 delete=False, suffix=".tmp") as handle:
                                    temporary = Path(handle.name)
                                    json.dump(entry, handle)
                                temporary.replace(path)
                            except OSError:
                                pass
                            finally:
                                if temporary:
                                    temporary.unlink(missing_ok=True)
                        return Payload(data, fetched, False)
            except requests.Timeout:
                delay = 0.5 * (2 ** attempt) + self.jitter()
                if attempt == self.options.max_retries or delay >= self.budget.seconds_left():
                    raise RetrievalError("timeout", "request_timeout") from None
            except requests.RequestException:
                raise RetrievalError("unavailable", "connection_error") from None
            finally:
                if not network_recorded:
                    self.network_ms += (time.perf_counter()-request_started)*1000
            self.sleep(min(delay, self.budget.seconds_left()))
        raise RetrievalError("failed", "retry_exhausted")

    @staticmethod
    def retry_after(value, attempt=0):
        if value:
            try:
                import math
                number = float(value)
                if math.isfinite(number):
                    return max(0.0, number)
            except ValueError:
                try:
                    return max(0.0, parsedate_to_datetime(value).timestamp() - time.time())
                except (TypeError, ValueError, OverflowError):
                    pass
        return 0.5 * (2 ** attempt) + random.uniform(0, 0.2)

    @staticmethod
    def _validate(url):
        parts = urlsplit(url)
        if (parts.scheme != "https" or parts.hostname not in ALLOWED_HOSTS
                or parts.username is not None or parts.password is not None or parts.port):
            raise RetrievalError("restricted", "unapproved_endpoint")
        paths = {
            "boards-api.greenhouse.io": r"^/v1/boards/[A-Za-z0-9._-]+/jobs(?:/\d+)?$",
            "api.lever.co": r"^/v0/postings/[A-Za-z0-9._-]+$",
            "api.eu.lever.co": r"^/v0/postings/[A-Za-z0-9._-]+$",
            "www.arbeitnow.com": r"^/api/job-board-api$",
            "remotive.com": r"^/api/remote-jobs$",
            "jobicy.com": r"^/api/jobs(?:/status)?$",
            "weworkremotely.com": r"^/remote-jobs\.rss$",
        }
        import re
        if not re.fullmatch(paths[parts.hostname], parts.path):
            raise RetrievalError("restricted", "unapproved_endpoint")

    def _pace(self, url):
        host = urlsplit(url).hostname
        if host not in {"jobicy.com","remotive.com"}:
            return
        pacing_lock = _ROBOTS_LOCKS["pace:"+host]
        if not pacing_lock.acquire(timeout=self.budget.seconds_left()):
            raise RetrievalError("timeout","global_deadline")
        try:
            path = self._cache_path("last_request:"+host)
            try:
                record = json.loads(path.read_text())
                history = [t for t in record.get("attempts",[]) if t>time.time()-86400]
                if host == "remotive.com" and len(history)>=4:
                    raise RetrievalError("rate_limited","local_daily_request_budget",history[0]+86400-time.time())
                interval = 31 if host == "remotive.com" else 1
                delay = max(0, record["at"]+interval-time.time())
            except (OSError,ValueError,KeyError,TypeError):
                delay,history = 0,[]
            if delay >= self.budget.seconds_left():
                raise RetrievalError("timeout","global_deadline")
            if delay:
                self.sleep(delay)
            try:
                self.cache_dir.mkdir(parents=True,exist_ok=True)
                path.write_text(json.dumps({"at":time.time(),"attempts":history+[time.time()]}))
            except OSError:
                # Without a persistent rate marker we cannot safely schedule repeated feed requests.
                raise RetrievalError("restricted","rate_state_unavailable") from None
        finally:
            pacing_lock.release()

    def check_robots(self, url):
        """Cached host policy; explicit denial never triggers a fallback/bypass."""
        parts = urlsplit(url)
        robots_url = f"https://{parts.hostname}/robots.txt"
        policy_path = self._cache_path("robots:" + parts.hostname)
        policy_lock = _ROBOTS_LOCKS[parts.hostname]
        # A shared lock avoids a burst of simultaneous checks on the same host.
        if not policy_lock.acquire(timeout=self.budget.seconds_left()):
            raise RetrievalError("timeout", "global_deadline")
        policy_network_started = None
        try:
            try:
                entry = json.loads(policy_path.read_text())
                if entry["until"] <= time.time():
                    raise ValueError("Expired")
                rules = entry["rules"]
            except (OSError, ValueError, KeyError):
                self.budget.claim()
                self.requests += 1
                policy_network_started = time.perf_counter()
                timeout = min(self.options.timeout_seconds, self.budget.seconds_left())
                with self.session.get(robots_url, headers={"User-Agent": USER_AGENT},
                                      timeout=timeout, allow_redirects=False, stream=True) as response:
                    if response.status_code in {404, 410}:
                        rules = []
                    elif response.status_code != 200:
                        raise RetrievalError("restricted", "robots_unverified")
                    else:
                        body = bytearray()
                        for chunk in response.iter_content(chunk_size=65536):
                            self.budget.claim_bytes(len(chunk))
                            body.extend(chunk)
                            if len(body) > 256000 or self.budget.seconds_left() <= 0:
                                raise RetrievalError("restricted", "robots_unverified")
                        rules = body.decode("utf-8", errors="replace").splitlines()
                    try:
                        self.cache_dir.mkdir(parents=True, exist_ok=True)
                        policy_path.write_text(json.dumps({"until": time.time() + 86400, "rules": rules}))
                    except OSError:
                        pass
            if rules:
                parser = RobotFileParser()
                parser.parse(rules)
                if not parser.can_fetch(USER_AGENT, url):
                    raise RetrievalError("restricted", "robots_denied")
        except requests.RequestException:
            raise RetrievalError("restricted", "robots_unverified") from None
        finally:
            if policy_network_started is not None:
                self.network_ms += (time.perf_counter()-policy_network_started)*1000
            policy_lock.release()
