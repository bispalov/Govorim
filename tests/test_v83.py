# v83: защита от масштабирования в три слоя (как в SeeColor и MyVoice v16):
# viewport + touch-action на всех элементах + отмена самого жеста (два пальца, gesture*, Ctrl+колесо).
# Настоящий щипок — через CDP Input.dispatchTouchEvent; копия без viewport-ограничения («Принудительное
# масштабирование» Chrome) тоже ×1; контрольная копия без всех защит увеличивается.
import json, re
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from playwright.sync_api import sync_playwright
results, errors = [], []
def check(name, ok):
    results.append((name, bool(ok))); print(('PASS ' if ok else 'FAIL ') + name)
allseen = json.dumps({'home': 1, 'tiles': 1, 'hear': 1, 'show': 1, 'abc': 1})
SRC_HTML = open(os.path.join(APP, 'index.html'), encoding='utf-8').read()
VP_FREE = 'width=device-width,initial-scale=1,viewport-fit=cover'
def no_vp(s):  # как «Принудительное масштабирование»: user-scalable=no не действует
    return re.sub(r'<meta name="viewport" content="[^"]*">', f'<meta name="viewport" content="{VP_FREE}">', s)
def no_all(s):  # контроль: без всех трёх защит
    s = no_vp(s).replace('<html lang="uk" class="nozoom">', '<html lang="uk">')
    s = s.replace('html{touch-action:pan-x pan-y}', '')
    s = re.sub(r"\['gesturestart'[^\n]*\n", '', s)
    s = re.sub(r"document\.addEventListener\('touchmove',e=>\{if\(e\.touches&&e\.touches\.length>1[^\n]*\n", '', s)
    return s
def page(b, L='ru', html=None, W=360, H=640, extra=None):
    ctx = b.new_context(service_workers='block', viewport={'width': W, 'height': H}, has_touch=True, is_mobile=True, device_scale_factor=2)
    local_only(ctx)
    if html is not None:
        def h(route): route.fulfill(status=200, content_type='text/html; charset=utf-8', body=html)
        ctx.route(re.compile(re.escape(URL) + r'(index\.html)?(\?.*)?$'), h)
    pg = ctx.new_page(); pg.on('pageerror', lambda e: errors.append(str(e)))
    s = {'level': 'L3', 'theme': 'dark'}; s.update(extra or {})
    pg.add_init_script("if(!sessionStorage.__i){" + f"localStorage.setItem('aac.lang','{L}');localStorage.setItem('aac.tour.seen',{json.dumps(allseen)});localStorage.setItem('aac.settings',{json.dumps(json.dumps(s))});" + "}sessionStorage.__i=1;")
    pg.goto(URL); pg.wait_for_timeout(400); return pg
def pinch(pg, x, y, steps=12, spread=130):
    c = pg.context.new_cdp_session(pg)
    pts = lambda d: [{'x': x - 20 - d, 'y': y, 'id': 1}, {'x': x + 20 + d, 'y': y, 'id': 2}]
    c.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': pts(0)})
    for i in range(1, steps + 1):
        c.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': pts(spread * i / steps)}); pg.wait_for_timeout(16)
    c.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []}); pg.wait_for_timeout(500)
    return pg.evaluate('visualViewport.scale')
def swipe(pg, x, y0, y1, steps=10):
    c = pg.context.new_cdp_session(pg)
    c.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': x, 'y': y0, 'id': 1}]})
    for i in range(1, steps + 1):
        c.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': [{'x': x, 'y': y0 + (y1 - y0) * i / steps, 'id': 1}]}); pg.wait_for_timeout(16)
    c.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []}); pg.wait_for_timeout(500)
TA = "(s=>{const e=document.querySelector(s);return e?getComputedStyle(e).touchAction:'(none)'})"
CANCEL = """(([type,n,ctrl])=>{let ev;
  if(type==='touchmove'){const t=[...Array(n)].map((_,i)=>new Touch({identifier:i,target:document.body,clientX:100+i*50,clientY:200}));
    ev=new TouchEvent('touchmove',{touches:t,cancelable:true,bubbles:true})}
  else if(type==='wheel')ev=new WheelEvent('wheel',{deltaY:-100,ctrlKey:ctrl,cancelable:true,bubbles:true});
  else ev=new Event(type,{cancelable:true,bubbles:true});
  document.querySelector('#main').dispatchEvent(ev);return ev.defaultPrevented})"""

