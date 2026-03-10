# Creator Campaign Intelligence Dashboard — Recruiter Summary

## Project Snapshot

A portfolio project demonstrating **creator marketing analytics** and **partnerships-style data work** using real YouTube Data API v3 data.

---

## What This Project Shows

1. **Data pipeline**: Collects real creator and video metrics via YouTube Data API v3 (no mock data)
2. **Business analytics layer**: Streamlit dashboard for executive overview, cohort benchmarking, awareness vs engagement, and creator shortlisting
3. **Client-ready output**: Business language, exportable shortlists, and clear limitations

---

## Tech Stack

- Python, pandas, YouTube Data API v3
- Streamlit, Plotly
- Modular pipeline (seed → channels → videos → features)

---

## Relevance to Creator Marketing Roles

- Mirrors workflows at Humanz, Ubiquitous, and similar creator analytics platforms
- Answers questions like: Which creators for awareness? Which for engagement? How to shortlist?

---

## How to Run

1. `./setup.sh` (creates venv, installs deps, checks API key)
2. `make run` (runs data pipeline)
3. `streamlit run dashboard/app.py` (launches dashboard)

---

## Portfolio Use

- **Resume**: Use bullets under "Creator Analytics" or "Data Analytics"
- **Interview**: 20-second pitch: "I built a creator analytics project using real YouTube data. I collected creator and video metrics, then built a dashboard to benchmark cohorts, compare awareness vs engagement, and support creator shortlisting for partnerships teams."
- **GitHub**: Include screenshots of dashboard pages and key findings
