"""Read public reference material outside the recording and retain scene evidence."""
if __package__:
    from .caption_content import plain
else:
    from caption_content import plain
from datetime import datetime, timezone
import json
import re
from urllib.parse import urlsplit


def compact(text):
    return ' '.join(text.split())


def matches(text, phrase):
    # Keep spelling, case and argument order. Ignore layout whitespace only.
    pattern=r'(?<![\w.-])'+re.escape(compact(phrase))+r'(?![\w-]|\.\w)'
    return bool(phrase.strip()) and any(re.search(pattern,compact(line)) for line in text.splitlines())


def lookup(page,url,query,component,version=None):
    """Each lookup runs in its own context, with no recorded session cookies."""
    parsed=urlsplit(url)
    if parsed.scheme!='https' or not parsed.hostname or parsed.username or parsed.password or parsed.query:
        raise ValueError('Choose a public HTTPS documentation URL without credentials or query parameters')
    query=compact(query)
    if len(query)>240 or not component.strip():
        raise ValueError('Specify the tool or library and a short passage to locate')
    context=page.context.browser.new_context(accept_downloads=False)
    try:
        doc=context.new_page()
        response=doc.goto(url,wait_until='domcontentloaded',timeout=20000)
        if not response or not response.ok:
            raise ValueError('Documentation unavailable. Check the page and version.')
        final=urlsplit(doc.url)
        if final.scheme!='https' or final.hostname!=parsed.hostname or final.query:
            raise ValueError('Documentation redirected. Review the canonical URL and try again.')
        content=doc.locator('article:visible, main:visible, [role=main]:visible').first
        if not content.count():
            content=doc.locator('body')
        # Prefer the article over repeated sidebar and navigation entries.
        article=doc.locator('article:visible')
        if article.count()==1:
            content=article
        if not query:
            sections=content.locator('h1,h2,h3,h4,a[href]').evaluate_all('''nodes=>nodes
                .filter(n=>n.getClientRects().length && n.innerText.trim())
                .map(n=>({label:n.innerText.trim().slice(0,110),url:n.href||undefined}))
                .filter(v=>!v.url || v.url.startsWith('https://') && !v.url.includes('?'))
                .slice(0,60)''')
            return dict(title=doc.title(),url=doc.url,sections=sections)
        text=content.inner_text(timeout=5000)
        if query not in compact(text):
            doc.get_by_text(query,exact=False).first.wait_for(state='visible',timeout=3500)
            text=content.inner_text(timeout=5000)
        flat=compact(text)
        at=flat.find(query)
        if at<0:
            raise ValueError('Passage not found in the article. Check the spelling, page and version.')
        # Preserve command boundaries and indentation when citing examples.
        tokens=list(re.finditer(r'\S+',text))
        lo=flat[:at].count(' ')
        hi=min(len(tokens)-1,lo+query.count(' '))
        start,end=tokens[lo].start(),tokens[hi].end()
        left=text.rfind('\n\n',max(0,start-150),start)
        if left>=0 and start-left<8:
            left=text.rfind('\n\n',max(0,start-150),left)
        right=text.find('\n\n',end,end+190)
        excerpt=text[left+1 if left>=0 else max(0,start-100):right if right>=0 else end+150].strip()
        return dict(component=component,title=doc.title(),url=doc.url,query=query,
                    excerpt=excerpt,version=version,checked=datetime.now(timezone.utc).isoformat(timespec='seconds'))
    finally:
        context.close()


def attach(step,request,library,required=True):
    ids=request.get('sources',[])
    if not isinstance(ids,list) or any(type(i)!=int or i not in library for i in ids):
        raise ValueError('Use source IDs returned by the docs tool')
    selected=[library[i] for i in dict.fromkeys(ids)]
    snippets=re.findall(r'`([^`\n]+)`',plain(step.get('caption','')))
    unmatched=[]
    for snippet in snippets:
        if any(matches(s['excerpt'],snippet) for s in selected):
            continue
        hit=next((s for s in library.values() if matches(s['excerpt'],snippet)),None) if not ids else None
        if hit:
            selected.append(hit)
        else:
            unmatched.append(snippet)
    note=request.get('adaptation','').strip()
    if (note or request.get('technical')) and not selected:
        raise ValueError('Cite at least one relevant documentation passage')
    if unmatched and (required or selected) and not (selected and note):
        raise ValueError('Check the docs before recording '+', '.join(unmatched)+
                         '. For adapted examples cite sources and explain the adaptation.')
    if selected:
        step['references']=selected
        step['source_caption']=step['caption']
        if note:
            step['adaptation']=note


def save_sources(output,steps):
    scenes=[]
    for i,step in enumerate(steps,1):
        refs=step.get('references',[])
        if not refs:
            continue
        caption=plain(step.get('caption',''))
        snippets=re.findall(r'`([^`\n]+)`',caption)
        scenes.append(dict(scene=i,caption=caption,references=refs,
                           caption_changed=plain(step.get('source_caption',''))!=caption,
                           matched=[s for s in snippets if any(matches(r['excerpt'],s) for r in refs)],
                           adaptation=step.get('adaptation')))
    if scenes:
        output.with_suffix('.sources.json').write_text(json.dumps(scenes,ensure_ascii=False,indent=2))
    return len(scenes)
