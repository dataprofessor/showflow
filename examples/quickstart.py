from showflow import Browser, Recorder

with Recorder(
    "tutorial",
    browser=Browser(name="none"),
    resolution="1080p",
    fps=30,
) as rec:
    rec.open("https://docs.python.org/3/", caption="Find the Python tutorial.")
    rec.click(
        "Tutorial",
        narration="Open the tutorial in "
                  "the Python documentation.",
    )
    rec.page.wait_for_url(
        "**/tutorial/index.html"
    )
    rec.show(
        "css=h1",
        narration="Choose a chapter to "
                  "start learning Python.",
    )

rec.export("tutorial.mp4")
