// node seomu/tests/e2e_meal.mjs — 급식비: 급식처 지우기·파일 다시 넣기·이름 빠진 줄·다른 달 기록·단가·엑셀 모양
import { createRequire } from 'module';
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PW_PATH || 'playwright'); const X = require('xlsx'), ExcelJS = require('exceljs');
import path from 'path'; import fs from 'fs'; import { fileURLToPath } from 'url';
const here = path.dirname(fileURLToPath(import.meta.url)), dist = process.env.DIST || path.resolve(here, '../dist/서무종합프로그램.html');
const book = (sheets, name) => { const w = X.utils.book_new(); sheets.forEach(([n, rows]) => X.utils.book_append_sheet(w, X.utils.aoa_to_sheet(rows), n)); return { name, mimeType: 'application/octet-stream', buffer: X.write(w, { type: 'buffer', bookType: 'xlsx' }) }; };
const HEAD = ['No.', '근무일자', '부서', '직급', '성명', '휴일구분', '출근(실제)', '퇴근(실제)', '총초과(분)', '근무내역'];
const day = (d, n, kind = '평일', out = '20:30', i = '09:00') => [1, d, '문화과', '7급', n, kind, i, out, 90, '정리'];
const ot = (rows, name = '초과.xlsx') => book([['초과근무 내역', [HEAD, ...rows]]], name);
let bad = 0; const eq = (n, a, e) => { const ok = JSON.stringify(a) === JSON.stringify(e); if (!ok) bad++; console.log(ok ? 'ok ' : 'NG ', n, ok ? '' : JSON.stringify(a) + ' ≠ ' + JSON.stringify(e)); };
const b = await chromium.launch(), ctx = await b.newContext({ viewport: { width: 1440, height: 900 }, timezoneId: 'Asia/Seoul', acceptDownloads: true });
async function open() {
  const p = await ctx.newPage(); p.on('pageerror', e => { bad++; console.log('PAGEERR', e.message); }); p.on('dialog', d => d.accept());
  await p.goto('file://' + dist + '#meal'); const f = await (await p.locator('#frame-meal').elementHandle()).contentFrame(); await f.waitForFunction(() => window.seomuLoad, null, { timeout: 30000 }); await f.evaluate(() => Promise.all(['xlsx', 'exceljs'].map(seomuLoad)));
  const t = { p, f, put: async (id, file) => { await f.locator(id).setInputFiles(file); await p.waitForTimeout(450); }, name: i => f.locator('#vendorBody input[type=text]').nth(i), count: i => f.locator('#vendorBody input[type=number]').nth(i),
    msg: async (yes = true) => { await p.waitForTimeout(250); const s = await p.locator('.msg-bg.open').count() ? await p.locator('#msgB').innerText() : ''; if (s) { await p.click(yes ? '#msgOk' : '#msgNo'); await p.waitForTimeout(100); } return s; },
    vendors: () => f.evaluate(() => state.vendors.map(v => [v.name, v.count])),
    book: async () => { const [d] = await Promise.all([p.waitForEvent('download', { timeout: 20000 }), f.locator('#generateBtn').click()]); const w = new ExcelJS.Workbook(); await w.xlsx.load(fs.readFileSync(await d.path())); return w; } };
  return t;
}
const N = ['홍길동', '김영희', '박하나', '최두리'], ROWS = N.flatMap((n, i) => [day(`2026-09-0${i + 1}`, n), day(`2026-09-1${i}`, n)]);
const run = (n, fn) => fn().catch(e => { bad++; console.log('NG ', n, e.message.slice(0, 260)); });
await Promise.all([
  run('급식처 지우기', async () => { const t = await open(); await t.put('#fileInput', ot(ROWS)); await t.name(0).fill('가식당'); await t.count(0).fill('3'); await t.f.locator('#addVendorBtn').click(); await t.name(1).fill('나식당'); await t.count(1).fill('2');
    await t.f.locator('#vendorBody tr').nth(1).locator('button').click(); eq('누른 줄이 지워진다', await t.vendors(), [['가식당', 3]]);
    await t.put('#fileInput', ot(ROWS, '다시.xlsx')); eq('파일을 다시 넣어도 급식처가 남는다', await t.vendors(), [['가식당', 3]]); }),
  run('특수 글자', async () => { const t = await open(); await t.put('#fileInput', ot(ROWS)); await t.name(0).fill('"큰"집 <본점>'); await t.f.locator('#addVendorBtn').click(); eq('따옴표가 든 이름', await t.name(0).inputValue(), '"큰"집 <본점>'); }),
  run('이름 빠진 줄', async () => { const t = await open(); await t.put('#fileInput', ot(ROWS)); await t.name(0).fill('가식당'); await t.count(0).fill('3'); await t.f.locator('#addVendorBtn').click(); await t.count(1).fill('2');
    let got = false; t.p.once('download', () => { got = true; }); await t.f.locator('#generateBtn').click(); const m = await t.msg(); await t.p.waitForTimeout(800); eq('이름이 빠지면 알리고 만들지 않는다', [/이름/.test(m), got], [true, false]); }),
  run('대상보다 많을 때', async () => { const t = await open(); await t.put('#fileInput', ot(ROWS)); await t.name(0).fill('가식당'); await t.count(0).fill('20'); let got = false; t.p.once('download', () => { got = true; });
    await t.f.locator('#generateBtn').click(); const m = await t.msg(false); await t.p.waitForTimeout(800); eq('대상보다 많으면 묻는다', [/8/.test(m) && /20/.test(m), got], [true, false]); }),
  run('다른 달·휴일 표기', async () => { const t = await open(); await t.put('#fileInput', ot([...ROWS, day('2026-08-31', '홍길동'), day('2026-09-05', '홍길동', '토요일', '12:00'), day('2026-09-06', '김영희', '공휴일', '09:30'), day('2026-09-25', '박하나', '', '11:00')]));
    eq('다른 달은 빼고, 토요일·공휴일·빈 칸(추석)은 휴일로', await t.f.evaluate(() => state.maxMealCount), 10); eq('다른 달 기록을 알린다', /8월/.test(await t.f.locator('body').innerText()), true); }),
  run('엑셀', async () => { const t = await open(); await t.put('#fileInput', ot(ROWS)); await t.name(0).fill('가식당'); await t.count(0).fill('3'); await t.f.locator('#unitPrice').fill('10000', { timeout: 1500 }).catch(() => {});
    const w = await t.book(), a = w.getWorksheet('급식확인서'), c = w.getWorksheet('급식지급 상세내역');
    eq('글자가 칸 가운데에 온다', [a.getCell('A2').alignment.vertical, a.getCell('C6').alignment.vertical, c.getCell('B5').alignment.vertical], ['middle', 'middle', 'middle']);
    eq('단가를 바꾸면 식과 값에', [a.getCell('E6').value, a.getCell('F6').value.formula], [10000, 'D6*E6']); eq('가로 한 쪽 맞춤', [c.pageSetup.orientation, c.pageSetup.fitToWidth, c.pageSetup.fitToPage], ['landscape', 1, true]);
    eq('버튼 글자가 그대로', (await t.f.locator('#generateBtn').innerText()).trim(), '지급내역 엑셀 내려받기'); }),
  run('지난달 정산', async () => { const t = await open(); await t.put('#fileInputTemplate', book([['급식확인서', [['연번', '기간', '급식처', '급식인원'], ['', '계', 1, 3], [1, '2026.8.', '옛식당', 3]]], ['급식지급 상세내역', [['연번', '성명', '일자 계'], ['', '2명', 3], [1, '박하나', 1], [2, '홍길동', 2]]]], '8월.xlsx'));
    await t.put('#fileInput', ot(ROWS)); eq('지난달 순서대로, 새 사람은 뒤에', await t.f.evaluate(() => state.masterEmployees), ['박하나', '홍길동', '김영희', '최두리']);
    await t.f.locator('#fileChipTemplate button').click({ timeout: 2000 }); eq('빼면 원래 순서로', await t.f.evaluate(() => state.masterEmployees), N); }),
]);
await b.close(); console.log(bad ? 'MEAL FAIL ' + bad : 'MEAL OK'); process.exit(bad ? 1 : 0);
