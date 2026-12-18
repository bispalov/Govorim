# v82: запрет масштабирования (viewport, touch-action) и распознавание без окончательного результата
# (только промежуточный, nomatch с вариантами и без, пустой end, ошибки) на обеих вкладках 🎤.
import json
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from playwright.sync_api import sync_playwright
results, errors = [], []
def check(name, ok):
    results.append((name, bool(ok))); print(('PASS ' if ok else 'FAIL ') + name)
allseen = json.dumps({'home': 1, 'tiles': 1, 'hear': 1, 'show': 1, 'abc': 1})
# FakeSR: window.__plan задаёт, что пришлёт распознавание: {final}, {interim}, {nomatch}, {nomatchEmpty}, {nothing}, {error}
FAKE = """
window.__plan={nothing:1};
const mk=(t,fin)=>{const a=[{transcript:t,confidence:.4}];a.isFinal=fin;return a};
class FakeSR{constructor(){window.__rec=this}
  start(){setTimeout(()=>{this.onstart&&this.onstart();const p=window.__plan;setTimeout(()=>{
    if(p.final)this.onresult&&this.onresult({results:[mk(p.final,true)]});
    if(p.interim)this.onresult&&this.onresult({results:[mk(p.interim,false)]});
    if(p.nomatch)this.onnomatch&&this.onnomatch({results:[mk(p.nomatch,false)]});
    if(p.nomatchEmpty)this.onnomatch&&this.onnomatch({results:[]});
    if(p.error)this.onerror&&this.onerror({error:p.error});
    this.onend&&this.onend()},20)},5)}
  stop(){} abort(){}}
window.SpeechRecognition=FakeSR;window.webkitSpeechRecognition=FakeSR;
"""
def page(b, L='ru', extra=None, W=360, H=640):
    ctx = b.new_context(service_workers='block', viewport={'width': W, 'height': H}, has_touch=True)
    local_only(ctx)
    pg = ctx.new_page(); pg.on('pageerror', lambda e: errors.append(str(e)))
    s = {'level': 'L3', 'theme': 'dark'}; s.update(extra or {})
    pg.add_init_script(FAKE + "if(!sessionStorage.__i){" + f"localStorage.setItem('aac.lang','{L}');localStorage.setItem('aac.tour.seen',{json.dumps(allseen)});localStorage.setItem('aac.settings',{json.dumps(json.dumps(s))});" + "}sessionStorage.__i=1;")
    pg.goto(URL); pg.wait_for_timeout(350); return pg
def say(pg, btn, plan):
    pg.evaluate(f"window.__plan={json.dumps(plan, ensure_ascii=False)}"); pg.click(btn); pg.wait_for_timeout(250)
MSG = {'ru': 'Не удалось разобрать сказанное', 'uk': 'Не вдалося розібрати сказане', 'en': 'could not be made out'}

