"""Focused white-header acceptance; synthetic data, no Firebase/GA/R2 traffic."""
import argparse
import json
import logging
from pathlib import Path
import tempfile
from threading import Thread
from urllib.parse import urlparse
from urllib.request import urlopen

from flask import request, session, redirect
from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server
from test_guest_flow import guest_app
from test_trade_marketplace import seed
from check_group_theme_browser import GROUPS, contrast
from extensions import db
from models import Group, Member, Costume, Photo, UserPhoto, User


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--baseline',type=Path,required=True,help='CSS captured before this header change')
    args=parser.parse_args();before_css=args.baseline.read_bytes()
    output=Path(tempfile.gettempdir())/'spcolle-header-review';output.mkdir(exist_ok=True)
    app=guest_app();logging.getLogger('werkzeug').setLevel(logging.ERROR)
    with app.app_context():
        seed();db.session.add(Group(id=3,key='sakurazaka',name='櫻坂46'));db.session.flush()
        for i,key in enumerate(GROUPS,10):
            group=Group.query.filter_by(key=key).one()
            db.session.add_all([Member(id=i,name='確認用メンバー',group_id=group.id),Costume(id=i,name='確認用衣装',group_id=group.id)])
            db.session.flush();db.session.add(Photo(id=2000+i,member_id=i,costume_id=i,type_id=1));db.session.flush()
            db.session.add(UserPhoto(user_id=100,photo_id=2000+i,quantity=3))
        db.session.get(User,100).username='テストコレクター';db.session.commit()

    @app.get('/fixture/session')
    def fixture_session():
        session.clear()
        if request.args.get('guest')!='1':
            user=db.session.get(User,100);user.dark_mode=request.args.get('dark')=='1';db.session.commit()
            session['_user_id']='100';session['_fresh']=True
        return redirect('/')

    server=make_server('127.0.0.1',0,app,threaded=False)
    Thread(target=server.serve_forever,daemon=True).start()
    origin=f'http://127.0.0.1:{server.server_port}';cache={};checks=[];errors=[]
    try:
        with sync_playwright() as p:
            for engine in ('chromium','webkit'):
                browser=(p.chromium.launch(headless=True,executable_path='C:/Program Files/Google/Chrome/Application/chrome.exe')
                         if engine=='chromium' else p.webkit.launch(headless=True))
                def external(route):
                    url=route.request.url
                    if urlparse(url).hostname in ('cdn.jsdelivr.net','cdnjs.cloudflare.com'):
                        if url not in cache:
                            with urlopen(url,timeout=30) as response:cache[url]=(response.read(),response.headers.get('Content-Type'))
                        body,typ=cache[url];route.fulfill(body=body,content_type=typ)
                    else:route.abort()
                for width in (390,1440):
                    context=browser.new_context(viewport={'width':width,'height':900},service_workers='block',reduced_motion='reduce')
                    context.route('https://**/*',external)
                    page=context.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
                    def visit(path):
                        response=page.goto(origin+path);assert response.status==200,(path,response.status)
                        page.wait_for_load_state('networkidle')
                    def inspect(key,scenario,dark=False):
                        result=page.evaluate("""() => {
                          const h=document.querySelector('.site-header'), hs=getComputedStyle(h), b=getComputedStyle(document.body);
                          const sample=selector=>{const e=document.querySelector(selector),s=getComputedStyle(e);return {color:s.color,background:s.backgroundColor,border:s.borderColor,visible:e.getBoundingClientRect().width>0};};
                          return {header:hs.backgroundColor,line:hs.borderBottomColor,dot:getComputedStyle(document.querySelector('.group-chip > span')).backgroundColor,
                            brand:sample('.brand-name'),group:sample('.group-chip'),menu:sample('#menu-button'),
                            body:b.backgroundColor,theme:b.getPropertyValue('--sc-group').trim(),
                            primary:b.getPropertyValue('--sc-primary').trim(),height:h.getBoundingClientRect().height};
                        }""")
                        color=GROUPS[key];rgb='rgb('+', '.join(str(int(color[i:i+2],16)) for i in (1,3,5))+')'
                        assert result['header']=='rgb(255, 255, 255)',result
                        assert result['line']==result['dot']==rgb,result
                        assert result['theme']==color
                        for item in ('brand','group','menu'):
                            assert result[item]['visible']
                            result[item]['contrast']=round(contrast(result[item]['color'],result['header']),2)
                            assert result[item]['contrast']>=4.5,result
                        assert contrast(result['menu']['border'],result['header'])>=3
                        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                        checks.append(dict(engine=engine,width=width,group=key,scenario=scenario,dark=dark,styles=result,passed=True))
                        return result
                    for key in GROUPS:
                        for dark in (False,True):
                            page.goto(origin+f'/fixture/session?dark={int(dark)}');page.wait_for_load_state('networkidle')
                            for name in ('add','index'):
                                path=f'/{name}/{key}'
                                if engine=='chromium' and not dark:
                                    def old_style(route):route.fulfill(body=before_css,content_type='text/css')
                                    page.route('**/static/css/group-theme.css',old_style);visit(path)
                                    old=page.evaluate("""() => {const h=document.querySelector('.site-header'),b=getComputedStyle(document.body);return {height:h.getBoundingClientRect().height,body:b.backgroundColor,primary:b.getPropertyValue('--sc-primary').trim()};}""")
                                    page.screenshot(path=str(output/f'{name}-{key}-{width}-before.png'))
                                    page.unroute('**/static/css/group-theme.css',old_style)
                                visit(path);current=inspect(key,name,dark)
                                if engine=='chromium' and not dark:
                                    assert current['height']==old['height'],'header layout changed'
                                    assert current['body']==old['body'] and current['primary']==old['primary'],'page theme changed'
                                    page.screenshot(path=str(output/f'{name}-{key}-{width}-after.png'))
                        page.goto(origin+'/fixture/session?guest=1');page.wait_for_load_state('networkidle')
                        visit('/index/'+key);assert '未ログイン' in page.locator('main').inner_text();inspect(key,'guest-invitation')
                        visit('/');page.locator('[data-lp-cta="hero"]').click();page.wait_for_selector('#start-groups.show')
                        page.locator(f'[data-lp-group="{key}"]').click();page.wait_for_url('**/add/'+key);page.wait_for_load_state('networkidle')
                        inspect(key,'lp-arrival')
                        page.locator('#menu-button').click();page.wait_for_selector('#sidebar.open')
                        assert page.locator('#menu-button').get_attribute('aria-expanded')=='true'
                        page.locator('#menu-close').click();page.wait_for_selector('#sidebar.open',state='hidden')
                    context.close();print(f'Completed {engine} {width}px',flush=True)
                browser.close()
    finally:server.shutdown()
    assert not errors,errors
    result=dict(checks=checks,errors=errors,minimum_header_text_contrast=min(r['styles'][k]['contrast'] for r in checks for k in ('brand','group','menu')))
    (output/'results.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    names={'nogizaka':'乃木坂46','sakurazaka':'櫻坂46','hinatazaka':'日向坂46'}
    parts=['<meta charset="utf-8"><title>SP Colle ヘッダー調整比較</title><style>body{font:16px system-ui;margin:24px;color:#222}.groups{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:20px}.pair{display:grid;grid-template-columns:1fr 1fr;gap:8px}figure{margin:0}img{width:100%;border:1px solid #ddd}figcaption{font-size:12px}h1{font-size:24px}h2{font-size:20px}h3{font-size:16px}</style><h1>白ヘッダーへの調整（合成データ）</h1>']
    for width in (390,1440):
        for name,label in (('add','生写真追加'),('index','所持一覧')):
            parts.append(f'<h2>{label} / {width}px</h2><div class="groups">')
            for key,japanese in names.items():
                parts.append(f'<article><h3>{japanese}</h3><div class="pair">')
                for state,caption in (('before','変更前'),('after','変更後')):
                    filename=f'{name}-{key}-{width}-{state}.png'
                    parts.append(f'<figure><a href="{filename}"><img src="{filename}" alt="{japanese} {caption}"></a><figcaption>{caption}</figcaption></figure>')
                parts.append('</div></article>')
            parts.append('</div>')
    (output/'comparison.html').write_text(''.join(parts),encoding='utf-8')
    print(json.dumps(dict(output=str(output),checks=len(checks),minimum_header_text_contrast=result['minimum_header_text_contrast'],errors=errors)))


if __name__=='__main__':main()
