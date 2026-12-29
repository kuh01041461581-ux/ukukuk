// node seomu/tests/e2e_wage_more.mjs — 기간제 인부임: 점검에서 찾은 잘못이 되돌아오지 않는지 (가짜 이름만 씀)
// ONLY=번호,번호 로 골라 돌릴 수 있다. soffice 가 있으면 만든 엑셀의 수식도 다시 계산해 본다.
import { createRequire } from 'module'; const require = createRequire(import.meta.url);
import path from 'path'; import fs from 'fs'; import os from 'os'; import { execFileSync } from 'child_process';
import { chromium, open, raw, xl } from './load.mjs';
const X = require('xlsx'), ExcelJS = require('exceljs'), JSZip = require('jszip');
const J = JSON.stringify, only = (process.env.ONLY || '').split(',').filter(Boolean); let fails = 0, no = 0;
const ok = (c, m, got) => { console.log('  ' + (c ? 'PASS ' : 'FAIL ') + m + (c || got === undefined ? '' : '  ← ' + (typeof got === 'string' ? got : J(got)).slice(0, 700))); if (!c) fails++; };
const b = await chromium.launch({ env: { ...process.env, LC_ALL: 'C.UTF-8' } });
const ROSTER = raw('fixtures/roster.xlsx', '근로자 명부.xlsx'), BILL = raw('fixtures/insurance.xlsx', '4대보험 고지서.xlsx'), SCAN = raw('fixtures/scan_signed.pdf', '스캔.pdf');
const book = (sheets, name = 'a.xlsx') => { const w = X.utils.book_new(); for (const n in sheets) X.utils.book_append_sheet(w, X.utils.aoa_to_sheet(sheets[n]), n); return { name, mimeType: 'application/octet-stream', buffer: X.write(w, { type: 'buffer', bookType: 'xlsx' }) }; };
const src = X.read(BILL.buffer, { type: 'buffer' }), billOf = (pick, fn, name = '고지서.xlsx') => { const s = {}; src.SheetNames.filter(n => pick.some(k => n.includes(k))).forEach(n => { const r = X.utils.sheet_to_json(src.Sheets[n], { header: 1, defval: '' }); s[n] = fn ? fn(n, r) || r : r; }); return book(s, name); };
const ALL = ['건강', '국민연금', '고용', '산재'], H = ['성명', '주민등록번호', '은행', '계좌번호', '구분'];
const one = (kind = '평일', more = {}) => xl([[...H, ...Object.keys(more)], ['홍길동', '900101', '농협', '301-1111-2222-33', kind, ...Object.values(more)]], '명부.xlsx');

async function tool(ym = '2026-10', o = {}) {
  const t = await open(b, 'wage', o); t.errs = []; t.p.on('pageerror', e => t.errs.push(e.message)); await t.f.waitForFunction(() => !!window.__wage);
  t.tab = async n => { await t.f.click(`.wtabs .tabbtn[data-tab="${n}"]`); await t.p.waitForTimeout(80); };
  t.ym = async v => { await t.tab('prep'); await t.f.fill('#ym', v); await t.p.waitForTimeout(60); };
  t.idle = async (ms = 90000) => { await t.p.waitForTimeout(250); await t.f.waitForFunction(() => !/읽는 중|확인 중|준비 중|기다리는 중/.test(document.querySelector('#tab-files').textContent), null, { timeout: ms }); await t.p.waitForTimeout(120); };
  t.put = async (box, ...files) => { await t.tab('files'); await t.f.setInputFiles('#' + box, files); await t.idle(); };
  t.st = () => t.f.evaluate(() => __wage.state().workers.map(w => { const c = __wage.calc(w); return { n: w.name, id: w.id, b: w.birth8 || w.birth6, bank: w.bank, acct: w.account, kind: w.kind, dow: w.dow, hire: w.hire, end: w.end, days: c.days, joo: c.joo, wol: c.wolcha, base: c.basePay, gross: c.gross, health: c.ded.health, pension: c.ded.pension, employ: c.ded.employ, tax: c.ded.incomeTax, local: c.ded.localTax, net: c.net, codes: w.codes, extra: w.extraHours, leave: w.leaveBefore, ins: w.ins && w.ins.status }; }));
  t.open1 = async (n = 1) => { await t.tab('fix'); const id = (await t.st())[n - 1].id; if (await t.f.$(`tr.dt[data-w="${id}"][hidden]`)) await t.f.click(`tr.fx[data-w="${id}"] [data-tog]`); return `tr.dt[data-w="${id}"] `; };
  t.pick = async (n, d, c) => { const D = await t.open1(n); await t.f.click(D + `button[data-d="${d}"]`); await t.f.click(D + `.cpal [data-code="${c}"]`); };
  t.set = async (n, o) => { const D = await t.open1(n); for (const k in o) { await t.f.fill(D + `[data-o="${k}"]`, String(o[k])); } await t.p.waitForTimeout(30); };
  t.log = () => t.f.$eval('#allOut', e => e.innerText.replace(/\s+/g, ' ')); t.toast = () => t.p.$$eval('.toast', a => a.map(x => x.textContent).join(' / '));
  t.dlg = () => t.p.evaluate(() => { const m = document.querySelector('#msgBg'); return m && m.classList.contains('open') ? m.innerText : ''; });
  t.checks = async () => { await t.tab('docs'); return t.f.$eval('#checks', e => e.innerText); };
  t.save = async sel => { await t.tab('docs'); const [d] = await Promise.all([t.p.waitForEvent('download', { timeout: 60000 }), t.f.click(sel)]); return fs.readFileSync(await d.path()); };
  if (ym) await t.ym(ym); return t;
}
const V = c => c.formula ? c.result : c.value; // c.value.result 는 0 이면 비어 있다
const readX = async buf => { const w = new ExcelJS.Workbook(); await w.xlsx.load(buf); return w; };
let office = null; try { execFileSync('soffice', ['--version'], { stdio: 'pipe' }); office = 'soffice'; } catch (e) {}
async function recalc(buf) { // 저장된 결과값과 다시 계산한 값이 다른 칸
  if (!office) return []; const w = await readX(buf), was = {}; w.eachSheet(s => s.eachRow(r => r.eachCell(c => { if (c.formula) { was[s.name + '!' + c.address] = c.result; c.value = { formula: c.formula }; } })));
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'wage-')); fs.writeFileSync(dir + '/a.xlsx', Buffer.from(await w.xlsx.writeBuffer())); execFileSync(office, ['--headless', '--convert-to', 'xlsx:Calc MS Excel 2007 XML', '--outdir', dir + '/o', dir + '/a.xlsx'], { stdio: 'pipe' });
  const n = await readX(fs.readFileSync(dir + '/o/a.xlsx')); fs.rmSync(dir, { recursive: true }); return Object.keys(was).filter(k => { const i = k.lastIndexOf('!'), v = V(n.getWorksheet(k.slice(0, i)).getCell(k.slice(i + 1))), a = was[k]; return typeof a === 'number' && typeof v === 'number' ? Math.abs(a - v) > .005 : String(a ?? '') !== String(v ?? ''); });
}
async function T(name, fn) { no++; if (only.length && !only.includes(String(no))) return; console.log(no + '. ' + name); const opened = []; const mk = async (...a) => { const t = await tool(...a); opened.push(t); return t; }; try { await fn(mk); } catch (e) { ok(false, '끝까지 가지 못함: ' + e.message.split('\n')[0]); } for (const t of opened) { if (t.errs.length && !t.quiet) ok(false, '스크립트 오류', t.errs); await t.close(); } }
const nets = a => a.map(w => w.net).join();

