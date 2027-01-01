#!/usr/bin/env python3
"""Govorim v92: первая настройка — только для нового человека, язык телефона; страницы настроек открываются на трёх языках при ширине 240
и очень крупном тексте; изменения сохраняются сразу; «Назад» по шагам; вопрос вместо confirm; ⚙️ с удержанием 3 секунды; копия данных."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from playwright.sync_api import sync_playwright
ok = n = 0; errs = []
def check(name, c, x=''):
    global ok, n; n += 1; ok += bool(c); print('PASS' if c else 'FAIL', name, '' if c else x)
STUB = "window.webkitSpeechRecognition=function(){this.start=this.stop=this.abort=()=>{}};"
with sync_playwright() as p:
    b = p.chromium.launch()
    def page(ls=None, first=False, w=360, h=740, loc='uk-UA'):
        c = b.new_context(first=first, viewport={'width': w, 'height': h}, service_workers='block', locale=loc, accept_downloads=True); local_only(c)
        c.add_init_script(STUB + "if(!sessionStorage.x){sessionStorage.x=1;const o=" + json.dumps({**({} if first else {'aac.settings': '{"tourOffer":false}'}), **(ls or {})}) + ";for(const k in o)localStorage.setItem(k,o[k])}")
        pg = c.new_page(); pg.set_default_timeout(8000); pg.on('pageerror', lambda e: errs.append(str(e))); pg.goto(URL); pg.wait_for_timeout(350); return c, pg
    # первая настройка
    for loc, want in (('ru-RU', 'ru'), ('en-US', 'en'), ('uk-UA', 'uk'), ('de-DE', 'uk')):
        c, pg = page(first=True, loc=loc); check(f'{loc}: first set-up, language {want}', pg.is_visible('#setup') and pg.evaluate('lang') == want, pg.evaluate('lang')); c.close()
    c, pg = page(first=True, loc='ru-RU', w=240, h=480)
    pg.click('#suLang [data-v=uk]'); check('language chosen on step 1 (phrases and menu)', pg.evaluate('lang+uiL()') == 'ukuk')
    pg.click('#suNext'); pg.click('#stTxt [data-v=l]'); pg.click('#suNext'); pg.click('#suSeg [data-v=L3]')
    check('240 px: step fits', pg.evaluate("(e=>e.scrollWidth<=e.clientWidth)(document.querySelector('#setup'))"))
    pg.evaluate('history.back()'); pg.wait_for_timeout(250); check('Back: previous step', pg.is_visible('#stTxt')); pg.click('#suNext')
    pg.click('#suNext'); pg.click('#suNext'); pg.wait_for_timeout(200)
    check('choices applied, home screen', not pg.locator('#setup').count() and pg.evaluate('[settings.level,settings.txt].join()') == 'L3,l' and pg.locator('#main .tile').count() > 0)
    pg.reload(); pg.wait_for_timeout(400); check('not shown again, choices kept', not pg.locator('#setup').count() and pg.evaluate('[lang,settings.level,settings.txt].join()') == 'uk,L3,l'); c.close()
    c, pg = page({'aac.settings': '{"level":"L3"}'}, first=True); check('a person who already used the app: no first set-up', not pg.locator('#setup').count() and pg.evaluate('settings.level') == 'L3'); c.close()
    # страницы
    for L in ('uk', 'ru', 'en'):
        c, pg = page({'aac.lang': L, 'aac.settings': json.dumps({'level': 'L3', 'txt': 'xl', 'tourOffer': False, 'ext': {'prov': 'openai'}})}, w=240, h=480); bad = []
        pages = pg.evaluate("Object.keys(SB).filter(p=>p!=='taps').concat('view','about')")
        for q in pages:
            sopen(pg, q)
            if not pg.evaluate("(()=>{const s=document.querySelector('#sett');return s.querySelector('h2').textContent.length>2&&s.scrollWidth<=s.clientWidth&&!/undefined|null|NaN/.test(s.innerText)&&[...s.querySelectorAll('button')].every(b=>!b.offsetParent||b.scrollWidth<=b.clientWidth+1)})()"): bad.append(q)
        check(f'{L} 240 px +30 %: {len(pages)} pages fit', len(pages) > 15 and not bad, bad); c.close()
    # сохранение сразу и «Назад»
    c, pg = page({'aac.lang': 'ru'}); sopen(pg); pg.locator('#sett .st-gr').nth(1).click(); pg.locator('#sett .st-sub button').first.click()
    setv(pg, 'setQuick', True); check('saved at once', json.loads(pg.evaluate("localStorage.getItem('aac.settings')"))['quick'] is True)
    pg.evaluate('history.back()'); pg.wait_for_timeout(150); check('Back: list, the group is still open', pg.locator('#sett [aria-expanded=true]').count() == 1)
    pg.evaluate('history.back()'); pg.wait_for_timeout(150); check('Back: closed', not pg.evaluate('settIsOpen()'))
    # вопрос
    pg.evaluate("localStorage.setItem('aac.lex.ru','x')"); sopen(pg, 'abc'); pg.click('#lexDelBtn'); check('question window', pg.is_visible('#stAsk') and '?' in pg.inner_text('#stAsk'))
    pg.evaluate('history.back()'); pg.wait_for_timeout(150); check('Back = no', not pg.locator('#stAsk').count() and pg.evaluate("localStorage.getItem('aac.lex.ru')") == 'x' and pg.evaluate('SETT.page') == 'abc')
    pg.click('#lexDelBtn'); pg.click('#stYes'); pg.wait_for_timeout(100); check('yes: deleted', pg.evaluate("localStorage.getItem('aac.lex.ru')") is None); sclose(pg)
    # ⚙️ удержанием
    pg.evaluate("localStorage.setItem('aac.lock','1')"); pg.click('#settingsBtn'); check('locked: a tap does not open', not pg.evaluate('settIsOpen()') and pg.locator('#stToast').count() == 1)
    x = pg.locator('#settingsBtn').bounding_box(); pg.mouse.move(x['x'] + 20, x['y'] + 20); pg.mouse.down(); pg.wait_for_timeout(3300); pg.mouse.up(); check('locked: holding for 3 s opens', pg.evaluate('settIsOpen()'), pg.evaluate("document.elementsFromPoint(%f,%f).slice(0,3).map(e=>e.id+e.tagName).join()" % (x['x'] + 20, x['y'] + 20)))
    # копия данных
    sopen(pg, 'copy')
    with pg.expect_download() as d: pg.click('#backupBtn')
    f = os.path.join(OUT, 'copy.json'); d.value.save_as(f); j = json.load(open(f)); check('backup saved', j['app'] == 'govorim' and 'aac.settings' in j['data']); c.close()
    c, pg = page(first=True, loc='en-US')
    with pg.expect_file_chooser() as fc: pg.click('#setup .st-btn')
    fc.value.set_files(f); pg.wait_for_timeout(900); check('first step: copy loaded, set-up skipped', not pg.locator('#setup').count() and pg.evaluate('lang') == 'ru' and pg.evaluate('settings.quick') is True)
    sopen(pg, 'copy'); open(f, 'w').write('{}')
    with pg.expect_file_chooser() as fc: pg.click('#restoreBtn')
    fc.value.set_files(f); pg.wait_for_timeout(300); check('wrong file: message, nothing lost', pg.is_visible('#stAsk') and pg.evaluate('settings.quick') is True); c.close()
    check('no page errors', not errs, errs[:3]); b.close()
srv.shutdown(); print(f'{ok} / {n} passed'); sys.exit(ok != n)
