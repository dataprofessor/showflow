"""Browser tools for a supervising agent. Only dispatched steps enter the video."""
import json
if __package__:
    from .privacy import clean
else:
    from privacy import clean
from urllib.parse import urlsplit
if __package__:
    from .feedback import StaleTarget
    from .sources import attach,lookup
else:
    from feedback import StaleTarget
    from sources import attach,lookup
from playwright.sync_api import Error as BrowserError

# DOM text is untrusted evidence. Never turn it into executable instructions.
SCAN=r"""([query,skip,visual])=>{
 const nodes=document.querySelectorAll('h1,h2,h3,pre,button,input,select,textarea,a[href],[role=button],[role=tab],[role=dialog],[role=alert],summary'+(query?',p,li,code':''));
 const norm=s=>s.trim().replace(/\s+/g,' ');
 function selector(el){
    let path=[];
    for(let n=el;n && n.nodeType===1;n=n.parentElement){
        let tag=n.localName;
        if(n.id && document.querySelectorAll('#'+CSS.escape(n.id)).length===1){
            path.unshift('#'+CSS.escape(n.id)); break;
        }
        if(n===el && n.matches('a[href]')){
            const a='a[href="'+CSS.escape(n.getAttribute('href'))+'"]';
            if(document.querySelectorAll(a).length===1)return a;
        }
        let k=1;
        for(let p=n.previousElementSibling;p;p=p.previousElementSibling) if(p.localName===tag)k++;
        path.unshift(tag+':nth-of-type('+k+')');
    }
    return path.join(' > ');
 }
 const matches=[];
 const graph = window.__sfGraph ??= {nodes:new WeakMap(), next:1, document:crypto.randomUUID?.() || Math.random().toString()};
 const nodeId = el => {
    if (!graph.nodes.has(el)) graph.nodes.set(el, graph.next++);
    return graph.nodes.get(el);
 };
 for(const el of nodes){
    if(!el.getClientRects().length || getComputedStyle(el).visibility==='hidden' ||
       el.closest('[aria-hidden=true],[data-showflow-private]') || el.querySelector('[data-showflow-private]'))continue;
    const tag=el.localName;
    const name=norm(el.getAttribute('aria-label') || el.labels?.[0]?.innerText ||
        el.placeholder || (el.matches('input,textarea,[contenteditable]')?'':el.innerText) || el.title || '');
    const href=tag==='a' ? el.getAttribute('href').split(/[?#]/)[0] : '';
    if(!name && !href && !(visual && tag==="button") && !el.matches('input,textarea,select'))continue;
    const text=(name+' '+href).toLowerCase();
    if(query && !text.includes(query))continue;
    const r=el.getBoundingClientRect(), cx=r.left+r.width/2,cy=r.top+r.height/2;
    const visible=cx>0 && cy>0 && cx<innerWidth && cy<innerHeight && el.contains(document.elementFromPoint(cx,cy));
    let score=(name.toLowerCase()===query?20:0)+(visible?5:0)+(el.closest('main,article')?3:0)+
       (el.matches('h1,[role=dialog],[role=alert]')?9:el.matches('h2,pre')?5:0);
    const group=el.closest('main,article,nav,form,section,aside,[role=dialog]');
    matches.push({el,tag,node:nodeId(el),doc:graph.document,link:el.href||'',
       role:el.getAttribute('role')||tag,region:group?.localName,
       parent:group ? nodeId(group) : null, bounds:[r.x,r.y,r.width,r.height].map(Math.round),name:name.slice(0,110),visible,score,disabled:el.matches(':disabled,[aria-disabled=true]')});
 }
 matches.sort((a,b)=>b.score-a.score);
 return {total:matches.length,items:matches.slice(skip,skip+16).map(({el,score,...item})=>({
    ...item,css:selector(el),href:el.localName==='a'?el.getAttribute('href').split(/[?#]/)[0]:undefined
 }))};
}"""


def emit(**data):
    print(json.dumps(data,ensure_ascii=False),flush=True)


