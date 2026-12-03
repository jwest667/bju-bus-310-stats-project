"""Streamlit dashboard for BUS 310 airport trip economics."""

from pathlib import Path

import pandas as pd
import streamlit as st


ROOT = Path(__file__).resolve().parent
FIGURES = ROOT / "outputs" / "figures"

st.set_page_config(page_title="Airport Trip Economics", layout="wide")
st.title("Airport Trip Economics")
st.caption(
    "BUS 310 | Do airport pickup trips generate higher gross fares and lower unit "
    "revenue, and does airport pickup change cancellation risk?"
)

col1, col2, col3 = st.columns(3)
col1.metric("Completed trips", "16,827")
col2.metric("Mean completed fare", "$35.93")
col3.metric("Completed fare SD", "$26.44")

panel = FIGURES / "airport_trip_economics_panel_charts.png"
city = FIGURES / "city_breakdown.png"
hourly = FIGURES / "hourly_fare_curve.png"

if panel.exists():
    st.image(str(panel), use_container_width=True)
else:
    st.info("Run `python analysis/airport_trip_analysis.py` to generate the figures.")

st.subheader("Core findings")
st.markdown(
    """
- **Gross fare:** Airport $51.62 vs. non-airport $32.48; +$19.14 (Welch t = 37.60, p < 0.001).
- **Unit revenue:** Airport $1.98/km vs. non-airport $2.33/km; -$0.36/km (Welch t = -18.05, p < 0.001).
- **Cancellation risk:** Airport 14.3416% vs. non-airport 14.94%; chi-squared = 0.8226, p = 0.3644.
- **Fare prediction:** categorical hour raises training R-squared from 0.209 to 0.345.
"""
)

two_col1, two_col2 = st.columns(2)
with two_col1:
    if city.exists():
        st.image(str(city), use_container_width=True)
with two_col2:
    if hourly.exists():
        st.image(str(hourly), use_container_width=True)

model_path = ROOT / "data" / "model_results.csv"
if model_path.exists():
    st.subheader("Model validation")
    st.dataframe(pd.read_csv(model_path), use_container_width=True)