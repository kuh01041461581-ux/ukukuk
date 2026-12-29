// node seomu/tests/e2e_bill.mjs — 고지서 인식: 금액 읽기, 손으로 고친 값 지키기, 멈추기, 여러 PDF 차례, 오류 안내, 원본과 맞춰 보기, 이호조 엑셀
// (AI 는 부르지 않고 가짜 답을 준다. ONLY=1,5 로 골라 돌릴 수 있다)
import { createRequire } from 'module'; const require = createRequire(import.meta.url);
import { open, chromium } from './load.mjs'; import fs from 'fs'; const ExcelJS = require('exceljs');
const ONLY = (process.env.ONLY || '').split(',').filter(Boolean), want = i => !ONLY.length || ONLY.includes(String(i));
let bad = 0; const ok = (n, c, x) => { if (!c) bad++; console.log((c ? '  ok  ' : '  NG  ') + n, c ? '' : x === undefined ? '' : JSON.stringify(x).slice(0, 900)); };
const b = await chromium.launch({ env: { ...process.env, LC_ALL: 'C.UTF-8' } }), sleep = ms => new Promise(r => setTimeout(r, ms));
const GEM = 'https://generativelanguage.googleapis.com/**', CLA = 'https://api.anthropic.com/**', J = (status, o, headers = {}) => ({ status, contentType: 'application/json', headers: { 'access-control-allow-origin': '*', 'access-control-allow-headers': '*', ...headers }, body: typeof o === 'string' ? o : JSON.stringify(o) });
const gem = t => J(200, { candidates: [{ finishReason: 'STOP', content: { parts: [{ text: typeof t === 'string' ? t : JSON.stringify(t) }] } }] }), cla = t => J(200, { content: [{ type: 'thinking', thinking: '' }, { type: 'text', text: typeof t === 'string' ? t : JSON.stringify(t) }], stop_reason: 'end_turn' });
const WATER = (n = 1, o = {}) => ({ 수전번호: '134-159' + n, 수용가명: '왕궁도서관', 은행별계좌: [{ 은행: '전북은행', 계좌번호: '999-1' }, { 은행: '농 협', 계좌번호: `790-1111-2222-3${n}` }], 농협계좌번호: `790-1111-2222-3${n}`, 총납부금액: String(12340 + n), 사용기간: '06/16~07/15', 비고: '', ...o });

/* ---------- 시험 자료 ---------- */
const mk = await b.newPage();
const png = (name, text = name) => mk.evaluate(t => { const c = document.createElement('canvas'); c.width = 900; c.height = 1270; const x = c.getContext('2d'); x.fillStyle = '#fff'; x.fillRect(0, 0, 900, 1270); x.fillStyle = '#123'; x.font = '40px sans-serif'; for (let i = 0; i < 20; i++) x.fillText(t + ' ' + i, 60, 80 + i * 60); return c.toDataURL().split(',')[1]; }, text).then(s => ({ name, mimeType: 'image/png', buffer: Buffer.from(s, 'base64') }));
const pdf = async (name, n, t = name) => { await mk.setContent('<meta charset=utf-8>' + Array.from({ length: n }, (_, i) => `<h1 style="page-break-after:always;font:60px sans-serif">${t} ${i + 1}</h1>`).join('')); return { name, mimeType: 'application/pdf', buffer: await mk.pdf() }; };
const [A, B2, C, D, E] = await Promise.all(['가.png', '나.png', '다.png', '라.png', '마.png'].map(n => png(n)));

