([x,y,scale,style="mac",layered=false]) => {
  const pageZoom = parseFloat(getComputedStyle(document.documentElement).zoom) || 1;
  const previous = window.__tourCursor;
  const owner = JSON.stringify([style,scale,layered]);
  if (previous?.host.isConnected && previous.owner === owner) {
    window.__tourCursor.host.style.setProperty('zoom',1/pageZoom,'important');
    window.__tourCursor.paint();
    return;
  }
  // A cursor atlas and a live overlay must never share a visible host.
  previous?.dispose();
  const host = document.createElement('div');
  host.style.cssText = 'all:initial!important;position:fixed!important;inset:0 auto auto 0!important;pointer-events:none!important;z-index:2147483647!important;width:0!important;height:0!important';
  if(layered) host.style.setProperty('opacity','0','important');
  const zoom = scale || pageZoom;
  host.style.setProperty('zoom', 1 / pageZoom, 'important');
  host.style.setProperty('transform-origin', '0 0', 'important');
  document.documentElement.append(host);
  const root = host.attachShadow({mode:'closed'});
  // Offline cursor layers only need pointer state, including on Trusted Types pages.
  if (!layered) {
  root.innerHTML = `<style>
    svg {position:absolute;overflow:visible;pointer-events:none;
         filter:drop-shadow(0 1px 1px #0005);stroke-linejoin:round;stroke-linecap:round}
    [hidden] {display:none}
    </style>
    <svg id="arrow" width="22" height="28" style="left:-2px;top:-2px">
      <path fill="#111" stroke="white" stroke-width="1.35"
        d="M2 2V20L6.4 15.9L9.6 23.4L13 22L9.8 14.6H15Z"/>
    </svg>
    <svg id="hand" width="26" height="28" style="left:-9px;top:-2px">
      <path fill="white" stroke="#171717" stroke-width="1.35"
        d="M7.3 13V3.7C7.3 1.3 10.8 1.3 10.8 3.7V10V8.4C10.8 6.2 14.3 6.5 14.3 8.6V11.4V9.6C14.3 7.7 17.5 8 17.5 10.1V12.7V11.2C17.5 9.6 20.5 10.1 20.5 12.6V16C20.5 21.4 18.4 24.4 13.1 24.4C8.8 24.4 6.6 22.4 5.2 18.8L2.6 12.5C1.7 10 4.4 9.2 5.8 11.5L7.3 14Z"/>
    </svg>
    <svg id="text" width="12" height="26" style="left:-6px;top:-13px;filter:none">
      <defs><path id="beam" d="M3 3Q6 4 6 6Q6 4 9 3M6 6V20M3 23Q6 22 6 20Q6 22 9 23" fill="none"/></defs>
      <use href="#beam" stroke="white" stroke-width="2.9"/>
      <use href="#beam" stroke="#111" stroke-width="1.55"/>
    </svg>`;
  // Ubuntu-style dark pointer, glove and straight I-beam.
  if(style==='ubuntu'){
    const arrow=root.getElementById('arrow').firstElementChild;
    arrow.setAttribute('d','M2 2L3 21L8 16L12 24L15 22.5L11 15H18Z');
    arrow.setAttribute('fill','#292929');
    const hand=root.getElementById('hand').firstElementChild;
    hand.setAttribute('fill','#303030');
    hand.setAttribute('stroke','#fff');
    root.getElementById('beam').setAttribute('d','M3 4H9M6 4V22M3 22H9');
  }
  // All coordinates here are local to the cursor hotspot.
  function icon(id, body, x=14,y=14) {
    const svg = document.createElementNS('http://www.w3.org/2000/svg','svg');
    svg.id=id;
    svg.style.cssText='width:30px;height:30px;left:-'+x+'px;top:-'+y+'px';
    svg.innerHTML=body;
    root.appendChild(svg);
  }
  const outlined = d => `<path d="${d}" fill="none" stroke="white" stroke-width="4"/><path d="${d}" fill="none" stroke="#151515" stroke-width="2"/>`;
  const glove = d => `<path d="${d}" fill="white" stroke="#121212" stroke-width="1.45"/>`;
  icon('grab',glove('M8 13L6 6Q7 3 9 5L12 11L11 3Q13 0 15 3L16 10L17 4Q20 2 21 5L20 12L23 8Q26 7 26 10L23 19Q21 26 15 26Q9 26 6 20L2 14Q2 10 5 12L9 16Z'));
  icon('grabbing',glove('M5 15V10Q7 6 10 9Q12 5 15 8Q18 6 20 9Q24 8 24 13L23 19Q21 25 14 25Q7 25 5 20L3 16Q2 13 6 13L12 15Q14 17 11 18L8 17Z'));
  for(const [name,angle] of [['ew',0],['ns',90],['nesw',-45],['nwse',45]]) {
    icon(name,`<g transform="rotate(${angle} 14 14)">${outlined('M3 14H25M8 9L3 14L8 19M20 9L25 14L20 19')}</g>`);
  }
  icon('crosshair',outlined('M2 14H26M14 2V26'));
  icon('blocked','<circle cx="14" cy="14" r="10" fill="white" stroke="white" stroke-width="6"/><circle cx="14" cy="14" r="10" fill="none" stroke="#222" stroke-width="3"/><path d="M7 7L21 21" stroke="#222" stroke-width="3"/>');
  for(const name of ['zoom-in','zoom-out']){
    icon(name,outlined('M18 18L26 26')+`<circle cx="12" cy="12" r="8.5" fill="white" stroke="#161616" stroke-width="2"/><path d="M8 12H16${name==='zoom-in'?'M12 8V16':''}" stroke="#111" stroke-width="1.6"/>`,12,12);
  }
  icon('copy',root.getElementById('arrow').innerHTML+'<circle cx="21" cy="20" r="7" fill="#269946" stroke="white"/><path stroke="white" stroke-width="2" d="M17 20H25M21 16V24"/>',2,2);
  }
  const shapes = {'col-resize':'ew','row-resize':'ns','e-resize':'ew','w-resize':'ew',
    'n-resize':'ns','s-resize':'ns','ew-resize':'ew','ns-resize':'ns',
    'ne-resize':'nesw','sw-resize':'nesw','nesw-resize':'nesw',
    'nw-resize':'nwse','se-resize':'nwse','nwse-resize':'nwse',
    'not-allowed':'blocked','no-drop':'blocked','grab':'grab','grabbing':'grabbing',
    'zoom-in':'zoom-in','zoom-out':'zoom-out','crosshair':'crosshair','copy':'copy'};
  const state = window.__tourCursor = {host,x,y,owner};
  function paint() {
    const {x,y} = state;
    const el = document.elementFromPoint(x,y);
    const css = el && getComputedStyle(el);
    const cursor = css?.cursor.split(',').pop().trim();
    let kind = 'arrow';
    if (cursor==='pointer' || (cursor==='auto' && el?.closest('a[href],button,[role=button],summary')))
      kind='hand';
    else if (cursor==='text' || cursor==='vertical-text' || (cursor==='auto' && el &&
             css.userSelect!=='none' && (el.isContentEditable ||
             document.caretRangeFromPoint(x,y)?.startContainer.parentElement===el &&
             [...el.childNodes].some(n=>n.nodeType===3 && n.textContent.trim() &&
               [...rangeFor(n).getClientRects()].some(r=>x>=r.left&&x<=r.right&&y>=r.top&&y<=r.bottom)))))
      kind='text';
    if(Object.hasOwn(shapes,cursor)) kind=shapes[cursor];
    if(state.dragging && !['copy','blocked'].includes(kind))kind='grabbing';
    host.style.setProperty('transform', 'translate3d('+x+'px,'+y+'px,0) scale('+(zoom*(state.size||1))+')', 'important');
    if (state.kind!==kind) {
      state.kind=kind;
      for (const svg of root.querySelectorAll('svg')) svg.toggleAttribute('hidden', svg.id!==kind);
    }
  }
  function rangeFor(n) { const r=document.createRange(); r.selectNodeContents(n); return r; }
  state.atlas=()=>{
    host.style.setProperty('transform','none','important');
    const icons=[...root.querySelectorAll('svg')];
    icons.forEach((svg,i)=>{
      svg.removeAttribute('hidden');
      svg.style.transformOrigin='0 0';
      svg.style.transform='scale('+zoom+')';
      svg.style.left=(i%8*144+60+parseFloat(svg.style.left)*zoom)+'px';
      svg.style.top=(Math.floor(i/8)*144+60+parseFloat(svg.style.top)*zoom)+'px';
    });
    return icons.map(svg=>svg.id);
  };
  state.paint=paint;
  state.hide=()=>{
    state.hidden=true;
    host.style.setProperty('visibility','hidden','important');
  };
  state.magnify=value=>{state.size=value;paint()};
  state.drag=el=>{
    state.dragging=true;
    const ghost=document.createElement('div');
    ghost.style.cssText='position:absolute;top:17px;left:15px;max-width:210px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font:14px Arial;border-radius:7px;background:#ffffffda;color:#151515;padding:7px 12px;box-shadow:0 2px 10px #0003';
    ghost.textContent=el.getAttribute('aria-label')||el.innerText?.trim()||el.alt||'Item';
    state.ghost=ghost;
    root.appendChild(ghost);
    paint();
  };
  state.release=()=>{state.dragging=false;state.ghost?.remove();paint()};
  function move(e){
    if (state.hidden && (state.x!==e.clientX || state.y!==e.clientY)){
      state.hidden=false;
      host.style.setProperty('visibility','visible','important');
    }
    state.x=e.clientX;state.y=e.clientY;paint();
  }
  state.dispose=()=>{
    removeEventListener('mousemove',move,true);
    removeEventListener('dragover',move,true);
    removeEventListener('scroll',paint,true);
    host.remove();delete window.__tourCursor;
  };
  addEventListener('mousemove',move,true);
  addEventListener('dragover',move,true);
  addEventListener('scroll',paint,true);
  paint();
}
