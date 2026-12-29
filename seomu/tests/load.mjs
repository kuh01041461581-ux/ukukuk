// 각 도구에 가짜 자료를 넣어 '쓰는 중' 화면을 만든다 (e2e_screen.mjs 와 화면 찍기용)
import { createRequire } from 'module'; const require = createRequire(import.meta.url);
import path from 'path'; import fs from 'fs';
export const { chromium } = require(process.env.PW_PATH || 'playwright'); const X = require('xlsx'), ExcelJS = require('exceljs');
import { fileURLToPath } from 'url'; const T = path.dirname(fileURLToPath(import.meta.url)) + '/';
export const DIST = process.env.DIST || path.join(T, '../dist/서무종합프로그램.html');
/* 지도와 유가 서버는 시험에서 부르지 않는다. o.kakao = {km, toll, delay} 와 o.oil = {body, delay} 를 주면 가짜 답을 하고, 없으면 연결되지 않은 것으로 한다 */
export const OIL = JSON.stringify({ RESULT: { OIL: [['B027', '휘발유', '1700.12'], ['D047', '경유', '1600.40'], ['K015', 'LPG', '1050.10']].map(([PRODCD, PRODNM, PRICE]) => ({ TRADE_DT: '20261227', PRODCD, PRODNM, PRICE, DIFF: '0' })) } });
async function offline(ctx, o) {
  const say = (r, body) => r.fulfill({ status: 200, headers: { 'access-control-allow-origin': '*' }, contentType: 'application/json', body: typeof body === 'string' ? body : JSON.stringify(body) }).catch(() => {}), sleep = ms => new Promise(r => setTimeout(r, ms || 0));
  for (const h of ['www.opinet.co.kr', 'corsproxy.io', 'api.allorigins.win', 'api.codetabs.com']) await ctx.route(`**://${h}/**`, async r => { if (o.oil) await sleep(o.oil.delay); return o.oil && o.oil.body ? say(r, o.oil.body) : r.abort().catch(() => {}); });
  await ctx.route('**://dapi.kakao.com/**', r => { if (!o.kakao) return r.abort(); const q = new URL(r.request().url()).searchParams.get('query') || '', home = /익산/.test(q); return say(r, { documents: /없는/.test(q) ? [] : [{ address_name: q, place_name: q, road_address: { address_name: q + '로 1' }, road_address_name: q + '로 1', x: home ? '126.95' : '126.91', y: home ? '35.94' : '37.53' }] }); });
  await ctx.route('**://apis-navi.kakaomobility.com/**', async r => { if (!o.kakao || !o.kakao.km) return r.abort(); await sleep(o.kakao.delay); o.kakao.calls = (o.kakao.calls || 0) + 1; return say(r, { routes: [{ result_code: 0, summary: { distance: o.kakao.km * 1000, duration: 9000, fare: { toll: o.kakao.toll || 0, taxi: 0 } }, sections: [] }] }); });
  await ctx.route('**://nominatim.openstreetmap.org/**', r => o.kakao ? say(r, []) : r.abort());
}
export async function open(b, tab, o = {}) { // 도구 하나를 새 창에서 연다
  const ctx = await b.newContext({ viewport: { width: o.width || 1440, height: o.height || 900 }, timezoneId: 'Asia/Seoul', locale: 'ko-KR', acceptDownloads: true, deviceScaleFactor: o.dsf || 1, colorScheme: o.dark ? 'dark' : 'light' }); if (o.init) await ctx.addInitScript(o.init[0], o.init[1]); if (o.block) await ctx.route(o.block, r => r.abort()); await offline(ctx, o); // o.block: 처음부터 막을 주소
  const p = await ctx.newPage(); p.errs = []; p.on('pageerror', e => p.errs.push(e.message)); p.on('filechooser', () => {}); /* 파일 창 감시를 계속 켜 둔다. 켰다 끄는 틈에 가끔 놓친다 */ if (o.clock) await p.clock.setFixedTime(new Date(o.clock)); await p.goto('file://' + DIST + '#' + tab); if (o.storage) { await p.evaluate(s => { for (const k in s) localStorage.setItem(k, typeof s[k] === 'string' ? s[k] : JSON.stringify(s[k])); }, o.storage); await p.waitForTimeout(150); await p.reload(); } if (tab !== 'home') await p.waitForSelector(`#panel-${tab}.ready`, { state: 'attached', timeout: 30000 }); await p.waitForTimeout(o.wait || 2200);
  return { p, f: tab === 'home' ? null : await (await p.locator('#frame-' + tab).elementHandle()).contentFrame(), close: () => ctx.close() };
}
export const xl = (rows, n = 'a.xlsx') => { const w = X.utils.book_new(); X.utils.book_append_sheet(w, X.utils.aoa_to_sheet(rows), '시트1'); return { name: n, mimeType: 'application/octet-stream', buffer: X.write(w, { type: 'buffer', bookType: 'xlsx' }) }; };
export const raw = (f, n) => ({ name: n, mimeType: 'application/octet-stream', buffer: fs.readFileSync(path.join(T, f)) });
const N = ['홍길동', '김영희', '이몽룡', '성춘향', '박하나', '최두리', '정세종', '한가람', '오나라', '윤슬기'];
const R = ['행정6급', '행정7급', '시설7급', '행정8급', '사서8급', '행정9급', '학예연구사', '행정7급', '시설8급', '행정9급'];
export const load = {
  async home() {},
  async travel(p, f) {
    const rows = [['관내출장 월별집계'], ['연번', '소속/직급', '성명', '출장기간', '출장목적']]; let k = 1;
    N.forEach((n, i) => { for (let d = 1; d <= 3 + (i * 3) % 9; d++) { const dd = String(1 + (d * 2 + i) % 28).padStart(2, '0'); rows.push([k++, '문화유산과 ' + R[i], `${n}(id${i})`, `2026-09-${dd} 09:00 ~ 2026-09-${dd} ${d % 3 ? '14:00' : '11:30'}`, ['미륵사지 현장 점검', '왕궁리 유적 안내판 정비', '시설물 안전 점검'][i % 3]]); } });
    await f.locator('#fileInput').setInputFiles(xl(rows, '출장 월별집계(9월).xlsx')); await p.waitForTimeout(900);
    
    await f.locator('#orderFileInput').setInputFiles(xl([['연번', '성명', '은행명', '계좌번호'], ...N.slice(0, 8).map((n, i) => [i + 1, n, ['농협', '국민', '전북', '신한'][i % 4], `352-0${i}12-3456-7${i}`])], '지급대상자 목록.xlsx')); await p.waitForTimeout(700);
    await f.locator('#metaApproverRank').fill('행정6급'); await f.locator('#metaApproverName').fill('홍길동');
  },
  async meal(p, f) {
    const rows = [['No.', '근무일자', '부서', '직급', '성명', '휴일구분', '출근(실제)', '퇴근(실제)', '총초과(분)', '근무내역']]; let k = 1;
    N.forEach((n, i) => { for (let d = 1; d <= 6; d++) { const day = 1 + (d * 4 + i) % 28; rows.push([k++, `2026-09-${String(day).padStart(2, '0')}`, '문화유산과', R[i], n, d === 6 ? '휴일' : '평일', '09:00', d % 2 ? '20:40' : '19:10', 60 + d * 20, '전시 준비']); } });
    await f.locator('#fileInput').setInputFiles(xl(rows, '초과근무 내역(9월).xlsx')); await p.waitForTimeout(900);
    const t = f.locator('#vendorBody input[type=text]').first(); await t.fill('왕궁식당'); await f.locator('#vendorBody input[type=number]').first().fill('12');
    await f.locator('#addVendorBtn').click(); await f.locator('#vendorBody input[type=text]').nth(1).fill('미륵분식'); await f.locator('#vendorBody input[type=number]').nth(1).fill('8');
    await f.locator('#officerRank').fill('행정6급'); await f.locator('#officerName').fill('홍길동');
  },
  async outtrip(p, f, st) {
    await f.evaluate(([N, R]) => { staffDB = N.slice(0, 7).map((n, i) => ({ name: n, bureau: '문화교육국', position: R[i], dept: '문화유산과', bankCode: ['011', '004', '037', '088'][i % 4], bankName: ['농협은행', '국민은행', '전북은행', '신한은행'][i % 4], account: `352-0${i}12-3456-7${i}` })); saveStaff(); draw(); }, [N, R]);
    const D = (d, e = d, a = '09:00', b = '18:00') => `2026-09-${d} ${a} ~ 2026-09-${e} ${b}`, H = ['연번', '소속', '직급', '성명', '출장기간', '출장지', '출장목적', '교통수단'];
    await f.locator('#tripImportFile').setInputFiles(xl([['관외출장 집계표'], H, ...[[D('03'), '국가유산청(대전)', '미륵사지 정비사업 국비 협의', '관용차'], [D('08', '10'), '부산광역시 벡스코', '문화유산 산업전 참가', 'KTX'], [D('11'), '대한민국 국회', '2027년 국가예산 확보 건의', '자가용'], [D('11'), '대한민국 국회', '2027년 국가예산 확보 건의', '동승'], [D('15', '15', '13:00', '17:30'), '전북특별자치도청', '박물관 진흥계획 회의', '관용차'], [D('17', '18'), '세종특별자치시', '지방보조금 담당자 교육', '버스'], [D('22'), '국립중앙박물관', '소장유물 대여 협의', ''], [D('24'), '광주광역시', '유물 보존처리 자문', '관용차']].map((r, i) => [i + 1, '문화유산과', R[i], N[i], ...r])], '9월 관외출장 집계표.xlsx')); await f.waitForFunction(() => tripDB.length === 8);
    await f.evaluate(() => { const g = i => tripDB[i]; Object.assign(g(1), { trainFare: 73800, trainTicket: true, nights: 2, lodge: 154000, lodgeReceipt: true }); Object.assign(g(2), { distance: 402.6, toll: 18800, tollReceipt: true }); Object.assign(g(3), { distance: 402.6 }); Object.assign(g(5), { etcFare: 21600 }); changed(); }); await p.waitForTimeout(300);
  },
  async wage(p, f) {
    await f.waitForSelector('#f1', { state: 'attached' }); const tab = async n => { await f.locator('.wtabs .tabbtn[data-tab="' + n + '"]').click(); await p.waitForTimeout(150); };
    await tab('prep'); await f.locator('#ym').fill('2026-10'); await tab('files'); await f.locator('#f1').setInputFiles(raw('fixtures/roster.xlsx', '근로자 명부.xlsx')); await f.waitForSelector('#rosterT tbody tr', { timeout: 30000 });
    await f.locator('#f2').setInputFiles(raw('fixtures/insurance.xlsx', '4대보험 고지서.xlsx')); await f.waitForSelector('#insT tbody tr', { timeout: 30000 }); await p.waitForTimeout(500);
  },
  async imgzip(p, f) {
    const JSZip = require('jszip'); const z = await JSZip.loadAsync(fs.readFileSync(T + 'fixtures/daily.hwpx'));
    const jpg = await p.evaluate(() => { const c = document.createElement('canvas'); c.width = 2400; c.height = 1600; const x = c.getContext('2d'); const g = x.createLinearGradient(0, 0, 2400, 1600); g.addColorStop(0, '#89a'); g.addColorStop(1, '#452'); x.fillStyle = g; x.fillRect(0, 0, 2400, 1600); for (let i = 0; i < 9000; i++) { x.fillStyle = `hsl(${i * 7 % 360},50%,50%)`; x.fillRect(Math.random() * 2400, Math.random() * 1600, 14, 14); } return c.toDataURL('image/jpeg', .95).split(',')[1]; });
    for (let i = 1; i <= 4; i++) z.file(`BinData/image${i}.jpg`, Buffer.from(jpg, 'base64'));
    const buf = await z.generateAsync({ type: 'nodebuffer' });
    await f.locator('#fileInput').setInputFiles({ name: '미륵사지 정비 결과보고.hwpx', mimeType: 'application/octet-stream', buffer: buf }); await p.waitForTimeout(300); await f.locator('#runBtn').click(); await p.waitForTimeout(3500);
  },
  async blur(p, f) {
    await f.locator('#fileInput').setInputFiles(raw('fixtures/scan_signed.pdf', '청구서 스캔.pdf')); await p.waitForTimeout(900); await f.locator('#optFace').uncheck();
  },
  async blur2(p, f) { await f.locator('#runBtn').click(); await f.locator('#dlBtn').waitFor({ timeout: 90000 }); await p.waitForTimeout(500); },
  async stamp(p, f) {
    const png = await p.evaluate(() => { const c = document.createElement('canvas'); c.width = 700; c.height = 420; const x = c.getContext('2d'); x.fillStyle = '#fbfaf6'; x.fillRect(0, 0, 700, 420); x.fillStyle = '#222'; x.font = '26px sans-serif'; ['위와 같이 청구합니다.', '2026년 10월 2일', '익산시장 귀하'].forEach((t, i) => x.fillText(t, 60, 110 + i * 70)); x.strokeStyle = '#c4231f'; x.lineWidth = 9; x.beginPath(); x.arc(500, 220, 92, 0, 7); x.stroke(); x.fillStyle = '#c4231f'; x.font = 'bold 54px sans-serif'; x.fillText('홍길', 446, 214); x.fillText('동인', 446, 274); return c.toDataURL().split(',')[1]; });
    await f.locator('#file').setInputFiles({ name: '직인 스캔.png', mimeType: 'image/png', buffer: Buffer.from(png, 'base64') }); await p.waitForTimeout(1500);
  },
  async cert(p, f) { // 수료증 9개(글자 PDF, 두 사람 묶음, 스캔, 직급 없는 것, 두 번 넣은 것, 못 여는 것)와 10명 명단이 든 우리 부서 양식
    const mk = await p.context().newPage(), C = ['장애인식개선교육', '성희롱 예방교육', '청렴교육', '개인정보보호 교육'], ink = '<meta charset=utf-8><style>@page{size:A4;margin:0}body{margin:0;background:#fff}</style>';
    const one = (n, i, x = {}) => `<div style="box-sizing:border-box;width:794px;height:1122px;padding:26px;page-break-after:always"><div style="box-sizing:border-box;height:100%;border:7px double #9a8046;padding:80px 84px;font:19px/2.3 'Noto Sans CJK KR',sans-serif;color:#222"><h1 style="margin:0 0 46px;text-align:center;font-size:44px;letter-spacing:.5em">이수증</h1><p>소 속 : 익산시 ${x.d || '문화유산과'}</p>${x.g === '' ? '' : `<p>직 급 : ${x.g || R[i]}</p>`}<p>성 명 : ${n}</p><p>교육과정 : ${C[i % 4]}</p><p>교육기간 : 2026.10.01 ~ 2026.10.02</p><p style="margin-top:60px">위 사람은 위 과정을 이수하였기에 이 증서를 수여합니다.</p><p style="text-align:center;margin-top:60px">2026년 10월 ${i + 1}일</p><p style="text-align:center;font-size:26px">○○교육원장</p></div></div>`;
    const pdf = async (name, html) => { await mk.setContent(ink + html); return { name, mimeType: 'application/pdf', buffer: await mk.pdf({ printBackground: true, preferCSSPageSize: true }) }; }, files = [];
    for (const i of [0, 1, 2]) files.push(await pdf(`수료증_${N[i]}.pdf`, one(N[i], i))); files.push(await pdf('문화유산과 묶음.pdf', one(N[3], 3) + one(N[4], 4))); files.push(await pdf('이수증5.pdf', one(N[5], 5, { g: '' }))); files.push(await pdf('이수증0(다시).pdf', one(N[0], 0)));
    await mk.setViewportSize({ width: 794, height: 1122 }); for (const [i, d] of [[6, -1.2], [7, .8]]) { await mk.setContent(ink + `<div style="transform:rotate(${d}deg)">${one(N[i], i)}</div>`); files.push({ name: `스캔_${i}.jpg`, mimeType: 'image/jpeg', buffer: await mk.screenshot({ type: 'jpeg', quality: 80 }) }); }
    files.push({ name: '열리지 않는 수료증.pdf', mimeType: 'application/pdf', buffer: Buffer.from('%PDF-1.4 깨진 파일') }); await mk.close();
    const wb = new ExcelJS.Workbook(), ws = wb.addWorksheet('명단'), B = { style: 'thin' }; [['법정의무교육 이수자 명단'], ['연번', '소속', '직급', '성명', '교육명', '이수일', '비고'], ...N.map((n, i) => [i + 1, '문화유산과', R[i], n, null, null, null])].forEach((r, i) => r.forEach((v, j) => { const c = ws.getCell(i + 1, j + 1); if (v !== null) c.value = v; if (i) c.border = { top: B, bottom: B, left: B, right: B }; })); ws.mergeCells('A1:G1');
    await f.locator('#tplFileInput').setInputFiles({ name: '교육이수자명단(서식).xlsx', mimeType: 'application/octet-stream', buffer: Buffer.from(await wb.xlsx.writeBuffer()) }); await f.locator('#fileInput').setInputFiles(files);
    await f.waitForFunction(() => rows.length >= 10 && !run, null, { timeout: 90000 }); await p.waitForTimeout(300);
  },
  async bill(p, f) { // 상하수도 고지서 8장: 다섯 장은 제대로, 하나는 계좌를 못 읽음, 하나는 두 번 넣은 것, 하나는 안내문
    const B = [['금마도서관', '08/11~09/10', 48210], ['왕궁유적전시관', '08/11~09/10', 312450], ['황등면 공중화장실', '08/09~09/08', 17630], ['미륵사지 관리동', '08/11~09/10', 90480], ['함라한옥체험관', '08/10~09/09', 126900], ['고도리 관리초소', '08/11~09/10', 8240], ['금마도서관', '08/11~09/10', 48210], null];
    const answer = i => { const x = B[i], a = '790-0112-3450-' + (i === 6 ? 10 : 10 + i); return !x ? { 수전번호: '', 수용가명: '', 은행별계좌: [], 농협계좌번호: '', 총납부금액: '', 사용기간: '', 비고: '고지서 본문 아님' } : { 수전번호: '134-15' + (90 + i), 수용가명: x[0], 은행별계좌: i === 3 ? [] : [{ 은행: '전북은행', 계좌번호: '900-1' }, { 은행: '농 협', 계좌번호: a }], 농협계좌번호: i === 3 ? '' : a, 총납부금액: String(x[2]), 사용기간: x[1], 비고: i === 3 ? '농협 줄이 접혀 숫자가 보이지 않음' : '' }; };
    let n = 0; await p.route('https://generativelanguage.googleapis.com/**', async r => { const i = n++; await new Promise(q => setTimeout(q, 150)); await r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ candidates: [{ finishReason: 'STOP', content: { parts: [{ text: JSON.stringify(answer(i)) }] } }] }) }).catch(() => {}); });
    await f.locator('#apikey').fill('dummy'); await f.evaluate(() => { const e = document.querySelector('#pacing'); e.value = '0.3'; });
    const pic = i => p.evaluate(([x, i]) => {
      const c = document.createElement('canvas'); c.width = 1240; c.height = 1754; const g = c.getContext('2d'), T = (s, X, Y, z = 26, w = 400, col = '#223') => { g.fillStyle = col; g.font = `${w} ${z}px sans-serif`; g.fillText(s, X, Y); }, R = (X, Y, W, H, rows, cw) => { g.strokeStyle = '#5b7f95'; g.lineWidth = 2; g.strokeRect(X, Y, W, H * rows.length); rows.forEach((r, k) => { if (k) { g.beginPath(); g.moveTo(X, Y + H * k); g.lineTo(X + W, Y + H * k); g.stroke(); } g.fillStyle = '#e8f1f5'; g.fillRect(X + 1, Y + H * k + 1, cw - 2, H - 2); T(r[0], X + 14, Y + H * k + H / 2 + 9, 23, 500); T(r[1], X + cw + 16, Y + H * k + H / 2 + 9, 25); }); };
      g.fillStyle = '#fff'; g.fillRect(0, 0, 1240, 1754);
      if (!x) { T('상하수도 요금 납부 안내', 90, 150, 44, 700); for (let k = 0; k < 16; k++) T('자동이체를 신청하시면 매달 요금을 감면받을 수 있습니다. 가까운 은행에서 신청하세요.', 90, 260 + k * 62, 26); return c.toDataURL('image/jpeg', .85).split(',')[1]; }
      g.fillStyle = '#2d6f8e'; g.fillRect(0, 0, 1240, 130); T('상 · 하수도 요금 고지서', 70, 86, 50, 700, '#fff'); T('2026년 9월분', 960, 82, 30, 500, '#fff');
      R(70, 190, 1100, 62, [['수전번호', '134-15' + (90 + i)], ['수용가', x[0]], ['사용기간', x[1]], ['검침량', 20 + i * 7 + ' m3']], 220);
      R(70, 500, 520, 58, [['상수도', Math.round(x[2] * .55).toLocaleString()], ['하수도', Math.round(x[2] * .35).toLocaleString()], ['물이용부담금', Math.round(x[2] * .1).toLocaleString()], ['합계', x[2].toLocaleString()]], 210); R(650, 500, 520, 58, [['납기내', x[2].toLocaleString()], ['납기후', Math.round(x[2] * 1.03).toLocaleString()], ['납부기한', '2026-10-31'], ['체납액', '0']], 210);
      T('가상계좌로 내실 때', 70, 1070, 28, 600); R(70, 1095, 780, 56, [['전북은행', '900-1'], ['농 협', '790-0112-3450-' + (i === 6 ? 10 : 10 + i)]], 220); if (i === 3) { g.fillStyle = '#c9ccc9'; g.fillRect(300, 1152, 560, 60); }
      g.setLineDash([14, 10]); g.strokeStyle = '#99a'; g.beginPath(); g.moveTo(40, 1270); g.lineTo(1200, 1270); g.stroke(); g.setLineDash([]); T('수납은행보관용', 70, 1330, 28, 600); R(620, 1360, 550, 58, [['총납부금액', x[2].toLocaleString() + ' 원'], ['납부기한', '2026-10-31']], 230); return c.toDataURL('image/jpeg', .85).split(',')[1];
    }, [B[i], i]);
    const files = []; for (let i = 0; i < B.length; i++) files.push({ name: `스캔_${String(i + 1).padStart(3, '0')}.jpg`, mimeType: 'image/jpeg', buffer: Buffer.from(await pic(i), 'base64') });
    for (const x of files) { const k = await f.evaluate(() => rows.length); await f.locator('#fileInput').setInputFiles([x]); await f.waitForFunction(k => rows.length > k && !adding, k); await f.locator('#processBtn').click(); await f.waitForFunction(() => !run, null, { timeout: 20000 }); }
  }
};