/* ---------- 도구 다루기 ---------- */
let p, f, close, calls, errs, answer;
async function start(o = {}) {
  if (close) await close(); const r = await open(b, 'bill', o); ({ p, f } = r); close = r.close; calls = []; errs = []; p.on('pageerror', e => errs.push(e.message));
  answer = o.answer || (n => gem(WATER(n)));
  for (const [host, who] of [[GEM, 'gemini'], [CLA, 'claude']]) await p.route(host, async q => { if (q.request().method() === 'OPTIONS') return q.fulfill(J(204, '')); const n = calls.push({ who, t: Date.now(), url: q.request().url(), body: JSON.parse(q.request().postData()) }), a = await answer(n, q); if (a === 'cut') return q.abort('internetdisconnected'); if (a) await q.fulfill(a).catch(() => {}); });
  if (o.key !== false) await key();
}
const key = async (k = 'dummy-key', pace = '0.5') => { await f.fill('#apikey', k); await f.evaluate(() => { document.querySelector('#advancedDetails').open = true; }); await f.fill('#pacing', pace); await f.locator('#pacing').blur(); };
const put = async (fs_, ms = 500) => { await f.setInputFiles('#fileInput', fs_); await sleep(ms); };
const go = async () => { await f.click('#processBtn'); await sleep(150); };
const each = async fs_ => { for (const x of fs_) { await put([x], 250); await go(); await idle(); } }; /* 몇 번째 답이 어느 고지서 것인지 분명해야 할 때: 한 장씩 읽는다 */
const idle = (ms = 60000) => f.waitForFunction(() => typeof run !== 'undefined' && !run && !rows.some(r => r.busy), null, { timeout: ms });
const cells = () => f.evaluate(() => rows.map(r => ({ id: r.id, name: r.name, page: r.page, state: stateOf(r), why: r.why || '', ...r.data })));
const text = s => f.evaluate(s => { const e = document.querySelector(s); return !e || !e.checkVisibility() ? '' : e.innerText; }, s);
const cell = (i, k) => f.locator(`#bodyRows tr.a:nth-of-type(${i * 2 - 1}) [data-key="${k}"]`);
const message = () => p.evaluate(() => document.querySelector('.msg-bg.open') ? document.querySelector('.msg-bg.open').innerText : ''), press = async (id = '#msgOk') => { await p.click(id); await sleep(200); };
const toast = () => p.evaluate(() => (document.querySelector('.toast') || {}).innerText || '');
const save = async (say) => { const w = p.waitForEvent('download', { timeout: 20000 }); await f.click('#exportBtn'); if (say) { await sleep(300); await press(say); } const d = await w, wb = new ExcelJS.Workbook(); await wb.xlsx.readFile(await d.path()); const ws = wb.worksheets[0], out = []; for (let i = 2; i <= ws.rowCount; i++) { const v = []; for (let c = 1; c <= 22; c++) v.push(ws.getCell(i, c).value); if (v.some(x => x != null)) out.push(v); } return { name: d.suggestedFilename(), wb, ws, rows: out }; };
const reuse = fn => fn().catch(e => ok('시험이 끝까지 돌아감', false, String(e).slice(0, 400)));

if (want(1)) await reuse(async () => { console.log('1) 금액과 계좌: 여러 모양으로 온 답'); 
  const T = ['12,340원 (납기후 12,700원)', '₩12,340-', 12340, '1 2,3', 0, '']; await start({ answer: n => gem(WATER(n, { 총납부금액: T[n - 1], 수용가명: n === 6 ? '' : '왕궁도서관' })) });
  await each([A, B2, C, D, E, await png('바.png')]); const c = await cells(), won = v => +String(v).replace(/,/g, '');
  ok('납기내 금액만 읽음', won(c[0].supply) === 12340, c[0].supply); ok('원 표시·줄표 떼기', won(c[1].supply) === 12340, c[1].supply); ok('숫자로 온 답', won(c[2].supply) === 12340, c[2].supply);
  ok('0원은 확인 필요', c[4].state === 'check' && /0원/.test(await f.evaluate(() => sayOf(rows[4]).join(' '))), c[4]); ok('금액이 없으면 확인 필요', c[5].state === 'check', c[5]); ok('계좌는 농협 줄만', c.every((r, i) => r.account === '790-1111-2222-3' + (i + 1)), c.map(r => r.account));
  ok('이유가 표에 보임', /금액/.test(await text('#bodyRows')), await text('#bodyRows'));
  await cell(3, 'supply').fill('1,000원'); await cell(3, 'supply').blur(); ok('손으로 적은 "1,000원"도 숫자로', won((await cells())[2].supply) === 1000 && await cell(3, 'supply').inputValue() === '1,000', (await cells())[2].supply); ok('오류 없음', !errs.length, errs); });

