// node seomu/tests/e2e_screen.mjs — 창 크기·스크롤·단축키: 칸이 흔들리지 않고, 화면이 옆으로 넘치지 않고, 어디서 눌러도 단축키가 듣는지
import { chromium, load, open } from './load.mjs';
let bad = 0; const ok = (n, c, x = '') => { console.log((c ? 'ok  ' : 'NG  ') + n + ' ' + (c ? '' : x)); if (!c) bad++; };
const only = (process.env.ONLY || '').split(',').filter(Boolean), tools = ['travel', 'meal', 'imgzip', 'blur', 'stamp', 'cert', 'bill', 'wage', 'outtrip'].filter(t => !only.length || only.includes(t));
const W = [1920, 1680, 1440, 1280, 1160, 1040, 920, 820, 700, 560], b = await chromium.launch({ args: ['--lang=ko-KR'], env: { ...process.env, LANGUAGE: 'ko' } }); // 날짜 칸이 실제 화면처럼 '2026. 09. 11. 오전 09:00'으로 나오게 한국어로 띄운다
const probe = f => f.evaluate(() => {
  const vis = e => e.checkVisibility({ visibilityProperty: true, opacityProperty: true }) && e.getBoundingClientRect().width > 0, o = {}, D = document.documentElement;
  const els = [...document.querySelectorAll('input:not([type=checkbox],[type=radio],[type=file],[type=range],[type=color]),select,textarea')].filter(vis);
  els.forEach(e => { const t = e.closest('table'), n = e.id || (t ? (t.id || t.className || 'table') + '/' + e.closest('td').cellIndex : e.closest('[id]')?.id || '?'); if (!(n in o)) o[n] = Math.round(e.getBoundingClientRect().width); });
  const rs = els.slice(0, 300).map(e => e.getBoundingClientRect()); let hit = 0; for (let i = 0; i < rs.length; i++) for (let j = i + 1; j < rs.length; j++) if (Math.min(rs[i].right, rs[j].right) - Math.max(rs[i].left, rs[j].left) > 2 && Math.min(rs[i].bottom, rs[j].bottom) - Math.max(rs[i].top, rs[j].top) > 2) hit++;
  const cut = [...document.querySelectorAll('button,.btn,th,h2,h3,label,summary')].filter(e => vis(e) && e.scrollWidth > e.clientWidth + 2 && getComputedStyle(e).overflow !== 'visible').map(e => e.textContent.trim().slice(0, 20));
  els.filter(e => /^(date|time|month|datetime-local)$/.test(e.type)).forEach(e => { const c = e.cloneNode(); c.removeAttribute('id'); c.value = { date: '2026-12-29', time: '22:50', month: '2026-12', 'datetime-local': '2026-12-29T22:50' }[e.type]; c.style.cssText = 'width:max-content;min-width:0;max-width:none;position:absolute;visibility:hidden'; e.parentNode.append(c); const n = c.getBoundingClientRect().width; c.remove(); if (n > e.getBoundingClientRect().width + .5) cut.push('날짜 칸 ' + (e.id || e.dataset.f || e.name)); });
  return { o, over: D.scrollWidth - D.clientWidth, hit, cut };
});
// 1) 창 폭을 바꿔도 칸은 그대로, 옆으로 넘치지 않는다
await Promise.all(tools.map(async tab => {
  const { p, f, close } = await open(b, tab); await load[tab](p, f); if (load[tab + '2']) await load[tab + '2'](p, f);
  const steps = tab === 'wage' || tab === 'outtrip' ? await f.$$eval('.steps .tabbtn', x => x.map(e => e.dataset.tab)) : [''], msg = [];
  for (const s of steps) {
    if (s) { await f.locator(`.tabbtn[data-tab="${s}"]`).first().click(); await p.waitForTimeout(200); }
    const t = {}; for (const w of W) { await p.setViewportSize({ width: w, height: 900 }); await p.waitForTimeout(220); const r = await probe(f); if (r.over > 1) msg.push(`${s} 폭${w} 옆으로 ${r.over}px 넘침`); if (r.hit) msg.push(`${s} 폭${w} 칸 겹침 ${r.hit}`); if (r.cut.length && w >= 820) msg.push(`${s} 폭${w} 잘림 ${r.cut.slice(0, 3)}`); for (const k in r.o) (t[k] = t[k] || []).push([w, r.o[k]]); }
    for (const k in t) { const v = t[k].map(x => x[1]), wide = t[k].filter(x => x[0] >= 1040).map(x => x[1]); if (Math.min(...v) < 40) msg.push(`${s} ${k} 너무 좁음 ${Math.min(...v)}`); if (wide.length && Math.max(...wide) > Math.min(...wide) * 1.05 && !(await f.evaluate(k => !!document.getElementById(k)?.closest('[data-flex]') || !!document.getElementById(k.split('/')[0])?.closest('.tbl'), k))) msg.push(`${s} ${k} 폭이 변함 ${Math.max(...wide)}~${Math.min(...wide)}`); }
    await p.setViewportSize({ width: 1440, height: 900 }); await p.waitForTimeout(150);
    for (const y of [0, 99999]) { const d = await f.evaluate(async y => { scrollTo(0, y); await new Promise(r => setTimeout(r, 60)); const e = [...document.querySelectorAll('.bar')].find(e => e.offsetWidth); return e ? Math.round(innerHeight - e.getBoundingClientRect().bottom) : null; }, y); if (d) msg.push(`${s} 단추 줄이 바닥에서 ${d}px 떠 있음 (${y ? '맨 아래' : '맨 위'})`); } await f.evaluate(() => scrollTo(0, 0));
  }
  ok(tab + ' 창 크기를 바꿔도 칸이 그대로다', !msg.length, '\n      ' + msg.slice(0, 14).join('\n      ')); await close();
}));
// 1-2) 창(대화상자)도 폭이 바뀌어 넘치거나 잘리지 않는다
const BOX = { outtrip: [['trip', '#tripAdd'], ['trip', '#tab-trip [data-bulk]']] };
await Promise.all(tools.filter(t => BOX[t]).map(async tab => {
  const { p, f, close } = await open(b, tab); await load[tab](p, f); const msg = [];
  for (const [s, open] of BOX[tab]) {
    await f.locator(`.tabbtn[data-tab="${s}"]`).first().click(); await f.locator(open).first().click(); await p.waitForTimeout(200);
    for (const w of [1440, 1100, 820, 700]) { await p.setViewportSize({ width: w, height: 800 }); await p.waitForTimeout(150); const r = await probe(f), m = await f.evaluate(() => { const m = [...document.querySelectorAll('.modal-bg.active .modal')].pop(), r = m.getBoundingClientRect(), k = m.querySelector('.modal-actions').getBoundingClientRect(); return { over: Math.max(0, ...[...m.querySelectorAll('.modal-body')].map(e => e.scrollWidth - e.clientWidth)), out: r.left < 0 || r.right > innerWidth || r.top < 0 || k.bottom > innerHeight }; }); if (r.over > 1 || m.over > 1) msg.push(`${open} 폭${w} 옆으로 넘침`); if (m.out) msg.push(`${open} 폭${w} 창이 화면 밖`); if (r.cut.length) msg.push(`${open} 폭${w} 잘림 ${r.cut}`); }
    await p.setViewportSize({ width: 1440, height: 900 }); await p.keyboard.press('Escape'); await p.waitForTimeout(150);
  }
  ok(tab + ' 대화상자가 창 크기에 맞는다', !msg.length, '\n      ' + msg.join('\n      ')); await close();
}));
// 2) 스크롤
if (tools.includes('meal')) {
  const { p, f, close } = await open(b, 'meal', { height: 640 }); const y = () => f.evaluate(() => [...document.querySelectorAll('.sec')].slice(0, 2).map(e => Math.round(e.getBoundingClientRect().height)).join()), y0 = await y(); await load.meal(p, f); const y1 = await y(); ok('파일을 넣어도 위쪽 칸의 높이가 그대로다', y0.split(',').every((h, i) => Math.abs(h - y1.split(',')[i]) < 2), y0 + ' → ' + y1);
  const n = f.locator('#vendorBody input[type=number]').first(), top = () => f.evaluate(() => Math.round(document.scrollingElement.scrollTop)); await n.click(); const bb = await n.boundingBox(); await p.mouse.move(bb.x + 8, bb.y + 8); await p.mouse.wheel(0, 200); await p.waitForTimeout(350);
  ok('숫자칸 위에서 바퀴를 굴려도 값은 그대로, 화면만 넘어간다', await n.inputValue() === '12' && await top() > 100, await n.inputValue() + ' ' + await top());
  const t0 = await top(); await p.keyboard.press('Alt+1'); await p.waitForTimeout(500); await p.keyboard.press('Alt+3'); await p.waitForTimeout(500); ok('다른 도구에 갔다 와도 보던 자리다', await top() === t0, t0 + ' → ' + await top());
  await f.evaluate(() => document.scrollingElement.scrollTo(0, 99999)); await p.waitForTimeout(200); ok('표 머리줄이 위에 붙어 있다', await f.evaluate(() => { const t = document.querySelector('.matrix th').getBoundingClientRect(), g = document.querySelector('.matrix table').getBoundingClientRect(); return g.top < 0 ? Math.abs(t.top) < 2 : true; }));
// 3) 단축키
  await f.evaluate(() => document.scrollingElement.scrollTo(0, 0)); let v = f.locator('#vendorBody input[type=text]'), c = f.locator('#vendorBody input[type=number]'); await v.nth(1).click(); await p.keyboard.press('Enter'); await p.waitForTimeout(100); ok('마지막 줄에서 Enter 를 누르면 줄이 늘고 그 칸으로 간다', await v.count() === 3 && await v.nth(2).evaluate(e => e === document.activeElement));
  await p.keyboard.type('셋째식당'); await p.keyboard.press('ArrowUp'); ok('↑ 로 윗칸', await v.nth(1).evaluate(e => e === document.activeElement)); await c.nth(2).click(); await p.keyboard.press('Control+d'); ok('Ctrl+D 로 윗칸 값', await c.nth(2).inputValue() === '8', await c.nth(2).inputValue()); await c.nth(2).fill('5'); await p.keyboard.press('ArrowDown'); ok('숫자칸에서 ↓ 를 눌러도 값이 바뀌지 않는다', await c.nth(2).inputValue() === '5');
  await v.nth(2).click(); await f.evaluate(() => { const d = new DataTransfer(); d.setData('text/plain', '가식당\t1명\r\n나식당\t2\r\n다식당\t3\r\n'); document.activeElement.dispatchEvent(new ClipboardEvent('paste', { clipboardData: d, bubbles: true, cancelable: true })); }); await p.waitForTimeout(200);
  ok('엑셀에서 복사한 여러 칸을 붙여넣는다', await v.count() === 5 && (await v.evaluateAll(x => x.map(e => e.value))).slice(2).join() === '가식당,나식당,다식당' && (await c.evaluateAll(x => x.map(e => e.value))).slice(2).join() === '1,2,3', (await v.evaluateAll(x => x.map(e => e.value))) + ' / ' + (await c.evaluateAll(x => x.map(e => e.value))));
  const dl = async (k, name) => { const [d] = await Promise.all([p.waitForEvent('download', { timeout: 15000 }).catch(() => null), p.keyboard.press(k)]); ok(name, !!d); }; await dl('Control+s', '도구 안에서 Ctrl+S 로 내려받기'); await p.waitForTimeout(1300); await p.locator('#pageTitle').click(); await dl('Control+Enter', '머리줄에 초점이 있어도 Ctrl+Enter 로 파란 단추');
  const fc = async (k, name) => { const [d] = await Promise.all([p.waitForEvent('filechooser', { timeout: 4000 }).catch(() => null), p.keyboard.press(k)]); ok(name, !!d); }; await fc('Control+o', '머리줄에 초점이 있어도 Ctrl+O 로 파일 창'); await v.nth(0).click(); await fc('Control+o', '도구 안에서 Ctrl+O 로 파일 창');
  await p.keyboard.press('F1'); await p.waitForTimeout(150); ok('F1 로 단축키 안내', await p.locator('#keysBg.open').isVisible()); await p.keyboard.press('Escape'); ok('Esc 로 닫힌다', !await p.locator('#keysBg').isVisible()); await close();
}
if (tools.includes('travel')) {
  const { p, f, close } = await open(b, 'travel'); await f.locator('body').click({ position: { x: 5, y: 500 } }); await p.keyboard.press('Control+s'); await p.waitForTimeout(200); ok('받을 것이 없으면 알려 준다', await p.locator('.toast').first().isVisible()); await load.travel(p, f); await f.locator('h2').first().click(); await p.keyboard.press('Slash'); await p.keyboard.type('김영'); ok('/ 로 이름 찾기', await f.locator('#searchBox').inputValue() === '김영', await f.locator('#searchBox').inputValue());
  const col = () => f.evaluate(() => [...document.querySelectorAll('#empTable th')].map(e => Math.round(e.getBoundingClientRect().left)).join()), c0 = await col(); await f.locator('#searchBox').fill(''); await p.waitForTimeout(150); ok('찾기로 줄을 걸러도 열이 흔들리지 않는다', c0 === await col(), c0 + ' / ' + await col()); await close();
}
{ // 4) 메뉴와 창 크기
  const { p, close } = await open(b, 'meal', { width: 1000 }), w = () => p.evaluate(() => document.querySelector('.paper').getBoundingClientRect().width), side = () => p.evaluate(() => document.querySelector('.side').getBoundingClientRect().width); const w0 = await w(); ok('좁은 창에서는 메뉴가 접혀 있다', await side() < 70); await p.keyboard.press('Control+b'); ok('펴도 도구 화면 폭은 그대로다', await side() > 200 && await w() === w0, w0 + ' → ' + await w());
  await p.locator('.tab-btn[data-tab=travel]').click(); ok('도구를 고르면 메뉴가 닫힌다', await side() < 70); await p.setViewportSize({ width: 1440, height: 900 }); await p.waitForTimeout(200); ok('창을 키우면 메뉴가 다시 펴진다', await side() > 200); await p.keyboard.press('Control+b'); ok('넓은 창에서 접기', await side() < 70); await p.reload(); await p.waitForTimeout(800); ok('접은 것을 기억한다', await side() < 70); await close();
}
await b.close(); console.log(bad ? 'SCREEN FAIL ' + bad : 'SCREEN OK'); process.exit(bad ? 1 : 0);
