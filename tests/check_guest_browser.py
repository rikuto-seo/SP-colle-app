"""Mobile/desktop guest acceptance with real routes, synthetic DB and no external auth."""
import json
import argparse
import logging
import subprocess
import tempfile
from pathlib import Path
from threading import Thread
from urllib.parse import urlparse
from urllib.request import urlopen

from flask import session, redirect, render_template_string
from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server
from test_guest_flow import guest_app
from test_trade_marketplace import seed
from extensions import db
from forms import AddPhotoForm


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--engine',choices=('chromium','webkit'),default='chromium')
    args=parser.parse_args()
    app=guest_app()
    app.config['WTF_CSRF_ENABLED']=True
    with app.app_context(): seed()
    logging.getLogger('werkzeug').setLevel(logging.ERROR)
    old_lp=subprocess.check_output(['git','show','e0b594933c4ca0d6cb9a3562bdf707114e138689:templates/lp.html']).decode('utf-8')
    old_add=subprocess.check_output(['git','show','e0b594933c4ca0d6cb9a3562bdf707114e138689:templates/add.html']).decode('utf-8')

    @app.get('/fixture/login/<int:uid>')
    def login(uid):
        assert app.testing and app.config['SQLALCHEMY_DATABASE_URI']=='sqlite://'
        session['_user_id']=str(uid);session['_fresh']=True
        return redirect('/auth/continue')

    @app.get('/fixture/logout')
    def logout():
        session.clear();return redirect('/')

    @app.get('/fixture/before-lp')
    def before_lp(): return render_template_string(old_lp)

    @app.get('/fixture/before-add')
    def before_add(): return render_template_string(old_add,form=AddPhotoForm(),group_key='hinatazaka')

    server=make_server('127.0.0.1',0,app,threaded=True)
    Thread(target=server.serve_forever,daemon=True).start()
    origin=f'http://127.0.0.1:{server.server_port}'
    output=Path(tempfile.gettempdir())/('spcolle-guest-review' if args.engine=='chromium' else 'spcolle-guest-review-webkit');output.mkdir(exist_ok=True)
    cache={};results=[]
    try:
        with sync_playwright() as p:
            browser=(p.chromium.launch(headless=True,executable_path='C:/Program Files/Google/Chrome/Application/chrome.exe')
                     if args.engine=='chromium' else p.webkit.launch(headless=True))
            def external(route):
                url=route.request.url
                if urlparse(url).hostname in ('cdn.jsdelivr.net','cdnjs.cloudflare.com'):
                    if url not in cache:
                        with urlopen(url,timeout=30) as response: cache[url]=(response.read(),response.headers.get('Content-Type'))
                    body,typ=cache[url];route.fulfill(body=body,content_type=typ)
                else: route.abort()
            for width in (390,1440):
                context=browser.new_context(viewport={'width':width,'height':900},service_workers='block',reduced_motion='reduce')
                context.route('https://**/*',external)
                # Spy local events without loading GA or transmitting any events.
                context.add_init_script('window.events=[]; window.gtag=(...args)=>window.events.push(args);')
                page=context.new_page();errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
                page.goto(origin+'/fixture/before-lp');page.screenshot(path=str(output/f'lp-before-{width}.png'),full_page=True)
                page.goto(origin+'/');page.screenshot(path=str(output/f'lp-after-{width}.png'),full_page=True)
                assert page.locator('[data-lp-cta="hero"]').get_attribute('href')=='#start-groups'
                page.locator('[data-lp-cta="hero"]').click();page.wait_for_selector('#start-groups.show')
                page.locator('[data-lp-group="nogizaka"]').click();page.wait_for_url('**/add/nogizaka')
                page.goto(origin+'/fixture/before-add');page.screenshot(path=str(output/f'add-before-{width}.png'),full_page=True)
                page.goto(origin+'/add/hinatazaka')
                page.wait_for_function("document.querySelector('#member').tomselect?.options['メンバーA']")
                page.evaluate("document.querySelector('#member').tomselect.setValue('メンバーA')")
                page.wait_for_function("document.querySelector('#costume').tomselect?.options['2026年 春の制服']")
                page.evaluate("document.querySelector('#costume').tomselect.setValue('2026年 春の制服')")
                page.wait_for_function("document.querySelector('#photo_type').tomselect?.options['ヨリ']")
                page.evaluate("document.querySelector('#photo_type').tomselect.setValue('ヨリ')")
                page.locator('#quantity').fill('2');page.locator('#stage-photo').click()
                page.evaluate("document.querySelector('#member').tomselect.setValue('メンバーB')")
                page.wait_for_function("document.querySelector('#costume').tomselect?.options['ライブ衣装']")
                page.evaluate("document.querySelector('#costume').tomselect.setValue('ライブ衣装')")
                page.wait_for_function("document.querySelector('#photo_type').tomselect?.options['ヒキ']")
                page.evaluate("document.querySelector('#photo_type').tomselect.setValue('ヒキ')")
                page.locator('#quantity').fill('3');page.locator('#stage-photo').click()
                page.locator('#save-staged').click();page.wait_for_selector('#auth-required-modal.show')
                page.screenshot(path=str(output/f'auth-required-{width}.png'),full_page=True)
                page.get_by_role('button',name='キャンセルして操作を続ける').click()
                page.wait_for_selector('#auth-required-modal.show',state='hidden')
                assert page.locator('#staged-photos > div').count()==2
                page.reload();page.wait_for_function("document.querySelector('#quantity').value==='3'")
                assert page.locator('#staged-photos > div').count()==2
                page.locator('#save-staged').click();page.wait_for_selector('#auth-required-modal.show')
                page.get_by_role('link',name='既存アカウントでログイン').click();page.wait_for_url('**/login?**')
                page.goto(origin+'/fixture/login/300');page.wait_for_url('**/add/hinatazaka')
                page.wait_for_function("document.querySelector('#quantity').value==='3'")
                assert page.locator('#staged-photos > div').count()==2
                assert page.locator('#member-hidden').input_value()=='メンバーB'
                assert page.locator('#photo_type').input_value()=='ヒキ'
                assert page.evaluate("window.events.filter(e=>e[1]==='guest_resume').length")==1
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'horizontal overflow'
                page.screenshot(path=str(output/f'add-restored-{width}.png'),full_page=True)
                page.locator('#save-staged').click();page.wait_for_url('**/index/hinatazaka')
                assert page.evaluate("localStorage.getItem('spcolle-draft-v1:collection:hinatazaka')") is None
                assert page.evaluate("window.events.filter(e=>e[1]==='photo_added').length")==1
                page.goto(origin+'/fixture/logout')
                page.goto(origin+'/want/hinatazaka/add')
                page.wait_for_function("document.querySelector('#member').tomselect?.options['メンバーA']")
                page.evaluate("document.querySelector('#member').tomselect.setValue('メンバーA')")
                page.wait_for_function("document.querySelector('#costume').tomselect?.options['2026年 春の制服']")
                page.evaluate("document.querySelector('#costume').tomselect.setValue('2026年 春の制服')")
                page.wait_for_function("document.querySelector('#photo_type').tomselect?.options['ヨリ']")
                page.evaluate("document.querySelector('#photo_type').tomselect.setValue('ヨリ')")
                page.locator('form').first.get_by_role('button',name='追加する').click()
                page.wait_for_selector('#auth-required-modal.show')
                page.get_by_role('link',name='無料アカウント登録',exact=True).click()
                page.wait_for_url('**/register?**')
                page.goto(origin+'/fixture/login/300');page.wait_for_url('**/want/hinatazaka/add')
                page.wait_for_function("document.querySelector('#photo_type').value==='ヨリ'")
                page.locator('form').first.get_by_role('button',name='追加する').click()
                page.wait_for_url('**/want/hinatazaka')
                assert page.evaluate("localStorage.getItem('spcolle-draft-v1:wishlist:hinatazaka')") is None
                # A tampered or expired browser draft is discarded without rendering rows.
                page.goto(origin+'/fixture/logout')
                page.goto(origin+'/add/hinatazaka')
                page.evaluate("localStorage.setItem('spcolle-draft-v1:collection:hinatazaka', JSON.stringify({version:1,path:'/add/hinatazaka',user:null,expires:1,rows:[],current:{}}))")
                page.reload()
                assert page.locator('#staged-photos > div').count()==0
                assert page.evaluate("localStorage.getItem('spcolle-draft-v1:collection:hinatazaka')") is None
                # Existing authenticated single-add flow still saves in one submit.
                page.goto(origin+'/fixture/login/300');page.goto(origin+'/add/hinatazaka')
                page.wait_for_function("document.querySelector('#member').tomselect?.options['メンバーA']")
                page.evaluate("document.querySelector('#member').tomselect.setValue('メンバーA')")
                page.wait_for_function("document.querySelector('#costume').tomselect?.options['2026年 春の制服']")
                page.evaluate("document.querySelector('#costume').tomselect.setValue('2026年 春の制服')")
                page.wait_for_function("document.querySelector('#photo_type').tomselect?.options['ヨリ']")
                page.evaluate("document.querySelector('#photo_type').tomselect.setValue('ヨリ')")
                page.locator('#quantity').fill('1')
                assert page.locator('#add-submit-button').is_visible()
                assert not page.locator('#save-staged').is_visible()
                page.locator('#add-submit-button').click();page.wait_for_url('**/index/hinatazaka')
                assert not errors, errors
                # New storage context represents a second browser: no false restoration claim.
                other=browser.new_context(viewport={'width':width,'height':900},service_workers='block')
                other.route('https://**/*',external)
                missing=other.new_page();missing.goto(origin+'/login?next=/add/hinatazaka')
                missing.goto(origin+'/fixture/login/300');missing.wait_for_url('**/add/hinatazaka')
                assert '有効な選択内容がありません' in missing.locator('#draft-notice').inner_text()
                other.close()
                results.append(dict(engine=args.engine,width=width,passed=True,errors=errors))
                context.close()
            browser.close()
    finally: server.shutdown()
    (output/'results.json').write_text(json.dumps(results,indent=2),encoding='utf-8')
    print(json.dumps(dict(output=str(output),results=results)))


if __name__=='__main__': main()
