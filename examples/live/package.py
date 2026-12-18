from showflow import record_desktop
from browser_window import browser_window

# Chromium fills the private display, with no outer wallpaper.
with browser_window("https://pypi.org/project/showflow/") as (page, mouse, display):
    for notice in (page.get_by_text("Dismiss for 7 days", exact=True).first,
                   page.get_by_role("button", name="Dismiss this notification").first):
        if notice.is_visible():
            notice.click()
    page.wait_for_timeout(800)
    with record_desktop("package.mp4", display=display, fps=30):
        mouse.move(page.get_by_text("pip install showflow", exact=True).first)
        page.wait_for_timeout(900)
        mouse.click(page.locator("#history-tab"))
        page.locator("#history").wait_for()
        page.wait_for_timeout(1300)
        mouse.click(page.locator("#files-tab"))
        page.locator("#files").wait_for()
        mouse.scroll(page.get_by_text("Release files for showflow", exact=False).first, pixels=360)
        page.locator("#files a[href*='.whl']").first.wait_for()
        page.wait_for_timeout(2200)
