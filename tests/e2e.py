"""실제로 쓰는 상황을 휴대폰처럼 따라 해 보는 시험 25가지

준비   pip install playwright && playwright install chromium
실행   python3 tests/e2e.py             전체
       python3 tests/e2e.py 4 17        4번과 17번만
       python3 tests/e2e.py --dir 폴더   다른 폴더에 있는 앱을 시험

시험마다 새 브라우저로 시작하고, 내역은 그 안에만 만들어졌다가 사라진다.
"""
import asyncio, csv, datetime, functools, http.server, json, os, random, sys, threading, time
from playwright.async_api import async_playwright

ARGS = sys.argv[1:]
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if '--dir' in ARGS:
    i = ARGS.index('--dir'); ROOT = ARGS[i + 1]; del ARGS[i:i + 2]
NOW = '2026-12-30T13:00:00+09:00'
NET = {'dead': False}          # True면 와이파이는 잡혔는데 응답이 없는 상태


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        if NET['dead']: time.sleep(20); return
        try: super().do_GET()
        except (BrokenPipeError, ConnectionResetError): pass


class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True
    def handle_error(self, *a): pass


server = Server(('127.0.0.1', 0), functools.partial(Handler, directory=ROOT))
threading.Thread(target=server.serve_forever, daemon=True).start()
URL = f'http://localhost:{server.server_port}/'
TESTS = []


def test(title):
    def add(f): TESTS.append((title, f)); return f
    return add


def same(real, want, what=''):
    assert real == want, f'{what + ": " if what else ""}{want!r}이어야 하는데 {real!r}'


class Phone:
    """터치만 쓰는 휴대폰 한 대. 사람 손 속도로 누른다."""
    def __init__(s, browser): s.browser, s.errors = browser, []

    async def on(s, size=(360, 740), zone='Asia/Seoul', now=NOW, data=None):
        s.now = now
        s.ctx = await s.browser.new_context(viewport={'width': size[0], 'height': size[1]}, has_touch=True, is_mobile=True,
                                            device_scale_factor=2, locale='ko-KR', timezone_id=zone, accept_downloads=True)
        s.p = await s.open()
        if data:
            await s.p.evaluate("d=>{for(const k in d)localStorage.setItem('gagyebu:'+k,JSON.stringify(d[k]))}", data)
            await s.p.reload(); await s.wait(300)
        return s

    async def open(s):
        p = await s.ctx.new_page(); p.set_default_timeout(5000); p.on('pageerror', lambda e: s.errors.append(str(e)))
        await p.clock.install(time=s.now); await p.goto(URL); await p.wait_for_timeout(300); return p

    async def wait(s, ms=200): await s.p.wait_for_timeout(ms)
    async def tap(s, sel, n=0): await s.p.locator(sel).nth(n).tap()
    async def text(s, sel, n=0): return (await s.p.locator(sel).nth(n).inner_text()).strip()
    async def texts(s, sel): return [x.strip() for x in await s.p.locator(sel).all_inner_texts()]
    async def count(s, sel): return await s.p.locator(sel).count()
    async def title(s): return await s.text('header h1')
    async def visible(s, sel): return await s.p.locator(sel).first.is_visible()

    async def center(s, sel, n=0):
        b = await s.p.locator(sel).nth(n).bounding_box(); return b['x'] + b['width'] / 2, b['y'] + b['height'] / 2

    async def double(s, sel, n=0):
        """같은 자리를 0.12초 간격으로 두 번 누른다."""
        x, y = await s.center(sel, n); await s.p.touchscreen.tap(x, y); await s.wait(120); await s.p.touchscreen.tap(x, y); await s.wait(500)

    async def touch(s, kind, points):
        s.cdp = getattr(s, 'cdp', None) or await s.ctx.new_cdp_session(s.p)
        await s.cdp.send('Input.dispatchTouchEvent', {'type': kind, 'touchPoints': [{'x': x, 'y': y, 'id': i} for i, x, y in points]})

    async def swipe(s, x, y0, y1): await s.drag(x, y0, x, y1)
    async def drag(s, x0, y0, x1, y1, up=True):
        """손가락을 대고 움직인다. up=False면 떼지 않는다."""
        await s.touch('touchStart', [(9, x0, y0)])
        for i in range(1, 9): await s.touch('touchMove', [(9, x0 + (x1 - x0) * i / 8, y0 + (y1 - y0) * i / 8)]); await s.wait(16)
        if up: await s.touch('touchEnd', []); await s.wait(500)

    async def keys(s, digits):
        for k in digits: await s.tap(f'.keys [data-k="{k}"]')

    async def memo(s, m): await s.p.fill('#memo', m); await s.p.evaluate('document.activeElement.blur()'); await s.wait(250)
    async def day(s, d):
        """날짜 창을 열고 그 달까지 넘긴다. 누를 칸을 돌려준다."""
        await s.tap('#dt'); await s.wait(100); want = int(d[:4]) * 12 + int(d[5:7])
        while (gap := want - (lambda t: int(t[0][:-1]) * 12 + int(t[1][:-1]))((await s.text('dialog .step b')).split())): await s.tap(f'[data-a=dm][data-n="{1 if gap > 0 else -1}"]')
        return f'.cal.pk [data-d="{d}"]'
    async def date(s, d): await s.tap(await s.day(d)); await s.wait(450)
    async def save(s): await s.tap('#okk'); await s.wait(480)
    async def tab(s, v): await s.tap(f'nav [data-v={v}]'); await s.wait()
    async def back(s): await s.p.go_back(); await s.wait(350)

    async def add(s, amount, memo='', cat='', income=False, date=''):
        await s.tap('.plus'); await s.wait(100)
        if income: await s.tap('[data-a=ftype][data-v=i]')
        if cat: await s.tap(f'.cats button:text-is("{cat}")')
        await s.keys(amount)
        if memo: await s.memo(memo)
        if date: await s.date(date)
        await s.save()

    async def new_cat(s, name, icon='dots'):
        await s.tap('.cats .new, .cats [data-a=cat]:has-text("추가")'); await s.p.fill('#s1', name); await s.tap(f'[data-i={icon}]')

    async def form(s):
        return dict(zip(('금액', '메모', '분류', '날짜'), (await s.text('#amt'), await s.p.input_value('#memo'), await s.text('.cats [aria-pressed=true]'), await s.text('#dt'))))

    async def items(s):
        return await s.p.evaluate("Object.keys(localStorage).filter(k=>k.startsWith('gagyebu:months/')).flatMap(k=>Object.values(JSON.parse(localStorage[k]).items))")

    async def cats(s): return (await s.p.evaluate("JSON.parse(localStorage['gagyebu:app/config']||'{\"cats\":[]}')"))['cats']

    async def file(s, action):
        async with s.p.expect_download() as d: await s.tap(f'[data-a={action}]')
        return open(await (await d.value).path(), 'rb').read()

    async def restore(s, raw):
        await s.p.set_input_files('#restore', {'name': '백업.json', 'mimeType': 'application/json', 'buffer': raw}); await s.tap('dialog .cta')
        await s.p.wait_for_function("document.querySelector('#toast').textContent.includes('불러왔어요')", timeout=60000)

    async def leave(s):
        """다른 앱으로 넘어간다. 휴대폰은 이때부터 언제든 앱을 끌 수 있다."""
        await s.p.evaluate("Object.defineProperty(document,'hidden',{value:true,configurable:true});document.dispatchEvent(new Event('visibilitychange'))")


