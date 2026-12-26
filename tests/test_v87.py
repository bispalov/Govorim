# v87: единый стиль (DESIGN.md): шапка в одну строку, «Размер текста», буквы «Азбуки» целиком в рамке,
# «✕ Закрыть» в строке заголовка, узкие экраны без прокрутки вбок.
import json
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from playwright.sync_api import sync_playwright
results, errors = [], []
def check(name, ok):
    results.append((name, bool(ok))); print(('PASS ' if ok else 'FAIL ') + name)
seen = json.dumps({'home': 1, 'tiles': 1, 'hear': 1, 'show': 1, 'abc': 1})
def page(b, L='ru', W=360, H=740, **extra):
    ctx = b.new_context(service_workers='block', viewport={'width': W, 'height': H}, has_touch=True, is_mobile=True)
    local_only(ctx); pg = ctx.new_page(); pg.on('pageerror', lambda e: errors.append(str(e)))
    s = {'level': 'L3', 'theme': 'dark'}; s.update(extra)
    pg.add_init_script("if(!sessionStorage.__i){" + f"localStorage.setItem('aac.lang','{L}');localStorage.setItem('aac.tour.seen',{json.dumps(seen)});localStorage.setItem('aac.brw.seen','x');localStorage.setItem('aac.settings',{json.dumps(json.dumps(s))});" + "}sessionStorage.__i=1;")
    pg.goto(URL); pg.wait_for_timeout(250); return pg