if (want(2)) await reuse(async () => { console.log('2) 손으로 고친 값은 다시 읽어도 그대로');
  await start({ answer: n => gem(WATER(n, n === 2 ? { 농협계좌번호: '', 은행별계좌: [], 비고: '농협 줄이 흐림' } : {})) }); await each([A, B2, C]); let c = await cells(); ok('계좌를 못 읽은 줄은 확인 필요', c[1].state === 'check' && c[0].state === 'ok', c.map(r => r.state));
  await cell(2, 'account').fill('790-9999-8888-77'); await cell(2, 'account').blur(); await f.click('#todo .link, #todo button'); await sleep(300); await f.click('#lookOk'); await sleep(300); ok('채우고 확인하면 완료', (await cells())[1].state === 'ok', (await cells())[1]); if (await f.evaluate(() => document.querySelector('#look').classList.contains('active'))) await p.keyboard.press('Escape');
  await put([D]); const n0 = calls.length; await go(); await idle(); c = await cells(); ok('새로 넣은 한 장만 읽음', calls.length - n0 === 1, calls.length - n0); ok('고친 계좌 그대로', c[1].account === '790-9999-8888-77' && c[1].state === 'ok', c[1]);
  await cell(1, 'account').fill('790-7777-7777-77'); await cell(1, 'account').blur(); await f.click('#bodyRows tr.a:nth-of-type(1) [data-act=again]'); await sleep(300); await idle(); ok('다시 읽기를 눌러도 고친 칸 그대로', (await cells())[0].account === '790-7777-7777-77', (await cells())[0].account); });

if (want(3)) await reuse(async () => { console.log('3) 읽는 동안에도 적을 수 있음');
  await start({ answer: async n => { await sleep(700); return gem(WATER(n)); } }); await put([A, B2, C, D, E]); await go(); await sleep(300); const x = cell(4, 'memo'); await x.click(); for (const ch of '홍길동과장입니다') { await p.keyboard.type(ch); await sleep(330); }
  ok('글자가 끊기지 않음', (await cells())[3].memo === '홍길동과장입니다', (await cells())[3].memo); ok('커서도 그대로', await f.evaluate(() => document.activeElement.dataset.key) === 'memo'); await idle(); ok('다 읽은 뒤에도 그대로', (await cells())[3].memo === '홍길동과장입니다'); ok('같은 줄의 다른 칸은 읽은 값', (await cells())[3].account.startsWith('790-'), (await cells())[3]); });

if (want(4)) await reuse(async () => { console.log('4) 멈추기, 종류 바꾸기, 모두 비우기');
  await start({ answer: async n => { await sleep(600); return gem(WATER(n)); } }); await put([A, B2, C, D, E, await png('바.png'), await png('사.png'), await png('아.png')], 900); await go(); await sleep(900); await f.click('#stopBtn'); await sleep(200); let n0 = calls.length; await sleep(1500); ok('멈추면 더 보내지 않음', calls.length === n0, [n0, calls.length]); let c = await cells(); ok('못 읽은 줄은 대기로 돌아감', !c.some(r => r.state === 'run') && c.some(r => r.state === 'wait'), c.map(r => r.state));
  await go(); await sleep(700); await f.click('#types label:has([value=kepco])'); await sleep(300); ok('읽은 것이 있으면 묻는다', /지워/.test(await message()), await message()); await press(); n0 = calls.length; await sleep(1500); ok('종류를 바꾸면 읽기도 멈춤', calls.length === n0, [n0, calls.length]); c = await cells(); ok('파일은 그대로 두고 새 종류로', c.length === 8 && c.every(r => r.state === 'wait' && r.name && !r.account), c.slice(0, 2));
  await f.click('#clearBtn'); await sleep(300); ok('모두 비우기도 묻는다', !!(await message())); await press(); ok('비워짐', (await cells()).length === 0); });

if (want(5)) await reuse(async () => { console.log('5) PDF 여러 개: 넣은 차례대로, 못 여는 파일은 이유를 보여 줌');
  await start(); await put([await pdf('B고지서.pdf', 6), await pdf('A고지서.pdf', 4)], 200); await f.waitForFunction(() => rows.length === 10, null, { timeout: 30000 }); const c = await f.evaluate(() => rows.map(r => r.name[0] + r.page)); ok('차례', c.join() === 'B1,B2,B3,B4,B5,B6,A1,A2,A3,A4', c);
  await f.evaluate(() => { rows.length = 0; }); await start(); await put([{ name: '깨진.pdf', mimeType: 'application/pdf', buffer: Buffer.from('%PDF-1.4 broken') }, await pdf('정상.pdf', 1), { name: '청구.hwp', mimeType: 'application/octet-stream', buffer: Buffer.from('hwp') }], 3000); const t = await text('#fileErr'); ok('깨진 파일과 한글 파일을 알려 줌', /깨진\.pdf/.test(t) && /청구\.hwp/.test(t) && !/[A-Z][a-z]+ [a-z]+ /.test(t), t); ok('정상 파일은 들어감', (await cells()).length === 1);
  await put([A]); await put([A]); ok('같은 파일을 또 넣으면 알려 줌', (await cells()).length === 2 && /같은 파일|이미/.test(await text('#fileErr') + await toast()), [(await cells()).length, await toast()]); });

