from showflow import Browser, Recorder

with Recorder("split", resolution="1080p", fps=30,
              browser=Browser(theme="dark"), browser_padding="5%",
              background="tide") as rec:
    rec.open_editor("app.py", window="code")
    rec.open("http://127.0.0.1:8501", window="app",
             ready_selector=".mark-rect.role-mark path >> nth=4")
    rec.switch_window("code")
    rec.layout("side-by-side", windows=["code", "app"], ratio=0.5)
    rec.layout("single", window="app")
    rec.expect_text("Daily visits")

rec.export("split.mp4")
