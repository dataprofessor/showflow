from pathlib import Path
from showflow import Browser, Camera, Recorder

page = Path(__file__).with_name("report.html")
with Recorder(resolution="1080p", fps=30, captions=True,
              browser=Browser(theme="dark"), camera=Camera(mode="off")) as rec:
    rec.page.set_content(page.read_text(encoding="utf-8"))
    rec.fill(rec.page.get_by_label("Recipient"), "team@example.com",
             caption="Enter the team's email address.")
    rec.click("Friday", caption="Choose Friday for delivery.")
    rec.click("Schedule report", caption="Save the weekly schedule.", hold=1.8)
    assert "every Friday" in rec.page.locator("output").inner_text()
rec.export("report.mp4")