with sync_playwright() as p:
    b = p.chromium.launch()
    # 1. Слои защиты
    for L in ['ru', 'uk', 'en']:
        pg = page(b, L)
        vp = pg.evaluate("document.querySelector('meta[name=viewport]').content")
        check(f'{L}: viewport maximum-scale=1,user-scalable=no,viewport-fit kept', all(x in vp for x in ['width=device-width', 'initial-scale=1', 'maximum-scale=1', 'user-scalable=no', 'viewport-fit=cover']))
        check(f'{L}: html has class nozoom', pg.evaluate("document.documentElement.classList.contains('nozoom')"))
        for sel in ['html', 'body', '#main', '#bar button', 'header button', '#main .tile']:
            check(f'{L}: touch-action {sel} = pan-x pan-y', pg.evaluate(TA + f"({json.dumps(sel)})") == 'pan-x pan-y')
        pg.click('#abcBtn') if pg.locator('#abcBtn').is_visible() else None; pg.wait_for_timeout(200)
        for sel in ['.kb button', '.abcsay']:
            check(f'{L}: touch-action {sel} (Азбука) = pan-x pan-y', pg.evaluate(TA + f"({json.dumps(sel)})") == 'pan-x pan-y')
        check(f'{L}: touchmove with 2 fingers is cancelled', pg.evaluate(CANCEL, ['touchmove', 2, False]))
        check(f'{L}: touchmove with 1 finger is not cancelled', not pg.evaluate(CANCEL, ['touchmove', 1, False]))
        check(f'{L}: gesturestart cancelled', pg.evaluate(CANCEL, ['gesturestart', 0, False]))
        check(f'{L}: gesturechange cancelled', pg.evaluate(CANCEL, ['gesturechange', 0, False]))
        check(f'{L}: Ctrl+wheel cancelled', pg.evaluate(CANCEL, ['wheel', 0, True]))
        check(f'{L}: plain wheel not cancelled', not pg.evaluate(CANCEL, ['wheel', 0, False]))
        pg.context.close()
    # 2. Настоящий щипок (CDP) — на разных экранах и размерах
    for (W, H) in [(360, 640), (277, 492)]:
        for scr in ['home', 'abc', 'hear', 'help', 'tiles']:
            pg = page(b, 'uk', W=W, H=H)
            if scr == 'abc': pg.click('#abcBtn'); pg.wait_for_timeout(200)
            if scr == 'hear': pg.click('#micBtn'); pg.wait_for_timeout(200)
            if scr == 'help': pg.click('#helpBtn'); pg.wait_for_timeout(200)
            if scr == 'tiles': pg.locator('#main .tile').first.click(); pg.wait_for_timeout(250)
            sc = pinch(pg, W / 2, H / 2)
            check(f'{W}x{H} {scr}: real pinch keeps scale 1 (got {sc:.2f})', abs(sc - 1) < 0.01)
            pg.context.close()
    # «Принудительное масштабирование»: viewport без ограничения — жест всё равно отменяется
    for scr in ['home', 'abc']:
        pg = page(b, 'ru', html=no_vp(SRC_HTML))
        check(f'forced-zoom copy ({scr}): viewport really unrestricted', 'user-scalable' not in pg.evaluate("document.querySelector('meta[name=viewport]').content"))
        if scr == 'abc': pg.click('#abcBtn'); pg.wait_for_timeout(200)
        sc = pinch(pg, 180, 330)
        check(f'forced-zoom copy ({scr}): pinch keeps scale 1 (got {sc:.2f})', abs(sc - 1) < 0.01)
        pg.context.close()
    # Контроль: без всех трёх защит щипок увеличивает (иначе тест ничего не проверяет)
    pg = page(b, 'ru', html=no_all(SRC_HTML))
    check('control copy: no nozoom class, no protection', not pg.evaluate("document.documentElement.classList.contains('nozoom')") and pg.evaluate(TA + "('#main')") == 'auto')
    sc = pinch(pg, 180, 330)
    check(f'control copy without protection DOES zoom (got {sc:.2f})', sc > 1.2)
    pg.context.close()
    # 3. Одним пальцем — прокрутка и перетаскивание работают
    pg = page(b, 'ru')
    pg.click('#helpBtn'); pg.wait_for_timeout(150)
    pg.evaluate("document.querySelectorAll('#help details').forEach(d=>d.open=true)")
    hb = pg.locator('#help').bounding_box()
    t0 = pg.evaluate("document.querySelector('#help').scrollTop")
    swipe(pg, hb['x'] + hb['width'] / 2, hb['y'] + hb['height'] * .8, hb['y'] + hb['height'] * .2)
    check('one-finger swipe scrolls the full help', pg.evaluate("document.querySelector('#help').scrollTop") > t0 + 50)
    check('scale still 1 after one-finger swipe', abs(pg.evaluate('visualViewport.scale') - 1) < 0.01)
    pg.context.close()
    pg = page(b, 'ru', H=480)
    mb = pg.locator('#main').bounding_box()
    can = pg.evaluate("(()=>{const m=document.querySelector('#main');return m.scrollHeight>m.clientHeight+20})()")
    swipe(pg, mb['x'] + mb['width'] / 2, mb['y'] + mb['height'] * .8, mb['y'] + mb['height'] * .2)
    check('one-finger swipe scrolls #main', (not can) or pg.evaluate("document.querySelector('#main').scrollTop") > 20)
    pg.context.close()
    # Тап одним пальцем по плитке и кнопке — работает
    pg = page(b, 'ru')
    pg.locator('#main .tile').first.tap(); pg.wait_for_timeout(300)
    check('tap on a tile still works', pg.evaluate("!!document.querySelector('#ov:not([hidden]), #main .tile')"))
    pg.tap('#abcBtn'); pg.wait_for_timeout(250)
    check('tap opens Азбука', pg.evaluate("document.body.classList.contains('in-abc')"))
    pg.context.close()
    # Перетаскивание слова в рамке 🎤 одним пальцем (свой touchmove с preventDefault) — работает, масштаб 1
    for L, W in [('uk', 360), ('ru', 277)]:
        pg = page(b, L, W=W)
        pg.evaluate("hearTab='sug';settings.hearTab='sug';hearBuild=['я','хочу','пити'];hearOpen=true;openHear()"); pg.wait_for_timeout(300)
        ch = pg.locator('.hbuild .hchips .chip')
        pg.evaluate("document.querySelector('.hbuild').scrollIntoView({block:'center'})"); pg.wait_for_timeout(200)
        check(f'{L} {W}: frame words on screen before drag', ch.nth(2).bounding_box()['y'] + 48 < pg.viewport_size['height'])
        a0, a2 = ch.nth(0).bounding_box(), ch.nth(2).bounding_box()
        x0, y0 = a0['x'] + a0['width'] / 2, a0['y'] + a0['height'] / 2
        x1, y1 = a2['x'] + a2['width'] - 4, a2['y'] + a2['height'] / 2
        c = pg.context.new_cdp_session(pg)
        c.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': x0, 'y': y0, 'id': 1}]}); pg.wait_for_timeout(650)
        for i in range(1, 13):
            c.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': [{'x': x0 + (x1 - x0) * i / 12, 'y': y0 + (y1 - y0) * i / 12, 'id': 1}]}); pg.wait_for_timeout(25)
        c.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []}); pg.wait_for_timeout(400)
        order = pg.evaluate("hearBuild.join(' ')")
        check(f'{L} {W}: one-finger drag in 🎤 frame reorders words ({order})', order != 'я хочу пити' and sorted(order.split()) == sorted(['я', 'хочу', 'пити']))
        check(f'{L} {W}: scale 1 after drag', abs(pg.evaluate('visualViewport.scale') - 1) < 0.01)
        before = pg.evaluate("JSON.stringify([hearBuild,hearSlot])")
        pg.evaluate("document.querySelector('.hbuild').scrollIntoView({block:'center'})"); pg.wait_for_timeout(200)
        pg.locator('.hbuild .hchips .chip').nth(1).tap(); pg.wait_for_timeout(300)
        check(f'{L} {W}: short tap on a frame word still acts (opens/removes)', pg.evaluate("JSON.stringify([hearBuild,hearSlot])") != before)
        pg.context.close()
    check('no script errors', not errors)
    if errors: print('\n'.join(errors[:5]))
    b.close()
ok = sum(1 for _, r in results if r)
print(f'\n{ok} / {len(results)} passed')
sys.exit(0 if ok == len(results) else 1)
