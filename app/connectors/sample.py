from __future__ import annotations
from datetime import datetime, timezone
from app.connectors.base import JobConnector
from app.models.schemas import JobPosting

class SampleConnector(JobConnector):
    name = "sample_local"
    def search(self, query: str, locations: list[str], freshness_hours: int, max_results: int) -> list[JobPosting]:
        samples = [
            JobPosting(id="demo-siemens-data-engineer", title="Data Engineer - Industrial AI", company="Siemens Energy", location="Munich, Germany", country="Germany", url="https://example.com/siemens", source=self.name, posted_at=datetime.now(timezone.utc), remote=False, description="Required: Python, SQL, Azure, Spark, Databricks, ETL, data warehouse, stakeholder communication. Build analytics pipelines for industrial AI use cases. 2+ years experience preferred."),
            JobPosting(id="demo-sap-ai-analyst", title="AI Business Systems Analyst", company="SAP", location="Walldorf / Remote Europe", country="Germany", url="https://example.com/sap", source=self.name, posted_at=datetime.now(timezone.utc), remote=True, description="You have business analysis, requirements gathering, SQL, Python, Jira, Agile, stakeholder management, and knowledge of LLM or RAG systems. Power BI is a plus."),
            JobPosting(id="demo-bmw-bi", title="Business Intelligence Analyst", company="BMW Group", location="Berlin, Germany", country="Germany", url="https://example.com/bmw", source=self.name, posted_at=datetime.now(timezone.utc), remote=False, description="Required skills include SQL, Tableau, Power BI, Excel, data visualization, KPI reporting, statistics, business analytics, and collaboration with finance and operations teams."),
        ]
        return samples[:max_results]
