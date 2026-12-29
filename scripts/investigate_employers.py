"""Opt-in bounded career-page relationship audit. Does not enable boards or collect vacancies."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from html import unescape
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from threading import Lock
import time
from urllib.parse import urlsplit, parse_qs, urljoin
from urllib.robotparser import RobotFileParser

import requests
from app.discovery.http import USER_AGENT
from app.discovery.registry import load_registry
from app.utils.job_filters import validated_url
from app.discovery.network_safety import public_target


def board_relationship(url):
    if not validated_url(url):
        return None
    parts = urlsplit(url)
    provider = {"boards.greenhouse.io":"greenhouse","job-boards.greenhouse.io":"greenhouse",
        "jobs.lever.co":"lever","jobs.eu.lever.co":"lever","jobs.ashbyhq.com":"ashby"}.get(parts.hostname)
    if not provider or parts.scheme != "https" or parts.username is not None:
        return None
    token = parse_qs(parts.query).get("for",[None])[0] if parts.path.startswith("/embed/") else parts.path.strip("/").split("/")[0]
    if not token or not re.fullmatch(r"[A-Za-z0-9._-]{1,100}",token) or token in {"embed","privacy","legal"}:
        return None
    return {"provider":provider,"board_id":token,"region":"eu" if parts.hostname == "jobs.eu.lever.co" else "global",
        "observed_url":url,"board_url":f"https://{parts.hostname}/{token}"}


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = []
    def handle_starttag(self,tag,attrs):
        self.urls.extend(value for key,value in attrs if key in {"href","src"} and value)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live",action="store_true")
    parser.add_argument("--limit",type=int,default=160)
    parser.add_argument("--max-requests",type=int,default=400)
    parser.add_argument("--output",default="app/data/phase2b_evaluation/employer_research.json")
    args = parser.parse_args()
    if not args.live or not 1<=args.limit<=200 or not 1<=args.max_requests<=500:
        parser.error("Require --live, limit 1..200, max-requests 1..500")
    employers = load_registry()[:args.limit]
    lock,deadline = Lock(),time.monotonic()+300
    request_count = [0]
    def fetch(session,url,maximum):
        if not public_target(url):
            raise ValueError("unsafe_url")
        with lock:
            if request_count[0]>=args.max_requests or time.monotonic()>=deadline:
                raise ValueError("audit_budget")
            request_count[0]+=1
        with session.get(url,headers={"User-Agent":USER_AGENT},timeout=5,allow_redirects=False,stream=True) as response:
            body = bytearray()
            for chunk in response.iter_content(chunk_size=65536):
                body.extend(chunk)
                if len(body)>maximum or time.monotonic()>=deadline:
                    raise ValueError("audit_response_bound")
            return response.status_code,response.headers,body.decode("utf-8",errors="replace")
    def inspect(employer):
        session = requests.Session()
        session.trust_env = False
        result = {"id":employer.id,"careers_url":employer.careers_url,"status":"unverified","ats_links":[]}
        url = employer.careers_url
        try:
            policies = {}
            for _ in range(3):
                parts = urlsplit(url)
                if parts.hostname not in policies:
                    code,_,body = fetch(session,f"https://{parts.hostname}/robots.txt",256000)
                    if code in {404,410}:
                        policies[parts.hostname] = None
                    elif code == 200:
                        policy = RobotFileParser()
                        policy.parse(body.splitlines())
                        policies[parts.hostname] = policy
                    else:
                        result["status"] = "robots_unverified"
                        break
                policy = policies[parts.hostname]
                if policy and not policy.can_fetch(USER_AGENT,url):
                    result["status"] = "robots_denied"
                    break
                code,headers,body = fetch(session,url,1024*1024)
                result.update(http_status=code,inspected_url=url)
                if 300<=code<400:
                    target = urljoin(url,headers.get("Location", ""))
                    board = board_relationship(target)
                    if board:
                        result["ats_links"].append(board)
                        result["status"] = "observed_official_redirect"
                        break
                    host = urlsplit(target).hostname or ""
                    if host == employer.corporate_domain or host.endswith("."+employer.corporate_domain):
                        url = target
                        continue
                    result["status"] = "external_redirect_manual_review"
                    result["redirect_url"] = target
                    break
                if code != 200:
                    result["status"] = f"http_{code}"
                    break
                links = Links()
                links.feed(body)
                # Literal documented ATS embedding URLs are identity evidence, not private API reverse engineering.
                urls = links.urls + re.findall(r'https://(?:boards\.greenhouse\.io|job-boards\.greenhouse\.io|jobs\.(?:eu\.)?lever\.co|jobs\.ashbyhq\.com)/[^\s"<>\\]+',unescape(body).replace("\\/","/"))
                observed = {}
                for value in urls:
                    board = board_relationship(unescape(value))
                    if board:
                        observed.setdefault((board["provider"],board["region"],board["board_id"]), board)
                result["ats_links"] = list(observed.values())
                result["status"] = "inspected_public_career_page"
                break
        except (requests.RequestException,ValueError):
            result["status"] = "request_or_policy_unverified"
        finally:
            session.close()
        return result
    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(inspect,employers))
    report = {"checked_at":datetime.now(timezone.utc).isoformat(),"requests":request_count[0],
        "records":results,"scope":"Career-page status and literal ATS relationships only; no jobs/descriptions collected; no automatic enablement"}
    output = Path(args.output)
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"investigated":len(results),"requests":request_count[0],
        "relationships":[r for r in results if r["ats_links"]],"output":str(output)},indent=2))


if __name__ == "__main__":
    main()
