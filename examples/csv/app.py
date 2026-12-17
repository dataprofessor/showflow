import pandas as pd
import streamlit as st

visits = pd.read_csv("visits.csv")

st.title("Daily visits")
st.bar_chart(
    visits, x="Day", y="Visits",
    sort=False, color="#3A8EEE"
)