CATS = [dict(zip(('id', 't', 'n', 'i'), x)) for x in [
    ('e0', 'e', '지출', 'wallet'), ('e1', 'e', '인건비', 'people'), ('e2', 'e', '월세·공과금', 'home'), ('e3', 'e', '비품', 'box'), ('e4', 'e', '식비', 'food'),
    ('e5', 'e', '교통', 'bus'), ('e6', 'e', '쇼핑', 'bag'), ('e7', 'e', '기타', 'dots'), ('i0', 'i', '수입', 'coin'), ('i3', 'i', '기타', 'dots')]]


def config(**k): return {'app/config': {'cats': CATS, 'accts': [], 'budgets': {}, 'carry': False, **k}}


def records(*rows):
    """(날짜, 금액, 분류, 메모) 목록을 저장 형식으로 바꾼다. 뒤에 적은 것이 최근 내역이다."""
    out = {}
    for n, (d, a, c, m) in enumerate(rows, 1):
        out.setdefault('months/' + d[:7], {'items': {}})['items'][f'r{n}'] = {'id': f'r{n}', 't': 'i' if c[0] == 'i' else 'e', 'a': a, 'c': c, 'n': m, 'd': d, 'acc': None, 'to': None, 'at': n, 'at0': n}
    return out


# 글자가 화면이나 창 밖으로 나가는지, 서로 겹치는지 찾는다. 일부러 줄임표(…)로 자르거나 옆으로 미는 곳은 뺀다
LOOK = '''()=>{const V=innerWidth,out=[],box=[],root=document.querySelector('dialog[open]')||document.body,w=document.createTreeWalker(root,NodeFilter.SHOW_TEXT);
while(w.nextNode()){const n=w.currentNode,e=n.parentElement,name=n.data.trim().slice(0,20);if(!name||!e.checkVisibility()||e.closest('script,style,#toast,.sug,.hs'))continue;
  let cut=null;for(let p=e;p&&p!==document.body;p=p.parentElement)if(getComputedStyle(p).overflowX!=='visible'&&!p.matches('.scr,dialog,#view')){cut=p.getBoundingClientRect();break}
  const r=document.createRange();r.selectNodeContents(n);for(const q of r.getClientRects()){const a=cut?Math.max(q.left,cut.left):q.left,b=cut?Math.min(q.right,cut.right):q.right;if(b-a<1)continue;
    if(a<-1||b>V+1)out.push('화면 밖: '+name);if(root!==document.body&&b>root.getBoundingClientRect().right-8)out.push('창 밖: '+name);
    const s=e.closest('.scr')?.getBoundingClientRect();if(!s||(q.bottom>s.top&&q.top<s.bottom))box.push([a,q.top,b,q.bottom,name,n])}}
for(let i=0;i<box.length;i++)for(let j=i+1;j<box.length;j++){const a=box[i],b=box[j];if(a[5]!==b[5]&&Math.min(a[2],b[2])-Math.max(a[0],b[0])>1&&Math.min(a[3],b[3])-Math.max(a[1],b[1])>5)out.push('겹침: '+a[4]+' / '+b[4])}
const c=document.querySelector('.don .ring');if(c){const r=document.createRange();r.selectNodeContents(c.querySelector('div').lastChild);if(r.getBoundingClientRect().width>c.offsetWidth*.6-4)out.push('차트 가운데 글자가 고리에 닿음')}
if(root.scrollWidth>root.clientWidth+1)out.push('가로로 밀림');return out}'''