if (want(6)) await reuse(async () => { console.log('6) 답이 없거나 틀린 키, 오류 안내');
  await start({ answer: async n => { if (n <= 2) return null; return gem(WATER(n)); } }); await f.evaluate(() => { WAIT = 1500; }); await put([A]); await go(); await idle(20000); let c = await cells(); ok('답이 없으면 스스로 멈추고 이유를 적음', c[0].state === 'bad' && /답이 없/.test(await text('#bodyRows')), [c[0].state, await text('#bodyRows')]); await go(); await idle(); ok('다시 누르면 읽힘', (await cells())[0].state === 'ok', (await cells())[0]);
  await start({ key: false }); await put([A, B2]); await f.click('#processBtn').catch(() => {}); await sleep(400); ok('키가 없으면 보내기 전에 알려 줌', calls.length === 0 && /키/.test(await toast() + await text('#say')) && !(await cells()).some(r => r.state === 'bad'), [calls.length, await text('#say')]); });

const errors = async R => {
  for (const [n, a, re, all] of R) { await start({ answer: () => a }); await put([A, B2, C]); await go(); await idle(40000); const t = await text('#bodyRows'), c = await cells(); ok(n + ': 우리말로 표에 보임', re.test(t) && !/not valid|denied|not found|Internal|Unexpected|Failed to fetch/i.test(t), t); if (all) ok(n + ': 남은 고지서까지 헛되이 보내지 않음', calls.length <= 3 && c.filter(r => r.state === 'bad').length === 1, [calls.length, c.map(r => r.state)]); }
};
if (want(14)) await reuse(async () => { console.log('14) 오류 안내: 키, 권한, 모델, 하루 한도'); await errors([['틀린 키', J(400, { error: { message: 'API key not valid. Please pass a valid API key.' } }), /키가 맞지/, true], ['권한 없음', J(403, { error: { message: 'Permission denied' } }), /권한|쓸 수 없/, true], ['없는 모델', J(404, { error: { message: 'models/x is not found' } }), /모델/, true], ['하루 한도', J(429, { error: { message: 'Quota exceeded', details: [{ violations: [{ quotaId: 'GenerateRequestsPerDayPerProjectPerModel-FreeTier' }] }] } }), /오늘|하루/, true]]); });
if (want(15)) await reuse(async () => { console.log('15) 오류 안내: 서버, 깨진 답, 인터넷'); await errors([['서버 오류', J(500, { error: { message: 'Internal error' } }), /잠시/, false], ['깨진 답', gem('{"농협계좌번호":"790-1'), /답/, false], ['인터넷 끊김', 'cut', /인터넷/, true]]); });

if (want(7)) await reuse(async () => { console.log('7) 요청 한도(429)는 기다렸다가 다시, ↻ 두 번 눌러도 한 번');
  await start({ answer: n => n === 1 ? J(429, { error: { message: 'x', details: [{ retryDelay: '2s' }] } }) : gem(WATER(n)) }); await put([A]); const t0 = Date.now(); await go(); await sleep(400); ok('기다리는 까닭을 보여 줌', /초 뒤/.test(await text('#bodyRows')), await text('#bodyRows')); await idle(); ok('기다렸다가 읽음', (await cells())[0].state === 'ok' && Date.now() - t0 >= 1900, [Date.now() - t0]);
  const n0 = calls.length; await f.dblclick('#bodyRows [data-act=again]'); await sleep(1200); await idle(); ok('한 번만 보냄', calls.length - n0 === 1, calls.length - n0); });

