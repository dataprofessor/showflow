"""Walk through the Python tutorial on the official documentation site."""
from showflow import Browser, Recorder

with Recorder("tutorial", resolution="1080p", fps=30, browser=Browser(name="none")) as rec:
    rec.open("https://docs.python.org/3/tutorial/index.html")
    rec.click(rec.page.locator('a[href="appetite.html"]:visible').first,
              narration="Open the first chapter of the Python tutorial.")
    rec.page.wait_for_url("**/tutorial/appetite.html")
    rec.show(rec.page.locator("h1").first,
             narration="The first chapter introduces what Python can do.")
rec.export("tutorial.mp4")
