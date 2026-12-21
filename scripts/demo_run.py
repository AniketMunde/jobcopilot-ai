from app.agents.workflow import run_pipeline, run_application_pipeline

CV = """
Yash Parmar
Data Analyst / Business Analyst
Skills: Python, SQL, Tableau, Power BI, Excel, Jira, Agile, Machine Learning, Pandas, Business Analysis, Requirements Gathering
Experience: 3 years as Business Analyst at TCS. Built dashboards, automated reporting, gathered requirements, supported migration projects, improved delivery efficiency.
Projects: RAG system using LangChain and Chroma. Power BI procurement dashboard. Sales analytics dashboard in Tableau.
Education: MS Business Analytics.
"""

if __name__ == "__main__":
    state = run_pipeline(CV, "data analyst OR business analyst OR data engineer", ["Germany", "Europe Remote"], 168, 10)
    print("Profile skills:", state["resume_profile"].skills)
    for i, m in enumerate(state["matches"][:5], 1):
        print(f"{i}. {m.fit_score}% | {m.job.title} | {m.job.company} | missing={m.missing_skills[:4]}")
    if state["matches"]:
        state = run_application_pipeline(state, state["matches"][0].job.id)
        print("\nCover letter preview:\n", state["application_drafts"].cover_letter[:600])
