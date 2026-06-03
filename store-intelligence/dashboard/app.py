"""Streamlit live dashboard for Store Intelligence Platform."""

import os
import time

import pandas as pd
import requests
import streamlit as st

API_URL = os.getenv("SI_DASHBOARD_API_URL", "http://localhost:8000")
STORE_ID = os.getenv("SI_DEFAULT_STORE_ID", "STORE_BLR_001")
REFRESH_SECONDS = 5


def fetch(path: str):
    try:
        resp = requests.get(f"{API_URL}{path}", timeout=5)
        resp.raise_for_status()
        return resp.json()
    except requests.RequestException as exc:
        st.error(f"API error: {exc}")
        return None


st.set_page_config(page_title="Store Intelligence", layout="wide")
st.title("Store Intelligence Dashboard")
st.caption(f"Store: **{STORE_ID}** (Brigade Road) · Auto-refresh every {REFRESH_SECONDS}s")

health = fetch("/health")
if health:
    status_color = "🟢" if health["status"] == "healthy" else "🟡"
    st.sidebar.markdown(f"{status_color} **{health['status'].upper()}**")
    st.sidebar.write(f"Last event: {health.get('last_event_timestamp', 'N/A')}")
    st.sidebar.write(f"Stale feed: {health.get('stale_feed', False)}")

metrics = fetch(f"/stores/{STORE_ID}/metrics")
if metrics:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Unique Visitors", metrics["unique_visitors"])
    c2.metric("Conversion Rate", f"{metrics['conversion_rate']}%")
    c3.metric("Avg Dwell (s)", metrics["avg_dwell_time"])
    c4.metric("Queue Depth", metrics["queue_depth"])

col_left, col_right = st.columns(2)

with col_left:
    st.subheader("Conversion Funnel")
    funnel = fetch(f"/stores/{STORE_ID}/funnel")
    if funnel:
        df = pd.DataFrame(
            {"Stage": ["Entry", "Zone Visit", "Billing", "Purchase"], "Count": [
                funnel["entry"], funnel["zone_visit"], funnel["billing"], funnel["purchase"]
            ]}
        )
        st.bar_chart(df.set_index("Stage"))

with col_right:
    st.subheader("Zone Heatmap")
    heatmap = fetch(f"/stores/{STORE_ID}/heatmap")
    if heatmap:
        hz = pd.DataFrame(
            list(heatmap["zones"].items()), columns=["Zone", "Intensity"]
        )
        st.bar_chart(hz.set_index("Zone"))

st.subheader("Anomalies")
anomalies = fetch(f"/stores/{STORE_ID}/anomalies")
if anomalies:
    if not anomalies["anomalies"]:
        st.success("No anomalies detected")
    else:
        for a in anomalies["anomalies"]:
            icon = "⚠️" if a["severity"] == "WARN" else "ℹ️"
            st.warning(f"{icon} **{a['type']}**: {a['message']} → _{a['suggested_action']}_")

st.subheader("Live Events")
events_file = os.getenv("SI_EVENTS_PATH", "data/events.jsonl")
try:
    with open(events_file) as f:
        lines = f.readlines()[-20:]
    recent = [__import__("json").loads(l) for l in lines if l.strip()]
    if recent:
        st.dataframe(pd.DataFrame(recent)[
            ["timestamp", "event_type", "visitor_id", "zone_id", "is_staff"]
        ].iloc[::-1], use_container_width=True)
except FileNotFoundError:
    st.info("No events file yet. Run the pipeline on CCTV footage.")

time.sleep(REFRESH_SECONDS)
st.rerun()