async def tour(a):
    """모든 화면과 창을 돌며 깨진 글자를 모은다."""
    bad = []
    async def look(where): await a.wait(450); bad.extend(f'[{where}] {x}' for x in await a.p.evaluate(LOOK))
    async def esc(): await a.p.keyboard.press('Escape'); await a.wait(450)
    await look('내역'); await a.tap('.row'); await look('내역 창'); await esc()
    await a.tap('[data-a=calendar]'); await look('캘린더'); await a.back()
    await a.tap('[data-a=search]'); await a.p.fill('#q', '1'); await look('검색'); await a.back()
    await a.tab('chart'); await look('지출 차트'); await a.tap('[data-k=cg][data-v=n]'); await look('메모별 차트'); await a.tap('[data-k=ct][data-v=i]'); await look('수입 차트')
    await a.tab('report'); await look('보고서'); await a.tap('[data-v=stats]'); await look('통계'); await a.back(); await a.tap('[data-v=budget]'); await look('예산'); await a.tap('[data-a=bud]'); await look('예산 창'); await esc()
    await a.tab('me'); await look('관리'); await a.tap('[data-v=cats]'); await look('분류 관리'); await a.tab('home')
    await a.tap('[data-a=month]'); await look('월 창'); await esc(); await a.tap('.plus'); await a.keys('123456789'); await look('추가'); await a.tap('#dt'); await look('날짜 창'); await esc(); await a.tap('[data-a=edit]'); await look('분류 편집'); await a.tap('.cats .new'); await look('분류 창'); await esc()
    return list(dict.fromkeys(bad))


# ───────── 적기 ─────────
@test('영수증 다섯 장을 쉬지 않고 적고, 마지막 저장은 두 번 누른다')
async def _(a):
    await a.on()
    for n in '1234': await a.tap('.plus'); await a.keys(n + '000'); await a.tap('#okk')
    await a.wait(450); await a.tap('.plus'); await a.keys('5000'); await a.double('#okk')
    same(sorted(x['a'] for x in await a.items()), [1000, 2000, 3000, 4000, 5000], '저장된 금액')
    same(await a.title(), '내 가계부', '저장 뒤 화면'); same((await a.text('.row .amt'), await a.text('.sum strong')), ('-5,000', '15,000'))
    await a.back(); assert a.p.url.startswith('about'), '뒤로 가면 앱 밖이어야 하는데 ' + a.p.url


@test('분류 창과 날짜 창의 버튼을 두 번 눌러도 적던 금액은 그대로다')
async def _(a):
    await a.on(); await a.tap('.plus'); await a.keys('12000'); await a.new_cat('카페'); await a.double('dialog .cta'); same(await a.text('#amt'), '12,000', '분류 저장 뒤 금액')
    await a.double(await a.day('2026-12-24')); same(await a.form(), {'금액': '12,000', '메모': '', '분류': '카페', '날짜': '12.24'})
    await a.save(); x, = await a.items(); same((x['a'], x['d'], next(c['n'] for c in await a.cats() if c['id'] == x['c'])), (12000, '2026-12-24', '카페'))


@test('버튼을 두 번 누르는 버릇이 있어도 엉뚱한 화면이 열리지 않는다')
async def _(a):
    await a.on(data=records(*[('2026-12-29', 1000 * (i + 1), 'e4', f'내역 {i}') for i in range(12)])); bad = []
    low = await a.p.evaluate("[...document.querySelectorAll('.row')].findIndex(r=>r.getBoundingClientRect().top>555)")
    await a.double('.row', low); bad += [] if await a.visible('dialog') else ['내역을 두 번 누르면 창이 바로 닫힘']; await a.p.keyboard.press('Escape'); await a.wait(450)
    for sel, want in (('.plus', '추가'), ('[data-a=edit]', '분류 편집'), ('[data-a=done]', '추가'), ('[data-a=cancel]', '내 가계부')):
        if not await a.count(sel): bad.append(f'{want} 화면으로 갈 수 없음'); break
        await a.double(sel); bad += [] if await a.title() == want else [f'{sel}: {want} 대신 {await a.title()}']; await a.wait(300)
    if await a.title() != '내 가계부': await a.tab('home')
    await a.tap('.row', 3); await a.tap('[data-a=rm]'); await a.wait(450); await a.double('#toast button'); bad += [] if not await a.visible('dialog') else ['되돌리기를 두 번 누르면 다른 내역 창이 열림']
    same(bad, []); same(len(await a.items()), 12, '되돌린 뒤 건수')


