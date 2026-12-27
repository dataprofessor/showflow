"""Non-text window measurements and checks on encoded title bars."""


def editor_metrics(page):
    # Keep only numeric style information. Never read filenames or editor text.
    return page.evaluate("""() => {
        const root = document.querySelector('.part.titlebar');
        const line = document.querySelector('.monaco-editor .view-lines');
        const visible = selector => [...root.querySelectorAll(selector)]
            .some(el => el.getClientRects().length && getComputedStyle(el).visibility !== 'hidden');
        return {
            icon: !!root && visible('.window-appicon'),
            controls: !!root && visible('.window-controls-container'),
            font: line ? parseFloat(getComputedStyle(line).fontSize) : null,
            height: root ? root.getBoundingClientRect().height : 0
        };
    }""")


def layout_issues(edit, baseline, mac):
    metrics = edit.get("geometry", {}).get("window_metrics")
    if not metrics:
        return []
    issues = []
    if mac and (metrics["icon"] or metrics["controls"]):
        issues.append("Unexpected app icon or conflicting macOS window controls")
    if not metrics["height"]:
        issues.append("VS Code title bar is hidden")
    for key, label in (("font", "code font size"), ("height", "title bar height")):
        value = metrics[key]
        if value and abs(value - baseline.setdefault(key, value)) > 0.5:
            issues.append("VS Code " + label + " changed across scenes")
    if metrics.get("overflow"):
        issues.append("Browser content exceeds the paired window width")
    return issues


def traffic_lights(frame, left, top, scale):
    """Look for an ordered row of three colored dots in a 1080p-relative corner."""
    corner = frame.crop((left, top, left + round(116*scale), top + round(52*scale)))
    points = [[], [], []]
    pixels = corner.get_flattened_data() if hasattr(corner, "get_flattened_data") else corner.getdata()
    for n, (r, g, b) in enumerate(pixels):
        if r > 158 and r-g > 72 and r-b > 60 and g-b < 58:
            group = 0
        elif r > 160 and g > 115 and r-b > 90 and g-b > 55 and r-g > 10:
            group = 1
        elif g > 105 and g-r > 44 and g-b > 35:
            group = 2
        else:
            continue
        points[group].append((n % corner.width, n // corner.width))
    if any(len(group) < 2 for group in points):
        return False
    centers = [[sum(axis)/len(group)/scale for axis in zip(*group)] for group in points]
    (x, y), (u, v), (a, b) = centers
    return (10 <= x <= 46 and 9 <= y <= 40 and 12 <= u-x <= 40 and
            12 <= a-u <= 40 and max(abs(y-v), abs(y-b), abs(u-x-a+u)) <= 8)


def check_controls(im, edit, box, toolbar):
    """Only evaluate known managed window locations, never arbitrary sites."""
    if getattr(toolbar, "os", None) != "mac" or "expanded_from" in edit:
        return {}
    x, y, right, _ = box
    scale = (right-x)/1920
    results = {}
    meta = edit.get("geometry", {})
    if edit.get("native") and edit.get("surface") == "editor":
        results["editor"] = traffic_lights(im, x, y, scale)
        # The browser moves during a drag. Only inspect its settled location.
        if toolbar.top and "browser_left" in meta and meta.get("action") != "layout":
            results["browser"] = traffic_lights(im, x+round(scale*meta["browser_left"]), y, scale)
    elif not edit.get("native") and edit.get("surface") == "browser" and toolbar.top:
        results["browser"] = traffic_lights(im, x, y, scale)
    return results
