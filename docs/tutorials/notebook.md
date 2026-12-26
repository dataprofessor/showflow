# Record a public Colab notebook

Show the welcome notebook in Google Colab and point out the first heading. This tour reads a public page without uploading a file or running a cell.

**Requirements** · Showflow 0.1.16 or later, macOS, Windows or Linux, [Chromium and FFmpeg](../GETTING_STARTED.md#installation) and internet access.

<video controls muted playsinline preload="metadata" aria-label="Public Colab welcome notebook with a caption" src="../media/notebook.mp4"></video>

## Agent prompt

```text
Use Showflow to open https://colab.research.google.com/notebooks/intro.ipynb
in a named browser window called colab. Verify the Welcome to Colab! heading,
show it with a caption and export notebook.mp4 at 1080p and 30 fps.
Do not upload files, sign in or execute any cells. Stop if access is blocked.
Verify the heading and caption in the exported frames.
```

## Python instructions

Save this as `notebook.py` in a new directory and run `python notebook.py`.

```python
from showflow import Recorder

with Recorder("notebook", resolution="1080p", fps=30) as rec:
    rec.open("https://colab.research.google.com/notebooks/intro.ipynb",
             window="colab", ready_selector='h1:has-text("Welcome to Colab!")')
    rec.expect_text("Welcome to Colab!")
    rec.show(rec.page.locator('h1:has-text("Welcome to Colab!")'), caption="Explore the Colab welcome notebook")

rec.export("notebook.mp4", captions=True)
```

## Check the result

Open `notebook.mp4`. Check that the notebook heading is visible and the caption appears. Keep `notebook.project` for revisions. If Colab asks you to sign in, stop before recording credentials.

[Switch between a notebook and an app](../features/desktop.md#switch-between-a-web-app-and-a-notebook) · [Compare layouts](../visual/layouts.md)
