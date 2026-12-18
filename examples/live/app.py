import time
import altair as alt
import pandas as pd
import streamlit as st
time.sleep(2)  # Demo delay
visits = pd.read_csv("visits.csv")
st.title("Daily visits")
chart = alt.Chart(visits).mark_bar(
    color="#3A8EEE", tooltip=True,
    width={"band": 1.03}
).encode(
    alt.X("Day", sort=None),
    y="Visits")
st.altair_chart(chart, width="stretch")
