from showflow import Recorder

with Recorder("notebook", resolution="1080p", fps=30) as rec:
    rec.open("https://colab.research.google.com/notebooks/intro.ipynb",
             window="colab", ready_selector='h1:has-text("Welcome to Colab!")')
    rec.expect_text("Welcome to Colab!")
    rec.show(rec.page.locator('h1:has-text("Welcome to Colab!")'), caption="Explore the Colab welcome notebook")

rec.export("notebook.mp4", captions=True)