await T('보험별로 나뉜 고지서 두 파일', async mk => {
  const t = await mk(); await t.put('fAll', ROSTER, billOf(['건강', '국민연금'], null, '건강 연금.xlsx'), billOf(['고용', '산재'], null, '고용 산재.xlsx'));
  ok(nets(await t.st()) === '1575650,618320,1584720', '두 파일을 합쳐 계산', nets(await t.st()));
  await t.put('f2', billOf(['건강', '국민연금'], null, '건강 연금.xlsx')); ok(nets(await t.st()) === '1575650,618320,1584720', '한 파일만 다시 넣어도 두 번 더하지 않음', nets(await t.st()));
  const u = await mk(); await u.put('fAll', ROSTER, billOf(['건강', '국민연금'])); ok(/고용보험.*없어 0원/.test(await u.checks()), '빠진 보험은 받기 전에 알림', await u.checks());
});
await T('생년월일 머리글이 다른 고지서', async mk => {
  const t = await mk(); await t.put('fAll', ROSTER, billOf(ALL, (n, r) => /건강/.test(n) && r.map(x => x.map(c => String(c).replace(/\s/g, '') === '생년월일' ? '주민등록번호' : c))));
  ok((await t.st())[0].net === 1575650, '건강보험료를 찾음', (await t.st())[0]);
});
await T('엉뚱한 엑셀을 고지서 상자에', async mk => {
  const t = await mk(); await t.put('fAll', ROSTER, BILL); await t.put('f2', xl([['품명', '수량'], ['종이', 3]], '물품.xlsx'));
  ok(/읽지 못함.*물품\.xlsx.*찾지 못했습니다/.test(await t.log()), '읽지 못한 까닭을 적음', await t.log());
  ok(nets(await t.st()) === '1575650,618320,1584720' && !/0원입니다/.test(await t.checks()), '먼저 넣은 고지서는 그대로', await t.checks());
});
await T('다른 달 스캔', async mk => {
  const t = await mk('2026-12'); await t.put('f1', ROSTER); const was = await t.st(); await t.put('f4', SCAN); const now = await t.st();
  ok(J(now) === J(was) && now[0].gross === 1789260, '12월 근무일을 건드리지 않음', now[0]);
  await t.f.click('#scanYm'); await t.p.waitForTimeout(200); const o = await t.st(); ok(o[0].days === 17 && o[1].days === 9 && (await t.f.inputValue('#ym')) === '2026-10', '10월로 바꾸면 도장대로 17일', o[0]);
  await t.ym('2026-12'); ok((await t.st())[0].gross === 1789260, '다시 12월로 오면 12월 그대로');
});
await T('달을 바꾸면 그 달에 고친 값은 따라오지 않음', async mk => {
  const t = await mk(); await t.put('f1', ROSTER); await t.set(1, { days: 16, extra: 5, tax: 3000 }); const oct = (await t.st())[0];
  await t.f.click(await t.open1(1) + 'button[data-d="2026-10-14"]'); await t.ym('2026-11'); const nov = (await t.st())[0];
  ok(nov.gross === 1503580 && nov.tax === 8920 && nov.extra === 0, '11월은 자동 계산 1,503,580 / 8,920', nov); await t.tab('fix'); ok(!(await t.f.$('.cpal')), '열려 있던 날짜 고르기는 닫힘');
  await t.ym('2026-10'); const back = (await t.st())[0]; ok(back.gross === oct.gross && back.tax === 3000 && back.extra === 5, '10월로 돌아오면 고친 값이 그대로', back);
  await t.tab('fix'); ok(await t.f.$eval('tr.fx [data-b="gross"]', e => e.classList.contains('ed')), '고친 표시가 있음');
});
await T('명부를 다시 넣어도 고친 것이 남음', async mk => {
  const t = await mk(); await t.put('fAll', ROSTER, BILL); await t.pick(1, '2026-10-14', 'X'); await t.pick(1, '2026-10-15', 'L'); await t.set(1, { extra: 2, otherAllow: 30000, tax: 9999, ins_health0: 70000, leaveBefore: 3 });
  await t.tab('files'); await t.f.selectOption('#rosterT tbody tr:nth-child(3) [data-f="kind"]', 'custom'); const was = await t.st(); await t.put('f1', ROSTER); const now = await t.st();
  ok(J(now) === J(was), '근무 기호, 금액, 소득세, 보험료, 요일, 연차', [was[0], now[0], now[2]]);
  await t.tab('files'); await t.f.setInputFiles('#f1', xl([H, ['홍길동', '', '농협', '301-1', '평일'], ['홍길동', '', '농협', '301-2', '평일']])); for (let i = 0; i < 40 && !(await t.dlg()); i++) await t.p.waitForTimeout(100);
  ok(/지금 명부에 없는 사람/.test(await t.dlg()), '겹치는 사람이 없으면 더할지 바꿀지 물음', await t.dlg()); await t.p.click('#msgAlt'); await t.idle(); await t.set(1, { basePay: 1000000 });
  const two = await t.st(); ok(two.length === 2 && two[0].base === 1000000 && two[1].base === 1353240, '이름이 같은 두 사람은 따로', two.map(w => w.base));
});
await T('손으로 고친 보험료', async mk => {
  const t = await mk(); await t.put('fAll', ROSTER, BILL); await t.tab('files'); await t.f.fill('#insT tbody tr:nth-child(1) [data-k="health0"]', '80000');
  await t.f.fill('#rosterT tbody tr:nth-child(3) [data-f="name"]', '이중복가'); await t.f.click('#btnAddW'); await t.f.type('#rosterT tbody tr:nth-child(4) [data-f="name"]', '박'); await t.put('f2', BILL); ok((await t.st())[0].health === 80000, '다른 사람을 고치거나 고지서를 다시 넣어도 80,000', (await t.st())[0].health);
  await t.f.fill('#insT tbody tr:nth-child(1) [data-k="health0"]', ''); ok((await t.st())[0].health === 65070, '지우면 고지서 값으로', (await t.st())[0].health);
  const u = await mk(); await u.put('f1', one()); const auto = (await u.st())[0]; await u.set(1, { ins_health0: 65070 }); const typed = (await u.st())[0];
  ok(auto.employ === 14880 && typed.employ === 14880 && typed.net === 1560770, '고지서 없이 건강보험만 적어도 고용보험 어림은 그대로', typed); await u.f.click(await u.open1(1) + '[data-reset]'); await u.p.waitForTimeout(60); ok((await u.st())[0].net === auto.net, '모두 자동 계산으로 누르면 처음 값');
});
await T('명부 두 개, 파일 여러 개', async mk => {
  const t = await mk(); await t.put('fAll', xl([H, ['홍길동', '900101', '농협', '301-1', '평일'], ['김영희', '910202', '농협', '301-2', '평일']], '평일 명부.xlsx'), xl([H, ['박철수', '920303', '국민은행', '123-1', '주말']], '주말 명부.xlsx'));
  ok((await t.st()).map(w => w.n).join() === '홍길동,김영희,박철수', '두 명부의 사람이 모두 있음', (await t.st()).map(w => w.n));
  ok((await t.f.$eval('.tabbtn.active', e => e.dataset.tab)) === 'fix', '모두 읽으면 급여 확정으로');
});
await T('명부가 아닌 엑셀', async mk => {
  const t = await mk(); await t.put('f1', ROSTER); await t.put('fAll', xl([['과목', '예산액'], ['인건비', 3000000], ['재료비', 200000], ['여비', 100000]], '예산표.xlsx'));
  ok((await t.st()).map(w => w.n).join() === '홍평일,김주말,이중복' && /읽지 못함.*예산표/.test(await t.log()), '명부를 덮어쓰지 않고 읽지 못했다고 함', await t.log()); ok((await t.f.$eval('.tabbtn.active', e => e.dataset.tab)) === 'files', '읽지 못했으면 다음으로 넘어가지 않음');
  await t.put('fAll', { name: '깨진.xlsx', mimeType: 'application/octet-stream', buffer: Buffer.from('not a workbook, just text') }, { name: '문서.hwpx', mimeType: 'application/octet-stream', buffer: Buffer.from('PK') }); ok((await t.st()).length === 3 && (await t.log()).match(/읽지 못함/g)?.length === 2, '깨진 파일과 한글 파일', await t.log());
  const pay = await t.save('#btnXlsx'); await t.put('f1', { name: '지급명세서.xlsx', mimeType: 'application/octet-stream', buffer: pay }); const a = await t.st(); ok(a.map(w => w.n).join() === '홍평일,김주말,이중복' && a[0].acct === '1021-01-0000001', '이 프로그램이 만든 지급명세서를 넣으면 근로자만', a.map(w => [w.n, w.acct]));
});
await T('빈 명부 양식', async mk => {
  const t = await mk(); await t.tab('files'); const [d] = await Promise.all([t.p.waitForEvent('download'), t.f.click('#btnTpl')]); const wb = X.read(fs.readFileSync(await d.path()));
  X.utils.sheet_add_aoa(wb.Sheets[wb.SheetNames[0]], [['홍길동', '900101', '농협', '301-1111-2222-33', '평일', 2, 1, '2026-10-15', '', 5000, '']], { origin: 'A2' }); await t.put('f1', { name: '명부.xlsx', mimeType: 'application/octet-stream', buffer: X.write(wb, { type: 'buffer', bookType: 'xlsx' }) });
  const w = (await t.st())[0]; ok(w.hire === '2026-10-15' && w.days === 10 && w.tax === 5000, '계약 시작일과 소득세를 읽음', w);
});
await T('스캔: 다른 사람, 순서, 여러 파일', async mk => {
  const t = await mk(); await t.put('f1', xl([H, ['강평일', '900101', '농협', '301-1111-2222-33', '평일']])); await t.put('f4', SCAN); ok((await t.st())[0].days === 18 && /이름이 비슷함|근무 요일로 짐작/.test(await t.f.$eval('#scanT', e => e.innerText)), '이름이 다른 사람은 자동으로 바꾸지 않음', (await t.st())[0].days);
  const u = await mk(); await u.put('f4', SCAN); ok(/명부가 비어 있습니다/.test(await u.f.$eval('#scanOut', e => e.innerText)), '스캔만 넣었을 때 안내'); await u.put('f1', ROSTER); let a = await u.st(); ok(a[0].days === 17 && /도장대로 자동 반영/.test(await u.f.$eval('#scanT', e => e.innerText)), '명부를 나중에 넣어도 도장대로 17일', a[0].days);
  await u.pick(1, '2026-10-14', 'O'); await u.tab('files'); ok(/지금 근무일과 다름/.test(await u.f.$eval('#scanT tbody tr', e => e.innerText)), '근무일을 고치면 대조표도 따라감'); await u.f.click('#rosterT tbody tr:nth-child(2) [data-del]'); await u.p.click('#msgOk'); await u.p.waitForTimeout(100); await u.f.click('#scanApplyAll'); await u.p.waitForTimeout(100); a = await u.st(); ok(a.length === 2 && a[0].days === 17, '한 명을 뺀 뒤에도 모두 도장대로 맞추기', a.map(w => w.days));
  await u.put('f4', { ...SCAN, name: '스캔 둘.pdf' }); ok((await u.f.evaluate(() => __wage.scans().length)) === 8, '스캔을 더 넣으면 앞의 쪽이 남음', await u.f.evaluate(() => __wage.scans().length)); await u.put('f4', { ...SCAN, name: '스캔 둘.pdf' }); ok((await u.f.evaluate(() => __wage.scans().length)) === 8, '같은 파일을 다시 넣으면 겹치지 않음');
});
await T('글자 인식 부품을 내려받지 못함', async mk => {
  const t = await mk(); await t.p.route(/tesseract/, r => r.abort()); await t.put('f1', ROSTER); await t.put('f4', SCAN); const s = await t.f.$eval('#scanOut', e => e.innerText); ok(/내려받지 못해/.test(s), '이름을 못 읽은 까닭을 알림', s.slice(0, 200)); ok((await t.st())[0].days === 18, '짐작으로는 자동 반영하지 않음');
});
await T('연차가 있을 때 같은 근무일수를 적으면', async mk => {
  const t = await mk(); await t.put('f1', one()); await t.pick(1, '2026-10-14', 'A'); const auto = (await t.st())[0]; await t.set(1, { days: auto.days }); ok((await t.st())[0].base === auto.base && auto.base === 1353240, '기본급이 줄지 않음', [(await t.st())[0].base, auto.base]);
  await t.set(1, { days: 10 }); ok(/10일로 적었는데 달력은 17일/.test(await t.checks()), '달력과 다르면 알림', await t.checks());
});
await T('납부서: 이름이 같은 두 사람, 두 파일', async mk => {
  const page = (k, amt, who, g) => `<div style="page-break-after:always"><h2>세입세출외현금 납부서</h2><p>금${amt.toLocaleString('ko-KR')}원(금일만이천이십원)</p><p>정리구분 보관금-${k}</p><p>건 명 2026년 구춘포역사 기간제근로자 10월분 인부임(${who}:${g.toLocaleString('ko-KR')}원)</p></div>`;
  const t = await mk(), mkPdf = async (h, name) => { const p = await t.p.context().newPage(); await p.setContent('<meta charset="utf-8">' + h); const buffer = await p.pdf({ format: 'A4' }); await p.close(); return { name, mimeType: 'application/pdf', buffer }; };
  await t.put('f1', xl([H, ['홍길동', '700101', '농협', '301-1', '평일'], ['홍길동', '800202', '국민은행', '123-1', '평일']])); await t.set(2, { basePay: 1299300 });
  await t.put('f3', await mkPdf(page('소득세', 7520, '홍길동', 1600000) + page('지방소득세', 750, '홍길동', 1600000), '나.pdf'), await mkPdf(page('소득세', 12100, '홍길동', 1653940) + page('지방소득세', 1210, '홍길동', 1653940), '가.pdf'));
  ok((await t.f.$$eval('#noticeOut tbody tr', a => a.length)) === 2, '두 파일 모두 남음'); await t.f.click('#btnFillTax'); await t.p.waitForTimeout(80); const a = await t.st(); ok(a[0].tax === 12100 && a[0].local === 1210 && a[1].tax === 7520 && a[1].local === 750, '급여액이 같은 사람에게 넣음', a.map(w => [w.gross, w.tax, w.local]));
  await t.put('fAll', await mkPdf('<h1>근무 안내</h1><p>각 부서는 참고하시기 바랍니다.</p>', '공문.pdf')); ok(/읽지 못함|✗/.test(await t.log()) && /공문/.test(await t.log()), '관계없는 PDF는 읽지 못했다고 함', await t.log());
});
await T('받기 전에 확인', async mk => {
  const t = await mk(); await t.put('fAll', xl([[...H, '계약시작', '계약종료'], ['홍길동', '900101', '없는은행', '301-1', '평일', '2026-10-20', '2026-10-01'], ['김영희', '', '농협', '', '평일', '2026-01-02', '2026-12-31'], ['홍평일', '510203', '농협', '301-3', '평일', '2026-01-06', '2026-09-30']]), BILL); const c = await t.checks();
  ok(/홍길동: 계약 종료일이 시작일보다 빠릅니다/.test(c) && /홍길동: "없는은행"/.test(c), '계약일과 은행', c); ok(/김영희: 생년월일이 없어/.test(c) && /김영희: 계좌번호가 비어/.test(c) && /김영희: 고지서에서 찾지 못해/.test(c), '생년월일, 계좌, 고지서', c); ok(/홍평일: 근무일이 0일/.test(c) && /홍평일: 실지급액이 -/.test(c), '근무일 0일과 음수 지급액', c); ok(/건강보험료.*보낼 계좌가 비어/.test(c), '보험료 보낼 계좌', c);
  await t.f.locator('#checks li', { hasText: '김영희: 계좌번호' }).locator('button').click(); await t.p.waitForTimeout(150); ok(await t.f.evaluate(() => document.activeElement.dataset.f === 'account' && document.querySelector('#tab-files').classList.contains('active')), '고치러 가기: 계좌 칸으로'); const ih = await t.f.evaluate(async () => { const r = await __wage.buildIhojo(); return [r.rows, r.warn.join('|')]; }); ok(/홍평일: 실지급액이 -/.test(ih[1]), '이호조에서 뺀 사람을 알림', ih);
});
await T('명부 기억하기', async mk => {
  const t = await mk(); await t.put('f1', ROSTER); await t.f.fill('#rosterT tbody tr:nth-child(1) [data-f="account"]', '999-1'); await t.set(1, { leaveBefore: 4 }); await t.p.waitForTimeout(80); const mem = () => t.f.evaluate(() => localStorage.getItem('seomu_wage_roster_v1')); ok(/999-1/.test(await mem()) && /"leaveBefore":4/.test(await mem()) && !/510203-?\d/.test(await mem()), '고친 계좌와 연차를 기억', await mem());
  await t.p.reload(); await t.p.waitForTimeout(2500); const f = await (await t.p.locator('#frame-wage').elementHandle()).contentFrame(); await f.waitForFunction(() => window.__wage && __wage.state().workers.length); ok((await f.evaluate(() => __wage.state().workers[0].account)) === '999-1', '다시 열어도 그대로'); await f.click('.wtabs [data-tab="files"]'); await f.click('#forgetRoster'); await f.fill('#rosterT tbody tr:nth-child(1) [data-f="bank"]', '농협'); await t.p.waitForTimeout(80); ok(!(await f.evaluate(() => localStorage.getItem('seomu_wage_roster_v1'))), '지운 뒤에 고쳐도 다시 저장되지 않음');
});
await T('서류 한꺼번에 받기', async mk => {
  const t = await mk(); await t.put('fAll', ROSTER, BILL); await t.tab('docs'); const got = []; t.p.on('download', d => got.push(d.suggestedFilename())); await t.f.click('#btnMakeAll'); await t.f.click('#btnMakeAll', { force: true, noWaitAfter: true, timeout: 2000 }).catch(() => {}); for (let i = 0; i < 60; i++) { await t.p.waitForTimeout(250); if (await t.dlg()) await t.p.click('#msgOk'); if (/서류 \d개를 내려받았습니다/.test(await t.toast())) break; } ok(got.length === 5, '두 번 눌러도 다섯 개', got);
  const u = await mk('2026-10', { block: /exceljs/ }); await u.put('fAll', ROSTER, BILL); await u.tab('docs'); await u.f.click('#btnMakeAll'); let m = ''; for (let i = 0; i < 80 && !/만들지 못한/.test(m); i++) { await u.p.waitForTimeout(250); m = await u.dlg(); if (/빈칸이나/.test(m)) await u.p.click('#msgOk'); } ok(/만들지 못한 서류/.test(m) && /지급명세서/.test(m), '못 만든 서류를 알림', m);
});
await T('지급하는 달을 지움', async mk => { const t = await mk(); await t.put('f1', ROSTER); await t.tab('prep'); await t.f.fill('#ym', ''); await t.f.focus('#hourly'); await t.p.waitForTimeout(80); ok((await t.f.inputValue('#ym')) === '2026-10' && (await t.st())[0].days === 18, '쓰던 달로 되돌아옴', await t.f.inputValue('#ym')); });
await T('저장이 막힌 브라우저', async mk => {
  const t = await mk(null, { init: [() => { const s = Storage.prototype.setItem; Storage.prototype.setItem = function (k, v) { if (/seomu_wage/.test(k)) throw new Error('QuotaExceededError'); return s.call(this, k, v); }; }, null] }); await t.put('f1', ROSTER); ok(!(await t.f.isChecked('#keepRoster')) && /저장을 막고/.test(await t.toast()), '기억하지 못한다고 말하고 표시를 끔', await t.toast()); await t.f.click('#keepRoster'); await t.p.waitForTimeout(100); ok(/저장을 막고/.test(await t.dlg()), '다시 켜도 기억할 수 없다고 말함', await t.dlg());
});
await T('계산 근거와 화면이 같은 말', async mk => {
  const t = await mk(); await t.tab('prep'); await t.f.fill('#snackPerDay', '5000'); await t.f.selectOption('#taxPct', '80'); await t.put('f1', one()); await t.pick(1, '2026-10-14', 'A'); await t.set(1, { days: 16 }); const D = await t.open1(1), why = await t.f.$$eval(D + '[data-b="why"] li', a => a.map(x => x.textContent)), w = (await t.st())[0], f = k => why.find(x => x.startsWith(k)) || '';
  ok(new RegExp('= ' + w.base.toLocaleString('ko-KR') + '원').test(f('기본급')) && /유급 119시간/.test(f('기본급')), '기본급: 시간과 금액이 맞음', f('기본급')); ok(/16일 × 5,000원 = 80,000원/.test(f('간식비')), '간식비: 날수 × 단가', f('간식비'));
  const m = /구간, 가족 1명이면 ([\d,]+)원 × 80% = ([\d,]+)원/.exec(f('소득세')); ok(m && Math.floor(+m[1].replace(/,/g, '') * .8 / 10) * 10 === +m[2].replace(/,/g, '') && +m[2].replace(/,/g, '') === w.tax, '소득세: 표의 값 × 80%', f('소득세'));
  const ph = await t.f.$eval(D + '[data-o="basePay"]', e => e.placeholder); ok(ph === w.base.toLocaleString('ko-KR'), '기본급 칸의 흐린 숫자 = 지금 금액', [ph, w.base]); const u = await mk(); await u.put('f1', one('주말')); await u.open1(1); ok(!/0~0원|~0원 구간/.test(await u.f.$eval('[data-b="why"]', e => e.textContent)), '0~0원 구간이라고 적지 않음');
});
await T('미리보기는 고친 값을 따라감', async mk => { const t = await mk(); await t.put('f1', one()); await t.tab('docs'); await t.f.click('#btnPvClaim'); await t.p.waitForTimeout(80); const a = await t.f.$eval('.previewbox', e => e.innerText); await t.set(1, { basePay: 1000000 }); await t.tab('docs'); const c = await t.f.$eval('.previewbox', e => e.innerText); ok(/1,653,940/.test(a) && /1,300,700/.test(c), '청구금액이 바뀜', c.slice(0, 200)); });
await T('지급명세서 엑셀', async mk => {
  const t = await mk(); await t.tab('prep'); await t.f.fill('#snackPerDay', '5000'); await t.put('fAll', xl([[...H, '계약시작', '계약종료'], ['홍평일', '510203', '전북은행', '1021-01-0000001', '평일', '2026-01-06', '2026-12-31'], ['김주말', '980706', '카카오뱅크', '3333-21-0000002', '주말', '2026-01-01', '2026-12-31'], ['최그만', '910202', '하나은행', '123-456789-12345', '평일', '2026-01-02', '2026-10-15'], ['박중간', '900101', '신한은행', '110-123-456789', '평일', '2026-10-15', '2027-06-30']]), BILL);
  await t.pick(1, '2026-10-09', 'W'); await t.set(2, { juPay: 60140 }); await t.set(3, { extra: 2.5, holidayBonus: 100000 }); const s = await t.st(), buf = await t.save('#btnXlsx'), wb = await readX(buf), a = wb.getWorksheet('임금지급 명세서'), bk = wb.getWorksheet('은행이체(개인별)');
  const rows = []; for (let r = 8; r < 30; r++) { const c = V(a.getCell('C' + r)); if (/^(소계|기본|특별|수당)$/.test(c)) rows.push([r, String(c), V(a.getCell('K' + r)) || 0, V(a.getCell('I' + r)) || 0]); } const blocks = []; rows.forEach(r => { if (r[1] === '소계') blocks.push([]); blocks.at(-1).push(r); });
  ok(blocks.length === 4 && blocks.every((x, i) => x[0][2] === s[i].gross && x.slice(1).reduce((n, y) => n + y[2], 0) === s[i].gross), '줄마다 더하면 소계 = 화면의 산출액', blocks); ok(blocks[0].some(x => x[1] === '수당' && x[2] > 0), '수당이 줄로 보임', blocks[0]);
  const g3 = blocks[2]; ok(g3[0][3] === 2.5 && a.getCell('I' + g3[0][0]).numFmt === '0.0' && V(a.getCell('I5')) === 2.5, '추가근무 2.5시간이 소계와 합계에', [g3, V(a.getCell('I5'))]);
  const last = rows.at(-1)[0], line = c => (a.getCell(c + last).border || {}).bottom?.style; ok('ABCKNRX'.split('').every(c => line(c)), '마지막 근로자 아래 줄이 이어짐', 'ABCKNRX'.split('').map(line)); ok(V(bk.getCell('D8')) === s[0].net && V(bk.getCell('D9')) === s[1].net, '은행이체 금액 = 실지급액');
  const per = n => wb.worksheets.find(w => w.name.startsWith(n)); ok(/10\. 1\. ~ 10\. 15\./.test(V(per('최그만').getCell('B4'))) && /10\. 15\. ~ 10\. 31\./.test(V(per('박중간').getCell('B4'))), '그만둔 사람과 새로 온 사람의 기간', [V(per('최그만').getCell('B4')), V(per('박중간').getCell('B4'))]);
  const p1 = per('홍평일'), col = c => { let n = 0; for (let r = 11; r <= 16; r++) n += +V(p1.getCell(c + r)) || 0; return n; }; ok(col('D') === s[0].gross && V(p1.getCell('D10')) === s[0].gross && /휴일수당/.test(V(p1.getCell('A15'))), '개인별 명세서에도 수당 줄', [col('D'), s[0].gross, V(p1.getCell('A15'))]); const diff = await recalc(buf); ok(!diff.length, office ? '다시 계산해도 같은 값' : '(soffice 없음: 다시 계산은 건너뜀)', diff);
});
await T('직접 적은 금액이 있는 엑셀', async mk => {
  for (const [k, o] of [['주말', { wolchaPay: 60140 }], ['주말', { joo: 1 }], ['평일', { basePay: 1000000 }], ['평일', { extraPay: 33000 }], ['평일', { juUnit: 50000 }], ['평일', { days: 15.5 }]]) { const t = await mk(); await t.put('f1', one(k)); await t.set(1, o); const w = (await t.st())[0], buf = await t.save('#btnXlsx'), s = (await readX(buf)).getWorksheet('임금지급 명세서'), d = await recalc(buf); ok(V(s.getCell('K8')) === w.gross && V(s.getCell('K5')) === w.gross && V(s.getCell('R8')) === w.net && !d.length, k + ' ' + J(o) + ' 화면 = 파일', [w.gross, V(s.getCell('K8')), V(s.getCell('K5')), w.net, V(s.getCell('R8')), d]); }
});
await T('그 밖의 서류', async mk => {
  const bill = book({ '건강보험': [['2026년 10월 건강보험 고지내역'], [], ['성명', '생년월일', '취득일자', '건강고지보험료', '장기요양고지보험료', '근로자총부담금', '사업장부담금'], ['홍길동', '900101', '2026-01-02', 59450, 7690, 67140, 67140]] }); const t = await mk(); await t.put('fAll', one('평일', { '계약종료': '2026-10-28' }), bill);
  await t.pick(1, '2026-10-13', 'H'); await t.pick(1, '2026-10-14', 'L'); await t.pick(1, '2026-10-10', 'W'); await t.set(1, { ins_health0: 0 }); const r = X.utils.sheet_to_json(X.read(await t.save('#btnInsangse')).Sheets['인건비상세'], { header: 1 })[1]; ok(r[7] === 0 && r[8] === 0, '인건비상세: 건강보험이 음수가 되지 않음', r);
  const xml = await (await JSZip.loadAsync(await t.save('#btnHwpxDaily'))).file('Contents/section0.xml').async('string'); ok(['반차', '휴일근무', '지각'].every(k => xml.includes(k)), '한글 일일점검부에 반차, 휴일근무, 지각'); const cl = await t.f.evaluate(() => __wage.claimHtml(__wage.state().workers[0])); ok(/10\.1\. ~ 10\.28\./.test(cl), '청구서의 사역기간', cl.match(/10\.1\. ~[^<]*/)?.[0]); ok(/print-color-adjust:\s*exact/.test(await t.f.evaluate(() => [...document.querySelectorAll('style')].map(s => s.textContent).join(''))), '인쇄할 때 빗금과 바탕색을 남김');
});
await T('고지서의 취득일', async mk => {
  const ins = (hire, name) => book({ '건강보험': [['2026. 10. 건강보험 고지내역'], [], ['연번', '성명', '생년월일', '취득일자', '근로자총부담금', '사업장부담금'], [1, '홍길동', '900101', hire, 50000, 50000]] }, name), see = async t => { const w = (await t.st())[0]; await t.tab('files'); return [w.hire, w.days, await t.f.inputValue('#rosterT [data-f="hire"]')]; };
  const t = await mk(); await t.put('f1', one()); const plain = (await t.st())[0].days; await t.put('f2', ins('2026-10-19', '잘못 넣은 고지서.xlsx')); let s = await see(t); ok(s[0] === '2026-10-19' && s[1] < plain && s[2] === '2026-10-19', '채용일이 비어 있으면 고지서의 취득일을 쓴다', s);
  ok(/취득일/.test(await t.f.$eval('#rosterT [data-f="hire"]', e => e.title)), '고지서에서 왔다고 알려 준다');
  await t.f.click('#chip2 button'); await t.p.waitForTimeout(200); s = await see(t); ok(s[0] === '' && s[1] === plain && s[2] === '', '그 고지서를 빼면 채용일도 비운다', s);
  await t.put('f2', ins('2026-10-19', 'a.xlsx')); await t.put('f2', ins('2026-10-05', 'b.xlsx')); s = await see(t); ok(s[0] === '2026-10-05', '고지서를 바꾸면 새 취득일로', s);
  await t.p.waitForTimeout(500); ok(!/2026-10-05/.test(await t.f.evaluate(() => JSON.stringify({ ...localStorage }))), '기억하는 명부에는 넣지 않는다');
  await t.f.fill('#rosterT [data-f="hire"]', '2026-10-12'); await t.f.click('#chip2 button'); await t.p.waitForTimeout(200); s = await see(t); ok(s[0] === '2026-10-12', '직접 적은 채용일은 고지서를 빼도 그대로', s);
});
await T('같은 이름인데 산재 고지서에 생년월일이 없을 때', async mk => {
  const t = await mk(), ins = book({ '건강보험': [['2026. 10. 건강보험 고지내역'], [], ['연번', '성명', '생년월일', '근로자총부담금', '사업장부담금'], [1, '홍길동', '800101', 50000, 50000], [2, '홍길동', '900202', 20000, 20000], [3, '김영희', '850505', 30000, 30000]], '산재보험료': [['2026. 10. 산재보험료 고지내역'], [], ['연번', '근로자명', '보험료합계'], [1, '홍길동', 14000], [2, '홍길동', 5000], [3, '김영희', 7000]] });
  await t.put('f1', xl([H, ['홍길동', '800101', '농협', '301-1', '평일'], ['홍길동', '900202', '국민', '402-2', '주말'], ['김영희', '850505', '국민', '5', '평일']], '명부.xlsx')); await t.put('f2', ins);
  const row = i => t.f.$eval(`#insT tbody tr:nth-child(${i})`, e => e.innerText.replace(/\s+/g, ' ')), er = () => t.f.evaluate(() => __wage.state().workers.map(w => __wage.calc(w).er.accident));
  ok(J(await er()) === '[0,0,7000]', '누구 것인지 모르는 금액은 넣지 않는다', await er()); ok(/산재/.test(await row(1)) && /19,000/.test(await row(1)) && !/산재/.test(await row(3)), '고지서 표에 까닭과 합계를 적는다', await row(1));
  let c = await t.checks(); ok((c.match(/산재보험/g) || []).length >= 2 && /19,000/.test(c), '확인할 것에 나온다', c); await t.tab('files'); const box = i => t.f.locator('#insT tbody tr').nth(i).locator('[data-k="accident"]'); await box(0).fill('14000'); await box(1).fill('5000'); c = await t.checks();
  ok(!/19,000/.test(c) && J(await er()) === '[14000,5000,7000]', '직접 적으면 사라진다', c);
});
await T('엑셀 날짜로 저장된 고지서', async mk => {
  const D = (y, m, d) => (Date.UTC(y, m - 1, d) - Date.UTC(1899, 11, 30)) / 864e5, ws = X.utils.aoa_to_sheet([['2026. 10. 건강보험 고지내역'], [], ['연번', '성명', '생년월일', '취득일자', '근로자총부담금', '사업장부담금'], [1, '홍길동', D(1990, 1, 1), D(2026, 10, 5), 50000, 50000]]); ws.C4.z = 'yyyy-mm-dd'; ws.D4.z = 'm/d/yy';
  const w = X.utils.book_new(); X.utils.book_append_sheet(w, ws, '건강보험'); const t = await mk(); await t.put('f1', one()); await t.put('f2', { name: '고지서.xlsx', mimeType: 'application/octet-stream', buffer: X.write(w, { type: 'buffer', bookType: 'xlsx' }) }); const s = (await t.st())[0]; ok(s.ins === 'ok' && s.health === 50000 && s.hire === '2026-10-05', '생년월일과 취득일을 읽는다', s);
});
await T('열 이름을 모르는 고지서', async mk => {
  const t = await mk(), pen = h => ['성명', '생년월일', h, '사용자부담금'], ins = h => book({ '건강보험': [['2026. 10. 건강보험 고지내역'], [], ['성명', '생년월일', '근로자총부담금', '사업장부담금'], ['홍길동', '900101', 50000, 50000]], '국민연금': [['2026. 10. 국민연금 고지내역'], [], pen(h), ['홍길동', '900101', 70000, 80000]] });
  await t.put('f1', one()); await t.put('f2', ins('본인 몫')); let say = await t.f.$eval('#insInfo', e => e.innerText); ok(/국민연금 시트에서 본인 부담금 열을 찾지 못해 0원으로 둡니다/.test(say) && /적어 주세요/.test(say) && !/국민연금이 없어/.test(say), '본인 몫 열을 못 찾으면 알린다', say); let c = await t.checks(); ok(/국민연금 시트에서 본인 부담금 열/.test(c), '확인할 것에도 나온다', c);
  await t.tab('files'); await t.f.fill('#insT [data-k="pension0"]', '70000'); c = await t.checks(); ok(!/국민연금 시트/.test(c) && (await t.st())[0].pension === 70000, '직접 적으면 사라진다', c); const u = await mk(); await u.put('f1', one()); await u.put('f2', ins('근로자부담금')); ok((await u.st())[0].pension === 70000 && !/국민연금 시트/.test(await u.f.$eval('#insInfo', e => e.innerText)), '흔한 다른 이름은 읽는다', (await u.st())[0]);
});
await T('달을 바꾸면 그 달에만 쓰는 값', async mk => {
  const t = await mk(); await t.put('f1', one('평일', { '소득세': 12340 })); ok((await t.st())[0].tax === 12340, '명부의 소득세를 쓴다'); await t.ym('2026-11'); const say = await t.toast(); ok((await t.st())[0].tax !== 12340 && /홍길동/.test(say) && /10월/.test(say), '다음 달에는 쓰지 않고, 그렇다고 알려 준다', say);
  await t.ym('2026-10'); ok((await t.st())[0].tax === 12340, '달을 되돌리면 그대로 있다'); const u = await mk(); await u.put('f1', one()); await u.ym('2026-11'); ok(!/홍길동/.test(await u.toast()), '고친 값이 없으면 알리지 않는다', await u.toast());
});
await T('두 달에 걸친 주의 주휴수당', async mk => {
  const t = await mk('2026-12'); await t.put('f1', one()); let D = await t.open1(); const joo = async () => (await t.st())[0].joo, why = () => t.f.$eval(D + '[data-b="why"]', e => e.innerText.replace(/\s+/g, ' '));
  ok(await joo() === 5 && /12월 29일~1월 1일 주는 12월에 시작해 여기에 넣었습니다\. 1월 1일에 결근하면 빼야 합니다/.test(await why()), '12/29~1/1 주는 12월분에 넣고 까닭을 보여 준다', [await joo(), await why()]);
  ok(!/시작한 주/.test(await t.checks()), '결근이 없으면 확인 목록에 올리지 않는다', await t.checks());
  await t.set(1, { joo: 4 }); ok(!/여기에 넣었습니다/.test(await why()), '주수를 직접 적으면 그 설명은 사라진다', await why()); await t.set(1, { joo: '' });
  await t.ym('2027-01'); await t.f.fill('#hourly', '10740'); D = await t.open1(); ok(await joo() === 4 && /1월 1일은 12월에 시작한 주라 12월분에 넣습니다/.test(await why()), '1월은 4주이고 1/1 은 12월분이라고 알린다', [await joo(), await why()]);
  await t.pick(1, '2027-01-01', 'X'); const c = await t.checks(); ok(/홍길동: 1월 1일 결근으로 12월에 시작한 주\(12월 29일~1월 1일\)를 다 채우지 못했습니다/.test(c) && await joo() === 4, '1/1 결근을 적으면 12월분에 넣은 주휴수당을 빼라고 알린다', c);
  await t.f.locator('#checks li', { hasText: '시작한 주' }).locator('[data-fix]').click(); await t.p.waitForTimeout(150); ok(await t.f.evaluate(() => document.activeElement.getAttribute('data-o')) === 'joo', '고치러 가기 → 주휴 주수 칸');
  await t.set(1, { joo: 3 }); ok(!/시작한 주/.test(await t.checks()), '주수를 적으면 알림이 없어진다', await t.checks());
  await t.ym('2026-12'); ok(await joo() === 4, '아직 12월분을 만들기 전이면 12월에서 바로 빠진다', await joo());
  const u = await mk('2026-12'); await u.put('f1', one('주말')); D = await u.open1(); ok((await u.st())[0].joo === 0 && !/시작한 주|시작해/.test(await u.f.$eval(D + '[data-b="why"]', e => e.innerText)), '주말 근로자(주 14시간)에게는 나오지 않는다');
});
await T('계약이 주 중간에 끝나는 마지막 주', async mk => {
  const list = (...a) => xl([[...H, '계약시작', '계약종료'], ...a.map(([n, s, e, k = '평일'], i) => [n, '90010' + (i + 1), '농협', '301-1111-2222-3' + i, k, s, e])], '명부.xlsx'), whyOf = async (t, n = 1) => t.f.$eval(await t.open1(n) + '[data-b="why"]', e => e.innerText.replace(/\s+/g, ' '));
  const t = await mk('2026-12'); await t.put('f1', list(['홍길동', '2026-03-03', '2026-12-31'], ['이평일', '2026-10-05', '2026-12-31'], ['박계속', '2026-03-03', '2027-02-28'], ['김주말', '', '2026-12-31', '주말']));
  let s = await t.st(); ok(s.map(w => w.joo).join() === '4,4,5,0' && s[0].gross === 1729120 && s[2].gross === 1789260, '12월 31일(목)에 끝나면 4주, 이어지면 5주', s.map(w => [w.n, w.joo, w.gross]));
  ok(/12월 29일~31일 주는 계약이 12월 31일에 끝나 넣지 않았습니다\. 그 주 일요일까지 이어져야 생깁니다/.test(await whyOf(t)), '계산 근거에 까닭을 보여 준다', await whyOf(t));
  let c = await t.checks(); ok(/마지막 주 주휴수당을 뺀 사람: 홍길동, 이평일\. 이어서 재계약했으면 계약 종료일을 고치세요/.test(c) && !/박계속|김주말/.test(c), '뺀 사람만 한 줄로 모아 알린다', c);
  await t.f.locator('#checks li', { hasText: '마지막 주' }).locator('[data-fix]').click(); await t.p.waitForTimeout(150); ok(await t.f.evaluate(() => document.activeElement.getAttribute('data-f')) === 'end', '고치러 가기 → 계약 종료일 칸');
  await t.f.evaluate(() => { const i = document.activeElement; i.value = '2027-12-31'; i.dispatchEvent(new Event('input', { bubbles: true })); i.dispatchEvent(new Event('change', { bubbles: true })); }); await t.p.waitForTimeout(150);
  s = await t.st(); c = await t.checks(); ok(s[0].joo === 5 && /뺀 사람: 이평일\./.test(c), '재계약한 종료일로 고치면 다시 5주', [s[0], c]); await t.set(2, { joo: 4 }); ok(!/마지막 주/.test(await t.checks()), '주수를 적으면 알림이 없어진다', await t.checks());
  const u = await mk('2026-10'); await u.put('f1', list(['홍길동', '2026-03-03', '2026-10-01'])); s = (await u.st())[0]; c = await u.checks();
  ok(s.joo === 0 && s.days === 1 && /홍길동: 계약이 10월 1일에 끝나 9월에 시작한 주\(9월 29일~10월 1일\)를 다 채우지 못했습니다\. 9월분에 그 주 주휴수당을 넣었으면 이번 달 주휴 주수를 -1로 고치세요/.test(c), '지난달에 넣은 주가 퇴직으로 깨지면 얼마로 고칠지 알린다', [s, c]);
  await u.set(1, { joo: -1, wolcha: 0 }); s = (await u.st())[0]; ok(s.gross === 75180 - 60140 && !/시작한 주/.test(await u.checks()), '-1주로 적으면 그만큼 빠진다', s);
  const x = await u.save('#btnXlsx'), w = await readX(x), sh = w.worksheets[0]; let sum = null; sh.eachRow(r => r.eachCell(q => { if (V(q) === 15040) sum = q.address; })); ok(sum && !(await recalc(x)).length, '뺀 주도 명세서 합계와 수식에 맞게 들어간다', [sum, await recalc(x)]);
  const v = await mk('2026-10'); await v.put('f1', list(['홍길동', '2026-08-01', '2026-10-31'], ['이평일', '2026-08-03', '2026-10-31'])); s = await v.st();
  ok(s.map(w => w.joo).join() === '4,3' && /마지막 주는 10월 31일에 계약이 끝나지만, 시작일부터 7일씩 세면 한 주가 차서 넣었습니다/.test(await whyOf(v)) && !/7일씩/.test(await whyOf(v, 2)), '토요일에 시작한 계약은 7일씩 세어 마지막 주가 차면 넣는다', [s.map(w => w.joo), await whyOf(v)]);
});
await T('월차는 한 달을 채운 다음 날에도 계약이 이어질 때만', async mk => {
  const list = (...a) => xl([[...H, '계약시작', '계약종료'], ...a.map(([n, s, e, k = '평일'], i) => [n, '90010' + (i + 1), '농협', '301-1111-2222-3' + i, k, s, e])], '명부.xlsx'), whyOf = async (t, n = 1) => t.f.$eval(await t.open1(n) + '[data-b="why"]', e => e.innerText.replace(/\s+/g, ' '));
  const again = async (t, ym) => { await t.p.reload(); await t.p.waitForSelector('#panel-wage.ready', { state: 'attached' }); t.f = await (await t.p.locator('#frame-wage').elementHandle()).contentFrame(); await t.f.waitForFunction(() => window.__wage && __wage.state().workers.length); await t.p.waitForTimeout(300); if (ym) await t.ym(ym); };
  const at = { clock: '2026-12-26T10:00:00+09:00' }, wol = async t => (await t.st()).map(w => w.wol).join();
  const t = await mk('2026-12', at); await t.put('f1', list(['홍길동', '2026-10-01', '2026-12-31'], ['이평일', '2026-10-15', '2026-12-31'], ['박계속', '2026-10-01', '2027-02-28'], ['최신규', '2026-12-08', '2027-03-31'], ['정일년', '2026-01-01', '2027-12-31'], ['김주말', '2026-10-01', '2026-12-31', '주말']));
  ok(await wol(t) === '0,1,1,0,0,0', '12월 31일에 끝나는 계약은 12월 월차가 없고, 이어지거나 달 중간에 채용했으면 있다', await wol(t));
  const say = []; for (const n of [1, 2, 3, 4, 5]) say.push((await whyOf(t, n)).match(/월차수당(.*?)(?=[가-힣]*보험|소득세|$)/)[1]);
  ok(/없음\(계약이 12월 31일에 끝남\. 한 달을 채운 다음 날에도 계약이 이어져야 생김\)/.test(say[0]) && /채용 뒤 2번째 달을 개근해 1일 × 60,140원/.test(say[1]) && /채용 뒤 3번째 달을 개근해 1일/.test(say[2]) && /없음\(채용한 지 아직 한 달이 안 됨\)/.test(say[3]) && /입사 1년까지 11일을 다 채움/.test(say[4]), '있고 없는 까닭을 계산 근거에 보여 준다', say);
  await t.tab('files'); const deal = await t.f.$$eval('#contractT tbody tr', a => a.map(r => (r.innerText.match(/계약 동안 (\d+)일/) || [])[1])); ok(J(deal) === J(['2', '2', '4', '3', '11', null]), '계약 표에 계약 기간 동안의 월차 일수를 보여 준다', deal);
  let c = await t.checks(); ok(/이번 달 월차를 뺀 사람: 홍길동, 이평일\. 이어서/.test(c) && !/비어 있는 사람/.test(c), '뺀 사람을 한 줄로 알린다', c);
  await t.pick(1, '2026-12-10', 'A'); c = await t.checks(); ok(/홍길동: 이번 달에 생기는 월차보다 연차를 1일 더 썼습니다/.test(c), '월차가 없는 달에 연차를 쓰면 알린다', c);
  await t.f.locator('#checks li', { hasText: '더 썼습니다' }).locator('[data-fix]').click(); await t.p.waitForTimeout(150); ok(await t.f.evaluate(() => document.activeElement.getAttribute('data-o')) === 'leaveBefore', '고치러 가기 → 남은 연차 칸');
  await t.set(1, { leaveBefore: 1 }); ok(!/더 썼습니다/.test(await t.checks()), '남은 연차를 적으면 알림이 없어진다', await t.checks());
  await t.set(1, { wolcha: 1 }); c = await t.checks(); ok((await t.st())[0].wol === 1 && /마지막 주 주휴수당을 뺀 사람/.test(c) && !/월차를 뺀/.test(c), '일수를 직접 적으면 그대로 쓰고 알림에서 뺀다', c);
  const x = await t.save('#btnXlsx'), bad = await recalc(x); ok(!bad.length, '명세서 엑셀을 다시 계산해도 같다', bad);
  await t.tab('prep'); await t.f.selectOption('#leaveMode', 'accrue'); ok(/이번 달에 생긴 연차는 없고\(채용한 지 아직 한 달이 안 됨\) 0일을 써서 0일 남음/.test(await whyOf(t, 4)), '모아 두는 방식에서도 까닭을 보여 준다', await whyOf(t, 4));
  /* 지난달 결근: 채용일이 1일이 아니면 한 달이 두 달력에 걸친다 */
  const u = await mk('2026-11', at); await u.put('f1', list(['홍길동', '2026-10-15', '2027-03-31'], ['이평일', '2026-10-15', '2027-03-31'], ['박계속', '2026-10-15', '2027-03-31']));
  await u.pick(1, '2026-11-10', 'X'); await u.pick(1, '2026-11-20', 'X'); await u.pick(2, '2026-11-20', 'X'); await u.pick(3, '2026-11-20', 'A'); ok(await wol(u) === '0,0,1', '11월에 결근하면 11월 월차에서 뺀다', await wol(u));
  ok(/이 달에 결근이 있음\. 11월 20일 결근으로 다음 달에도 없음/.test(await whyOf(u, 1)) && /이 달에 결근이 있음\)/.test(await whyOf(u, 2)), '다음 달에서도 빠질 결근이면 미리 알린다', [await whyOf(u, 1), await whyOf(u, 2)]);
  const mem = () => u.f.evaluate(() => JSON.parse(localStorage.getItem('seomu_wage_roster_v1')).map(o => (o.miss || []).join()).join('/')); await u.p.waitForTimeout(80);
  ok(await mem() === '2026-11-10,2026-11-20/2026-11-20/', '결근한 날짜만 명부와 함께 기억한다(연차는 아니다)', await mem());
  await again(u); ok(await wol(u) === '0,1,1', '다시 열어 12월을 만들어도 지난달 결근을 안다', [await wol(u), await u.st()]);
  ok(/11월 15일~12월 14일 중 11월 20일에 결근이 있음/.test(await whyOf(u, 1)) && /11월 20일 결근은 지난달 월차에서 이미 빼서 이번 달은 1일/.test(await whyOf(u, 2)), '12월 계산 근거에 지난달 결근을 보여 준다', [await whyOf(u, 1), await whyOf(u, 2)]);
  await u.pick(3, '2026-12-22', 'X'); ok(await wol(u) === '0,1,0', '한 달을 채운 뒤에 결근해도 그 달에서 뺀다', await wol(u)); await again(u);
  ok((await u.st())[2].codes['2026-12-22'] === undefined && /\/2026-12-22$/.test(await mem()) && await wol(u) === '0,1,1', '이번 달 달력에는 되살리지 않고 기억만 한다', [await mem(), (await u.st())[2]]);
  await u.ym('2027-01'); ok(await wol(u) === '1,1,1' && /12월 22일 결근은 지난달 월차에서 이미 빼서/.test(await whyOf(u, 3)), '달을 넘기면 그 결근을 쓴다', [await wol(u), await whyOf(u, 3)]);
  await u.ym('2026-11'); await u.tab('fix'); const D = await u.open1(1); await u.f.click(D + '[data-calreset]'); await u.p.waitForTimeout(80); ok(await mem() === '/2026-11-20/2026-12-22' && await wol(u) === '1,0,1', '결근을 지우면 기억에서도 지운다', [await mem(), await wol(u)]);
  await u.tab('files'); await u.f.click('#keepRoster'); await u.p.waitForTimeout(80); ok(await u.f.evaluate(() => localStorage.getItem('seomu_wage_roster_v1')) === null, '기억하기를 끄면 모두 지운다');
  /* 날짜가 비어 있으면 알린다 */
  const v = await mk('2026-12', at); await v.put('f1', list(['홍길동', '', '2026-12-31'], ['이평일', '2026-10-15', ''], ['김주말', '', '', '주말'])); c = await v.checks();
  ok(/계약 시작일이나 종료일이 비어 있는 사람: 홍길동, 이평일\. 두 날짜가 있어야/.test(c), '날짜가 비어 있으면 확인 목록에 올린다', c); ok(await wol(v) === '0,1,0' && /계약 시작일이 비어 있어 매달 1일부터 셈/.test(await whyOf(v)), '채용일이 없으면 1일에 채용한 것으로 세고 그렇다고 적는다', [await wol(v), await whyOf(v)]);
  await v.checks(); await v.f.locator('#checks li', { hasText: '비어 있는 사람' }).locator('[data-fix]').click(); await v.p.waitForTimeout(150); ok(await v.f.evaluate(() => document.activeElement.getAttribute('data-f')) === 'hire', '고치러 가기 → 채용일 칸');
});
await b.close(); console.log(fails ? 'WAGE MORE FAIL ' + fails : 'WAGE MORE OK'); process.exit(fails ? 1 : 0);
