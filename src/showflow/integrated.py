"""Visible VS Code panel actions shared by desktop and lesson capture."""


def point(control):
    control.wait_for(state="visible", timeout=5000)
    return control.evaluate("""el => {
        const r = el.getBoundingClientRect();
        const x = r.left + r.width/2, y = r.top + r.height/2;
        if (!el.contains(document.elementFromPoint(x,y))) throw Error("Panel control covered");
        return [x,y];
    }""")


def prompt(screen):
    return screen.evaluate("""el => {
        const r = el.getBoundingClientRect();
        const input = el.querySelector('.xterm-helper-textarea').getBoundingClientRect();
        const x = Math.min(r.right-12, Math.max(r.left+24, input.right+32));
        const y = Math.min(r.bottom-8, Math.max(r.top+12, input.top+input.height/2));
        if (!el.contains(document.elementFromPoint(x,y))) throw Error("Terminal input covered");
        return [x,y];
    }""")


def reveal(page, click, *, trust_disposable=False):
    """Click only the missing controls. A visible panel may show Output."""
    panel = page.locator('.part.panel:visible').first
    if not panel.is_visible():
        toggle = page.locator('.titlebar [aria-label^="Toggle Panel"]:visible').first
        click(point(toggle), "hand", .65)
        if trust_disposable:
            dialog = page.locator(".monaco-dialog-box").filter(has_text="Creating a terminal process")
            panel.or_(dialog).first.wait_for(state="visible", timeout=8000)
            if dialog.is_visible():
                click(point(dialog.get_by_text("Trust Workspace & Continue", exact=True)), "hand", .3)
        panel.wait_for(state="visible", timeout=5000)
    screen = panel.locator('.xterm-screen:visible').first
    tab = panel.locator('[role="tab"]:visible').filter(has_text="Terminal").first
    if tab.is_visible() and tab.get_attribute("aria-selected") != "true":
        click(point(tab), "hand", .2)
    elif not tab.is_visible() and not screen.is_visible():
        # A wide Output toolbar can move Terminal into the overflow menu.
        more = panel.get_by_role("tab", name="Additional Views").first
        if more.is_visible():
            click(point(more), "hand", .2)
            entry = page.locator('.monaco-menu:visible').get_by_text("Terminal", exact=True).first
            click(point(entry), "hand", .2)
    return screen
