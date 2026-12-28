"""Deterministic synthetic catalog benchmark; no network, CVs or model weights."""
from __future__ import annotations

import argparse
import cProfile
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import pstats
import statistics
import tempfile
import time
import tracemalloc

from sqlalchemy import create_engine, event
from app.discovery.catalog import Catalog
from app.discovery.models import BoardBatch, DiscoveryOptions, SourceResult
from app.discovery.query import matches
from app.models.schemas import JobPosting


def corpus(size):
    published = datetime(2026, 12, 23, 12, tzinfo=timezone.utc)
    jobs = []
    for i in range(size):
        title = ["Machine Learning Engineer", "Data Scientist", "Embedded Systems Engineer", "Accountant"][i % 4]
        description = f"Synthetic fixture {i}. " + ("Python SQL engineering requirements. " * 20)
        url = f"https://example.org/synthetic/{i}"
        jobs.append(JobPosting(id=f"job_synthetic_{i}",provider_job_id=str(i),employer_id=f"synthetic_{i%25}",
            source="greenhouse",source_classification="official",employer_verified=True,
            title=title,company=f"Synthetic employer {i%25}",location="Berlin, Germany",country_codes=["DE"],
            url=url,original_url=url,application_url=url,canonical_url=url,
            requisition_id=f"synthetic-{i}",description=description,
            description_hash=hashlib.sha256(description.encode()).hexdigest(),
            original_published_at=published,posted_at=published,listing_status="active"))
    return jobs


def percentile95(values):
    return sorted(values)[max(0, __import__("math").ceil(len(values)*.95)-1)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--label",required=True)
    parser.add_argument("--sizes",nargs="+",type=int,default=[500,1000,5000,10000])
    parser.add_argument("--repeats",type=int,default=3)
    parser.add_argument("--search-repeats",type=int,default=20)
    parser.add_argument("--query",choices=["Machine Learning Engineer","*","Python"],default="Machine Learning Engineer")
    parser.add_argument("--output",required=True)
    args = parser.parse_args()
    if not 1 <= args.repeats <= 5 or any(not 1 <= n <= 10000 for n in args.sizes):
        parser.error("Bound sizes to 1..10000 and repeats to 1..5")
    report = {"synthetic":True,"label":args.label,"environment":platform.platform(),"search_query":args.query,
        "python":platform.python_version(),"corpus_version":1,"measurements":[],
        "scope":"SQLite catalog only; prebuilt identical synthetic jobs; no network/ranking/UI; peak Python allocations, not RSS"}
    for size in args.sizes:
        jobs = corpus(size)
        fingerprint = hashlib.sha256("\n".join(j.model_dump_json() for j in jobs).encode()).hexdigest()
        cold, warm, sql_counts = [], [], []
        with tempfile.TemporaryDirectory(prefix="jobcopilot-benchmark-") as folder:
            for repetition in range(args.repeats):
                bind = create_engine("sqlite:///"+(Path(folder)/f"{repetition}.db").as_posix())
                catalog = Catalog(bind)
                queries = [0]
                def count_sql(*unused):
                    queries[0] += 1
                event.listen(bind,"before_cursor_execute",count_sql)
                diagnostic = SourceResult(source="synthetic",provider="greenhouse",status="successful",
                    received=size,complete=False,fetched_at=datetime(2026,12,24,12,tzinfo=timezone.utc))
                for pass_index, timings in enumerate((cold,warm)):
                    run = catalog.start_run([])
                    queries[0] = 0
                    start = time.perf_counter()
                    result = catalog.ingest(run,BoardBatch(jobs=jobs,diagnostic=diagnostic))
                    timings.append(time.perf_counter()-start)
                    if pass_index == 0:
                        assert result["new"] == size
                        sql_counts.append(queries[0])
                    else:
                        assert result["new"] == 0 and result["changes"] == 0
                if repetition == args.repeats-1:
                    search_times = []
                    for _ in range(args.search_repeats):
                        start = time.perf_counter()
                        if hasattr(catalog,"search"):
                            found = catalog.search(args.query,["Germany"],24,100,
                                DiscoveryOptions(freshness_mode="available"))
                        else:
                            found = [j for j in catalog.list_jobs(size) if matches(j,args.query,
                                ["Germany"],24,DiscoveryOptions(freshness_mode="available"))][:100]
                        assert len(found) == min(100,(size+3)//4)
                        search_times.append(time.perf_counter()-start)
                    tracemalloc.start()
                    run = catalog.start_run([])
                    profiler = cProfile.Profile()
                    profiler.enable()
                    catalog.ingest(run,BoardBatch(jobs=jobs,diagnostic=diagnostic))
                    profiler.disable()
                    _,peak = tracemalloc.get_traced_memory()
                    tracemalloc.stop()
                    profile_path = Path(args.output).with_suffix(f".{size}.profile.txt")
                    profile_path.parent.mkdir(parents=True,exist_ok=True)
                    with profile_path.open("w",encoding="utf-8") as handle:
                        pstats.Stats(profiler,stream=handle).strip_dirs().sort_stats("cumulative").print_stats(20)
                bind.dispose()
        entry = {"size":size,"corpus_sha256":fingerprint,"cold_ingest_seconds":cold,"warm_ingest_seconds":warm,
            "cold_median_seconds":statistics.median(cold),"warm_median_seconds":statistics.median(warm),
            "cold_sql_statements":sql_counts,"search_seconds":search_times,
            "search_p95_seconds":percentile95(search_times),"python_peak_allocated_bytes_warm_profiled":peak}
        report["measurements"].append(entry)
        path = Path(args.output)
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
        print(json.dumps({k:v for k,v in entry.items() if not isinstance(v,list)}),flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
