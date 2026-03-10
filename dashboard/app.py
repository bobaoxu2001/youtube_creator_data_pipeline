"""
Creator Campaign Intelligence Dashboard
Business-facing analytics for creator partnerships.
Uses existing processed CSVs only — no API calls.
"""
from pathlib import Path

import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go

# Paths relative to project root
PROJECT_ROOT = Path(__file__).resolve().parent.parent
CF_PATH = PROJECT_ROOT / "data" / "processed" / "creator_features.csv"
VF_PATH = PROJECT_ROOT / "data" / "processed" / "video_features.csv"

st.set_page_config(
    page_title="Creator Campaign Intelligence",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Load data once
@st.cache_data
def load_data():
    cf = pd.read_csv(CF_PATH)
    vf = pd.read_csv(VF_PATH)
    return cf, vf

cf, vf = load_data()

# Fill NaN for display where needed
cf_display = cf.copy()
for col in ["awareness_score", "engagement_score", "creator_fit_score", "consistency_score", "engagement_proxy", "avg_views"]:
    if col in cf_display.columns:
        cf_display[col] = cf_display[col].fillna(0)

# Sidebar navigation
page = st.sidebar.radio(
    "Navigate",
    [
        "Executive Overview",
        "Creator Cohort Benchmarking",
        "Awareness vs Engagement",
        "Creator Shortlist Tool",
        "Client-Facing Recap",
    ],
)

# --- Executive Overview ---
if page == "Executive Overview":
    st.title("Executive Overview")
    st.markdown("---")

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Creators", int(cf_display.shape[0]))
    with col2:
        st.metric("Videos", int(vf.shape[0]))
    with col3:
        avg_eng = cf_display["engagement_proxy"].replace(0, pd.NA).dropna()
        avg_eng_val = float(avg_eng.mean()) if len(avg_eng) > 0 else 0
        st.metric("Avg Engagement Proxy", f"{avg_eng_val:.4f}" if avg_eng_val else "N/A")
    with col4:
        avg_views = cf_display["avg_views"].replace(0, pd.NA).dropna()
        avg_views_val = float(avg_views.mean()) if len(avg_views) > 0 else 0
        st.metric("Avg Views", f"{avg_views_val:,.0f}" if avg_views_val else "N/A")

    st.subheader("Creator Tier Distribution")
    tier_counts = cf_display["creator_tier"].value_counts().reindex(["nano", "micro", "mid", "macro"]).fillna(0)
    fig_tier = px.bar(
        x=tier_counts.index,
        y=tier_counts.values,
        labels={"x": "Tier", "y": "Count"},
        color=tier_counts.values,
        color_continuous_scale="Blues",
    )
    fig_tier.update_layout(showlegend=False)
    st.plotly_chart(fig_tier, use_container_width=True)

    if "seed_category" in cf_display.columns:
        st.subheader("Top Categories")
        cat_counts = cf_display["seed_category"].value_counts()
        st.bar_chart(cat_counts)

    st.subheader("Top 10 Creators by Fit Score")
    top10 = cf_display.nlargest(10, "creator_fit_score")[
        ["channel_title", "creator_tier", "awareness_score", "engagement_score", "creator_fit_score", "avg_views"]
    ]
    st.dataframe(top10, use_container_width=True, hide_index=True)


# --- Creator Cohort Benchmarking ---
elif page == "Creator Cohort Benchmarking":
    st.title("Creator Cohort Benchmarking")
    st.markdown("---")

    cf_valid = cf_display[cf_display["creator_tier"].notna() & (cf_display["creator_tier"] != "")]

    col1, col2 = st.columns(2)
    with col1:
        eng_by_tier = cf_valid.groupby("creator_tier")["engagement_proxy"].mean().reindex(["nano", "micro", "mid", "macro"])
        fig = px.bar(
            x=eng_by_tier.index,
            y=eng_by_tier.values,
            labels={"x": "Creator Tier", "y": "Avg Engagement Proxy"},
            title="Engagement Proxy by Creator Tier",
        )
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        views_by_tier = cf_valid.groupby("creator_tier")["avg_views"].mean().reindex(["nano", "micro", "mid", "macro"])
        fig2 = px.bar(
            x=views_by_tier.index,
            y=views_by_tier.values,
            labels={"x": "Creator Tier", "y": "Avg Views"},
            title="Avg Views by Creator Tier",
        )
        st.plotly_chart(fig2, use_container_width=True)

    st.subheader("Awareness vs Engagement by Tier")
    fig3 = px.scatter(
        cf_valid,
        x="awareness_score",
        y="engagement_score",
        color="creator_tier",
        hover_name="channel_title",
        category_order={"creator_tier": ["nano", "micro", "mid", "macro"]},
    )
    fig3.update_layout(title="Awareness Score vs Engagement Score (by Tier)")
    st.plotly_chart(fig3, use_container_width=True)

    st.subheader("Consistency Score Distribution")
    cons = cf_valid["consistency_score"].dropna()
    if len(cons) > 0:
        fig4 = px.histogram(cons, nbins=30, labels={"value": "Consistency Score"})
        st.plotly_chart(fig4, use_container_width=True)


# --- Awareness vs Engagement ---
elif page == "Awareness vs Engagement":
    st.title("Awareness vs Engagement Analysis")
    st.markdown("---")

    mid_a = cf_display["awareness_score"].median()
    mid_e = cf_display["engagement_score"].median()

    cf_quad = cf_display.copy()
    cf_quad["quadrant"] = "low / low"
    cf_quad.loc[(cf_quad["awareness_score"] >= mid_a) & (cf_quad["engagement_score"] >= mid_e), "quadrant"] = "high / high"
    cf_quad.loc[(cf_quad["awareness_score"] >= mid_a) & (cf_quad["engagement_score"] < mid_e), "quadrant"] = "high / low"
    cf_quad.loc[(cf_quad["awareness_score"] < mid_a) & (cf_quad["engagement_score"] >= mid_e), "quadrant"] = "low / high"

    fig = px.scatter(
        cf_quad,
        x="awareness_score",
        y="engagement_score",
        color="quadrant",
        hover_name="channel_title",
        size="creator_fit_score",
        size_max=15,
    )
    fig.add_hline(y=mid_e, line_dash="dash", line_color="gray", opacity=0.7)
    fig.add_vline(x=mid_a, line_dash="dash", line_color="gray", opacity=0.7)
    fig.update_layout(
        title="Awareness vs Engagement Quadrant Analysis",
        xaxis_title="Awareness Score",
        yaxis_title="Engagement Score",
    )
    st.plotly_chart(fig, use_container_width=True)

    st.markdown("### Business Interpretation")
    st.markdown("""
| Quadrant | Profile | Best For |
|----------|---------|----------|
| **High Awareness / High Engagement** | Strong reach + strong interaction | Full-funnel campaigns; ideal partners |
| **High Awareness / Low Engagement** | Strong reach, weaker interaction | Top-of-funnel brand exposure |
| **Low Awareness / High Engagement** | Smaller reach, strong interaction | Niche communities, loyalty programs |
| **Low Awareness / Low Engagement** | Early-stage or low-activity | Test pilots; may need more content |

- **Brand awareness objectives** → Prioritize high-awareness creators (top-right quadrants).
- **Engagement / conversion objectives** → Prioritize high-engagement creators (top-left and top-right).
- Use the **Creator Shortlist Tool** to filter and export candidates by these scores.
""")


# --- Creator Shortlist Tool ---
elif page == "Creator Shortlist Tool":
    st.title("Creator Shortlist Tool")
    st.markdown("---")

    col1, col2 = st.columns(2)
    with col1:
        tiers = st.multiselect(
            "Creator Tier",
            options=["nano", "micro", "mid", "macro"],
            default=["nano", "micro", "mid", "macro"],
        )
        cats = ["All"] + cf_display["seed_category"].dropna().unique().tolist()
        cat_sel = st.selectbox("Category", cats)
    with col2:
        min_aware = st.slider("Min Awareness Score", 0.0, 1.0, 0.0, 0.01)
        min_eng = st.slider("Min Engagement Score", 0.0, 1.0, 0.0, 0.01)
        min_cons = st.slider("Min Consistency Score", 0.0, 1.0, 0.0, 0.01)

    df = cf_display.copy()
    df = df[df["creator_tier"].isin(tiers)]
    df = df[df["awareness_score"] >= min_aware]
    df = df[df["engagement_score"] >= min_eng]
    df = df[df["consistency_score"] >= min_cons]
    if cat_sel != "All":
        df = df[df["seed_category"] == cat_sel]

    cols_show = ["channel_title", "creator_tier", "avg_views", "engagement_proxy", "awareness_score", "engagement_score", "consistency_score", "creator_fit_score"]
    shortlist = df[cols_show].sort_values("creator_fit_score", ascending=False)

    st.dataframe(shortlist, use_container_width=True, hide_index=True)
    st.download_button(
        "Export Shortlist to CSV",
        data=shortlist.to_csv(index=False).encode("utf-8"),
        file_name="creator_shortlist.csv",
        mime="text/csv",
    )


# --- Client-Facing Recap ---
elif page == "Client-Facing Recap":
    st.title("Client-Facing Recap")
    st.markdown("---")

    st.markdown("### What We Found")
    st.markdown(f"""
Based on **{int(cf_display.shape[0])} creators** and **{int(vf.shape[0])} videos** from real public YouTube data:

- Creator tiers range from nano to macro, with nano representing the majority of the sample.
- Engagement proxy and awareness/engagement scores have been computed to support campaign planning.
- A subset of creators has high awareness (reach) and/or high engagement (interaction quality), suitable for different campaign objectives.
""")

    st.markdown("### Which Creator Cohorts to Prioritize")
    st.markdown("""
- **For brand exposure** (top-of-funnel): Prioritize high awareness_score creators.
- **For deeper engagement** (likes, comments, community): Prioritize high engagement_score creators.
- **For consistency and predictability**: Use consistency_score to filter creators with steadier performance.
- **For balance**: Use creator_fit_score to surface creators strong across awareness, engagement, and consistency.
""")

    st.markdown("### Which Creators Are Better for Awareness")
    st.markdown("""
Creators in the **high awareness / high engagement** and **high awareness / low engagement** quadrants are better suited for awareness objectives. They deliver broader reach per post and can support brand visibility campaigns.
""")

    st.markdown("### Which Creators Are Better for Engagement")
    st.markdown("""
Creators in the **high awareness / high engagement** and **low awareness / high engagement** quadrants deliver stronger interaction rates. They are better for community building, product trials, and conversion-focused activations.
""")

    st.markdown("### Risks / Limitations of Using Public Data")
    st.markdown("""
- **No campaign performance data**: This dataset uses public metrics only. It does not include CPM, paid spend, conversions, or affiliate outcomes.
- **Sample bias**: The sample reflects search-based discovery. It may underrepresent certain niches or regions.
- **Recency**: Data reflects a point-in-time snapshot. Ongoing campaigns would benefit from fresh pulls.
- **Quota limits**: YouTube API quota constrained the number of videos collected per channel.
""")

    st.markdown("### What a Partnerships Manager Could Say to a Client")
    st.markdown("""
> "We've analyzed creator performance using public YouTube data to benchmark reach, engagement, and consistency. Based on this, we can shortlist creators who align with your campaign goals—whether that's broad awareness or deeper community engagement. The dashboard lets us filter by tier, category, and scores, and export a shortlist for outreach. Keep in mind this is directional; final selection should factor in content fit, rates, and historical campaign data where available."
""")
