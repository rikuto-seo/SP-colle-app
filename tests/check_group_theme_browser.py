"""Real-route themes plus matched synthetic screenshots; Chrome and WebKit, no cloud I/O."""
import argparse
import base64
import json
import logging
from pathlib import Path
import tempfile
from threading import Thread
from urllib.parse import urlparse
from urllib.request import urlopen

from flask import request, session, redirect, Response
from jinja2 import Environment, ChoiceLoader, FileSystemLoader, select_autoescape
from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server
from test_guest_flow import guest_app
from test_trade_marketplace import seed
from test_design_templates import render_fixture, fixture_context, ROOT
from extensions import db
from models import Group, User, Member, Costume, Photo, UserPhoto

GROUPS={'nogizaka':'#8b72ac','sakurazaka':'#ba778d','hinatazaka':'#4586a5'}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--baseline',type=Path,required=True)
    args=parser.parse_args()
    output=Path(tempfile.gettempdir())/'spcolle-final-review';output.mkdir(exist_ok=True)
    app=guest_app();app.config['WTF_CSRF_ENABLED']=True
    logging.getLogger('werkzeug').setLevel(logging.ERROR)
    costumes={}
    with app.app_context():
        seed()
        db.session.add(Group(id=3,key='sakurazaka',name='櫻坂46'));db.session.flush()
        user=db.session.get(User,100);user.username='テストコレクター';user.primary_group='nogizaka'
        for i,key in enumerate(GROUPS,10):
            group=Group.query.filter_by(key=key).one()
            member=Member(id=i,name='テーマ確認メンバー',group_id=group.id)
            costume=Costume(id=i,name='テーマ確認衣装',group_id=group.id)
            db.session.add_all([member,costume]);db.session.flush()
            photo=Photo(id=2000+i,member_id=i,costume_id=i,type_id=1)
            db.session.add(photo);db.session.flush()
            db.session.add(UserPhoto(user_id=100,photo_id=photo.id,quantity=3));costumes[key]=i
        db.session.commit()
    old=Environment(loader=ChoiceLoader([FileSystemLoader(args.baseline/'templates'),FileSystemLoader(ROOT/'templates')]),autoescape=select_autoescape(['html']))
    old.filters['normalize_type']=lambda value,*args:value
    old.filters['trade_time']=lambda value:value.strftime('%Y/%m/%d %H:%M')

    @app.get('/fixture/session')
    def fixture_session():
        if request.args.get('guest')=='1':session.clear()
        else:
            user=db.session.get(User,100);user.dark_mode=request.args.get('dark')=='1';db.session.commit()
            session['_user_id']='100';session['_fresh']=True
        return redirect('/')

    @app.get('/fixture/screen/<name>')
    def screen(name):
        assert name in ('index','add','lp')
        kwargs=dict(group_key=request.args.get('group','hinatazaka'),dark=request.args.get('dark')=='1',authenticated=True)
        if request.args.get('before')=='1':
            html=old.get_template(name+'.html').render(**fixture_context(name+'.html',**kwargs))
            return html.replace('/static/css/style.css','/fixture/before.css')
        return render_fixture(name+'.html',**kwargs)

    @app.get('/fixture/before.css')
    def before_css():return Response((args.baseline/'static/css/style.css').read_bytes(),mimetype='text/css')

    # In-memory SQLite uses one connection; concurrency is tested separately on PostgreSQL.
    server=make_server('127.0.0.1',0,app,threaded=False);Thread(target=server.serve_forever,daemon=True).start()
    origin=f'http://127.0.0.1:{server.server_port}'
    cache={};checks=[];contrasts=[];errors=[];semantic_palettes={}
    try:
        with sync_playwright() as p:
            for engine in ('chromium','webkit'):
                browser=(p.chromium.launch(headless=True,executable_path='C:/Program Files/Google/Chrome/Application/chrome.exe')
                         if engine=='chromium' else p.webkit.launch(headless=True))
                def external(route):
                    url=route.request.url
                    if urlparse(url).hostname in ('cdn.jsdelivr.net','cdnjs.cloudflare.com'):
                        if url not in cache:
                            with urlopen(url,timeout=30) as r:cache[url]=(r.read(),r.headers.get('Content-Type'))
                        body,typ=cache[url];route.fulfill(body=body,content_type=typ)
                    else:route.abort()
                for width in (390,1440):
                    context=browser.new_context(viewport={'width':width,'height':900},service_workers='block',reduced_motion='reduce')
                    context.route('https://**/*',external)
                    context.add_init_script("window.events=[];window.gtag=(...args)=>{window.events.push(args);if(args[1]==='lp_cta_click')sessionStorage.setItem('lp-event',JSON.stringify(args));};")
                    page=context.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
                    for dark in (False,True):
                        page.goto(origin+f'/fixture/session?dark={int(dark)}')
                        for key,color in GROUPS.items():
                            paths=[f'/index/{key}',f'/add/{key}',f'/explore/{key}',f'/explore/{key}/costumes/{costumes[key]}',
                                   f'/stats/{key}',f'/missing/{key}',f'/want/{key}',f'/want/{key}/add',f'/trade/{key}',f'/trade/qr/{key}']
                            for path in paths:
                                response=page.goto(origin+path);assert response.status==200,(path,response.status)
                                page.wait_for_load_state('networkidle')
                                assert page.locator('body').get_attribute('data-group')==key,path
                                actual=page.evaluate("getComputedStyle(document.body).getPropertyValue('--sc-group').trim()")
                                assert actual==color,(path,actual,color)
                                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'),(engine,width,path,'overflow')
                                header=page.locator('.site-header').evaluate('(e)=>getComputedStyle(e).backgroundColor')
                                assert header=='rgb(255, 255, 255)',(path,header)
                                expected='rgb('+', '.join(str(int(color[i:i+2],16)) for i in (1,3,5))+')'
                                assert page.locator('.site-header').evaluate('(e)=>getComputedStyle(e).borderBottomColor')==expected,path
                                checks.append(dict(engine=engine,width=width,dark=dark,path=path,passed=True))
                            if engine=='chromium' and not dark:
                                for name in ('index','add'):
                                    for before in (False,True):
                                        page.goto(origin+f'/fixture/screen/{name}?group={key}&before={int(before)}')
                                        page.screenshot(path=str(output/f'{name}-{key}-{width}-{"before" if before else "after"}.png'))
                            page.goto(origin+f'/add/{key}')
                            page.wait_for_load_state('networkidle')
                            # Contrast for actual computed theme pairs, including header and muted text.
                            palette=page.evaluate("""() => {
                              const b=getComputedStyle(document.body), h=getComputedStyle(document.querySelector('.site-header'));
                              const button=getComputedStyle(document.querySelector('#add-submit-button'));
                              return {body:[b.color,b.backgroundColor],muted:[b.getPropertyValue('--sc-muted').trim(),b.backgroundColor],
                                header:[h.getPropertyValue('--sc-text').trim(),h.backgroundColor],button:[button.color,button.backgroundColor],
                                link:[b.getPropertyValue('--sc-primary').trim(),b.getPropertyValue('--sc-surface').trim()]};
                            }""")
                            for pair,colors in palette.items():
                                ratio=contrast(*colors)
                                contrasts.append(dict(engine=engine,group=key,dark=dark,pair=pair,ratio=round(ratio,2)))
                                assert ratio>=4.5,(engine,key,dark,pair,colors,ratio)
                            semantic=page.evaluate("""() => {
                              const box=document.createElement('div');box.innerHTML='<button class="btn btn-danger">削除</button><span class="text-warning">警告</span><span class="text-success">成功</span>';
                              document.body.append(box);const colors=Array.from(box.children).map(e=>getComputedStyle(e).color+'|'+getComputedStyle(e).backgroundColor);box.remove();return colors;
                            }""")
                            palette_key=(engine,dark)
                            if palette_key in semantic_palettes:assert semantic_palettes[palette_key]==semantic
                            else:semantic_palettes[palette_key]=semantic
                    # Guest invite and auth modal use the URL group, with independent drafts.
                    page.goto(origin+'/fixture/session?guest=1')
                    for key in GROUPS:
                        page.goto(origin+f'/index/{key}');assert '未ログイン' in page.locator('main').inner_text()
                        page.goto(origin+f'/add/{key}')
                        page.wait_for_function("document.querySelector('#member').tomselect?.options['テーマ確認メンバー']")
                        page.evaluate("document.querySelector('#member').tomselect.setValue('テーマ確認メンバー')")
                        page.wait_for_function("document.querySelector('#costume').tomselect?.options['テーマ確認衣装']")
                        page.evaluate("document.querySelector('#costume').tomselect.setValue('テーマ確認衣装')")
                        page.wait_for_function("document.querySelector('#photo_type').tomselect?.options['ヨリ']")
                        page.evaluate("document.querySelector('#photo_type').tomselect.setValue('ヨリ')")
                        page.locator('#add-submit-button').click();page.wait_for_selector('#auth-required-modal.show')
                        assert page.evaluate("getComputedStyle(document.body).overflow")== 'hidden'
                        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                        if engine=='chromium':page.screenshot(path=str(output/f'modal-{key}-{width}.png'))
                        page.get_by_role('button',name='キャンセルして操作を続ける').click()
                        page.wait_for_selector('#auth-required-modal.show',state='hidden')
                        checks.append(dict(engine=engine,width=width,path=f'guest-modal-{key}',passed=True))
                    assert page.evaluate("Object.keys(localStorage).filter(k=>k.startsWith('spcolle-draft-v1:collection')).length")==3
                    # LP upper/lower CTA both choose explicitly; GA call records the chosen group.
                    for entry in ('hero','footer'):
                        for key in GROUPS:
                            page.goto(origin+'/');assert page.locator('body').get_attribute('data-group')==''
                            page.locator(f'[data-lp-cta="{entry}"]').click();page.wait_for_selector('#start-groups.show')
                            if engine=='chromium' and entry=='hero' and key=='nogizaka':page.screenshot(path=str(output/f'lp-group-picker-{width}.png'))
                            with page.expect_navigation():page.locator(f'[data-lp-group="{key}"]').click()
                            page.wait_for_load_state('networkidle')
                            assert page.url.endswith('/add/'+key)
                            event=page.evaluate("JSON.parse(sessionStorage.getItem('lp-event'))")
                            assert event[2]['group']==key and event[2]['cta_type']==entry,event
                    if engine=='chromium':
                        page.goto(origin+'/fixture/screen/lp?before=1');page.screenshot(path=str(output/f'lp-{width}-before.png'))
                        page.goto(origin+'/');page.screenshot(path=str(output/f'lp-{width}-after.png'))
                    # Revisit, reload, and history preserve the URL theme and each draft.
                    page.goto(origin+'/add/nogizaka');page.wait_for_load_state('networkidle')
                    page.goto(origin+'/add/sakurazaka');page.wait_for_load_state('networkidle')
                    page.go_back();page.wait_for_load_state('networkidle')
                    page.reload();page.wait_for_load_state('networkidle')
                    assert page.locator('body').get_attribute('data-group')=='nogizaka'
                    page.go_forward();assert page.locator('body').get_attribute('data-group')=='sakurazaka'
                    page.wait_for_load_state('networkidle')
                    context.close()
                    print(f'Completed {engine} {width}px',flush=True)
                browser.close()
            assert not errors,errors
            # Browser-rendered side-by-side comparisons; no image editing or external resources.
            browser=p.chromium.launch(headless=True,executable_path='C:/Program Files/Google/Chrome/Application/chrome.exe')
            sections=[]
            for name in ('index','add'):
                for width in (390,1440):
                    cards=[]
                    for key in GROUPS:
                        filename=f'{name}-{key}-{width}-after.png'
                        encoded=base64.b64encode((output/filename).read_bytes()).decode()
                        cards.append(f'<article><h2>{key}</h2><img alt="{key} {name} {width}px" src="data:image/png;base64,{encoded}"></article>')
                    body=f'<h1>{name} / {width}px / synthetic data</h1><div class="grid">'+''.join(cards)+'</div>'
                    markup='<meta charset="utf-8"><style>body{font:16px system-ui;margin:20px}h1{font-size:20px}h2{font-size:16px}.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}img{width:100%;border:1px solid #ccc}</style>'+body
                    page=browser.new_page(viewport={'width':1440,'height':1100});page.set_content(markup)
                    page.screenshot(path=str(output/f'comparison-{name}-{width}.png'),full_page=True);page.close()
                    sections.append(body)
            (output/'comparison.html').write_text('<meta charset="utf-8"><title>SP Colle theme comparison</title><style>body{font:16px system-ui;margin:24px}.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:16px}img{width:100%}h2{font-size:16px}</style>'+''.join(sections),encoding='utf-8')
            browser.close()
    finally:server.shutdown()
    (output/'theme-results.json').write_text(json.dumps(dict(checks=checks,contrasts=contrasts,errors=errors),indent=2),encoding='utf-8')
    print(json.dumps(dict(output=str(output),route_checks=len(checks),minimum_contrast=min(c['ratio'] for c in contrasts),errors=errors)))


def contrast(first,second):
    import re
    def luminance(color):
        color=color.strip()
        if color.startswith('#') and len(color)==4:
            color='#'+''.join(c*2 for c in color[1:])
        values=([int(color[i:i+2],16) for i in (1,3,5)] if color.startswith('#') else [float(n) for n in re.findall(r'[\d.]+',color)[:3]])
        rgb=[v/255 for v in values]
        linear=[v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in rgb]
        return sum(v*w for v,w in zip(linear,(.2126,.7152,.0722)))
    a,b=sorted((luminance(first),luminance(second)))
    return (b+.05)/(a+.05)


if __name__=='__main__':main()
