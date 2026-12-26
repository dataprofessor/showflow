"""Local observations. Pixels can establish stillness, never task success."""

from io import BytesIO
from time import monotonic

from PIL import Image, ImageChops


def changed(previous, current, tolerance=0):
    """Return a conservative envelope of all changed pixels, or None."""
    if (
        previous is None
        or previous.size != current.size
        or previous.mode != current.mode
    ):
        return (0, 0, *current.size)
    diff = ImageChops.difference(previous, current)
    if tolerance:
        diff = diff.point(
            [0 if i <= tolerance else 255 for i in range(256)] * len(diff.getbands())
        )
    return diff.getbbox()


def wait_stable(page, timeout=2500, quiet=200, region=None):
    """Observe the viewport off the movie clock. All durations in milliseconds."""
    if (
        not all(type(n) is int for n in (timeout, quiet))
        or not 0 < quiet < timeout <= 60000
    ):
        raise ValueError("Require 0 < quiet < timeout <= 60000 ms")
    if __package__:
        from .pacing import busy
    else:
        from pacing import busy
    from playwright.sync_api import TimeoutError as BrowserTimeout

    start = monotonic()
    deadline = start + timeout / 1000
    previous = since = None
    samples = updates = 0
    settled = False
    while monotonic() < deadline:
        try:
            raw = page.screenshot(
                timeout=max(1, int((deadline - monotonic()) * 1000)),
                caret="hide",
                scale="css",
            )
        except BrowserTimeout:
            break
        with Image.open(BytesIO(raw)) as frame:
            if region is not None:
                x, y, w, h = region
                if not (
                    0 <= x < x + w <= frame.width and 0 <= y < y + h <= frame.height
                ):
                    raise ValueError("Choose a rectangle inside the viewport")
                frame = frame.crop((x, y, x + w, y + h))
            frame.thumbnail((640, 360))
            current = frame.convert("RGB")
        samples += 1
        delta = changed(previous, current, 5)
        previous = current
        loading = busy(page)
        now = monotonic()
        if delta and samples > 1:
            updates += 1
        if loading:
            since = None
        elif since is None or delta:
            since = now
        elif now <= deadline and (now - since) * 1000 >= quiet:
            settled = True
            break
        page.wait_for_timeout(min(70, max(0, (deadline - now) * 1000)))
    return {
        "stable": settled,
        "samples": samples,
        "changes": updates,
        "elapsed_s": round(monotonic() - start, 4),
    }


def outcomes(evidence):
    rows = []
    for i, event in enumerate(evidence["events"], 1):
        action = event["action"]
        check = event.get("outcome")
        if evidence["authenticity"] != "strict":
            state = "inconclusive"
        elif event.get("output_checked") or check in (
            "expect",
            "path",
            "text in viewport",
            "value",
            "health check",
            "server URL and listener verified",
            "saved source verified",
            "verified editor selection",
            "shell completion verified",
            "panel moved",
        ):
            state = "verified"
        elif action in ("click", "type", "press", "scene", "command"):
            state = "inconclusive"
        else:
            state = "captured"
        rows.append(
            {
                "scene": i,
                "action": action,
                "status": state,
                "check": "transcript" if event.get("output_checked") else check,
            }
        )
    return rows