@test('두 엄지로 겹치게 빨리 쳐도 숫자가 빠지지 않는다')
async def _(a):
    await a.on(); await a.tap('.plus'); await a.wait(450); at = [(i, *await a.center(f'.keys [data-k="{k}"]')) for i, k in enumerate('123456')]
    await a.touch('touchStart', [at[0]])
    for i in range(1, 6): await a.wait(50); await a.touch('touchStart', [at[i - 1], at[i]]); await a.wait(25); await a.touch('touchMove', [at[i]])  # 앞 손가락을 떼기 전에 다음 손가락이 닿는다
    await a.wait(50); await a.touch('touchEnd', []); await a.wait(400); same(await a.text('#amt'), '123,456')
    x, y = await a.center('.keys [data-k="8"]'); await a.swipe(x, y, y - 200); same(await a.text('#amt'), '123,456', '숫자판 위에서 미끄러진 뒤')


@test('은행 앱을 보고 오는 사이 앱이 꺼져도 이어서 적는다')
async def _(a):
    await a.on(); await a.tap('.plus'); await a.tap('.cats button:text-is("식비")'); await a.keys('12500'); await a.memo('장보기'); await a.date('2026-12-24'); mine = await a.form()
    await a.leave(); await a.p.reload(); await a.wait(400); same(await a.title(), '추가', '다시 켜진 화면'); same(await a.form(), mine)
    await a.leave(); await a.p.close(); a.p = await a.open(); a.cdp = None; assert '이어 적기' in await a.text('#toast'), '새로 열었을 때 이어 적을 방법이 없음'  # 최근 앱 목록에서 밀어 끈 경우
    await a.tap('#toast button'); await a.wait(400); same(await a.form(), mine); await a.save(); same([(x['a'], x['n'], x['d'], x['c']) for x in await a.items()], [(12500, '장보기', '2026-12-24', 'e4')])
    await a.leave(); await a.p.reload(); await a.wait(400); same(await a.visible('#toast'), False, '저장한 뒤에도 남은 안내')


@test('은행 앱과 화면을 반씩 나눠 써도 저장까지 누를 수 있다')
async def _(a):
    await a.on(size=(360, 380)); await a.tap('.plus'); await a.tap('.cats button:text-is("교통")'); await a.wait(450)
    for _ in range(3): await a.swipe(180, 300, 90)
    async def press(sel):
        at = await a.p.evaluate("s=>{const e=document.querySelector(s),r=e.getBoundingClientRect(),x=r.left+r.width/2,y=r.top+r.height/2;return [x,y,r.top>=0&&r.bottom<=innerHeight&&e.contains(document.elementFromPoint(x,y))]}", sel)
        assert at[2], f'{sel} 버튼이 화면에 다 나오지 않음'; await a.p.touchscreen.tap(at[0], at[1]); await a.wait(80)
    for k in ('1', '4', '5', '00'): await press(f'.keys [data-k="{k}"]')
    await press('#okk'); await a.wait(400); same([(x['a'], x['c']) for x in await a.items()], [(14500, 'e5')])


@test('메모를 쓰다가 휴대폰 키보드를 내리면 숫자판이 돌아온다')
async def _(a):
    await a.on(); await a.tap('.plus'); await a.keys('5000'); await a.tap('#memo'); await a.p.set_viewport_size({'width': 360, 'height': 430}); await a.p.keyboard.type('점심'); await a.wait()
    y = await a.p.evaluate("(()=>{const r=document.querySelector('#memo').getBoundingClientRect();return r.top>=0&&r.bottom<=innerHeight})()"); assert y, '키보드가 떠 있을 때 메모 칸이 가려짐'
    await a.p.set_viewport_size({'width': 360, 'height': 740}); await a.wait(450); assert await a.visible('.keys'), '숫자판이 안 돌아옴'; await a.keys('00'); same(((await a.form())['금액'], (await a.form())['메모']), ('500,000', '점심'))


@test('새 분류 이름을 치고 키보드의 완료를 눌러도 아이콘을 고를 수 있다')
async def _(a):
    await a.on(); await a.tap('.plus'); await a.keys('4500'); await a.tap('.cats [data-a=cat]:has-text("추가")'); await a.tap('#s1'); await a.p.keyboard.type('카페'); await a.p.keyboard.press('Enter'); await a.wait()
    assert await a.visible('dialog'), '아이콘을 고르기 전에 저장됨'; await a.tap('[data-i=coffee]'); await a.tap('dialog .cta'); await a.wait(450); same([(c['n'], c['i']) for c in await a.cats() if c['n'] == '카페'], [('카페', 'coffee')]); same((await a.form())['분류'], '카페')


# ───────── 보기 ─────────
SHOP = [('2026-11-01', 870000, 'e2', ''), ('2026-12-01', 870000, 'e2', ''), ('2026-12-27', 48900, 'e3', '전기 난로 구매'), ('2026-12-28', 123000, 'e1', '주말 일당'), ('2026-12-29', 1456780, 'i0', '예약 매출'), ('2026-12-29', 3300, 'e3', '복사'), ('2026-12-30', 256700, 'i0', '온라인 판매')]  # 지어낸 예시


@test('폴드를 접은 좁은 화면(280px)에서도 글자가 겹치거나 잘리지 않는다')
async def _(a):
    await a.on(size=(280, 653), data={**records(*SHOP), **config(budgets={'2026-12': {'total': 1400000, 'cats': {'e1': 300000}}})}); same(await tour(a), [])