with sync_playwright() as p:
    b = p.chromium.launch()
    # 1. Масштабирование
    pg = page(b)
    vp = pg.evaluate("document.querySelector('meta[name=viewport]').content")
    check('viewport: maximum-scale=1, user-scalable=no, rest kept', all(x in vp for x in ['width=device-width', 'initial-scale=1', 'maximum-scale=1', 'user-scalable=no', 'viewport-fit=cover']))
    check('html touch-action: pan-x pan-y', pg.evaluate("getComputedStyle(document.documentElement).touchAction") == 'pan-x pan-y')
    pg.click('#helpBtn'); pg.wait_for_timeout(100)
    pg.evaluate("document.querySelectorAll('#help details').forEach(d=>d.open=true)")
    sc = pg.evaluate("(()=>{const h=document.querySelector('#help');h.scrollTop=0;h.scrollTop=800;return h.scrollTop})()")
    check('long screen (full help) still scrolls', sc > 100)
    pg.evaluate("document.querySelector('#help').style.display='none'")
    bb = pg.locator('#main').bounding_box()
    pg.evaluate("document.querySelector('#main').scrollTop=0")
    pg.mouse.move(bb['x'] + bb['width'] / 2, bb['y'] + bb['height'] / 2); pg.mouse.wheel(0, 400); pg.wait_for_timeout(200)
    check('main screen scrolls with the wheel', pg.evaluate("document.querySelector('#main').scrollTop") > 0 or pg.evaluate("document.querySelector('#main').scrollHeight<=document.querySelector('#main').clientHeight"))
    pg.context.close()
    # 2. «Говорю я» и «Говорит собеседник» — все случаи
    for L in ['ru', 'uk', 'en']:
        for simple in [False, True]:
            tag = f'{L} {"simple" if simple else "full"}'
            pg = page(b, L, {'hearSimple': simple})
            pg.click('#micBtn'); pg.wait_for_timeout(100)
            w = {'ru': 'сто', 'uk': 'сто', 'en': 'tea'}[L]
            say(pg, '#micGo', {'final': w})
            check(f'{tag} I speak: final result used', pg.evaluate("hearTxt") == w or w in pg.evaluate("hearBuild.join(' ')"))
            pg.evaluate("clearHear&&clearHear();hearTxt='';hearBuild=[];render()") if pg.evaluate("typeof clearHear==='function'") else pg.evaluate("hearTxt='';hearBuild=[];render()")
            say(pg, '#micGo', {'interim': w})
            got = pg.evaluate("hearTxt") == w or w in pg.evaluate("hearBuild.join(' ')")
            check(f'{tag} I speak: only interim — used', got and MSG[L] not in pg.inner_text('#main'))
            pg.evaluate("hearTxt='';hearBuild=[];render()")
            say(pg, '#micGo', {'nomatch': w})
            check(f'{tag} I speak: nomatch with a variant — used', pg.evaluate("hearTxt") == w or w in pg.evaluate("hearBuild.join(' ')"))
            pg.evaluate("hearTxt='';hearBuild=[];render()")
            say(pg, '#micGo', {'nomatchEmpty': 1})
            check(f'{tag} I speak: empty nomatch — clear message', MSG[L] in pg.inner_text('#main'))
            pg.evaluate("hearTxt='';render()")
            say(pg, '#micGo', {'nothing': 1})
            check(f'{tag} I speak: empty end — clear message, mic button back', MSG[L] in pg.inner_text('#main') and pg.evaluate("!rec") and 'rec' not in pg.get_attribute('#micGo', 'class'))
            pg.evaluate("hearTxt='';render()")
            say(pg, '#micGo', {'error': 'no-speech'})
            t = pg.inner_text('#main')
            check(f'{tag} I speak: no-speech error keeps its own message', MSG[L] not in t and pg.evaluate("u('m_nosp')") in t)
            pg.evaluate("hearTxt='';render()")
            say(pg, '#micGo', {'error': 'network'})
            check(f'{tag} I speak: network error not overwritten', pg.evaluate("u('m_net')") in pg.inner_text('#main') and MSG[L] not in pg.inner_text('#main'))
            if not simple:
                pg.evaluate("hearTab='show';settings.hearTab='show';render()"); pg.wait_for_timeout(100)
                ph = {'ru': 'Добрый день', 'uk': 'Добрий день', 'en': 'Good morning'}[L]
                for plan, name in [({'final': ph}, 'final'), ({'interim': ph}, 'only interim'), ({'nomatch': ph}, 'nomatch with a variant')]:
                    pg.evaluate("showText='';renderShow()")
                    say(pg, '#showMic', plan)
                    check(f'{L} other person: {name} — shown', pg.evaluate("showText") == ph)
                for plan, name in [({'nomatchEmpty': 1}, 'empty nomatch'), ({'nothing': 1}, 'empty end')]:
                    pg.evaluate("showText='';renderShow()")
                    say(pg, '#showMic', plan)
                    check(f'{L} other person: {name} — clear message', MSG[L] in pg.inner_text('#showSt') and pg.evaluate("!rec2"))
                pg.evaluate("showText='';renderShow()"); say(pg, '#showMic', {'error': 'not-allowed'})
                check(f'{L} other person: mic error not overwritten', pg.inner_text('#showSt') == pg.evaluate("u('m_nomic')"))
            pg.context.close()
    check('no script errors', not errors)
    b.close()
for n, r in results:
    if not r: print('FAIL', n)
print(errors[:3]); print(sum(r for _, r in results), '/', len(results), 'passed')