HEAD = "[...document.querySelectorAll('header button')].filter(b=>b.getClientRects().length).sort((a,b)=>{const p=a.getBoundingClientRect(),q=b.getBoundingClientRect();return Math.abs(p.top-q.top)>12?p.top-q.top:p.left-q.left}).map(b=>b.id).join()"
KEYS = """(()=>{const k=[...document.querySelectorAll('.letters .lt')].filter(b=>b.clientWidth);return {n:k.length,out:k.filter(b=>{const r=document.createRange();r.selectNodeContents(b);const z=r.getBoundingClientRect(),q=b.getBoundingClientRect();return z.left<q.left+1||z.right>q.right-1||z.height*.75>q.height}).map(b=>b.textContent).join(''),max:Math.max(...k.map(b=>parseFloat(getComputedStyle(b).fontSize)))}})()"""
SIDE = "document.documentElement.scrollWidth>innerWidth||document.querySelector('#main').scrollWidth>document.querySelector('#main').clientWidth+1"
FS = "(q=>parseFloat(getComputedStyle(document.querySelector(q)).fontSize))"
with sync_playwright() as p:
    b = p.chromium.launch()
    # шапка
    pg = page(b)
    check('home: logo, ✏️ ⚙️ ❓, below 🎤 and ABC', pg.evaluate(HEAD) == 'home,gear,settingsBtn,helpBtn,micBtn,abcBtn' and pg.locator('#home .logo').is_visible() and not pg.locator('#ttl').is_visible())
    pg.evaluate("say('Привет',true)"); check('phrase window over home: 🏠 is back and closes it', pg.locator('#home .ic').is_visible())
    pg.click('#home'); check('…closed', pg.evaluate("ov.style.display") == 'none' and pg.locator('#home .logo').is_visible())
    pg.evaluate("path=[tree.find(n=>n.c&&n.c.length)];render()")
    rows = pg.evaluate("new Set([...document.querySelectorAll('header button')].map(b=>Math.round(b.getBoundingClientRect().top))).size")
    check('inside: one row 🏠 🎤 🔤 ✏️ ⚙️ ❓', pg.evaluate(HEAD) == 'home,micBtn,abcBtn,gear,settingsBtn,helpBtn' and rows == 1)
    check('section name at the top of the page', pg.inner_text('.crumb') == pg.evaluate("$('#ttl').textContent"))
    # размер текста
    check('text size: normal by default', pg.evaluate("settings.txt") == 'm' and pg.evaluate(FS + "('body')") == 20)
    pg.click('#home'); pg.click('#settingsBtn'); pg.evaluate("settSet('home')")
    pg.select_option('#setText', 'xl'); pg.wait_for_timeout(80)
    check('text size +30 %: applied at once and saved', abs(pg.evaluate(FS + "('body')") - 26) < .1 and pg.evaluate("JSON.parse(localStorage.getItem('aac.settings')).txt") == 'xl')
    pg.evaluate("settSet('main')"); check('shown in the group summary', 'Аа Очень крупный' in pg.inner_text('#sett .sg[data-g="home"]'))
    x = pg.locator('#sett .helphead button').bounding_box(); t = pg.locator('#sett .helphead h2').bounding_box()
    check('«✕ Закрыть» on the right, same row', pg.inner_text('#sett .helphead button') == '✕ Закрыть' and x['x'] >= t['x'] + t['width'] and x['y'] < t['y'] + t['height'])
    pg.locator('#sett .helphead button').click(); pg.reload(); pg.wait_for_timeout(250)
    check('text size survives a restart', abs(pg.evaluate(FS + "('body')") - 26) < .1)
    pg.evaluate("tourOffer('home')"); q = pg.locator('#tourBox .tbtns button')
    check('tutorial question: «Да, показать» first', q.nth(0).inner_text().startswith('▶'))
    pg.evaluate("tourEnd()"); pg.context.close()
    pg = page(b, txt='bad'); check('broken saved value → normal', pg.evaluate("settings.txt") == 'm'); pg.context.close()
    # буквы целиком в рамке; «Размер текста» на них не действует
    for w, hh in ((240, 560), (277, 569), (360, 740), (740, 360)):
        for L in ('uk', 'en'):
            for mode, lay, small in (('prefix', 'abc', False), ('free', 'abc', False), ('free', 'qw', False), ('free', 'qw', True)):
                pg = page(b, L=L, W=w, H=hh, abcMode=mode, abcLayout=lay, abcKbSmall=small); pg.evaluate("abcOpen()"); pg.wait_for_timeout(60); k = pg.evaluate(KEYS)
                pg.evaluate("settings.txt='xl';applyUI();render()"); pg.wait_for_timeout(60); k2 = pg.evaluate(KEYS)
                check(f'{w} {L} {mode} {lay}{" small" if small else ""}: letters inside keys ({k["max"]}) {k["out"]}', k['n'] > 20 and not k['out'] and not k2['out'])
                pg.context.close()
    pg = page(b); pg.evaluate("abcOpen()"); pg.wait_for_timeout(60); check('360: letters larger than before (21)', pg.evaluate(KEYS)['max'] > 21); pg.context.close()
    # узкие экраны, +30 %
    for w, hh in ((240, 560), (277, 569), (360, 740)):
        for L in ('uk', 'ru', 'en'):
            pg = page(b, L=L, W=w, H=hh, txt='xl'); bad = []
            for name, js in (('home', 'render()'), ('tiles', "path=[tree.find(n=>n.c&&n.c.length)];render()"), ('hear', "hearTab='sug';openHear();toFrame('хочу пить воду')"), ('show', "hearTab='show';openHear()"), ('abc', 'abcOpen()')):
                pg.evaluate(js); pg.wait_for_timeout(50)
                if pg.evaluate(SIDE): bad.append(name)
                if not pg.evaluate("[...document.querySelectorAll('header button,#bar button')].every(b=>!b.getClientRects().length||(b.getBoundingClientRect().right<=innerWidth+.5&&b.scrollWidth<=b.clientWidth+1))"): bad.append(name + ' buttons')
            pg.evaluate("$('#settingsBtn').click()"); pg.wait_for_timeout(80)
            if pg.evaluate("(()=>{const s=document.querySelector('#sett'),h=s.querySelector('h2');return s.scrollWidth>s.clientWidth+1||h.scrollWidth>h.clientWidth+1})()"): bad.append('settings')
            check(f'{w} {L} +30 %: nothing cut or sideways {bad}', not bad); pg.context.close()
    check('no page errors', not errors)
    if errors: print('\n'.join(errors[:10]))
    b.close()
n = sum(1 for _, ok in results if ok); print(f'{n} / {len(results)} passed'); sys.exit(0 if n == len(results) else 1)