@test('전세 보증금 같은 억 단위 금액도 모든 화면에서 읽힌다')
async def _(a):
    await a.on(data={**records(('2026-12-28', 320000000, 'e2', '전세 보증금'), ('2026-12-28', 752345000, 'i0', '보증금 돌려받음'), ('2026-12-29', 12345600, 'e3', '가구'), ('2026-12-29', 1250000, 'e4', '장보기')), **config(budgets={'2026-12': {'total': 350000000, 'cats': {'e2': 330000000}}})})
    gap = await a.p.evaluate("(()=>{const a=document.querySelector('.sum p small').getBoundingClientRect(),b=document.querySelector('.sum dl').getBoundingClientRect();return b.top>=a.bottom-4?99:b.left-a.right})()")
    same([] if gap >= 10 else [f'지출과 수입 숫자 사이가 {gap:.0f}px뿐이라 한 숫자처럼 보임'], []); same(await tour(a), [])


@test('긴 링크, 이모지, 따옴표가 든 메모도 화면과 엑셀 파일에서 깨지지 않는다')
async def _(a):
    memos = ['=1+1', '커피, "디카페인" & 빵', '☕🍰 데이트 👩‍❤️‍👨', 'https://www.example.com/shop/order?id=1234567890&from=app_push_message_december', '<3 선물']; await a.on(); bad = []
    for n, m in enumerate(memos, 1): await a.add(f'{n}000', m)
    same(sorted(x['n'] for x in await a.items()), sorted(memos), '저장된 메모')
    for n in range(5): await a.tap('.row', n); await a.wait(450); bad += await a.p.evaluate(LOOK); await a.p.keyboard.press('Escape'); await a.wait(450)
    await a.tab('chart'); await a.tap('[data-k=cg][data-v=n]'); await a.wait(); bad += await a.p.evaluate(LOOK); same(list(dict.fromkeys(bad)), [])
    await a.tap('.crow:has-text("디카페인")'); await a.wait(); same(await a.texts('.row b'), [memos[1]], '메모 순위를 눌렀을 때')
    await a.tab('me'); rows = list(csv.reader((await a.file('csv')).decode('utf-8-sig').splitlines())); same(sorted(r[3] for r in rows[1:]), sorted(["'=1+1"] + memos[1:]), '엑셀 파일의 메모')


# ───────── 찾고 고치기 ─────────
@test('차트에서 분류를 누르면 그 달 그 분류만 나오고, 뒤로 가면 차트로 돌아온다')
async def _(a):
    await a.on(data=records(('2026-11-06', 50000, 'e7', '지난달 것'), ('2026-12-05', 10000, 'e7', '택배비'), ('2026-12-06', 20000, 'e7', ''), ('2026-12-07', 7000, 'i3', '기타 수입'), ('2026-12-08', 9000, 'e4', '기타줄 옆 식당')))
    await a.tab('chart'); await a.tap('.crow:has-text("기타")'); await a.wait(450); same(await a.texts('.row b'), ['기타', '택배비'], '12월 지출의 기타'); assert '30,000' in await a.text('.dh'), await a.text('.dh')
    await a.tap('.row:has-text("택배비")'); await a.tap('dialog .cta'); await a.wait(); await a.keys('<<<5'); await a.keys('00'); await a.save(); assert '30,500' in await a.text('.dh'), '고친 금액이 바로 보이지 않음: ' + await a.text('.dh')
    await a.back(); same(await a.text('nav [aria-current]'), '차트', '뒤로 간 화면'); await a.tap('.crow:has-text("기타")'); await a.wait(450); await a.tap('[data-a=allq]'); await a.wait(); same(await a.count('.row'), 5, '전체 기간에서 찾기')


@test('지난달 내역을 검색해 고쳐도 내역 탭은 이번 달 그대로다')
async def _(a):
    await a.on(data=records(('2026-11-05', 10000, 'e4', '회식'), ('2026-12-06', 20000, 'e4', '회식'), ('2026-12-07', 3000, 'e5', '버스'))); await a.tap('[data-a=search]'); await a.p.keyboard.type('회식'); await a.p.keyboard.press('Enter'); await a.wait()
    same(await a.p.evaluate("document.activeElement.id"), '', '검색 단추를 눌러도 키보드가 안 내려감'); await a.tap('.row', 1); await a.tap('dialog .cta'); await a.wait(); await a.keys('<<<<<15000'); await a.save()
    same((await a.p.input_value('#q'), await a.texts('.row .amt')), ('회식', ['-20,000', '-15,000']), '고친 뒤 검색 결과'); await a.back(); same((await a.text('[data-a=month]')).split()[1], '12월', '내역 탭의 달')


