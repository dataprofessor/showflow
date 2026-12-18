from showflow import record_desktop
from browser_window import browser_window

# Chromium fills the private display, with no outer wallpaper.
with browser_window("https://docs.streamlit.io/") as (page, mouse, display):
    # Hide the cookie overlay in this temporary session without choosing consent.
    page.add_style_tag(content="#onetrust-consent-sdk {display:none!important}")
    with record_desktop("installation.mp4", display=display, fps=30):
        page.wait_for_timeout(900)
        mouse.click(page.get_by_text("Setup and installation", exact=True).first)
        title = page.get_by_role("heading", name="Install Streamlit", exact=True)
        title.wait_for()
        page.wait_for_timeout(1200)
        mouse.scroll(title)
        commands = page.locator("pre").filter(has_text="pip install streamlit").first
        mouse.move(commands)
        assert "streamlit hello" in commands.inner_text()
        page.wait_for_timeout(2300)