if (want(8)) await reuse(async () => { console.log('8) 원본과 맞춰 보기');
  await start({ answer: n => gem(WATER(n, n === 2 ? { 총납부금액: '' } : {})) }); await each([A, B2, C]); await f.click('#bodyRows tr.a:nth-of-type(1) .shot button'); await sleep(900); const box = await f.evaluate(() => { const m = document.querySelector('#look .modal').getBoundingClientRect(), i = document.querySelector('#lookImg'); return { t: m.top, b: innerHeight - m.bottom, l: m.left, r: innerWidth - m.right, img: i.naturalWidth }; }); ok('창이 화면 안에 다 보임', box.t >= 0 && box.b >= 0 && box.l >= 0 && box.r >= 0 && box.img > 800, box);
  await p.keyboard.press('Alt+ArrowRight'); await sleep(500); ok('Alt+→ 다음 고지서', await f.evaluate(() => at === rows[1])); await f.fill('#look [data-key=supply]', '5,500'); await f.locator('#look [data-key=supply]').blur(); await p.keyboard.press('Control+Enter'); await sleep(400); const c = await cells(); ok('적은 값이 표에 들어가고 완료', +String(c[1].supply).replace(/,/g, '') === 5500 && c[1].state === 'ok', c[1]); await p.keyboard.press('Escape'); await sleep(200); ok('Esc 로 닫힘', !await f.evaluate(() => document.querySelector('#look').classList.contains('active'))); });

if (want(9)) await reuse(async () => { console.log('9) AI 회사와 키: 기억하기, 오가도 지워지지 않기, Claude 요청');
  await start({ key: false, answer: () => cla(WATER(1)) }); await f.selectOption('#provider', 'claude'); await f.fill('#apikey', 'c-key'); await f.selectOption('#provider', 'gemini'); await f.fill('#apikey', 'g-key'); await f.selectOption('#provider', 'claude'); ok('저장하지 않아도 화면이 열려 있는 동안 남음', await f.inputValue('#apikey') === 'c-key', await f.inputValue('#apikey')); await f.check('#saveKey'); ok('저장', await f.evaluate(() => localStorage.getItem('bill_apikey_claude')) === 'c-key');
  await put([A]); await go(); await idle(); const q = calls[0] || {}; ok('Claude 로 보냄', q.who === 'claude', q.who); ok('생각이 답 길이를 다 쓰지 않게', q.body && q.body.max_tokens >= 4000 && q.body.output_config && q.body.output_config.effort === 'low', q.body && { ...q.body, messages: 0, system: 0 }); ok('생각 칸이 앞에 와도 답을 읽음', (await cells())[0].state === 'ok', (await cells())[0]);
  await p.reload(); await sleep(1500); f = await (await p.locator('#frame-bill').elementHandle()).contentFrame(); await sleep(500); ok('다시 열어도 Claude 와 키 그대로', await f.inputValue('#provider') === 'claude' && await f.inputValue('#apikey') === 'c-key', [await f.inputValue('#provider'), await f.inputValue('#apikey')]); ok('키가 있으면 연결 칸은 한 줄로 접힘', await f.isVisible('#aiLine') && !await f.isVisible('#apikey')); });

if (want(10)) await reuse(async () => { console.log('10) 이호조 엑셀');
  await start({ answer: n => gem(WATER(n, n === 2 ? { 농협계좌번호: '', 은행별계좌: [] } : {})) }); await f.fill('#fixed [data-fix=name]', '익산시 문화유산과'); await f.locator('#fixed [data-fix=name]').blur(); await each([A, B2, C]); await f.click('#exportBtn'); await sleep(300); const m = await message(); ok('덜 된 줄이 있으면 묻는다', /1장|2번/.test(m), m); await press('#msgNo');
  let x = await save('#msgOk'); ok('양식 그대로 3장', x.wb.worksheets.map(s => s.name).join() === '거래처입력,거래처입력설명,은행코드_참고자료', x.wb.worksheets.map(s => s.name)); ok('세 줄 다', x.rows.length === 3, x.rows.length); const r = x.rows[0]; ok('거래처명은 위에 적은 것', r[0] === '익산시 문화유산과', r); ok('사업자등록번호는 숫자 10자리', r[2] === 4038300013, r[2]); ok('은행·계좌·예금주', r[5] === '011:농협은행' && r[7] === '790-1111-2222-31' && r[6] === '왕궁도서관', r); ok('금액은 숫자', r[8] === 12341 && r[10] === 0, r); ok('입금명세', r[21] === '상하수도요금(06/16~07/15)', r[21]); ok('파일 이름', /^거래처입력_상하수도요금_\d{8}\.xlsx$/.test(x.name), x.name);
  await p.reload(); await sleep(1500); f = await (await p.locator('#frame-bill').elementHandle()).contentFrame(); await sleep(400); ok('거래처명은 다음에도 그대로', await f.inputValue('#fixed [data-fix=name]') === '익산시 문화유산과'); });