@test('긴 목록 아래쪽 내역을 고치고 돌아오면 보던 자리다')
async def _(a):
    await a.on(data=records(*[('2026-12-%02d' % (1 + i * 29 // 40), 1000 * (i + 1), 'e4', f'내역 {i}') for i in range(40)])); 
    async def pos():  # 민 목록이 완전히 멈춘 뒤의 자리
        was = -1
        while (now := await a.p.evaluate("Math.round(document.querySelector('.scr').scrollTop)")) != was: was = now; await a.wait(150)
        return now
    for _ in range(6): await a.swipe(180, 600, 250)
    top = await pos(); n = await a.p.evaluate("[...document.querySelectorAll('.row')].findIndex(r=>r.getBoundingClientRect().top>300)"); name = await a.text('.row b', n); assert top > 800, top
    await a.tap('.row', n); await a.tap('dialog .cta'); await a.wait(); await a.keys('5'); await a.save(); same((await pos(), await a.text('.row b', n)), (top, name), '고친 뒤')
    await a.tap('.row', n); await a.tap('dialog .cta'); await a.wait(); await a.back(); same(await pos(), top, '고치지 않고 뒤로 온 뒤')
    await a.add('700', '새 내역'); same(await a.text('.row b'), '새 내역'); same(await pos(), 0, '새로 적은 뒤에는 맨 위')


@test('분류가 많아도 고른 분류가 숫자판에 가리지 않는다')
async def _(a):
    many = [{'id': f'c{i}', 't': 'e', 'n': f'분류{i}', 'i': 'dots'} for i in range(18)]; await a.on(data={**config(cats=many + [CATS[8]]), **records(('2026-12-25', 7000, 'c16', '약값'), ('2026-12-26', 7000, 'c9', '약값'))})
    seen = "(()=>{const e=document.querySelector('.cats [aria-pressed=true]'),r=e.getBoundingClientRect(),s=document.querySelector('.scr').getBoundingClientRect();return e.textContent+(r.top>=s.top-1&&r.bottom<=s.bottom+1?' 보임':' 가려짐')})()"
    for n, want in ((0, '분류9'), (1, '분류16')): await a.tap('.row', n); await a.tap('dialog .cta'); await a.wait(); same(await a.p.evaluate(seen), want + ' 보임'); await a.tap('[data-a=cancel]'); await a.wait(450)
    await a.tap('.plus'); await a.new_cat('반려동물', 'heart'); await a.tap('dialog .cta'); await a.wait(450); same(await a.p.evaluate(seen), '반려동물 보임', '새로 만든 분류')


@test('예산 가운데 숫자만 고치고, 달마다 다른 예산을 쓴다')
async def _(a):
    await a.on(); await a.tab('report'); await a.tap('[data-v=budget]'); amount = lambda: a.text('.tot')
    async def month(y, m):
        await a.tap('[data-a=month]'); await a.wait(100)
        while int((await a.text('dialog .step b'))[:4]) < y: await a.tap('[data-a=py][data-n="1"]')
        await a.tap(f'[data-a=pm][data-m="{y}-{m:02d}"]'); await a.wait(450)
    await a.tap('[data-a=bud]'); await a.p.keyboard.type('1200000'); await a.tap('dialog .cta'); await a.wait(450); same(await amount(), '1,200,000')
    await month(2027, 1); same(await amount(), '1,200,000', '1월은 12월 예산을 이어받음'); await a.tap('[data-a=bud]')
    await a.p.evaluate("document.querySelector('#n1').setSelectionRange(3,3)"); await a.p.keyboard.press('Backspace'); await a.p.keyboard.type('5'); same(await a.p.input_value('#n1'), '1,500,000', '2를 5로 고친 금액'); await a.tap('dialog .cta'); await a.wait(450)
    await month(2027, 2); same(await amount(), '1,500,000', '2월'); await a.tap('[data-a=month]'); await a.tap('dialog .cta'); await a.wait(450); same(await amount(), '1,200,000', '12월은 그대로')


# ───────── 지키기 ─────────
@test('백업한 뒤 만든 분류와 내역이 그 백업을 되살려도 남는다')
async def _(a):
    await a.on(); await a.add('5000', '점심', '식비'); await a.tab('me'); old = await a.file('json'); await a.tab('home'); await a.wait(450)
    await a.tap('.plus'); await a.new_cat('카페'); await a.tap('dialog .cta'); await a.wait(450); await a.keys('4500'); await a.save()
    await a.tap('.row:has-text("점심")'); await a.tap('dialog .cta'); await a.wait(); await a.date('2026-11-15'); await a.save()  # 백업에 있던 내역은 날짜를 옮겨 둔다
    for _ in range(2): await a.tab('me'); await a.restore(old); await a.wait(450)
    await a.tab('home'); await a.wait(); await a.tap('[data-a=month]'); await a.tap('dialog .cta'); await a.wait(450); same(sorted(await a.texts('.row b')), ['점심', '카페']); same(sorted((x['d'], x['a']) for x in await a.items()), [('2026-12-30', 4500), ('2026-12-30', 5000)], '두 번 되살린 뒤 내역')
    await a.tap('.plus'); same((await a.texts('.cats button')).count('카페'), 1, '분류 목록의 카페')


@test('저장 공간이 가득 차면 저장된 척하지 않고 적던 내용을 남긴다')
async def _(a):
    await a.on(); await a.add('1000'); await a.p.evaluate("(()=>{let n=1<<20,i=0;while(n)try{localStorage.setItem('other'+i++,'x'.repeat(n))}catch(e){n>>=1}})()")
    await a.tap('.plus'); await a.tap('.cats button:text-is("교통")'); await a.keys('7000'); await a.memo('택시'); mine = await a.form(); await a.save()
    same(len(await a.items()), 1, '실제로 저장된 건수'); same(await a.title(), '추가', '저장되지 않았는데 넘어간 화면'); same(await a.form(), mine); assert '저장하지 못했어요' in await a.text('#toast'), await a.text('#toast')
    await a.p.evaluate("Object.keys(localStorage).filter(k=>k.startsWith('other')).forEach(k=>localStorage.removeItem(k))"); await a.save(); same(sorted(x['a'] for x in await a.items()), [1000, 7000], '공간을 비운 뒤'); same(await a.count('.row'), 2)


@test('앱과 크롬 탭을 함께 켜 두고, 인터넷이 먹통인 곳에서 적어도 모두 남는다')
async def _(a):
    await a.on(); app = a.p; tab = await a.open(); await a.tap('.plus'); await a.tap('.cats button:text-is("식비")'); await a.keys('3000')
    a.p = tab; await a.add('4000', '탭에서'); await a.tap('.plus'); await a.tap('[data-a=edit]'); await a.wait(); await a.tap('.cats [aria-label="식비 지우기"]'); await a.wait()
    a.p = app; await a.wait(); same(((await a.form())['금액'], (await a.form())['분류']), ('3,000', '지출'), '다른 탭에서 분류를 지운 뒤'); await a.save(); same(sorted(await a.texts('.row .amt')), ['-3,000', '-4,000'], '앱에 보이는 내역')
    await a.wait(1200); await app.close(); await tab.close(); NET['dead'] = True; t = time.time(); a.p = await a.ctx.new_page(); await a.p.goto(URL, wait_until='commit', timeout=15000); await a.p.wait_for_selector('.row', timeout=15000); took = time.time() - t; assert took < 6, f'여는 데 {took:.1f}초'
    await a.add('2000', '지하철'); await a.p.reload(wait_until='commit'); await a.p.wait_for_selector('.row', timeout=15000); same(sorted(await a.texts('.row .amt')), ['-2,000', '-3,000', '-4,000'], '다시 열었을 때')


@test('3년 치 6천 건을 새 휴대폰으로 옮기고 해외에서 열어도 그대로다')
async def _(a):
    random.seed(1); day = lambda i: str(datetime.date(2024, 1, 1) + datetime.timedelta(days=i * 1095 // 6000)); rows = [(day(i), random.randrange(1, 90) * 500, random.choice(['e0', 'e1', 'e3', 'e4', 'e5', 'i0']), random.choice(['커피', '점심', '택시', '마트', '']) + (str(i % 97) if i % 3 else '')) for i in range(6000)]
    await a.on(data={**records(*rows), **config(budgets={'2026-12': {'total': 700000, 'cats': {}}}, carry=True)}); slow = []
    async def screens(): return [(await a.tab(v), await a.p.inner_text('.scr' if v != 'home' else '#view'))[1] for v in ('home', 'chart', 'report')]
    await (await a.ctx.new_cdp_session(a.p)).send('Emulation.setCPUThrottlingRate', {'rate': 4})  # 느린 휴대폰
    async def timed(what, limit, job): t = time.time(); await job; t = time.time() - t; slow.extend([f'{what} {t:.1f}초'] if t > limit else [])
    async def reopen(): await a.p.reload(); await a.p.wait_for_selector('.row')
    await timed('열기', 3, reopen()); await a.tap('[data-a=search]'); await timed('검색', 1, a.p.keyboard.type('커피')); await a.back(); before = await screens(); await a.tab('me'); backup = await a.file('json'); await a.ctx.close()
    await a.on(); await (await a.ctx.new_cdp_session(a.p)).send('Emulation.setCPUThrottlingRate', {'rate': 4}); await a.tab('me'); await timed('백업 불러오기', 15, a.restore(backup)); same(slow, [], '느린 동작'); same(len(await a.items()), 6000); same(await screens(), before, '옮긴 뒤 화면')
    keep = await a.p.evaluate("Object.fromEntries(Object.keys(localStorage).filter(k=>k.startsWith('gagyebu:')).map(k=>[k.slice(8),JSON.parse(localStorage[k])]))"); await a.tab('home'); days = await a.texts('.dh b'); total = await a.text('.sum strong'); await a.ctx.close()
    await a.on(zone='America/New_York', data=keep); same((await a.texts('.dh b'), await a.text('.sum strong')), (days, total), '뉴욕에서 본 날짜와 합계'); await a.add('700', '뉴욕'); x = next(x for x in await a.items() if x['n'] == '뉴욕'); same(x['d'], '2026-12-29', '뉴욕의 오늘')


# ───────── 손동작 ─────────
@test('옆으로 밀면 앞뒤 달로 넘어가고, 목록을 비스듬히 밀 때는 넘어가지 않는다')
async def _(a):
    await a.on(data=records(*[('2026-11-%02d' % (i + 1), 1000, 'e4', f'지난달 {i}') for i in range(12)], *[('2026-12-%02d' % (i + 1), 2000, 'e4', f'이번 달 {i}') for i in range(12)])); month = lambda: a.text('[data-a=month]')
    await a.drag(210, 560, 150, 260); same(await month(), '2026년 12월', '비스듬히 민 뒤'); await a.drag(90, 400, 290, 410); same((await month(), await a.text('.row b')), ('2026년 11월', '지난달 11')); same(await a.p.evaluate("document.querySelector('.scr').scrollTop"), 0, '넘긴 달은 맨 위부터')
    await a.drag(290, 400, 90, 390); same(await month(), '2026년 12월'); same(await a.visible('dialog'), False, '미는 동안 열린 내역 창'); await a.tab('chart'); await a.tap('[data-k=cp][data-v=y]'); await a.drag(90, 400, 290, 400); same(await month(), '2025년', '연간 차트는 해를 넘김')
    await a.tab('me'); await a.drag(90, 400, 290, 400); same(await a.title(), '관리')


@test('일별 막대를 손가락으로 훑으면 그날 금액을 읽어 주고 달은 넘어가지 않는다')
async def _(a):
    await a.on(data=records(('2026-12-01', 50000, 'e4', ''), ('2026-12-20', 30000, 'e4', ''), ('2026-12-30', 700, 'e4', ''))); await a.tab('chart'); await a.p.locator('.tick').scroll_into_view_if_needed(); await a.wait(); same(await a.text('#bt'), '가장 큰 날은 1일, 50,000원')
    b = await a.p.locator('.bars').bounding_box(); x = lambda d: b['x'] + b['width'] * (d - .5) / 31; y = b['y'] + 60; await a.drag(x(2), y, x(20), y, up=False); same(await a.text('#bt'), '20일, 30,000원', '20일에서 멈췄을 때'); await a.touch('touchEnd', []); await a.wait(400); same(await a.text('[data-a=month]'), '2026년 12월')


@test('창은 손잡이를 잡아 내리면 닫히고, 창 안의 빈 곳을 눌러서는 닫히지 않는다')
async def _(a):
    await a.on(data=records(('2026-12-01', 50000, 'e4', '점심'))); open_ = lambda: a.visible('dialog'); await a.tap('.row'); await a.wait(450); x, y = await a.center('.grab')
    await a.drag(x, y, x, y + 40); same(await open_(), True, '조금 내렸다 놓았을 때'); h = await a.p.evaluate('innerHeight'); await a.p.touchscreen.tap(8, h - 12); await a.wait(450); same(await open_(), True, '창 안쪽 가장자리를 눌렀을 때')
    x, y = await a.center('.grab'); await a.drag(x, y, x, y + 160); same(await open_(), False, '끝까지 내렸을 때'); await a.tap('.row'); await a.wait(450); await a.p.touchscreen.tap(180, 60); await a.wait(450); same(await open_(), False, '창 바깥을 눌렀을 때')


@test('캘린더에서 날을 고르고 +를 누르면 그 날짜로 적힌다')
async def _(a):
    await a.on(); await a.tap('[data-a=calendar]'); await a.tap('[data-a=day][data-d="2026-12-10"]'); await a.tap('.plus'); await a.wait(); same((await a.form())['날짜'], '12.10'); await a.keys('8000'); await a.save(); same((await a.title(), await a.text('.cal .on span'), await a.text('.row .amt')), ('캘린더', '10', '-8,000'))
    await a.tap('.plus'); await a.wait(); await a.keys('500'); await a.tap('#dt'); await a.tap('.quick [data-a=dd]', 1); await a.wait(450); same((await a.form())['날짜'], '12.29', '어제'); await a.date('2025-02-28'); same((await a.form())['날짜'], '25.2.28'); await a.save(); same(sorted(x['d'] for x in await a.items()), ['2025-02-28', '2026-12-10']); same(await a.text('[data-a=month]'), '2025년 2월')


@test('분류 편집에서 아이콘 한가운데를 누르면 지워지지 않고 바꾸는 창이 열린다')
async def _(a):
    await a.on(); await a.tap('.plus'); await a.tap('[data-a=edit]'); await a.wait(450); n = await a.count('.cats .x')
    for i in range(n):
        x, y = await a.center('.cats div span', i); await a.p.touchscreen.tap(x, y); await a.wait(300); assert await a.visible('dialog'), f'{i + 1}번째 분류가 지워짐'; await a.p.keyboard.press('Escape'); await a.wait(450)
    x, y = await a.center('.cats .x i', 2); await a.p.touchscreen.tap(x, y); await a.wait(450); same(await a.count('.cats .x'), n - 1, '−를 누른 뒤 남은 분류')


async def main():
    pick = {int(x) for x in ARGS} or set(range(1, len(TESTS) + 1)); failed = []
    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        for n, (title, run) in enumerate(TESTS, 1):
            if n not in pick: continue
            NET['dead'] = False; a = Phone(browser)
            try: await run(a); same(a.errors, [], '화면 오류'); print(f'통과 {n:2} {title}')
            except Exception as e: failed.append(n); print(f'실패 {n:2} {title}\n        {str(e).split("Call log")[0].strip()[:400]}')
            sys.stdout.flush()
            for c in browser.contexts: await c.close()
        await browser.close()
    print(f'\n{len(pick) - len(failed)}개 통과, {len(failed)}개 실패' + (f' {failed}' if failed else '')); sys.exit(bool(failed))


if __name__ == '__main__': asyncio.run(main())
