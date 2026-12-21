"""Conservative identity resolution. Similar titles alone never establish identity."""
from __future__ import annotations
import re
from app.utils.job_filters import canonical_url


def normalized(value):
    return " ".join(re.findall(r"\w+", (value or "").casefold()))


def identity_keys(job):
    """Candidate index only; identity_reason still decides every potential merge."""
    if not job.employer_id:
        return set()
    keys = {(job.employer_id, "url", canonical_url(value))
            for value in (job.original_url, job.application_url, job.canonical_url, job.url) if value}
    if job.provider_job_id:
        keys.add((job.employer_id, "posting", job.source, job.provider_job_id))
    if job.requisition_id:
        keys.add((job.employer_id, "requisition", job.requisition_id, normalized(job.title)))
    if job.description_hash:
        keys.add((job.employer_id, "description", normalized(job.title), job.description_hash))
    return keys


def compatible_location(left, right):
    a = {normalized(x.name) for x in left.structured_locations if x.name}
    b = {normalized(x.name) for x in right.structured_locations if x.name}
    if not a and left.location:
        a = {normalized(left.location)}
    if not b and right.location:
        b = {normalized(right.location)}
    if left.workplace_type and right.workplace_type and left.workplace_type != right.workplace_type:
        return False
    return bool(a and b and a == b)


def identity_reason(left, right):
    if not left.employer_id or left.employer_id != right.employer_id:
        return None
    if left.requisition_id and right.requisition_id and left.requisition_id != right.requisition_id:
        return None
    if (left.source == right.source and left.provider_job_id and right.provider_job_id
            and left.provider_job_id == right.provider_job_id):
        return "provider_employer_posting_id"
    # Two distinct known postings on one provider are not merged on generic URLs/content.
    distinct_postings = (left.source == right.source and left.provider_job_id and right.provider_job_id
                         and left.provider_job_id != right.provider_job_id)
    if (left.requisition_id and left.requisition_id == right.requisition_id
            and normalized(left.title) == normalized(right.title) and compatible_location(left, right)):
        return "employer_requisition"
    if distinct_postings:
        return None
    urls_a = {canonical_url(v) for v in (left.original_url, left.application_url, left.canonical_url, left.url) if v}
    urls_b = {canonical_url(v) for v in (right.original_url, right.application_url, right.canonical_url, right.url) if v}
    if (urls_a & urls_b) - {""}:
        return "canonical_url"
    # Alias assignment is performed only from exact verified registry names. Fuzzy names never resolve ownership.
    if (normalized(left.title) == normalized(right.title) and compatible_location(left, right)
            and left.description_hash and left.description_hash == right.description_hash
            and left.source_classification != right.source_classification
            and "aggregator" in {left.source_classification, right.source_classification}):
        return "exact_description_employer_location"
    return None