if (want(11)) await reuse(async () => { console.log('11) 전기, 통신');
  const K = { 수신기관: '익산시청', 고객번호: '12 0691 7576', 은행별계좌: [{ 은행: '우리은행', 계좌번호: '1-1' }, { 은행: '농·축협', 계좌번호: '790-5555-6666-77' }, { 은행: '기업은행', 계좌번호: '222-2' }], 농협계좌번호: '222-2', 농협_은행표기: '농·축협', 기업은행계좌번호: '222-2', 농협계좌_위치: { x: .5, y: .5, w: .2, h: .02 }, 청구금액: '1,234,560', 사용기간: '2026년 06월 12일 ~ 2026년 07월 11일', 비고: '' }; await start({ answer: () => gem(K) }); await f.click('#types label:has([value=kepco])'); await put([A]); await go(); await idle(); let c = await cells(); ok('전기: 농·축협 줄을 고르고 기업은행은 안 씀', c[0].account === '790-5555-6666-77' && c[0].state === 'ok', c[0]); ok('예금주명 10자', c[0].holder === '한전(익산시청  )' && c[0].holder.length === 10, c[0].holder); const x = await save(); ok('엑셀에서도 빈칸 그대로', x.rows[0][6] === '한전(익산시청  )' && x.rows[0][2] === 4038202334, x.rows[0]);
  const T = n => ({ 발행사: ['SK', 'KT', ''][n - 1] ?? '', 대표상품명: '인터넷 에센스', 은행별계좌: [{ 은행: '농협은행', 계좌번호: '79' + n }], 농협계좌번호: '79' + n, 납부금액: '33,000', 이용기간: '6월 1일 ~ 6월 30일', 명세서번호: 'S' + n, 비고: '' }); await start({ answer: n => gem(T(n)) }); await f.click('#types label:has([value=telecom])'); await each([A, B2, C]); c = await cells(); ok('통신: SK, KT 거래처', c[0].name === 'SK' && c[1].name === 'KT' && c[0].holder === 'SKT 익산시청', c.map(r => [r.name, r.holder])); ok('발행사를 모르면 확인 필요', c[2].state === 'check' && !c[2].name, c[2]);
  await f.click('#bodyRows tr.a:nth-of-type(1) [data-act=again]'); await sleep(300); await idle(); c = await cells(); ok('다시 읽어 발행사를 모르게 되면 앞 회사가 남지 않음', !c[0].name && !c[0].bizno && c[0].state === 'check', c[0]); });

if (want(12)) await reuse(async () => { console.log('12) 두 번 넣은 고지서, 고지서가 아닌 쪽');
  await start({ answer: n => gem(n === 3 ? { 수전번호: '', 수용가명: '', 은행별계좌: [], 농협계좌번호: '', 총납부금액: '', 사용기간: '', 비고: '고지서 본문 아님' } : WATER(1)) }); await each([A, B2, C]); const c = await cells(); ok('계좌와 금액이 같은 줄을 알려 줌', c[1].state === 'check' && /1번/.test(await text('#bodyRows')), [c.map(r => r.state), await text('#bodyRows')]); ok('고지서가 아닌 쪽', /고지서가 아닌/.test(await text('#todo') + await text('#bodyRows')), await text('#todo')); await f.click('#todo [data-act=dropNo]'); await sleep(200); ok('한 번에 빼기', (await cells()).length === 2); });

if (want(13)) await reuse(async () => { console.log('13) 22칸 보기, 표에 붙여넣기');
  await start(); await put([A, B2]); await go(); await idle(); await f.check('#allCols'); await sleep(200); ok('22칸', await f.evaluate(() => document.querySelectorAll('#bodyRows tr.a:first-child [data-key]').length) === 22); await cell(1, 'addr1').click(); await f.evaluate(() => { const d = new DataTransfer(); d.setData('text/plain', '왕궁면 1\t2층\n금마면 2\t1층'); document.activeElement.dispatchEvent(new ClipboardEvent('paste', { clipboardData: d, bubbles: true, cancelable: true })); }); await sleep(200); const c = await cells(); ok('엑셀에서 복사한 칸을 한 번에', c[0].addr1 === '왕궁면 1' && c[0].addr2 === '2층' && c[1].addr1 === '금마면 2', c.map(r => [r.addr1, r.addr2])); await f.uncheck('#allCols'); await sleep(200); ok('접어도 값은 그대로', (await cells())[1].addr1 === '금마면 2'); });

if (close) await close(); await b.close(); console.log(bad ? `BILL NG (${bad})` : 'BILL OK'); process.exit(bad ? 1 : 0);