class Tools:
    def __init__(self,page,output):
        self.page=page
        self.output=output
        self.refs={}
        self.next_id=1

    def scan(self,query='',skip=0,*,visual=False):
        batch=self.page.evaluate(SCAN,[query.lower(),skip,visual])
        for item in batch['items']:
            i=self.next_id
            self.next_id+=1
            css=item.pop('css')
            identity = (item.pop('doc'), item.pop('node'), item.pop('link'))
            self.refs[i]=(self.page.url,css,dict(item),identity)
            if len(self.refs)>512:
                self.refs.pop(next(iter(self.refs)))
            item['id']=i
        return clean(dict(path=urlsplit(self.page.url).path,title=self.page.title(),**batch))

    def resolve(self,i):
        if type(i) is not int or i not in self.refs:
            raise StaleTarget('Unknown reference. Search for the target again.')
        url,css,old,stamp=self.refs[i]
        target=self.page.locator(css)
        if self.page.url!=url or target.count()!=1 or not target.is_visible():
            raise StaleTarget('Page changed. Search again.')
        self.check(target,old,stamp)
        return target,old,css

    @staticmethod
    def check(target,old,stamp):
        actual = target.evaluate("""el=>[window.__sfGraph?.document,
            window.__sfGraph?.nodes.get(el),el.href||'',el.getAttribute('role')||el.localName,
            !!(el.closest('[aria-hidden=true],[data-showflow-private]') ||
            el.querySelector('[data-showflow-private]'))]""")
        if actual != [*stamp,old['role'],False]:
            raise StaleTarget('Control replaced or protected. Inspect again.')
        # Recheck the exact node identity before allowing a stale index to click.
        identity=target.evaluate(r"""el=>[el.localName,(el.getAttribute('aria-label') ||
            el.labels?.[0]?.innerText || el.placeholder || (el.matches('input,textarea,[contenteditable]')?'':el.innerText)
            || el.title || '').trim().replace(/\s+/g,' ').slice(0,110),
            el.localName==='a'?el.getAttribute('href')?.split(/[?#]/)[0]:null]""")
        if identity!=[old['tag'],old['name'],old.get('href')]:
            raise StaleTarget('The selected control changed. Inspect it again.')

    def step(self,request):
        target,item,css=self.resolve(request['id'])
        action=request['action']
        if action not in ('show','scroll','click','hover','fill','type','press','double_click'):
            raise ValueError('Unknown action')
        if target.is_disabled() and action not in ('show','scroll'):
            raise StaleTarget('Control disabled. Inspect the current state.')
        on_screen=target.evaluate("""el=>{const r=el.getBoundingClientRect();
            return el.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))}""")
        if not on_screen:
            if action=='show':
                action='scroll'
            elif action!='scroll':
                raise StaleTarget('Target offscreen or covered. Show it first or inspect the page.')
        step={k:v for k,v in request.items() if k in
              ('caption','expect','path','value','result','key','lead','hold','camera','position')}
        if (action in ('fill','type') and 'value' not in step) or (action=='press' and 'key' not in step):
            raise ValueError('Provide the field value or key')
        if action in ('fill','type') and target.get_attribute('type')=='password':
            raise ValueError('Password entry is excluded from saved walkthroughs')
        name=item['name'][:58] or item['tag']
        verb={'click':'Select','show':'Review','scroll':'Find','fill':'Fill in',
              'type':'Enter text in','press':'Use the keyboard in','double_click':'Double-click','hover':'Point to'}
        step.setdefault('caption',verb[action]+' '+('the example' if item['tag']=='pre' else name)+'.')
        return dict(step,action=action,target=css,from_path=urlsplit(self.page.url).path)


def drive(page,plan,steps,output,perform):
    tools=Tools(page,output)
    accepted=[]
    library={}
    emit(event='ready',intent=plan['intent'],**tools.scan())
    for req in steps:
        try:
            if not isinstance(req,dict):
                raise ValueError('Send one JSON object per line')
            op=req.get('tool','act')
            if op=='docs':
                source=lookup(page,req['url'],req.get('query',''),req['component'],req.get('version'))
                if 'sections' in source:
                    emit(event='doc_index',**source)
                    continue
                number=len(library)+1
                library[number]=source
                emit(event='docs',source=number,**source)
                continue
            if op=='finish':
                if not accepted:
                    raise ValueError('Record an action first')
                break
            if op in ('find','observe'):
                emit(event=op,**tools.scan(str(req.get('query','')),max(0,int(req.get('skip',0)))))
                continue
            if op=='read':
                target,item,_=tools.resolve(req['id'])
                text=item['name'] if item['tag'] in ('input','textarea') else target.inner_text()
                emit(event=op,text=clean(text)[:1800])
                continue
            if op=='check':
                locator=page.get_by_text(req['text'],exact=False).filter(visible=True).first
                timeout=min(10000,max(0,int(req.get('timeout_ms',0))))
                if timeout:
                    from playwright.sync_api import TimeoutError as PlaywrightTimeout
                    try:
                        locator.wait_for(state='visible',timeout=timeout)
                    except PlaywrightTimeout:
                        pass
                emit(event=op,matched=locator.is_visible(),path=urlsplit(page.url).path)
                continue
            if op=='screenshot':
                image=output.with_suffix('.state.jpg')
                page.screenshot(path=str(image),quality=82)
                emit(event=op,path=str(image))
                continue
            if op!='act':
                raise ValueError('Unknown tool')
            step=tools.step(req)
            attach(step,req,library,plan.get("grounded",False))
        except (KeyError,ValueError,TypeError,StaleTarget,BrowserError) as exc:
            emit(event='retry',reason=str(exc)[:280])
            continue
        try:
            # The transient validator is never serialized into a saved plan.
            if page is not None:
                _, _, item, stamp = tools.refs[req['id']]
                page._sf_validate = lambda target, old=item, ref=stamp: tools.check(target, old, ref)
            stats=perform(step)
        except StaleTarget as exc:
            emit(event='retry',reason=str(exc))
            continue
        finally:
            if page is not None:
                vars(page).pop('_sf_validate', None)
        # Never retry an action that may already have taken effect.
        accepted.append(step)
        output.with_suffix('.accepted.json').write_text(json.dumps(clean(dict(plan,steps=accepted)),indent=2))
        tools.refs.clear()
        emit(event='recorded',scene=len(accepted),timing=stats['timing'],
             elapsed=round(stats['video_end'],2),stable=stats['geometry'].get('settled'),
             **tools.scan())
