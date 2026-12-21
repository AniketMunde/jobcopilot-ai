"""Documented phrase-OR / explicit-AND query representation and conservative eligibility."""
from __future__ import annotations
import re
import shlex
from datetime import timedelta
from app.discovery.models import DiscoveryOptions
from app.models.schemas import JobPosting
from app.utils import datetime_utils as dates
from app.utils.job_filters import matches_location

ALIASES = {
    "ai engineer": ["ai engineer", "ki ingenieur", "ki entwickler"],
    "machine learning": ["machine learning", "maschinelles lernen"],
    "data analyst": ["data analyst", "datenanalyst"],
    "research scientist": ["research scientist", "wissenschaftlicher mitarbeiter", "wissenschaftliche mitarbeiterin"],
    "phd": ["phd", "doctoral", "doktorand", "doktorandin", "promotion"],
    "working student": ["working student", "werkstudent", "werkstudentin"],
    "internship": ["internship", "praktikum", "praktikant", "praktikantin"],
    "graduate": ["graduate", "absolvent", "absolventin", "berufseinstieg"],
}
COUNTRIES = {"germany": {"DE", "DEU"}, "deutschland": {"DE", "DEU"}, "austria": {"AT", "AUT"},
             "österreich": {"AT", "AUT"}, "netherlands": {"NL", "NLD"}, "switzerland": {"CH", "CHE"},
             "united kingdom": {"GB", "GBR"}, "france": {"FR", "FRA"}, "spain": {"ES", "ESP"}}


def contains(text, phrase):
    options = ALIASES.get(phrase.casefold(), [phrase])
    return any(re.search(r"(?<![\w+#])" + re.escape(value).replace(r"\ ", r"[\s-]+") + r"(?![\w+#])",
                         text, re.I) for value in options)


def parse_query(query):
    if query.strip() == "*":
        return []
    tokens = shlex.split(query)
    groups, conjunction, phrase = [], [], []
    def finish_phrase():
        if phrase:
            conjunction.append(" ".join(phrase))
            phrase.clear()
    for token in tokens:
        if token.upper() == "OR":
            if not phrase:
                raise ValueError("OR needs a role phrase")
            finish_phrase()
            if not conjunction:
                raise ValueError("OR needs a role phrase")
            groups.append(conjunction.copy())
            conjunction.clear()
        elif token.upper() == "AND":
            if not phrase:
                raise ValueError("AND needs a term")
            finish_phrase()
            if not conjunction:
                raise ValueError("AND needs a term")
        elif token.upper() == "NOT":
            raise ValueError("NOT is not supported; use explicit positive filters")
        else:
            phrase.append(token)
    if not phrase:
        raise ValueError("Enter a role phrase after the operator")
    finish_phrase()
    if not conjunction:
        raise ValueError("Enter a role phrase after the operator")
    groups.append(conjunction)
    return groups


def matches(job: JobPosting, query: str, locations: list[str], hours: int, options: DiscoveryOptions):
    if job.listing_status == "closed":
        return False
    if options.official_only and not job.employer_verified:
        return False
    text = job.title + " " + job.description
    groups = [[role] for role in options.role_phrases] if options.role_phrases else parse_query(query)
    if groups and not any(all(contains(text, phrase) for phrase in group) for group in groups):
        return False
    if not all(contains(text, skill) for skill in options.required_skills):
        return False
    if locations:
        explicit_country = any({code.upper() for code in job.country_codes} & COUNTRIES.get(loc.casefold(), set())
                               for loc in locations)
        location_match = matches_location(locations, job.location, job.country, job.workplace_type == "remote" or job.remote)
        if not (explicit_country or location_match):
            return False
    if options.workplace_types and job.workplace_type not in options.workplace_types:
        return False
    if options.employment_types:
        observed = re.sub(r"[\s_-]+", "", job.employment_type or "").casefold()
        requested = {re.sub(r"[\s_-]+", "", value).casefold() for value in options.employment_types}
        observed = {"intern": "internship", "temporarycontract": "temporary"}.get(observed, observed)
        if observed not in requested:
            return False
    if options.freshness_mode == "available":
        return True
    if options.freshness_mode == "verified_publication":
        timestamp = job.original_published_at
    elif options.freshness_mode == "last_published":
        timestamp = job.last_published_at
    else:
        timestamp = job.first_seen_at
    if timestamp is None:
        return False
    now = dates.utc_now()
    return now - timedelta(hours=hours) <= dates.ensure_aware_utc(timestamp) <= now
