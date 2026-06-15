# JobCopilot AI

### Multi-Agent Job Discovery, Matching & Career Intelligence Platform

## Overview

JobCopilot AI is a production-style multi-agent AI platform designed to help job seekers discover relevant opportunities, analyze job-market demand, identify skill gaps, optimize resumes, and generate tailored application materials.

Unlike traditional ATS scanners that rely on keyword matching, JobCopilot combines semantic search, embedding models, cross-encoder reranking, and specialized AI agents to understand both candidate profiles and job descriptions.

The platform focuses on European job markets and supports intelligent job discovery, resume optimization, career intelligence, and application automation.

---

# Key Features

## Resume Intelligence Agent

Parses uploaded resumes and extracts:

* Skills
* Experience
* Education
* Certifications
* Projects
* Career trajectory

Automatically identifies likely career paths:

* AI Engineer
* ML Engineer
* LLM Engineer
* Data Scientist
* Data Engineer
* Analytics Engineer
* Business Analyst

---

## Job Discovery Agent

Aggregates recent opportunities from multiple sources.

Current sources:

* Arbeitnow
* Remotive
* Berlin Startup Jobs

Optional integrations:

* Adzuna
* Jooble

Supports:

* Germany
* Austria
* Switzerland
* Netherlands
* Europe Remote

Freshness filters:

* Last 24 Hours
* Last 48 Hours
* Last 72 Hours
* Last 7 Days

---

## Job Parsing Agent

Transforms raw job descriptions into structured profiles.

Extracts:

* Required Skills
* Preferred Skills
* Experience Requirements
* Education Requirements
* Seniority Level
* Location Information

---

## Hybrid Matching Agent

Uses modern NLP models instead of keyword matching.

### Embedding Model

BAAI/bge-small-en-v1.5

### Cross Encoder

cross-encoder/ms-marco-MiniLM-L-6-v2

Final ranking combines:

* Skill Match
* Experience Match
* Role Similarity
* Education Alignment
* Semantic Similarity

to generate an overall fit score.

---

## Career Intelligence Agent

Provides:

* Career fit analysis
* Missing skills
* Competitive strengths
* Resume positioning recommendations

---

## Market Trend Agent

Analyzes discovered jobs and identifies:

* Most requested skills
* Popular technologies
* Hiring trends
* Experience distributions
* High-demand locations

---

## Resume Optimization Agent

Generates structured resume improvements.

For every recommendation:

Current Resume Content

↓

Suggested Improvement

↓

Reason For Change

The system never invents experience and only rewrites existing information.

---

## Cover Letter Agent

Generates structured cover letters using:

1. Education Background
2. Professional Experience
3. Job Requirement Alignment
4. Company Motivation
5. Closing Statement

---

## LinkedIn Outreach Agent

Creates:

* Recruiter Outreach Message
* Hiring Manager Message
* Follow-Up Message

for professional networking.

---

## Application Tracker Agent

Tracks application status:

* Saved
* Applied
* Interview
* Rejected
* Offer

---

## Daily Discovery Agent

Periodically searches for new opportunities and highlights newly matched jobs.

---

# System Architecture

Resume Upload
↓
Resume Intelligence Agent
↓
Job Discovery Agent
↓
Job Parsing Agent
↓
Hybrid Matching Agent
↓
Career Intelligence Agent
↓
Market Trend Agent
↓
Resume Optimization Agent
↓
Cover Letter Agent
↓
LinkedIn Outreach Agent
↓
Application Tracker Agent

---

# Technology Stack

## Frontend

* Streamlit

## Backend

* FastAPI

## Agent Orchestration

* LangGraph

## AI Models

* BAAI/bge-small-en-v1.5
* cross-encoder/ms-marco-MiniLM-L-6-v2

## NLP Libraries

* Sentence Transformers
* Transformers

## Storage

* SQLite
* JSON

## Language

* Python

---

# Local Setup

## Clone Repository

```bash
git clone https://github.com/YOUR_USERNAME/jobcopilot-ai.git
cd jobcopilot-ai
```

---

## Create Virtual Environment

### Windows

```powershell
py -3.11 -m venv .venv
.venv\Scripts\activate
```

### Linux / macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
```

---

## Install Dependencies

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

---

## Download Local Models

```bash
python -m scripts.download_models
```

---

## Configure Environment Variables

Create:

```text
.env
```

Optional API Keys:

```env
ADZUNA_APP_ID=
ADZUNA_APP_KEY=

JOOBLE_API_KEY=
```

The application works without these keys using public job sources.

---

# Running the Application

## Streamlit Frontend

### PowerShell

```powershell
$env:PYTHONPATH="."
python -m streamlit run app/ui/streamlit_app.py
```

### Git Bash

```bash
export PYTHONPATH=.
python -m streamlit run app/ui/streamlit_app.py
```

Open:

```text
http://localhost:8501
```

---

## FastAPI Backend (Optional)

```bash
uvicorn app.main:app --reload --port 8000
```

Open:

```text
http://localhost:8000/docs
```

---

# Example Workflow

1. Upload Resume
2. Select Country
3. Select Experience Level
4. Select Freshness Filter
5. Discover Jobs
6. Analyze Fit Scores
7. Review Skill Gaps
8. Generate Resume Improvements
9. Generate Cover Letter
10. Generate LinkedIn Outreach Messages

---

# Supported Experience Levels

* 0–2 Years
* 2–3 Years
* 3–5 Years
* 5–8 Years
* 8+ Years

---

# Future Roadmap

Planned enhancements:

* Adzuna Integration
* Jooble Integration
* Salary Intelligence Agent
* ATS Simulation Engine
* Recruiter CRM
* Email Automation
* Cloud Deployment
* Multi-Language Support
* SerpAPI Integration
* Apify Integration

---

# Project Highlights

* Multi-Agent Architecture
* Semantic Job Matching
* Career Intelligence Analytics
* Local AI Inference
* Resume Optimization
* Cover Letter Automation
* LinkedIn Outreach Generation
* Market Trend Analysis

---

# Disclaimer

JobCopilot AI provides decision-support recommendations and should not replace professional career advice. Generated application materials should always be reviewed before submission.
