"""Conservative local filters; these cannot verify work authorization or office attendance."""
from __future__ import annotations

import ipaddress
import re
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode


def validated_url(value: str) -> str:
    if not value:
        return ""
    if any(ord(c) < 33 for c in value) or any(c in value for c in '<>\\'):
        return ""
    try:
        parts = urlsplit(value)
        if (parts.scheme not in {"http", "https"} or not parts.hostname
                or parts.username is not None or parts.password is not None):
            return ""
        if parts.hostname.lower() == "localhost" or parts.hostname.lower().endswith(".localhost"):
            return ""
        try:
            if not ipaddress.ip_address(parts.hostname).is_global:
                return ""
        except ValueError:
            if "." not in parts.hostname:
                return ""
        _ = parts.port
    except ValueError:
        return ""
    return value


def canonical_url(value: str) -> str:
    if not validated_url(value):
        return ""
    p = urlsplit(value)
    query = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True)
             if not k.lower().startswith("utm_") and k.lower() not in {"fbclid", "gclid"}]
    return urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path.rstrip("/"), urlencode(sorted(query)), ""))


def query_terms(query: str) -> list[str]:
    return [t.lower() for t in re.findall(r"[\w+#.\-]+", query)
            if t.lower() not in {"or", "and", "the"}]


def matches_query(query: str, title: str, description: str) -> bool:
    terms = query_terms(query)
    hay = title + " " + description
    return not terms or any(re.search(r"(?<!\w)" + re.escape(t) + r"(?!\w)", hay, re.I) for t in terms)


def matches_location(locations: list[str], location: str, country: str = "", remote: bool = False) -> bool:
    if not locations:
        return True
    country_names = {"de": "germany", "at": "austria", "nl": "netherlands", "ch": "switzerland",
                     "fr": "france", "es": "spain", "it": "italy", "gb": "united kingdom"}
    hay = (location + " " + country_names.get(country.lower(), country)).lower()
    global_remote = any(re.search(r"\b" + x + r"\b", location.lower()) for x in ("worldwide", "anywhere"))
    for loc in locations:
        loc = loc.strip().lower()
        if loc in {"europe remote", "remote europe"}:
            if remote and (global_remote or "europe" in location.lower()):
                return True
        elif loc == "remote":
            if remote:
                return True
        elif loc and re.search(r"(?<!\w)" + re.escape(loc) + r"(?!\w)", hay):
            return True
        elif remote and global_remote:
            return True
    return False
