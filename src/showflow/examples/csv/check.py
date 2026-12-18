"""Verify the tutorial data and run the actual app without a web server."""
import pandas as pd
from streamlit.testing.v1 import AppTest

data = pd.read_csv("visits.csv")
assert list(data.columns) == ["Day", "Visits"]
assert len(data) == 5
assert data.loc[data.Visits.idxmax(), "Day"] == "Thursday"
assert data.Visits.max() == 242
app = AppTest.from_file("app.py").run(timeout=20)
assert not app.exception, list(app.exception)
assert app.title[0].value == "Daily visits"
assert len(app.get("arrow_vega_lite_chart")) == 1
print("5 rows verified. Peak: Thursday, 242 visits. Chart rendered.")
