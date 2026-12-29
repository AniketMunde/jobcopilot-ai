"""Documented phrase-OR / explicit-AND query representation and conservative eligibility."""
from __future__ import annotations
import re
import shlex
from functools import lru_cache
from datetime import timedelta
from app.discovery.models import DiscoveryOptions
from app.models.schemas import JobPosting
from app.utils import datetime_utils as dates
from app.discovery.eligibility import location_matches, city_matches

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
ALIASES.update({
    "machine learning engineer": ["machine learning engineer", "ml engineer", "ingenieur maschinelles lernen"],
    "applied ai engineer": ["applied ai engineer", "angewandte ki"],
    "applied scientist": ["applied scientist", "angewandter wissenschaftler"],
    "research engineer": ["research engineer", "forschungsingenieur", "forschungsingenieurin"],
    "data scientist": ["data scientist", "datenwissenschaftler", "datenwissenschaftlerin"],
    "data engineer": ["data engineer", "dateningenieur", "dateningenieurin"],
    "software engineer": ["software engineer", "softwareentwickler", "softwareentwicklerin"],
    "robotics engineer": ["robotics engineer", "robotik ingenieur", "robotikingenieur"],
    "embedded systems engineer": ["embedded systems engineer", "embedded software engineer", "embedded entwickler"],
    "computer vision engineer": ["computer vision engineer", "ingenieur bildverarbeitung"],
    "nlp engineer": ["nlp engineer", "natural language processing engineer"],
    "llm engineer": ["llm engineer", "large language model engineer"],
    "business analyst": ["business analyst", "geschäftsanalyst"],
})
COUNTRIES = {"germany": {"DE", "DEU"}, "deutschland": {"DE", "DEU"}, "austria": {"AT", "AUT"},
             "österreich": {"AT", "AUT"}, "netherlands": {"NL", "NLD"}, "switzerland": {"CH", "CHE"},
             "united kingdom": {"GB", "GBR"}, "france": {"FR", "FRA"}, "spain": {"ES", "ESP"}}


def aliases(phrase):
    key = phrase.casefold()
    return next((values for canonical, values in ALIASES.items()
                 if key == canonical or key in values), [phrase])


@lru_cache(maxsize=512)
def phrase_patterns(phrase):
    return tuple(re.compile(r"(?<![\w+#])" + re.escape(value).replace(r"\ ", r"[\s-]+")
                            + r"(?![\w+#])", re.I) for value in aliases(phrase))


def contains(text, phrase):
    return any(pattern.search(text) for pattern in phrase_patterns(phrase))


@lru_cache(maxsize=256)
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


def remote_region(job):
    if job.workplace_type == "hybrid":
        return "hybrid"
    if not (job.workplace_type == "remote" or job.remote):
        return "not_remote"
    evidence = " ".join([job.location, job.remote_eligibility or ""]).casefold()
    if re.search(r"\b(worldwide|anywhere|global)\b", evidence):
        return "worldwide"
    if re.search(r"\b(europe|european union|eu|eea)\b", evidence):
        return "europe"
    if re.search(r"\b(germany|deutschland)\b", evidence):
        return "germany"
    return "restricted_other" if evidence.strip() and evidence.strip() != "remote" else "unknown"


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
    category_text = text+" "+" ".join(category for evidence in job.source_evidence
        for category in evidence.get("categories",[]) if isinstance(category,str))
    if options.categories and not any(contains(category_text, category) for category in options.categories):
        return False
    if options.remote_scope != "any":
        allowed = {"worldwide":{"worldwide"}, "europe":{"worldwide","europe"},
                   "germany":{"worldwide","europe","germany"}, "unknown":{"unknown"}}
        if remote_region(job) not in allowed[options.remote_scope]:
            return False
    selected_locations = options.countries or locations
    if selected_locations and not location_matches(job,selected_locations):
        return False
    if options.cities and not any(city_matches(job.location,city) for city in options.cities):
        return False
    for evidence in job.source_evidence:
        expiry = dates.parse_datetime(evidence.get("explicit_expiry"))
        if expiry and expiry <= dates.utc_now():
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
