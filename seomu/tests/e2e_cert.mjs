// NODE_PATH=<exceljs> PW_PATH=<playwright> node seomu/tests/e2e_cert.mjs — 수료증 PDF → 부서 양식 엑셀 채우기 (가짜 이름)
import { createRequire } from 'module';
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PW_PATH || 'playwright'), ExcelJS = require('exceljs');
import path from 'path'; import fs from 'fs'; import os from 'os'; import { fileURLToPath } from 'url';
const here = path.dirname(fileURLToPath(import.meta.url)), dist = process.env.DIST || path.resolve(here, '../dist/서무종합프로그램.html');
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'cert-')), shots = process.env.SHOTS;
const b = await chromium.launch(), mk = await b.newPage();
const page1 = (n, g, d, c, t) => `<div style="page-break-after:always;font:18px sans-serif;padding:60px;line-height:2.2"><h1 style="text-align:center">이 수 증</h1><p>소 속 : 익산시 ${d}</p>${g ? `<p>직 급 : ${g}</p>` : ''}<p>성 명 : ${n}</p><p>교육과정 : ${c}</p><p>교육기간 : 2026.10.01 ~ 2026.10.02</p><p>위 사람은 위 과정을 이수하였기에 이 증서를 수여합니다.</p><p style="text-align:center">${t}</p></div>`;
const pdf = async (f, list) => { await mk.setContent('<meta charset=utf-8>' + list.map(x => page1(...x)).join('')); await mk.pdf({ path: path.join(tmp, f) }); return path.join(tmp, f); };
const C = '장애인식개선교육';
const pdfs = [await pdf('a.pdf', [['홍길동', '지방행정주사보', '총무과', C, '2026년 10월 2일']]),
  await pdf('scan02.pdf', [['김영희', '', '총무과', C, '2026년 10월 5일']]),
  await pdf('c.pdf', [['박하나', '지방세무서기', '세무과', C, '2026년 10월 6일'], ['최두리', '지방행정서기보', '세무과', C, '2026년 10월 7일']])];
const wb = new ExcelJS.Workbook(), ws = wb.addWorksheet('제출양식'), B = { style: 'thin' };
[['법정의무교육 이수자 명단'], ['연번', '소 속', '직 급', '성  명', '교육명', '이 수 일', '연락처', '비 고'], [1, '총무과', '행정7급', '홍 길 동', null, null, '1234', '신규'], [2, '총무과', '행정9급', '김영희', null, null, '2345', null], [3, '총무과', '행정8급', '이몽룡', null, null, '3456', '휴직'], ['합계', null, null, null, null, null, null, null]]
  .forEach((r, i) => r.forEach((v, j) => { const c = ws.getCell(i + 1, j + 1); if (v !== null) c.value = v; c.font = { name: '돋움', size: 11 }; if (i) c.border = { top: B, bottom: B, left: B, right: B }; }));
ws.mergeCells('A1:H1'); const form = path.join(tmp, 'form.xlsx'); await wb.xlsx.writeFile(form);

const pg = await b.newPage({ viewport: { width: 1440, height: 900 }, acceptDownloads: true }); let errs = [];
pg.on('dialog', d => { console.log('DIALOG', d.message()); d.accept(); }); pg.on('pageerror', e => errs.push(e.message));
await pg.goto('file://' + dist + '#cert');
const fr = await (await pg.locator('#frame-cert').elementHandle()).contentFrame();
await fr.waitForSelector('#fileInput', { state: 'attached', timeout: 60000 }); await fr.waitForFunction(() => window.ExcelJS && window.pdfjsLib, null, { timeout: 60000 }); await pg.waitForTimeout(800);
await fr.setInputFiles('#fileInput', pdfs.map((f, i) => ({ name: ['총무과_수료증1.pdf', 'scan02.pdf', '붙임1. 묶음.pdf'][i], mimeType: 'application/pdf', buffer: fs.readFileSync(f) }))); await fr.setInputFiles('#tplFileInput', form); await fr.waitForSelector('#tplColsBtn:not([hidden])');
console.log(await fr.textContent('#tplCustomInfo')); if (shots) await pg.screenshot({ path: shots + '/cert1.png' });
await fr.click('#tplColsBtn'); if (shots) await pg.screenshot({ path: shots + '/cert2.png' });
const picks = await fr.$$eval('#colsBody select', x => x.map(s => s.value)); await fr.click('#colsSaveBtn');
await fr.click('#startBtn'); await fr.waitForFunction(() => document.querySelectorAll('#resultsTableBody tr').length === 4, null, { timeout: 30000 }).catch(async () => { console.log(errs, await fr.textContent('#logEl')); process.exit(1); }); await pg.waitForTimeout(1200);
const cells = await fr.$$eval('#resultsTableBody tr', t => t.map(r => [...r.children].map(c => c.querySelector('input') ? c.querySelector('input').value : c.textContent.trim()).slice(1, 8))); console.log(cells);
const [dl] = await Promise.all([pg.waitForEvent('download'), fr.click('#downloadBtn')]); const out = path.join(tmp, 'out.xlsx'); await dl.saveAs(out);
await pg.waitForTimeout(500); if (shots) { await pg.screenshot({ path: shots + '/cert3.png' }); fs.copyFileSync(out, shots + '/cert_out.xlsx'); }
const rep = await fr.textContent('#exportReport'); console.log(rep);
const w = new ExcelJS.Workbook(); await w.xlsx.readFile(out); const got = []; w.worksheets[0].eachRow(r => got.push(Array.from(r.values).slice(1).map(v => v === undefined ? null : v))); console.log(got);
await b.close(); fs.rmSync(tmp, { recursive: true });
const J = JSON.stringify, ok = !errs.length && J(picks) === J(['연번', '부서명', '직급', '성명', '과정명', '이수일', '', '비고'])
  && J(got[2]) === J([1, '총무과', '행정7급', '홍 길 동', C, '2026.10.02', '1234', '신규', 'o']) && J(got[3]) === J([2, '총무과', '행정9급', '김영희', C, '2026.10.05', '2345', null, 'o'])
  && J(got[4]) === J([3, '총무과', '행정8급', '이몽룡', null, null, '3456', '휴직', 'x']) && J(got[5].slice(0, 6)) === J([4, '세무과', '세무8급', '박하나', C, '2026.10.06']) && got[6][3] === '최두리' && got[7][0] === '합계' && /미제출 1명/.test(rep);
console.log(errs.join('\n'), ok ? 'CERT OK' : 'CERT FAIL'); process.exit(ok ? 0 : 1);
