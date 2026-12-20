"""Run from an empty folder with the development version of Showflow."""
import showflow as sf

with sf.record("verified.mp4", preset="tutorial", resolution="1080p",
               fps=30, quality="fast", provenance=True) as rec:
    rec.open("https://docs.python.org/3/")
    rec.click("Tutorial", path="/3/tutorial/index.html")
    rec.expect_text("The Python Tutorial")

print(rec.validate())
