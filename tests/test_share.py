#!/usr/bin/env python3
"""今天穿什麼？：分享成績鈕測試（Playwright + Chromium；這個遊戲沒接遊玩紀錄，所以不測 ref 記錄）
用法：python3 tests/test_share.py"""
import sys, json
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
URL = (ROOT / 'index.html').as_uri()
SHARE_URL = 'https://wangchiapin.github.io/climaytiempo/?ref=share'
FAKE_SPEECH = "(()=>{window.__spoken=[];const v=[{lang:'zh-TW',name:'Fake',default:true}];Object.defineProperty(window,'speechSynthesis',{value:{getVoices:()=>v,speak:u=>window.__spoken.push(u.text),cancel(){},addEventListener(){},speaking:false},configurable:true});window.SpeechSynthesisUtterance=function(t){this.text=t};})();"
fails = []
def check(c, m):
    print(('PASS ' if c else 'FAIL ') + m)
    if not c: fails.append(m)

def stubs(share='ok', clip='ok', settings=None):
    s = "window.__shared=[];window.__copied=[];"
    if settings: s += "try{localStorage.setItem('hanziGames.settings',%s)}catch(e){}" % json.dumps(json.dumps(settings))
    if share == 'none': s += "try{Object.defineProperty(navigator,'share',{value:undefined,configurable:true});}catch(e){}"
    else:
        body = "window.__shared.push(d);"
        if share == 'abort': body += "const e=new Error('x');e.name='AbortError';throw e;"
        if share == 'hang': body += "await new Promise(r=>setTimeout(r,600));"
        s += "navigator.share=async d=>{%s};" % body
    s += "document.execCommand=()=>%s;" % ('false' if clip == 'fail' else 'true')
    s += "try{Object.defineProperty(navigator,'clipboard',{value:{writeText:async t=>{%s}},configurable:true});}catch(e){}" % ("throw new Error('no')" if clip == 'fail' else "window.__copied.push(t)")
    return s

