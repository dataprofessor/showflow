# Browser automation

## Capture once and export twice

Narration is off by default for Recorder, Project, export and Agent. Scene narration is saved in the project for later use. Default exports skip speech generation and retain keyboard and click settings. Pass `narration=True` for Kokoro or `narration=Narration(...)` to customize speech.

Use the live Python docs. Save a draft first. For the optional narrated version, run `showflow download` before uncommenting the last line.

```python
from showflow import Recorder

with Recorder("python-tour", captions=True, resolution="1080p", fps=30) as rec:
    rec.open("https://docs.python.org/3/")
    rec.click("Tutorial", caption="Open the tutorial", narration="Open the Python tutorial.")
    rec.page.wait_for_url("**/tutorial/index.html")
    rec.show("css=h1", caption="Choose a chapter")

rec.export("draft.mp4", captions=False, quality="draft")
# rec.export("tutorial.mp4", narration=True)
```

For a live site, use `rec.open("https://docs.streamlit.io", caption="Streamlit documentation")`. Use exact visible text, a Playwright locator or an explicit selector like `css=input[name=q]`. Methods include click, hover, fill, type, press, show, highlight, scroll(direction="down", amount=500) and scroll(target=locator). For repeated code snippets pass a specific containing locator to highlight. Strings supplied as narration become text entries. You can also supply a scene dictionary with text or a relative file and an optional offset. Store WAVs inside the narration script folder.

The public API defaults to 4K, 60 fps, a light Chrome frame, macOS appearance, natural pointer speed 0.5, smart camera, keyboard sounds and hidden captions. Chrome and Safari are visual frames over Chromium. An attached page retains its existing color scheme. Choose 1080p and 30 fps for faster capture. Export supports source, 1080p, 720p and vertical. A 4K export requires a 4K source. Draft renders at 720p30. Setting an output fps changes presentation cadence, it cannot restore motion absent from the source. Use quality="fast", "balanced" or "quality" for regular exports.

Use rec.export("out.mp4") as the last call inside the context, or export from rec.project afterward. Edit `python-tour.project/narration.json` before the next narrated export. Timeline, audio and styling edits apply on the next export. Capture assets and scripts can contain private material. Keep the project directory private.

## Bring a Playwright page

```python
from playwright.sync_api import sync_playwright
from showflow import Recorder

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page()
    with Recorder(page=page, project="existing") as rec:
        with rec.scene(caption="Visit the docs", narration="Let's explore the docs."):
            page.goto("https://docs.streamlit.io", wait_until="domcontentloaded")
        # Use another scene for each independent Playwright gesture.
        # For precise animated clicks, use rec.click(page.get_by_role(...)).
    browser.close()

rec.export("docs.mp4")
```

The sync scene adapter temporarily resizes a fixed viewport and applies page zoom. It captures screen changes via Playwright screencast. It can interpolate the pointer between observed endpoints on the same page. Native calls that navigate or perform several gestures in one block may lose intermediate cursor positions. Use the recorder methods for event-specific timing, highlights and keyboard audio. The lower-level sync and async helpers remain available for silent capture.

## Record an existing Playwright page

Use Playwright Python 1.62 and FFmpeg. Wrap part of a live script without replacing its navigation, locators or assertions. Keep the page open and its viewport fixed until the block exits.

```python
from playwright.sync_api import sync_playwright
from showflow import record_page

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page()
    page.goto("https://docs.python.org/3/")
    with record_page(page, "python.mp4"):
        page.get_by_role("link", name="Tutorial", exact=True).first.click()
        page.wait_for_url("**/tutorial/index.html")
        page.wait_for_timeout(1500)
    browser.close()
```

For async scripts, use `async with async_record_page(page, "form.mp4"):` from the same module. Both yield the supplied page and leave browser ownership with the caller. A successful block writes a silent, real-time MP4 at the initial page resolution and 60 fps (or pass fps=30). Capture covers a single page. The actual number of distinct frames depends on the browser. Playwright's action annotations and animated pointer are off by default. Check for sensitive content before enabling them. Use recording plans for the custom cursor, camera, keyboard sounds, captions and editable projects.
