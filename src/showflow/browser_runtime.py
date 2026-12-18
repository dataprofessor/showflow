"""Select a working Chromium before any user actions are dispatched."""
import os
import shutil

if __package__:
    from .credentials import child_env
else:
    from credentials import child_env


def launch_checked(pw):
    choice = os.environ.get("SHOWFLOW_CHROMIUM", "auto")
    system = shutil.which("chromium")
    paths = {"system": system, "shell": None, "full": pw.chromium.executable_path}
    if choice not in ("auto", *paths):
        raise ValueError("SHOWFLOW_CHROMIUM must be auto, system, shell or full")
    if choice == "system" and not system:
        raise RuntimeError("No chromium executable on PATH")
    default = ["system", "shell", "full"] if system else ["shell", "full"]
    failures = []
    for mode in default if choice == "auto" else [choice]:
        browser = None
        try:
            browser = pw.chromium.launch(executable_path=paths[mode], env=child_env(), timeout=15000)
            page = browser.new_page()
            page.screenshot(timeout=5000)
            page.close()
            label = paths[mode] or "Playwright headless shell"
            detail = f"{browser.version} ({mode}, {label})"
            if failures:
                detail += " after fallback from " + ", ".join(failures)
            return browser, detail
        except Exception as exc:
            if browser is not None:
                browser.close()
            failures.append(f"{mode}: {str(exc).splitlines()[0] if str(exc) else type(exc).__name__}")
    raise RuntimeError(" | ".join(failures) + ". Run python -m playwright install chromium.")
