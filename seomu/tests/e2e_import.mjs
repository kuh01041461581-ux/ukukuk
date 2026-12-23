// node seomu/tests/e2e_import.mjs — 엑셀 열 제목·이름 표기가 달라도 읽는지(관내여비·급식비·관외출장 명단·인부임 명부), 고지서 키 기억
import { createRequire } from 'module';
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PW_PATH || 'playwright');
const X = require('xlsx');
import path from 'path'; import { fileURLToPath } from 'url';
const here = path.dirname(fileURLToPath(import.meta.url));
const dist = process.env.DIST || path.resolve(here, '../dist/서무종합프로그램.html');
const xl = (rows, name = 't.xlsx') => { const wb = X.utils.book_new(); X.utils.book_append_sheet(wb, X.utils.aoa_to_sheet(rows), '시트1'); return { name, mimeType: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', buffer: X.write(wb, { type: 'buffer', bookType: 'xlsx' }) }; };
const dt = (n, z) => ({ t: 'n', v: n, z });
let bad = 0; const eq = (n, a, e) => { const ok = JSON.stringify(a) === JSON.stringify(e); if (!ok) bad++; console.log(ok ? 'ok ' : 'NG ', n, ok ? '' : JSON.stringify(a) + ' ≠ ' + JSON.stringify(e)); };
const b = await chromium.launch(); const ctx = await b.newContext({ timezoneId: 'Asia/Seoul', viewport: { width: 1440, height: 900 } });
const dialogs = [];
async function open(tab) {
  const p = await ctx.newPage(); p.on('dialog', d => { dialogs.push(tab + ': ' + d.message()); d.accept(); }); p.on('pageerror', e => { bad++; console.log(tab, 'PAGEERR', e.message); });
  await p.goto('file://' + dist + '#' + tab); await p.waitForTimeout(3500);
  return { p, f: await (await p.locator('#frame-' + tab).elementHandle()).contentFrame() };
}
await Promise.all([
  (async () => { const { f, p } = await open('travel');
    await f.locator('#fileInput').setInputFiles(xl([['관내출장 내역'], ['연번', '소속 / 직급', '성  명', '출장\n기간', '출장 목적'], [1, '문화과 행정7급', '홍 길 동(hong1)', '2026-09-01 09:00 ~ 2026-09-01 14:00', '점검'], [2, '문화과 행정8급', '김영희', '2026. 9. 2. 9:00 ~ 2026. 9. 2. 12:00', '회의'], [null, null, '합계', '2건', null]]));
    await p.waitForTimeout(1500);
    await f.locator('#orderFileInput').setInputFiles(xl([['순번', '이 름', '은 행', '계좌 번호'], [1, '김 영 희', '농협', '111-22'], [2, '홍길동', '국민', '333-44'], ['', '합 계', '', '']])); await p.waitForTimeout(1200);
    const t = await f.evaluate(() => ({ body: document.body.innerText, ym: document.getElementById('metaTitleYM').value }));
    eq('관내여비 제목 달', t.ym, '2026년 9월'); eq('관내여비 사람', ['홍길동', '김영희'].map(n => t.body.includes(n)), [true, true]);
    const vals = await f.evaluate(() => [...document.querySelectorAll('input')].map(i => i.value)); eq('관내여비 계좌', ['111-22', '333-44'].map(v => vals.includes(v) || t.body.includes(v)), [true, true]);
    if (process.env.SHOTS) await p.screenshot({ path: process.env.SHOTS + '/i_travel.png' }); })(),
  (async () => { const { f, p } = await open('meal');
    await f.locator('#fileInput').setInputFiles(xl([['No.', '근무 일자', '부서', '직급', '성 명', '휴일 구분', '출근\n(실제)', '퇴근\n(실제)', '총초과(분)', '근무내역'], [1, dt(46266, 'yyyy-mm-dd'), '문화과', '7급', '홍 길 동', '평일', dt(0.375, 'hh:mm'), dt(0.8125, 'hh:mm'), 90, 'a'], [3, '2026. 9. 3.', '문화과', '8급', '김영희', '평일', '09:00', '00:30', 240, 'c'], [2, '2026-09-30', '문화과', '8급', '김영희', '평일', '09:00', '19:00', 60, 'b']]));
    await p.waitForTimeout(1500);
    eq('급식비 날짜·19:30 경계', await f.evaluate(() => state.records.map(r => [r.dateStr, r.name, r.checkoutMin])), [['2026-09-01', '홍길동', 1170], ['2026-09-03', '김영희', 30], ['2026-09-30', '김영희', 1140]]);
    eq('급식비 대상', await f.evaluate(() => state.maxMealCount), 2);
    if (process.env.SHOTS) await p.screenshot({ path: process.env.SHOTS + '/i_meal.png' }); })(),
  (async () => { const { f, p } = await open('outtrip');
    const file = xl([['부서원 명단'], ['연번', '실국', '부서', '직  급', '성  명', '은행명', '계좌번호'], [1, '문화국', '문화과', '행정7급', '홍 길 동', '농협', '111'], [2, '문화국', '문화과', '행정8급', '김영희', '국민', '222'], [3, '', '', '', '문화과', '', '']]);
    const put = () => f.evaluate(([b64]) => { const u = Uint8Array.from(atob(b64), c => c.charCodeAt(0)); handleStaffFile(new File([u], 'a.xlsx')); }, [file.buffer.toString('base64')]);
    await f.evaluate(() => { staffDB = []; }); await put(); await p.waitForTimeout(1000); await put(); await p.waitForTimeout(800);
    eq('관외출장 명단(두 번 넣어도 중복 없음)', await f.evaluate(() => staffDB.map(s => [s.name, s.position, s.dept, s.account])), [['홍길동', '행정7급', '문화과', '111'], ['김영희', '행정8급', '문화과', '222']]);
    eq('관외출장 부서 기본값', await f.evaluate(() => defDept()), '문화과'); })(),
  (async () => { const { f, p } = await open('wage');
    const file = xl([['성 명', '주민등록번호', '은행', '계좌번호', '채용일', '종료일'], ['홍길동', '900101-1234567', '농협', '1', dt(46266, 'm/d/yy'), dt(46295, 'yyyy-mm-dd')], ['김영희', '910101-2234567', '농협', '2', '2026. 9. 1.', '2026.9.30']]);
    await f.locator('#f1').setInputFiles(file); await p.waitForTimeout(2500);
    eq('인부임 명부 날짜', await f.evaluate(() => __wage.state().workers.map(w => [w.name, w.hire, w.end])), [['홍길동', '2026-09-01', '2026-09-30'], ['김영희', '2026-09-01', '2026-09-30']]); })(),
  (async () => { const { f, p } = await open('bill');
    await f.locator('#apikey').fill('test-key'); eq('키 저장 기본 꺼짐', await f.evaluate(() => localStorage.getItem('bill_apikey_gemini')), null);
    await f.locator('#saveKey').check({ force: true }); eq('키 저장', await f.evaluate(() => localStorage.getItem('bill_apikey_gemini')), 'test-key');
    await f.locator('#saveKey').uncheck({ force: true }); eq('키 지움', await f.evaluate(() => localStorage.getItem('bill_apikey_gemini')), null); })(),
]);
dialogs.forEach(d => console.log('dialog', d));
await b.close(); console.log(bad ? 'IMPORT FAIL ' + bad : 'IMPORT OK'); process.exit(bad ? 1 : 0);