base = {'v': 1, 'script': 'trad', 'lang': 'es', 'phon': 'pinyin', 'rate': 'normal'}
errors = []
with sync_playwright() as p:
    b = p.chromium.launch()
    def end_page(share='ok', clip='ok', settings=base, score=70, level=2, name='Ana'):
        ctx = b.new_context(viewport={'width': 390, 'height': 844})
        ctx.route('**/*', lambda r: r.continue_() if r.request.url.startswith('file://') else r.abort())
        ctx.add_init_script(FAKE_SPEECH); ctx.add_init_script(stubs(share, clip, settings))
        pg = ctx.new_page()
        pg.on('pageerror', lambda e: errors.append(str(e)[:150]))
        pg.goto(URL); pg.wait_for_selector('#bStart')
        pg.evaluate("([s,l,n])=>{G.score=s;G.level=l;G.name=n;endGame()}", [score, level, name])
        pg.wait_for_timeout(200)
        return pg
    shared = lambda pg: pg.evaluate('window.__shared')
    has = lambda pg: pg.query_selector('#bShare') is not None
    txt = lambda pg, sel: ' '.join(pg.inner_text(sel).split())

    print('結算畫面的分享鈕')
    pg = end_page()
    check(has(pg), '有分數：顯示分享鈕')
    check('分享成績' in txt(pg, '#bShare') and 'Compartir resultado' in txt(pg, '#bShare'), '中文＋西文小字：' + txt(pg, '#bShare'))
    pos = pg.evaluate("(()=>{const a=document.getElementById('bShare').getBoundingClientRect(),b=document.getElementById('bAgain').getBoundingClientRect();return [a.bottom<=b.top+1,Math.abs(a.width-b.width)<2]})()")
    check(pos[0] and pos[1], '分享鈕在「再玩一次」的正上方、同寬 %s' % pos)
    st = pg.evaluate("(()=>{const c=getComputedStyle(document.getElementById('bShare'));return [c.backgroundColor,parseFloat(c.borderTopWidth)]})()")
    check(st[1] >= 1.5 and st[0] == 'rgb(255, 255, 255)', '空心外框樣式 %s' % st)
    pg.click('#bShare'); pg.wait_for_timeout(200)
    s = shared(pg)
    check(len(s) == 1, '呼叫系統分享選單一次')
    check(s and s[0]['url'] == SHARE_URL, '連結＝公開頁＋?ref=share：%s' % (s and s[0]['url']))
    check(s and s[0]['text'].startswith('Ana consiguió 140 puntos en el nivel 2') and '¿Qué me pongo hoy?' in s[0]['text'], '西文句子（70 分 × 第 2 關＝140）：%s' % (s and s[0]['text']))

    print('語言／字體／暱稱')
    pg = end_page(name='')
    pg.click('#bShare'); pg.wait_for_timeout(200); s = shared(pg)
    check(s and s[0]['text'].startswith('¡Conseguí 140 puntos'), '西文沒暱稱：%s' % (s and s[0]['text']))
    pg = end_page(settings=dict(base, lang='en'))
    check('Share result' in txt(pg, '#bShare'), '英文介面：Share result')
    pg.click('#bShare'); pg.wait_for_timeout(200); s = shared(pg)
    check(s and s[0]['text'].startswith('Ana scored 140 points on level 2'), '英文句子：%s' % (s and s[0]['text']))
    pg = end_page(settings=dict(base, lang='zh'), name='')
    check(txt(pg, '#bShare') == '分享成績', '繁體純中文：分享成績：' + txt(pg, '#bShare'))
    pg.click('#bShare'); pg.wait_for_timeout(200); s = shared(pg)
    check(s and s[0]['text'] == '我在「今天穿什麼？」第 2 關拿了 140 分！你也來試試', '繁體句子，沒暱稱用「我」：%s' % (s and s[0]['text']))
    pg = end_page(settings=dict(base, lang='zh', script='simp'), name='小明')
    check(txt(pg, '#bShare') == '分享成绩', '简体：分享成绩：' + txt(pg, '#bShare'))
    pg.click('#bShare'); pg.wait_for_timeout(200); s = shared(pg)
    check(s and s[0]['text'] == '小明在「今天穿什么？」第 2 关拿了 140 分！你也来试试' and s[0]['title'].startswith('今天穿什么？'), '简体句子與標題：%s' % [s and (s[0]['text'], s[0]['title'])])
    pg = end_page(settings=dict(base, lang='es', script='simp'))
    pg.click('#bShare'); pg.wait_for_timeout(200); s = shared(pg)
    check(s and s[0]['title'].startswith('今天穿什么？'), '西文＋简体：標題中文名用简体：%s' % (s and s[0]['title']))

    print('分享選單的各種結果')
    pg = end_page(share='abort'); before = txt(pg, '#bShare')
    pg.click('#bShare'); pg.wait_for_timeout(200)
    check(txt(pg, '#bShare') == before and pg.evaluate('window.__copied') == [], '玩家關掉選單：文字不變、不複製')
    pg = end_page(share='none'); pg.click('#bShare'); pg.wait_for_timeout(250)
    cp = pg.evaluate('window.__copied')
    check(len(cp) == 1 and cp[0].endswith('\n' + SHARE_URL), '不支援分享選單：複製「句子＋連結」')
    check('已複製' in txt(pg, '#bShare'), '按鈕顯示已複製')
    pg.wait_for_timeout(2500)
    check('分享成績' in txt(pg, '#bShare'), '約 2 秒後文字恢復')
    pg = end_page(share='none', clip='fail'); pg.click('#bShare'); pg.wait_for_timeout(250)
    check('複製失敗' in txt(pg, '#bShare'), '連複製也失敗：顯示複製失敗')
    pg = end_page(share='hang')
    pg.evaluate("document.getElementById('bShare').click();document.getElementById('bShare').click()"); pg.wait_for_timeout(900)
    check(len(shared(pg)) == 1, '連點兩下只分享一次')

    print('0 分不顯示')
    pg = end_page(score=0)
    check(not has(pg), '0 分：沒有分享鈕')
    check(pg.query_selector('#bAgain') is not None, '「再玩一次」還在')

    b.close()
check(not errors, '沒有網頁錯誤 %s' % errors)
print('失敗 %d 項' % len(fails) if fails else '全部通過')
sys.exit(1 if fails else 0)
