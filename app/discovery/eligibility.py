"""Explicit country/city labels only: city names never manufacture a country."""
from __future__ import annotations

import re

COUNTRY_LABELS = {
    "DE": ("Germany","Deutschland"), "AT": ("Austria","Österreich"),
    "CH": ("Switzerland","Schweiz","Suisse"), "NL": ("Netherlands","Niederlande"),
    "FR": ("France","Frankreich"), "GB": ("United Kingdom","UK"),
    "IE": ("Ireland","Irland"), "ES": ("Spain","Spanien"), "IT": ("Italy","Italien"),
    "PT": ("Portugal",), "BE": ("Belgium","Belgien"), "PL": ("Poland","Polen"),
    "DK": ("Denmark","Dänemark"), "SE": ("Sweden","Schweden"),
    "NO": ("Norway","Norwegen"), "FI": ("Finland","Finnland"), "CZ": ("Czechia","Czech Republic"),
    "US": ("United States","USA"), "CA": ("Canada",),
}
ISO3 = dict(zip("DE AT CH NL FR GB IE ES IT PT BE PL DK SE NO FI CZ US CA".split(),
                "DEU AUT CHE NLD FRA GBR IRL ESP ITA PRT BEL POL DNK SWE NOR FIN CZE USA CAN".split()))
CITY_LABELS = {
    "munich": ("Munich","München"), "cologne": ("Cologne","Köln"),
    "nuremberg": ("Nuremberg","Nürnberg"), "vienna": ("Vienna","Wien"),
    "zurich": ("Zurich","Zürich"), "brussels": ("Brussels","Brüssel","Bruxelles"),
}


def explicit_countries(job):
    supplied = {str(c).upper() for c in [*job.country_codes,job.country] if c}
    result = {code for code,three in ISO3.items() if code in supplied or three in supplied}
    for code,labels in COUNTRY_LABELS.items():
        if any(re.search(r"(?<!\w)"+re.escape(label)+r"(?!\w)",job.location,re.I) for label in labels):
            result.add(code)
        # A terminal comma-delimited ISO code is explicit source context; arbitrary city names are not.
        if re.search(r",\s*"+code+r"\s*(?:$|[;)])",job.location):
            result.add(code)
    return result


def requested_country(value):
    key = value.strip().casefold()
    return next((code for code,labels in COUNTRY_LABELS.items()
        if key in {code.casefold(),ISO3[code].casefold(),*(label.casefold() for label in labels)}),None)


def city_matches(location,city):
    labels = next((values for canonical,values in CITY_LABELS.items()
        if city.casefold() == canonical or city.casefold() in {v.casefold() for v in values}),[city])
    return any(re.search(r"(?<!\w)"+re.escape(label)+r"(?!\w)",location,re.I) for label in labels)


def location_matches(job,locations):
    from app.utils.job_filters import matches_location
    evidence = explicit_countries(job)
    for selected in locations:
        country = requested_country(selected)
        if country and country in evidence:
            return True
        if (country in set(COUNTRY_LABELS)-{"US","CA"} and job.workplace_type != "hybrid"
                and (job.remote or job.workplace_type == "remote")
                and re.search(r"\b(europe|european union|eu|eea)\b",job.location,re.I)):
            return True
        if selected.casefold() in {"europe","europa"} and evidence.intersection(set(COUNTRY_LABELS)-{"US","CA"}):
            return True
        if not country and city_matches(job.location,selected):
            return True
    return matches_location(locations,job.location,job.country,job.workplace_type == "remote" or job.remote)
