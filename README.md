# Creator Campaign Intelligence

> A portfolio project for creator marketing and partnerships analytics roles (e.g. Humanz, Ubiquitous).

---

## Project Story

Partnerships teams need to answer: *Which creators should we shortlist for this campaign?* This project demonstrates how a data analyst can support that decision using real public YouTube data—no mock data, no scraping.

**What I built:**
1. **Data pipeline**: Collects real creator and video metrics via YouTube Data API v3
2. **Creator Campaign Intelligence Dashboard**: A Streamlit app for executive overview, cohort benchmarking, awareness vs engagement analysis, and creator shortlisting

---

## Business Problem

Creator marketing teams must:
- Discover creators by category
- Evaluate reach (awareness) vs interaction quality (engagement)
- Shortlist partners for campaigns
- Communicate recommendations to clients in business language

This project simulates that workflow end-to-end using real public data.

---

## Why This Matters for Creator Marketing Analytics

- Mirrors workflows at Humanz, Ubiquitous, and similar platforms
- Uses real API data (no synthetic rows)
- Produces client-ready outputs: shortlists, quadrant analysis, recap narratives

---

## Real Data Provenance

- **Source**: YouTube Data API v3 (official, no scraping)
- **Coverage**: 200 creators, ~1,400 videos
- **Categories**: beauty, fitness, food, travel, lifestyle
- **Tiers**: nano (<10K), micro (10K–100K), mid (100K–1M), macro (>1M)

---

## Methodology

1. **Seed discovery**: Search channels by category
2. **Channel metrics**: Subscribers, views, video count
3. **Video metrics**: Recent videos per channel; views, likes, comments
4. **Feature engineering**: engagement_proxy, awareness_score, engagement_score, consistency_score, creator_fit_score
5. **Dashboard**: Executive overview, cohort benchmarks, quadrant analysis, shortlist tool

---

## Key Findings (from current sample)

- Creator tiers are distributed across nano to macro
- Awareness vs engagement quadrant analysis surfaces distinct creator profiles
- High-awareness / high-engagement creators are ideal for full-funnel campaigns
- Shortlist tool enables filtering by tier, category, and scores with CSV export

---

## Setup (3 commands max)

```bash
cd youtube_creator_data_pipeline
./setup.sh
make run
```

Create `.env` first:

```bash
cp .env.example .env
# Edit .env: YOUTUBE_API_KEY=your_key
```

---

## Run the Dashboard

```bash
streamlit run dashboard/app.py
```

**Dashboard pages:**
- Executive Overview
- Creator Cohort Benchmarking
- Awareness vs Engagement Analysis
- Creator Shortlist Tool
- Client-Facing Recap

---

## Screenshots

<!-- Add screenshots of dashboard pages for portfolio visibility -->

| Page | Description |
|------|-------------|
| Executive Overview | Creators, videos, tier distribution, top 10 by fit score |
| Cohort Benchmarking | Engagement/views by tier, awareness vs engagement scatter |
| Awareness vs Engagement | Quadrant analysis with business interpretation |
| Shortlist Tool | Filters + CSV export |

---

## Limitations

- **Public data only**: No CPM, spend, or conversion data
- **Sample bias**: Search-based discovery; may underrepresent niches
- **Point-in-time**: Snapshot; refresh for ongoing use
- **API quota**: YouTube daily quota may limit scale

---

## Next Steps (production version)

- Add more categories and channels
- Optimize quota usage (reduce search calls)
- Integrate campaign delivery data where available
- Deploy dashboard (Streamlit Cloud, etc.)

---

## Deliverables

- `deliverables/client_recap_sample.md` — Sample client-facing recap
- `deliverables/recruiter_share_summary.md` — Recruiter quick reference
- `deliverables/resume_bullets.md` — Resume bullets for this project
