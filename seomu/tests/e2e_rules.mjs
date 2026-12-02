// node seomu/tests/e2e_rules.mjs — 근무 기호·수당 규정·근로계약·이호조(인건비상세/공제 한 줄) 시험 (가짜 데이터)
import { createRequire } from 'module'; import path from 'path'; import fs from 'fs'; import { fileURLToPath } from 'url';
const require = createRequire(import.meta.url); const { chromium } = require(process.env.PW_PATH || 'playwright');
const here = path.dirname(fileURLToPath(import.meta.url)), fx = n => path.join(here, 'fixtures', n);
const out = process.env.OUT || path.join(here, 'out'); fs.mkdirSync(out, { recursive: true });
let fails = 0; const ok = (c, m) => { console.log((c ? 'PASS ' : 'FAIL ') + m); if (!c) fails++; };
const b = await chromium.launch(); const pg = await (await b.newContext({ viewport: { width: 1360, height: 900 }, acceptDownloads: true })).newPage();
pg.on('pageerror', e => { console.log('PAGEERR', e.message); fails++; }); pg.on('dialog', d => d.accept());
await pg.goto('file://' + path.resolve(here, '../dist/서무종합프로그램.html') + '#wage');
const fr = await (await pg.locator('#frame-wage').elementHandle()).contentFrame();
const tab = async n => { await fr.click('.wtabs .tabbtn[data-tab="' + n + '"]'); await pg.waitForTimeout(150); };
await fr.waitForSelector('#fAll', { state: 'attached', timeout: 60000 });
await tab('prep'); await fr.fill('#ym', '2026-10');
await fr.selectOption('#holidayMode', 'premium'); await fr.fill('#snackPerDay', '5000');
await tab('files'); await fr.setInputFiles('#fAll', [fx('roster.xlsx'), fx('insurance.xlsx')]);
await fr.waitForFunction(() => document.querySelector('.wtabs .tabbtn.active').dataset.tab === 'fix', null, { timeout: 60000 });
const c0 = await fr.evaluate(() => { const c = __wage.calc(__wage.state().workers[0]); return { hol: c.holidayPay, snack: c.snack, gross: c.gross, tax: c.ded.incomeTax, allow: c.allow }; });
ok(c0.hol === 112770 && c0.snack === 90000 && c0.gross === 1653940 - 75180 + 112770 + 90000, '공휴일(10/9) 휴일근로 1.5배 · 간식비 5,000×18일: ' + JSON.stringify(c0));
const allowCell = await fr.$eval('tr.fx:nth-of-type(1) td[data-b="allow"]', e => e.textContent);
ok(allowCell === '202,770', '확정표 수당 열 = 휴일수당 + 간식비: ' + allowCell);
// 달력에서 반차·연차·병가
await fr.click('tr.fx:nth-of-type(1) [data-tog]');
const pick = async (d, code) => { await fr.click('tr.dt:not([hidden]) button[data-d="' + d + '"]'); await fr.click('tr.dt:not([hidden]) .cpal [data-code="' + code + '"]'); };
await pick('2026-10-13', 'H'); await pick('2026-10-14', 'A'); await pick('2026-10-15', 'S');
const c1 = await fr.evaluate(() => { const c = __wage.calc(__wage.state().workers[0]); return { days: c.days, used: c.used, base: c.basePay, joo: c.joo, wolchaPay: c.wolchaPay, sick: c.counts.S }; });
ok(c1.used === 1.5 && c1.sick === 1 && c1.base === 1353240 - 75180 - 75180 && c1.joo === 4 && c1.wolchaPay === 0, '반차·연차·무급 병가: ' + JSON.stringify(c1));
const why = await fr.$eval('tr.dt:not([hidden]) [data-b="why"]', e => e.textContent);
ok(/◐ 반차 1/.test(why) && /★ 연차 1/.test(why) && /병가 1/.test(why) && /휴일수당/.test(why) && /비과세/.test(why), '계산 근거에 근무 기호·휴일수당·비과세 표시');
// 근로계약 확인
await tab('files');
const ct = await fr.$eval('#contractT tbody', e => e.textContent);
ok(/만 76세/.test(ct) && /국민연금 없음/.test(ct) && /고용보험 실업급여 없음/.test(ct) && /계약 종료일 없음/.test(ct), '근로계약 확인: 나이·보험 제외·종료일 없음 안내');
// 엑셀: 수당이 들어가도 합계가 앱과 같음(수식 결과값)
const xb64 = await fr.evaluate(async () => { const u = new Uint8Array(await __wage.buildXlsx()); let s = ''; for (let i = 0; i < u.length; i++) s += String.fromCharCode(u[i]); return btoa(s); });
fs.writeFileSync(path.join(out, 'rules.xlsx'), Buffer.from(xb64, 'base64'));
fs.writeFileSync(path.join(out, 'rules_app.json'), JSON.stringify(await fr.evaluate(() => __wage.state().workers.map(w => [__wage.calc(w).gross, __wage.calc(w).net]))));
// 인건비상세
await tab('docs');
const dl = pg.waitForEvent('download'); await fr.click('#btnInsangse'); const d = await dl; await d.saveAs(path.join(out, 'insangse.xlsx'));
ok(fs.statSync(path.join(out, 'insangse.xlsx')).size > 1000, '인건비상세 엑셀 내려받기');
// 공제액 한 줄 방식
await tab('prep'); await fr.evaluate(() => document.querySelectorAll('details.fold').forEach(x => x.open = true));
await fr.selectOption('[data-ih="dedMode"]', 'single'); await fr.fill('[data-ih="singleName"]', '가상시세입세출외현금'); await fr.fill('[data-ih="singleNo"]', '301-0000-0000-00'); await fr.fill('[data-ih="singleBank"]', '농협');
const ih = await fr.evaluate(async () => { const r = await __wage.buildIhojo(); return r.rows; });
ok(ih === 4, '공제 한 줄 방식: 세입세출외현금 1줄 + 근로자 3줄 = ' + ih);
await b.close(); console.log(fails ? 'RULES FAIL ' + fails : 'RULES OK'); process.exit(fails ? 1 : 0);
