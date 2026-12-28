({auto, selectors}) => {
  if (window.__sfPointerGuard) return;
  const hidden = new Set();
  const samples = new WeakMap();
  const style = document.createElement("style");
  const marker = "data-showflow-agent-pointer";
  style.textContent = (selectors ? selectors + "," : "") +
    "[" + marker + "]{opacity:0!important;visibility:hidden!important;pointer-events:none!important}";
  function mount() {
    if (document.documentElement && !style.isConnected) document.documentElement.append(style);
  }
  let pointer;
  function move(e) { pointer = [e.clientX, e.clientY]; }
  function inspect(el) {
    if (!(el instanceof Element) || el === style || el === window.__tourCursor?.host ||
        !el.isConnected || el.hasAttribute(marker) || el === document.documentElement ||
        el === document.body || el.childElementCount > 8) return;
    const name = [el.id, el.getAttribute("class"), el.getAttribute("data-testid"),
                  el.getAttribute("data-agent-cursor") !== null ? "agent-cursor" : ""].join(" ");
    const tagged = /(?:openai|chatgpt|agent|computer[-_ ]?use|codex|puppeteer)[-_ ]*(?:mouse[-_ ]*)?(?:pointer|cursor|mouse|mouse-helper)/i.test(name);
    if (!tagged && (!pointer || !el.matches('[style],svg,img,canvas'))) return;
    const s = getComputedStyle(el);
    if (s.pointerEvents !== "none" || !["absolute","fixed"].includes(s.position) ||
        el.matches("button,a,input,[role=button]") || el.querySelector("button,a,input,[role=button]") ||
        el.textContent.trim().length > 4) return;
    const r = el.getBoundingClientRect();
    if (Math.max(r.width, r.height) > 128 || (!tagged && Math.min(r.width,r.height) < 5)) return;
    if (!tagged) {
      // A blue color alone is not evidence. Require a glow and repeated
      // movement with the real pointer at a stable hotspot offset.
      const glow = s.boxShadow + " " + s.filter;
      const blue = [...glow.matchAll(/rgba?\((\d+), (\d+), (\d+)/g)]
        .some(([,r,g,b]) => +b > 155 && b-r > 55 && b-g > 18);
      if (!blue || (s.position !== "fixed" && !(Number(s.zIndex) >= 1000))) return;
      const [x,y] = pointer;
      const dx=x-r.left, dy=y-r.top;
      if (dx < -6 || dy < -6 || dx > r.width+6 || dy > r.height+6) return;
      const last = samples.get(el);
      if (!last || Math.hypot(dx-last.dx,dy-last.dy)>4) {
        samples.set(el,{x,y,dx,dy});
        return;
      }
      if (Math.hypot(x-last.x,y-last.y)<12) return;
    }
    el.setAttribute(marker,"");
    hidden.add(el);
  }
  const observer = new MutationObserver(records => {
    mount();
    if (!auto) return;
    for (const rec of records) {
      if (rec.type === "attributes" && rec.target !== window.__tourCursor?.host) inspect(rec.target);
      for (const el of rec.addedNodes) {
        inspect(el);
        if (el instanceof Element && el.childElementCount)
          el.querySelectorAll('[id*="cursor" i],[class*="cursor" i],[id*="pointer" i],[class*="pointer" i],[data-agent-cursor]').forEach(inspect);
      }
    }
  });
  mount();
  if (auto) {
    addEventListener("pointermove",move,true);
    document.querySelectorAll('[id],[class],[data-agent-cursor],[data-testid]').forEach(inspect);
  }
  observer.observe(document,{subtree:true,childList:true,attributes:auto,
    ...(auto ? {attributeFilter:["id","class","style","data-testid","data-agent-cursor"]} : {})});
  window.__sfPointerGuard = {
    get count() { return hidden.size; },
    dispose() {
      observer.disconnect();
      removeEventListener("pointermove",move,true);
      hidden.forEach(el=>el.removeAttribute(marker));
      style.remove();
      delete window.__sfPointerGuard;
    }
  };
}
