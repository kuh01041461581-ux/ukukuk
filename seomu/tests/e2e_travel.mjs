// node seomu/tests/e2e_travel.mjs — 관내여비: 파일을 바꾸거나 빼거나 잘못 넣어도 고친 값과 다른 파일이 살아 있는지, 은행코드·배차 이름·한도 입력, 직접 적은 지급액, 하루 2건 표시
import { createRequire } from 'module';
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PW_PATH || 'playwright'); const X = require('xlsx'), ExcelJS = require('exceljs');
import path from 'path'; import fs from 'fs'; import { fileURLToPath } from 'url';
const here = path.dirname(fileURLToPath(import.meta.url)), dist = process.env.DIST || path.resolve(here, '../dist/서무종합프로그램.html');
const xl = (rows, name) => { const w = X.utils.book_new(); X.utils.book_append_sheet(w, X.utils.aoa_to_sheet(rows), '시트1'); return { name, mimeType: 'application/octet-stream', buffer: X.write(w, { type: 'buffer', bookType: 'xlsx' }) }; };
const HEAD = ['연번', '소속/직급', '성명', '출장기간', '출장목적'];
const trips = (rows, name = '9월.xlsx') => xl([HEAD, ...rows.map((r, i) => [i + 1, '문화과 7급', ...r])], name);
/* 소속까지 줄마다 적는 파일. merge: [[시작 줄, 끝 줄]] 은 성명 칸을 위아래로 합친 것(0부터) */
const free = (rows, merge = []) => { const w = X.utils.book_new(), s = X.utils.aoa_to_sheet([HEAD, ...rows.map((r, i) => [i + 1, ...r])]); s['!merges'] = merge.map(([a, z]) => ({ s: { r: a + 1, c: 2 }, e: { r: z + 1, c: 2 } })); X.utils.book_append_sheet(w, s, '시트1'); return { name: '9월.xlsx', mimeType: 'application/octet-stream', buffer: X.write(w, { type: 'buffer', bookType: 'xlsx' }) }; };
const on = (d, a = '09:00', z = '14:00') => `2026-09-${d} ${a} ~ 2026-09-${d} ${z}`;
let bad = 0; const eq = (n, a, e) => { const ok = JSON.stringify(a) === JSON.stringify(e); if (!ok) bad++; console.log(ok ? 'ok ' : 'NG ', n, ok ? '' : JSON.stringify(a) + ' ≠ ' + JSON.stringify(e)); };
const b = await chromium.launch(), ctx = await b.newContext({ viewport: { width: 1440, height: 900 }, timezoneId: 'Asia/Seoul', acceptDownloads: true });
async function open() {
  const p = await ctx.newPage(), msgs = []; p.setDefaultTimeout(9000); p.on('dialog', d => { msgs.push(d.message()); d.accept(); }); p.on('pageerror', e => { bad++; console.log('PAGEERR', e.message); });
  await p.goto('file://' + dist + '#travel'); const f = await (await p.locator('#frame-travel').elementHandle()).contentFrame(); await f.waitForFunction(() => window.seomuLoad, null, { timeout: 30000 }); await f.evaluate(() => Promise.all(['xlsx', 'exceljs', 'jszip'].map(seomuLoad)));
  const t = { p, f, msgs, put: async (id, file) => { await f.locator(id).setInputFiles(file); await p.waitForTimeout(450); },
    row: n => f.evaluate(n => { const r = [...document.querySelectorAll('#empTableBody tr')].find(r => r.textContent.includes(n)); return r && { on: r.querySelector('.chkSel').checked, bank: r.querySelector('.fldBank').value, acc: r.querySelector('.fldAccount').value, purpose: r.querySelector('.fldPurpose').value, amt: +r.querySelector('.fldPay').value }; }, n),
    dlg: async (yes = true) => { const s = await p.locator('.msg-bg.open').count() ? await p.locator('#msgB').innerText() : ''; if (s) { await p.click(yes ? '#msgOk' : '#msgNo'); await p.waitForTimeout(100); } return s; },
    book: async sel => { const [d] = await Promise.all([p.waitForEvent('download', { timeout: 20000 }), (async () => { await f.locator(sel).click(); await p.waitForTimeout(400); await t.dlg(); })()]); const w = new ExcelJS.Workbook(); await w.xlsx.load(fs.readFileSync(await d.path())); return w; } };
  return t;
}
const A = [['홍길동(h1)', '2026-09-01 09:00 ~ 2026-09-01 14:00', '9월 점검'], ['김영희(k1)', '2026-09-02 09:00 ~ 2026-09-02 11:00', '9월 회의'], ['박하나(p1)', '2026-09-03 09:00 ~ 2026-09-03 14:00', '9월 점검']];
const ORDER = xl([['연번', '성명', '은행명', '계좌번호'], [1, '김영희', '농협', '111-22'], [2, '홍길동', '국민은행', '333-44']], '대상자.xlsx');
const run = (n, fn) => fn().catch(e => { bad++; console.log('NG ', n, e.message.slice(0, 260)); });
await Promise.all([
  run('다시 계산', async () => { const t = await open(); await t.put('#fileInput', trips(A)); await t.put('#orderFileInput', ORDER);
    eq('목록에 있는 사람만 체크', [(await t.row('홍길동')).on, (await t.row('박하나')).on], [true, false]);
    await t.f.locator('#empTableBody tr:has-text("박하나") .chkSel').check(); await t.f.locator('#empTableBody tr:has-text("홍길동") .fldAccount').fill('999-99');
    await t.f.evaluate(() => { const r = document.getElementById('ruleDailyCap'); r.value = 16000; r.dispatchEvent(new Event('change', { bubbles: true })); }); await t.p.waitForTimeout(200);
    eq('기준을 바꿔도 직접 고친 체크·계좌는 그대로', [(await t.row('박하나')).on, (await t.row('홍길동')).acc, (await t.row('홍길동')).amt], [true, '999-99', 16000]); }),
  run('다음 달 파일', async () => { const t = await open(); await t.put('#fileInput', trips(A)); await t.put('#orderFileInput', ORDER); await t.f.locator('#metaTitleYM').fill('2026년 9월 ');
    await t.put('#fileInput', trips([['홍길동(h1)', '2026-10-01 09:00 ~ 2026-10-01 14:00', '10월 정비']], '10월.xlsx')); const r = await t.row('홍길동');
    eq('출장목적은 새 파일 것, 계좌는 그대로', [r.purpose, r.acc], ['10월 정비', '333-44']); eq('제목도 새 달로', (await t.f.locator('#metaTitleYM').inputValue()).trim(), '2026년 10월'); }),
  run('잘못된 파일', async () => { const t = await open(); await t.put('#fileInput', trips(A)); await t.put('#fileInput', xl([['아무거나'], ['없음']], '엉뚱한 파일.xlsx'));
    const msg = await t.dlg(); eq('무엇이 없는지 알려 준다', /성명/.test(msg) && /출장기간/.test(msg), true);
    eq('먼저 넣은 파일과 표는 남는다', [(await t.f.locator('#fileChipWrap').innerText()).includes('9월.xlsx'), !!(await t.row('홍길동'))], [true, true]);
    await t.put('#orderFileInput', xl([['아무거나']], '이상한 목록.xlsx')); await t.dlg(); eq('못 읽은 목록은 넣은 것으로 보이지 않는다', await t.f.locator('#orderFileChipWrap .file-chip').count(), 0); }),
  run('빼기', async () => { const t = await open(); await t.put('#fileInput', trips(A)); await t.put('#orderFileInput', ORDER); await t.f.locator('#metaApproverName').fill('대조자');
    await t.f.locator('#fileChipWrap button').click(); await t.p.waitForTimeout(1200); const f = t.f.isDetached() ? await (await t.p.locator('#frame-travel').elementHandle()).contentFrame() : t.f;
    eq('집계 파일만 빠지고 목록은 남는다', [await f.locator('#orderFileChipWrap .file-chip').count(), await f.locator('#step2').isVisible()], [1, false]);
    await t.put('#fileInput', trips(A)); await f.locator('#orderFileChipWrap button').click(); await t.p.waitForTimeout(200); const r = await t.row('홍길동');
    eq('목록을 빼면 목록에서 온 계좌도 빠진다', [r.bank, r.acc, (await t.row('박하나')).on], ['', '', true]); }),
  run('전체 선택', async () => { const t = await open(); await t.put('#fileInput', trips(A)); await t.f.locator('#empTableBody tr:has-text("김영희") .chkSel').uncheck();
    eq('하나라도 빠지면 전체 선택이 꽉 찬 표시가 아니다', await t.f.evaluate(() => { const x = document.getElementById('toggleAll'); return x.checked && !x.indeterminate; }), false);
    await t.f.locator('#empTableBody tr:has-text("홍길동") .chkSel').focus(); await t.p.keyboard.press('Space'); eq('체크해도 초점이 남는다', await t.f.evaluate(() => document.activeElement.className), 'chkSel'); await t.p.keyboard.press('Space');
    await t.f.locator('#searchBox').fill('박하나'); await t.f.locator('#toggleAll').click(); await t.f.locator('#searchBox').fill(''); eq('찾은 사람만 바뀐다', [(await t.row('홍길동')).on, (await t.row('김영희')).on], [true, false]); }),
  run('기준 입력', async () => { const t = await open(); await t.put('#fileInput', trips(Array.from({ length: 20 }, (_, i) => ['홍길동(h1)', `2026-09-${String(i + 1).padStart(2, '0')} 09:00 ~ 2026-09-${String(i + 1).padStart(2, '0')} 14:00`, '점검'])));
    const set = async v => { await t.f.evaluate(v => { const r = document.getElementById('ruleMonthlyCap'); r.value = v; r.dispatchEvent(new Event('change', { bubbles: true })); }, v); await t.p.waitForTimeout(150); return [(await t.row('홍길동')).amt, await t.f.locator('#ruleMonthlyCap').inputValue()]; };
    eq('30만원을 넘기면 칸에도 30만원', await set('500000'), [300000, '300,000']); eq('한도 칸을 비우면 기본 14만원', await set(''), [140000, '140,000']); }),
  run('못 읽은 줄', async () => { const t = await open(); await t.put('#fileInput', trips([...A, ['최두리(c1)', '9월 5일 오후', '점검'], ['정세종(j1)', '2026-09-05(토) 13:00 ~ 18:00', '점검']]));
    eq('끝 날짜가 없는 표기도 읽는다', (await t.row('정세종') || {}).amt, 20000); eq('못 읽은 줄을 알려 준다', /최두리/.test(await t.f.locator('body').innerText()), true); }),
  run('성명을 적는 여러 모양', async () => { const t = await open(), who = ['박 하나', '최두리 주무관', '김영희\n문화유산과', '홍길동(h1)\n문화유산과', 'John Kim', '남궁 민', '황보 석', '7급 오나라', '이몽룡(행정7급)', '성춘향(행정7급)', '독고영재(dokgo)', '김태군'];
    await t.put('#fileInput', free([...who.map(n => ['문화유산과 7급', n, on('01'), '점검']), ['문화유산과 7급', '윤슬기 외 1명', on('02'), '점검'], ['문화유산과 7급', '', on('03'), '점검'], ['', '합계', '14건', '']]));
    const names = await t.f.evaluate(() => [...document.querySelectorAll('#empTableBody tr[data-id]')].map(r => r.querySelector('.who b').textContent + ' ' + Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').get.call(r.querySelector('.fldPay'))));
    eq('빠지는 사람이 없고 이름만 남는다', names, ['박하나', '최두리', '김영희', '홍길동', 'John Kim', '남궁민', '황보석', '오나라', '이몽룡', '성춘향', '독고영재', '김태군'].map(n => n + ' 20,000'));
    const say = await t.f.locator('#checks').innerText(); eq('누구인지 모르는 줄은 알려 준다', [/윤슬기 외 1명/.test(say), /성명이 빈/.test(say), /합계/.test(say)], [true, true, false]); }),
  run('성명 칸을 합친 파일', async () => { const t = await open(); await t.put('#fileInput', free([['문화유산과 7급', '홍길동', on('01'), '점검'], ['문화유산과 7급', '', on('02'), '점검'], ['문화유산과 7급', '', on('03'), '점검'], ['문화유산과 8급', '김영희', on('01'), '점검']], [[0, 2]]));
    eq('합친 칸의 아랫줄도 같은 사람', [(await t.row('홍길동')).amt, (await t.row('김영희')).amt, await t.f.locator('#checks').innerText()], [60000, 20000, '']); }),
  run('이름은 같고 소속이 다른 사람', async () => { const t = await open(), F = free([['문화유산과 행정7급', '김민수', on('01'), '점검'], ['문화유산과 행정7급', '김민수', on('02'), '점검'], ['건설과 시설8급', '김민수', on('01'), '측량'], ['건설과 시설8급', '김민수', on('03'), '측량'], ['', '김영희', on('01'), '점검'], ['문화유산과 8급', '김영희', on('02'), '점검']]);
    const all = () => t.f.evaluate(() => [...document.querySelectorAll('#empTableBody tr[data-id]')].map(r => r.querySelector('.who').innerText.replace(/\s+/g, ' ') + ' ' + Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').get.call(r.querySelector('.fldPay'))));
    await t.put('#fileInput', F); eq('두 사람으로 나눈다', await all(), ['김민수 문화유산과 행정7급 40,000', '김민수 건설과 시설8급 40,000', '김영희 문화유산과 8급 40,000']); eq('나누었다고 알린다', /김민수/.test(await t.f.locator('#checks').innerText()), true);
    await t.f.locator('#checks [data-join]').click(); await t.p.waitForTimeout(200); eq('한 사람이면 합칠 수 있다', await all(), ['김민수 문화유산과 행정7급 60,000', '김영희 문화유산과 8급 40,000']);
    await t.put('#fileInput', F); eq('같은 파일을 다시 넣어도 합친 채로', (await all()).length, 2); await t.f.locator('#checks [data-split]').click(); await t.p.waitForTimeout(200); eq('다시 나눌 수 있다', (await all()).length, 3); }),
  run('같은 이름', async () => { const t = await open(); await t.put('#fileInput', trips([['김민수(a)', '2026-09-01 09:00 ~ 2026-09-01 14:00', '점검'], ['김민수(b)', '2026-09-02 09:00 ~ 2026-09-02 14:00', '점검']])); await t.put('#orderFileInput', xl([['연번', '성명', '은행명', '계좌번호'], [1, '김민수', '농협', '1']], '목록.xlsx'));
    eq('같은 이름을 알려 준다', /같은 이름/.test(await t.f.locator('#step2').innerText()), true); }),
  run('같은 날 여러 건', async () => { const t = await open(), d = (n, day, ...hs) => hs.map(h => { const [a, z] = h.split('-'); return [n, `2026-09-0${day} ${a} ~ 2026-09-0${day} ${z}`, '점검']; });
    await t.put('#fileInput', trips([...d('가나다(1)', 1, '09:00-11:00', '14:00-16:00'), ...d('나다라(2)', 1, '09:00-14:00', '15:00-15:30'), ...d('다라마(3)', 1, '09:00-10:30', '13:00-15:00', '16:00-18:00'), ...d('라마바(4)', 1, '09:00-11:00', '13:00-13:30'), ...d('마바사(5)', 1, '09:00-09:30', '10:00-12:00', '13:00-15:00'), ...d('바사아(6)', 1, '09:00-13:00', '14:00-18:00')]));
    eq('하루 2건까지, 합쳐서 2만원까지', await Promise.all(['가나다', '나다라', '다라마', '라마바', '마바사', '바사아'].map(async n => (await t.row(n)).amt)), [20000, 20000, 20000, 10000, 20000, 20000]); }),
  run('지급액을 직접 적기', async () => { const t = await open(), one = (n, k) => t.f.locator(`#empTableBody tr[data-id]:has-text("${n}") ${k}`), pay = n => one(n, '.fldPay'), see = n => pay(n).evaluate(e => Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').get.call(e));
    const sum = () => t.f.locator('#statsRow .main dd').innerText(), was = async n => await one(n, '.was').isVisible() ? (await one(n, '.was').innerText()).replace(/\s+/g, ' ') : '', bar = () => t.f.locator('#previewFootnote').innerText();
    await t.put('#fileInput', trips([...A, ['최두리(c1)', '2026-09-05 09:00 ~ 2026-09-05 09:30', '점검']])); await t.put('#orderFileInput', xl([['연번', '성명', '은행명', '계좌번호'], [1, '김영희', '농협', '111-22'], [2, '홍길동', '국민은행', '333-44'], [3, '최두리', '농협', '555-66']], '대상자.xlsx'));
    eq('처음에는 계산한 금액', [await see('김영희'), await was('김영희'), await sum(), /고친/.test(await bar())], ['10,000', '', '30,000원', false]);
    const top = () => t.f.evaluate(() => [...document.querySelectorAll('#empTableBody tr')].map(r => Math.round(r.getBoundingClientRect().top))), before = await top();
    await pay('김영희').fill('50000'); eq('적는 대로 합계가 바뀐다', [await sum(), /고친 사람 1명/.test(await bar())], ['70,000원', true]); await pay('김영희').blur();
    eq('적은 금액, 계산한 금액', [await see('김영희'), await was('김영희')], ['50,000', '계산 10,000 되돌리기']); eq('줄 높이가 흔들리지 않는다', await top(), before);
    await pay('최두리').fill('30000'); await pay('최두리').blur(); await pay('홍길동').fill('0'); await pay('홍길동').blur();
    eq('명세서 모양에도', await t.f.evaluate(() => [...document.querySelectorAll('#paper .r')].map(x => x.textContent)), ['80,000', '50,000', '0', '30,000']);
    const L = (await t.book('#btnDownload')).worksheets[0]; eq('지급명세서', [6, 7, 8, 9].map(r => [L.getCell(r, 2).value, L.getCell(r, 3).value]), [['계', 80000], ['김영희', 50000], ['홍길동', 0], ['최두리', 30000]]);
    const I = (await t.book('#btnDownloadEhojo')).worksheets[0], got = []; I.eachRow((r, i) => { if (i > 1 && r.getCell(1).value) got.push([r.getCell(1).value, r.getCell(9).value, r.getCell(12).value]); }); eq('이호조: 0원으로 적은 사람은 빠지고, 0원이던 사람은 들어간다', got, [['김영희', 50000, 50000], ['최두리', 30000, 30000]]);
    await one('홍길동', '[data-back]').click(); eq('되돌리기', [await see('홍길동'), await was('홍길동'), await sum()], ['20,000', '', '100,000원']);
    await pay('김영희').fill(''); eq('비우는 동안에는 계산한 금액으로', await sum(), '60,000원'); await pay('김영희').blur(); eq('비우면 계산한 금액', [await see('김영희'), await was('김영희')], ['10,000', '']);
    for (const v of ['-5000', '많이', '10,000']) { await pay('김영희').fill(v); await pay('김영희').blur(); eq('계산한 금액으로 본다: ' + v, [await see('김영희'), await was('김영희')], ['10,000', '']); }
    await pay('김영희').fill('200000'); await pay('김영희').blur(); eq('한 달 최대를 넘으면 알려 준다', /한 달 최대 140,000원을 넘/.test(await bar()), true); await one('김영희', '.chkSel').uncheck(); eq('체크를 끄면 빠진다', [await sum(), /고친|넘/.test(await bar())], ['50,000원', true]);
    await one('최두리', '[data-back]').click(); eq('고친 사람이 없으면 말도 없다', /고친|넘/.test(await bar()), false); }),
  run('지급액 칸에서 글쇠와 붙여넣기', async () => { const t = await open(), at = () => t.f.evaluate(() => document.activeElement.getAttribute('aria-label')), vals = k => t.f.evaluate(k => [...document.querySelectorAll('#empTableBody .' + k)].map(x => x.value), k); await t.put('#fileInput', trips(A));
    await t.f.locator('#empTableBody .tog').nth(0).click(); await t.f.locator('#empTableBody .fldPay').nth(0).click(); await t.p.keyboard.press('Enter'); eq('펼친 줄을 건너 다음 사람', await at(), '김영희 금액'); await t.p.keyboard.press('ArrowUp'); eq('위로', await at(), '홍길동 금액');
    await t.f.evaluate(() => { const d = new DataTransfer(); d.setData('text/plain', '40,000\t농협\t1-1\n55000원\t신한은행\t2-2\n70000\t국민은행\t3-3\n'); document.activeElement.dispatchEvent(new ClipboardEvent('paste', { clipboardData: d, bubbles: true, cancelable: true })); });
    eq('금액, 은행, 계좌를 한꺼번에', [await vals('fldPay'), await vals('fldBank'), await vals('fldAccount'), await t.f.locator('#statsRow .main dd').innerText()], [['40000', '55000', '70000'], ['농협', '신한은행', '국민은행'], ['1-1', '2-2', '3-3'], '165,000원']); }),
  run('적은 지급액은 그 달에만', async () => { const t = await open(), pay = n => t.f.locator(`#empTableBody tr[data-id]:has-text("${n}") .fldPay`), was = n => t.f.locator(`#empTableBody tr[data-id]:has-text("${n}") .was`).innerText(), set = async (n, v) => { await pay(n).fill(v); await pay(n).blur(); };
    const OCT = (...w) => trips(w.map(n => [n, '2026-10-01 09:00 ~ 2026-10-01 14:00', '정비']), '10월.xlsx');
    await t.put('#fileInput', trips(A)); await set('김영희', '50000'); await t.put('#fileInput', trips([...A, ['김영희(k1)', '2026-09-08 09:00 ~ 2026-09-08 14:00', '9월 회의']])); eq('같은 달 파일을 다시 넣어도 남고, 계산한 금액은 새로', [(await t.row('김영희')).amt, /30,000/.test(await was('김영희'))], [50000, true]);
    await t.f.evaluate(() => { const r = document.getElementById('ruleDailyCap'); r.value = 16000; r.dispatchEvent(new Event('change', { bubbles: true })); }); await t.p.waitForTimeout(150); eq('기준을 바꿔도 남는다', [(await t.row('김영희')).amt, /24,000/.test(await was('김영희')), (await t.row('홍길동')).amt], [50000, true, 16000]);
    await t.put('#fileInput', OCT('홍길동(h1)')); await t.put('#fileInput', OCT('홍길동(h1)', '김영희(k1)')); eq('다음 달에는 계산한 금액으로 (중간에 빠졌던 사람도)', [(await t.row('김영희')).amt, (await t.row('홍길동')).amt], [16000, 16000]);
    const F = free([['문화유산과 행정7급', '김민수', on('01'), '점검'], ['건설과 시설8급', '김민수', on('03'), '측량']]); await t.put('#fileInput', F); await t.f.locator('#empTableBody .fldPay').nth(0).fill('90000'); await t.f.locator('#empTableBody .fldPay').nth(0).blur();
    await t.f.locator('#checks [data-join]').click(); await t.p.waitForTimeout(200); eq('한 사람으로 합치면 더한 금액으로', (await t.row('김민수')).amt, 32000); }),
  run('하루 2건을 더한 날', async () => { const t = await open(), d = (n, day, ...hs) => hs.map(h => { const [a, z] = h.split('-'), D = '2026-09-' + String(day).padStart(2, '0'); return [n, `${D} ${a} ~ ${D} ${z}`, '점검']; });
    const tags = () => t.f.evaluate(() => [...document.querySelectorAll('#empTableBody tr[data-id]')].map(r => r.querySelector('.who b').textContent + ' ' + [...r.querySelectorAll('.tag')].map(x => x.textContent.replace(/\s+/g, ' ').trim()).join('/')));
    const days = async i => { const g = t.f.locator('#empTableBody tr[data-id] .tog').nth(i); await g.click(); const r = await t.f.locator('#empTableBody .days li').evaluateAll(l => l.map(x => [...x.children].map(c => c.innerText.replace(/\s+/g, ' ').trim()).join(' | '))); await g.click(); return r; };
    await t.put('#fileInput', trips([...d('가나다(1)', 1, '14:00-16:00', '09:00-11:00'), ...d('가나다(1)', 3, '09:00-14:00'), ...d('가나다(1)', 17, '09:00-10:00', '13:00-15:30'), ...d('나다라(2)', 1, '09:00-14:00', '15:00-15:30'), ...d('다라마(3)', 1, '09:00-10:30', '13:00-15:00', '16:00-18:00'), ...d('라마바(4)', 1, '09:00-11:00', '13:00-13:30'), ...d('바사아(6)', 1, '09:00-13:00', '14:00-18:00'), ...d('사아자(7)', 1, '09:00-09:30')]));
    eq('두 건을 더해 나온 날만 표시한다', await tags(), ['가나다 2건 합산 9/1, 9/17', '나다라 ', '다라마 2건 합산 9/1', '라마바 ', '바사아 ', '사아자 ']);
    eq('날짜별 내역', await days(0), ['9/1 (화) | 09:00~11:00, 14:00~16:00 | 2건 합산 | 20,000', '9/3 (목) | 09:00~14:00 | 4시간 이상 | 20,000', '9/17 (목) | 09:00~10:00, 13:00~15:30 | 2건 합산 | 20,000']);
    eq('까닭', [(await days(1))[0], (await days(2))[0], (await days(3))[0], (await days(4))[0], (await days(5))[0]].map(x => x.split(' | ').slice(2).join(' ')), ['4시간 이상 20,000', '3건 중 2건 합산 20,000', '4시간 미만 10,000', '하루 최대 20,000', '1시간 미만 0']);
    const L = (await t.book('#btnDownload')).worksheets[0], all = []; L.eachRow(r => r.eachCell(c => all.push(String(c.value)))); eq('엑셀에는 넣지 않는다', [all.some(x => /2건|합산/.test(x)), L.getCell(7, 6).value], [false, '1,3,17']);
    await t.f.locator('#empTableBody .tog').nth(0).click(); await t.f.evaluate(() => { const r = document.getElementById('ruleDailyCap'); r.value = 16000; r.dispatchEvent(new Event('change', { bubbles: true })); }); await t.p.waitForTimeout(150); eq('기준을 바꾸면 펼친 채로 다시 계산', await t.f.locator('#empTableBody .days li').first().innerText().then(s => /16,000/.test(s)), true);
    await t.put('#fileInput', trips(A)); eq('다른 파일을 넣으면 접힌다', await t.f.locator('#empTableBody .days').count(), 0); }),
  run('날짜별 내역: 한 달 최대와 공용차량', async () => { const t = await open(), day = i => '2026-09-' + String(i).padStart(2, '0'), T = (i, a, z) => ['박하나(p1)', `${day(i)} ${a} ~ ${day(i)} ${z}`, '점검'];
    await t.put('#fileInput', trips([1, 2, 3, 4, 7, 8, 9, 10, 14].flatMap(i => i % 2 ? [T(i, '09:00', '14:00')] : [T(i, '09:00', '11:00'), T(i, '13:00', '15:00')]).concat([T(11, '09:00', '10:30')])));
    await t.put('#vehicleFileInput', xl([['순번', '사용일시', '사용자', '동승자', '목적지', '배차여부', '운행상황'], [1, `${day(3)} 09:00 ~ ${day(3)} 14:00`, '박하나', '', '금마면', '승인', '운행완료'], [2, `${day(4)} 09:00 ~ ${day(4)} 14:00`, '박하나', '', '금마면', '승인', '운행완료'], [3, `${day(14)} 09:00 ~ ${day(14)} 14:00`, '박하나', '', '금마면', '승인', '운행완료']], '배차.xlsx'));
    const r = await t.f.evaluate(() => { document.querySelector('#empTableBody .tog').click(); return { tag: [...document.querySelectorAll('#empTableBody tr[data-id] .tag')].map(x => x.innerHTML.replace(/<(?!\/?s>)[^>]+>/g, '').trim()), li: [...document.querySelectorAll('#empTableBody .days li')].map(x => [...x.children].map(c => c.innerText.replace(/\s+/g, ' ').trim()).join(' | ')), paid: [...document.querySelectorAll('#empTableBody .days li')].filter(x => !x.querySelector('s')).reduce((n, x) => n + +x.lastElementChild.textContent.replace(/\D/g, ''), 0) }; });
    eq('줄 긋지 않은 날을 더하면 계산한 금액', [r.paid, (await t.row('박하나')).amt], [140000, 140000]);
    eq('뺀 까닭', [r.li[2], r.li[3], r.li[0], r.li[8], r.li[9]], ['9/3 (목) | 09:00~14:00 | 4시간 이상 공용차량 -10,000 | 10,000', '9/4 (금) | 09:00~11:00, 13:00~15:00 | 2건 합산 공용차량 -10,000 | 10,000', '9/1 (화) | 09:00~14:00 | 4시간 이상 | 20,000', '9/11 (금) | 09:00~10:30 | 4시간 미만 한 달 최대를 채워 뺌 | 10,000', '9/14 (월) | 09:00~11:00, 13:00~15:00 | 2건 합산 공용차량 -10,000 한 달 최대를 채워 뺌 | 10,000']);
    const stat = async () => (await t.f.locator('#statsRow').innerText()).replace(/\s+/g, ' '); eq('뺀 금액은 준 날 것만', /공용차량으로 뺀 금액 20,000원/.test(await stat()), true); await t.f.locator('#empTableBody .fldPay').fill('200000'); eq('금액을 고쳐도 집계와 줄의 표시가 같다', /한 달 최대에 걸린 사람 1명/.test(await stat()), true);
    eq('표의 표시', r.tag, ['한 달 최대', '2건 합산 9/2, 9/4, 9/8, 9/10, <s>9/14</s>', '차량 9/3, 9/4, <s>9/14</s>']); }),
  run('이호조', async () => { const t = await open(); await t.put('#fileInput', trips([...A, ['최두리(c1)', '2026-09-05 09:00 ~ 2026-09-05 09:30', '점검'], ['정세종(j1)', '2026-09-06 09:00 ~ 2026-09-06 14:00', '점검']]));
    await t.put('#orderFileInput', xl([['연번', '성명', '은행명', '계좌번호'], [1, '홍길동', '익산지역농협', '1'], [2, '김영희', '모르는은행', '2'], [3, '박하나', 'iM뱅크', '3'], [4, '최두리', '농협', '4'], [5, '정세종', 'NH농협은행', '5']], '목록.xlsx'));
    const w = await t.book('#btnDownloadEhojo'), s = w.worksheets[0], got = []; s.eachRow((r, i) => { if (i > 1) if (r.getCell(1).value) got.push([r.getCell(1).value, r.getCell(6).value, r.getCell(9).value]); });
    eq('양식 시트 세 장', w.worksheets.map(x => x.name), ['거래처입력', '거래처입력설명', '은행코드_참고자료']);
    eq("0원이 '-' 로 보이지 않는다", [10, 11].map(c => /"-"/.test(s.getCell(2, c).numFmt || '')), [false, false]); eq('다른 칸 서식은 양식 그대로', /"-"/.test(s.getCell(2, 9).numFmt), true);
    eq('은행코드, 0원인 사람은 뺌', got, [['홍길동', '012:지역 농축협', 20000], ['김영희', '모르는은행', 10000], ['박하나', '031:iM뱅크(구)대구은행', 20000], ['정세종', '011:농협은행', 20000]]); }),
  run('배차', async () => { const t = await open(); await t.put('#fileInput', trips([['홍길동(h1)', '2026-09-01 09:00 ~ 2026-09-01 14:00', '점검'], ['김영희(k1)', '2026-09-01 09:00 ~ 2026-09-01 14:00', '점검'], ['박하나(p1)', '2026-09-01 09:00 ~ 2026-09-01 14:00', '점검']]));
    await t.put('#vehicleFileInput', xl([['순번', '사용일시', '사용자', '동승자', '목적지', '배차여부', '운행상황'], [1, '2026-09-01 09:00 ~ 2026-09-01 14:00', '홍길동', '김영희\n박하나', '금마면', '승인', '운행완료']], '배차.xlsx'));
    eq('줄바꿈으로 적은 동승자도 감액', [(await t.row('홍길동')).amt, (await t.row('김영희')).amt, (await t.row('박하나')).amt], [10000, 10000, 10000]); }),
]);
await b.close(); console.log(bad ? 'TRAVEL FAIL ' + bad : 'TRAVEL OK'); process.exit(bad ? 1 : 0);
