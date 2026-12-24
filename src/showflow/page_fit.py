"""Choose a conservative CSS zoom before recording a browser document."""

# Measure geometry only. A white pixel can be a chart background, and a dark
# page can have generous margins. Never change the scale between interactions.
FIT = """async scale => {
    const root = document.documentElement;
    const apply = async factor => {
        root.style.setProperty('zoom', scale * factor, 'important');
        await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
    };
    const remember = factor => window.__sfPageFit = factor;
    const main = document.querySelector('main, [role=main], article') || document.body;
    const nodes = document.body.querySelectorAll(
        'h1,h2,h3,h4,p,li,pre,table,button,input,textarea,select,a,[role=button],img,svg,canvas,video,iframe'
    );
    if (nodes.length > 3000 || root.scrollWidth > root.clientWidth + 1) return remember(1);
    const visible = el => {
        const r = el.getBoundingClientRect();
        return r.width > 0 && r.height > 0 && r.bottom > 0 && r.right > 0 &&
            r.top < innerHeight && r.left < innerWidth && el.checkVisibility({opacityProperty:true}) &&
            getComputedStyle(el).visibility === 'visible';
    };
    const inside = el => {
        const r = el.getBoundingClientRect();
        return visible(el) && r.left >= -1 && r.right <= innerWidth + 1 &&
            r.top >= -1 && r.bottom <= innerHeight + 1;
    };
    // DOM rectangles can extend beyond a scrollable sidebar. Measure only
    // elements the viewer can actually see, including ancestor clipping.
    const intersections = elements => new Promise(resolve => {
        if (!elements.length) return resolve([]);
        const observer = new IntersectionObserver(entries => {
            observer.disconnect();
            resolve(entries.filter(e => e.intersectionRatio >= .98).map(e => e.target));
        });
        elements.forEach(el => observer.observe(el));
    });
    const shown = await intersections(Array.from(nodes).filter(visible));
    const content = shown.filter(el => main.contains(el) &&
        !el.closest('header,nav,footer,aside') && getComputedStyle(el).position !== 'fixed' && el.getBoundingClientRect().width > 8);
    if (!content.length) return remember(1);
    const width = () => {
        const boxes = content.map(el => el.getBoundingClientRect());
        return Math.max(...boxes.map(r => r.right)) - Math.min(...boxes.map(r => r.left));
    };
    const original = width();
    const ratio = original / innerWidth;
    if (ratio >= .72 || content.some(el => !inside(el))) return remember(1);
    // On articles, text below the main content can scroll normally.
    const protectedNodes = shown.filter(el => inside(el) &&
        (el.matches('button,input,textarea,select,[role=button],img,svg,canvas,video,iframe,table') ||
         el.getBoundingClientRect().bottom <= innerHeight * .75));
    const shortPage = root.scrollHeight <= root.clientHeight + 1;
    const limit = Math.min(1.5, .82 / ratio);
    for (const factor of [1.5, 1.4, 1.3, 1.2, 1.1]) {
        if (factor > limit) continue;
        await apply(factor);
        if (root.scrollWidth <= root.clientWidth + 1 &&
            (!shortPage || root.scrollHeight <= root.clientHeight + 1) &&
            protectedNodes.every(inside) && width() > original * 1.04 &&
            (await intersections(protectedNodes)).length === protectedNodes.length)
            return remember(factor);
    }
    await apply(1);
    return remember(1);
}"""
