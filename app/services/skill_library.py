from __future__ import annotations

# Broad but still curated taxonomy. Used by resume parsing, job parsing, market intelligence, and gap analysis.
# Keep lowercase canonical forms here; display names are created by format_skill().
SKILL_CATEGORIES: dict[str, list[str]] = {
    "programming": [
        "python", "r", "sql", "java", "scala", "javascript", "typescript", "c++", "c#", "bash", "powershell",
        "pandas", "numpy", "scipy", "scikit-learn", "tensorflow", "keras", "pytorch", "matplotlib", "seaborn",
    ],
    "data_engineering": [
        "spark", "pyspark", "databricks", "airflow", "dbt", "kafka", "flink", "etl", "elt", "data pipeline",
        "data warehouse", "data lake", "lakehouse", "snowflake", "redshift", "bigquery", "synapse", "postgresql",
        "mysql", "mongodb", "oracle", "teradata", "hadoop", "hive", "delta lake", "iceberg", "azure data factory",
    ],
    "analytics_bi": [
        "power bi", "powerbi", "tableau", "looker", "qlik", "excel", "power query", "dax", "dashboard", "reporting",
        "kpi", "forecasting", "statistics", "a/b testing", "experimentation", "business intelligence", "data visualization",
    ],
    "cloud_devops": [
        "aws", "azure", "gcp", "docker", "kubernetes", "terraform", "jenkins", "github actions", "gitlab ci",
        "ci/cd", "linux", "api", "rest api", "fastapi", "flask", "streamlit", "mlflow", "git", "github",
    ],
    "ai_genai": [
        "machine learning", "deep learning", "nlp", "llm", "large language model", "rag", "retrieval augmented generation",
        "langchain", "langgraph", "llamaindex", "chroma", "faiss", "vector database", "embedding", "transformers",
        "hugging face", "prompt engineering", "agentic ai", "agents", "fine-tuning", "fine tuning", "lora", "qwen", "llama", "generative ai", "openai", "ollama", "vllm", "ragas", "vector store",
    ],
    "business_analysis": [
        "business analysis", "requirements gathering", "stakeholder management", "jira", "agile", "scrum", "kanban",
        "brd", "frd", "srs", "user stories", "process improvement", "gap analysis", "uat", "service now", "servicenow",
    ],
    "product_ops": [
        "roadmap", "product analytics", "market analysis", "customer insights", "crm", "salesforce", "hubspot",
        "operations", "supply chain", "procurement", "compliance", "risk analysis", "cost optimization",
    ],
}

ALIASES = {
    "powerbi": "power bi",
    "ms power bi": "power bi",
    "postgres": "postgresql",
    "py spark": "pyspark",
    "llms": "llm",
    "large language models": "large language model",
    "gen ai": "generative ai",
    "genai": "generative ai",
    "retrieval augmented generation": "rag",
    "vector databases": "vector database",
    "vector stores": "vector store",
    "ci cd": "ci/cd",
    "cicd": "ci/cd",
    "scikit learn": "scikit-learn",
    "service now": "servicenow",
    "adf": "azure data factory",
    "gcp cloud": "gcp",
}

ALL_SKILLS = sorted({s for vals in SKILL_CATEGORIES.values() for s in vals} | set(ALIASES.keys()))

HIGH_VALUE_SKILLS = {
    "python", "sql", "spark", "pyspark", "databricks", "airflow", "dbt", "kafka", "snowflake", "aws", "azure", "gcp",
    "power bi", "tableau", "machine learning", "llm", "rag", "langchain", "langgraph", "generative ai", "agentic ai", "vector database", "vector store", "hugging face", "transformers", "docker", "kubernetes", "fastapi",
    "requirements gathering", "stakeholder management", "business analysis", "jira", "agile", "statistics", "forecasting",
}

SOFT_OR_LOW_SIGNAL = {"excel", "git", "agile", "scrum", "jira", "dashboard", "reporting", "kpi"}


def normalize_skill(skill: str) -> str:
    s = (skill or "").lower().strip().replace("_", " ")
    s = " ".join(s.replace("-", " ").split())
    if s == "c ++":
        s = "c++"
    if s == "c #":
        s = "c#"
    return ALIASES.get(s, s)


def format_skill(skill: str) -> str:
    s = normalize_skill(skill)
    special = {
        "sql": "SQL", "aws": "AWS", "azure": "Azure", "gcp": "GCP", "api": "API", "rest api": "REST API", "ci/cd": "CI/CD", "power bi": "Power BI",
        "dbt": "dbt", "dax": "DAX", "etl": "ETL", "elt": "ELT", "nlp": "NLP", "llm": "LLM", "rag": "RAG", "langgraph": "LangGraph", "langchain": "LangChain",
        "lora": "LoRA", "qwen": "Qwen", "faiss": "FAISS", "vllm": "vLLM", "ragas": "RAGAS", "openai": "OpenAI", "uat": "UAT", "brd": "BRD", "frd": "FRD", "srs": "SRS",
    }
    return special.get(s, s.title())


def skill_category(skill: str) -> str:
    s = normalize_skill(skill)
    for cat, vals in SKILL_CATEGORIES.items():
        if s in {normalize_skill(v) for v in vals}:
            return cat
    return "other"
