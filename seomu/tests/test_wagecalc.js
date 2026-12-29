// node seomu/tests/test_wagecalc.js — 기간제 인부임 계산·고지서 매칭 시험 (가짜 데이터, 숫자는 2026.10 지급명세서와 같게 맞춤)
// XLSX 는 npm 'xlsx@0.18.5' (NODE_PATH 로 지정)
const assert = require('assert'), fs = require('fs'), path = require('path'), vm = require('vm');
const XLSX = require('xlsx');
const here = __dirname;
global.SEOMU_TAXTABLE = vm.runInNewContext(fs.readFileSync(path.join(here, '../shared/taxtable.js'), 'utf8') + ';SEOMU_TAXTABLE');
global.SEOMU_HOLIDAYS = vm.runInNewContext(fs.readFileSync(path.join(here, '../shared/holidays.js'), 'utf8') + ';SEOMU_HOLIDAYS');
const W = require('../shared/wagecalc.js');
const P = require('../shared/personname.js');

const S = { ym: '2026-10', hourlyByYear: { 2026: 10740 }, hoursPerDay: 7, closedDow: [1], excludeHoliday: false };
const sheetRows = (wb, n) => XLSX.utils.sheet_to_json(wb.Sheets[n], { header: 1, defval: '' });

// 1) 명부 읽기: 과 이름 줄은 걸러지고 주민번호 뒷자리는 남지 않는다
const rwb = XLSX.readFile(path.join(here, 'fixtures/roster.xlsx'));
const roster = W.parseRoster(sheetRows(rwb, rwb.SheetNames[0]), v => P.seomuExtractPerson(v).name);
assert.deepStrictEqual(roster.workers.map(w => w.name), ['홍평일', '김주말', '이중복']);
assert.deepStrictEqual(roster.skipped, ['문화유산과']);
const [a, b, c] = roster.workers;
assert.strictEqual(a.birth6, '510203'); assert.strictEqual(a.birth8, '1951-02-03');
assert.strictEqual(b.birth6, '980706'); assert.strictEqual(b.birth8, '1998-07-06');   // 엑셀이 숫자로 저장해도 읽음
assert.strictEqual(a.kind, 'weekday'); assert.strictEqual(b.kind, 'weekend');
assert.strictEqual(a.bank, '전북은행'); assert.strictEqual(a.account, '1021-01-0000001');
assert.ok(!JSON.stringify(roster.workers).includes('1234567'), '주민번호 뒷자리가 남아 있음');

// 2) 고지서 읽기·매칭
const iwb = XLSX.readFile(path.join(here, 'fixtures/insurance.xlsx'));
const sheets = {}; iwb.SheetNames.forEach(n => sheets[n] = sheetRows(iwb, n));
const parsed = W.parseInsurance(sheets);
assert.deepStrictEqual(Object.keys(parsed.found).sort(), ['accident', 'employ', 'health', 'pension']);
assert.strictEqual(parsed.ym, '2026-10');
a.ins = W.matchInsurance(a, parsed); b.ins = W.matchInsurance(b, parsed); c.ins = W.matchInsurance(c, parsed);
assert.deepStrictEqual([a.ins.health, a.ins.pension, a.ins.employ, a.ins.accident], [[65070, 65070], [0, 0], [0, 13600], 14120]);
assert.deepStrictEqual([b.ins.health, b.ins.pension, b.ins.employ, b.ins.accident], [[24400, 24400], [28500, 28500], [5400, 10500], 5290]);
assert.strictEqual(b.ins.status, 'ok');                       // 이름만 같은 다른 사람(880101)은 섞이지 않음
assert.deepStrictEqual(c.ins.health, [15000, 15000]);         // 같은 사람 두 줄은 합산
assert.ok(c.ins.dup);
assert.strictEqual(W.matchInsurance({ name: '없는사람', birth6: '700101' }, parsed).found, false);
assert.strictEqual(W.matchInsurance({ name: '김주말', birth6: '770707' }, parsed).status, 'birthdiff');
assert.strictEqual(a.hire, ''); a.hire = a.ins.hire; assert.strictEqual(a.hire, '2026-01-06');

// 3) 계산 — 2026.10 샘플: 평일(화~금) 18일 + 주휴 4주 + 월차 1, 주말 9일
// 소득세는 간이세액표로 자동 산정: 월급여 1,653,940원 · 가족 1명 → 12,020원, 지방소득세 1,200원 (사용자 샘플과 같음)
const st0 = W.simpleTax(1653940, 1); assert.strictEqual(st0.tax, 12020); assert.deepStrictEqual(st0.row, [1650, 1660]);
assert.strictEqual(W.simpleTax(676620, 1).tax, 0);                 // 주말 근로자: 소득세 0
assert.strictEqual(W.simpleTax(1653940, 2).tax, 7520);             // 가족 2명 칸
assert.strictEqual(W.simpleTax(500000, 1).tax, 0);                 // 770천원 미만
assert.strictEqual(W.simpleTax(1650000, 1).tax, 12020); assert.strictEqual(W.simpleTax(1649999, 1).tax, 11810);   // 구간 경계
assert.strictEqual(W.simpleTax(10000000, 1).known, false);         // 표 밖 → 직접 입력 안내
assert.strictEqual(W.calcWorker(a, S).ded.incomeTax, 12020);       // 입력 없이도 자동
// 8~20세 자녀: 표에서 자녀까지 센 가족 수로 찾은 뒤 20,830 / 45,830 / +33,330원을 뺀다 (소득세법 시행령 별표 2 제3호, 2026.2.27. 개정)
assert.deepStrictEqual([0, 1, 2, 3, 4].map(W.childCredit), [0, 20830, 45830, 79160, 112490]);
assert.strictEqual(W.calcWorker(Object.assign({}, a, { fam: 2, kids: 1 }), S).ded.incomeTax, 0);                      // 7,520 − 20,830 → 0
{ const hi = Object.assign({}, a, { ovr: { basePay: 3000000 }, fam: 3, kids: 1 }), g = W.calcWorker(hi, S); assert.strictEqual(g.ded.incomeTax, W.simpleTax(g.taxable, 3).tax - 20830); assert.strictEqual(W.calcWorker(Object.assign({}, hi, { fam: 1, kids: 2 }), S).tax.fam, 3); }
a.tax = 12020;
const ca = W.calcWorker(a, S), cb = W.calcWorker(b, S);
assert.strictEqual(ca.dayRate, 75180);
assert.strictEqual(ca.days, 18); assert.strictEqual(ca.joo, 4); assert.strictEqual(ca.wolcha, 1);
assert.strictEqual(ca.juUnit, 60140);
assert.strictEqual(ca.basePay, 1353240); assert.strictEqual(ca.juPay, 240560); assert.strictEqual(ca.wolchaPay, 60140);
assert.strictEqual(ca.gross, 1653940);
assert.strictEqual(ca.ded.localTax, 1200);
assert.strictEqual(ca.net, 1575650);
assert.strictEqual(ca.erTotal, 65070 + 13600 + 14120 + 0);
assert.strictEqual(cb.days, 9); assert.strictEqual(cb.joo, 0); assert.strictEqual(cb.wolcha, 0);
assert.strictEqual(cb.gross, 676620); assert.strictEqual(cb.net, 618320);
assert.strictEqual(cb.erTotal, 24400 + 28500 + 10500 + 5290);
assert.deepStrictEqual(ca.worked.slice(0, 3), ['2026-10-01', '2026-10-02', '2026-10-06']);   // 10/5(월)은 휴관
assert.deepStrictEqual(cb.worked, ['2026-10-03', '2026-10-04', '2026-10-10', '2026-10-11', '2026-10-17', '2026-10-18', '2026-10-24', '2026-10-25', '2026-10-31']);
const two = W.calcAll([a, b], S);
assert.strictEqual(two.totals.gross, 2330560); assert.strictEqual(two.totals.er, 161480); assert.strictEqual(two.totals.total, 2492040);

// 4) 규칙 바꿔 보기
const half = Object.assign({}, a, { off: ['2026-10-14'] });                // 하루 빠지면 그 주 주휴·월차 없음
const ch = W.calcWorker(half, S); assert.strictEqual(ch.days, 17); assert.strictEqual(ch.joo, 3); assert.strictEqual(ch.wolcha, 0);
const old = Object.assign({}, a, { hire: '2025-01-01' });                   // 근속 1년 넘으면 월차 없음
assert.strictEqual(W.calcWorker(old, S).wolcha, 0);
const holi = W.calcWorker(a, Object.assign({}, S, { excludeHoliday: true })); // 공휴일(10/9 한글날) 제외
assert.strictEqual(holi.days, 17);
assert.strictEqual(W.calcWorker(a, Object.assign({}, S, { closedDow: [] })).days, 22); // 휴관 없음 → 평일 월~금 22일 (10/5 월 포함)
assert.strictEqual(W.calcWorker(a, Object.assign({}, S, { hourlyByYear: { 2026: 10000 } })).dayRate, 70000);
assert.strictEqual(W.calcWorker(Object.assign({}, a, { extraHours: 2 }), S).extraPay, 21480);

// 5) 납부서 글자 읽기
const txt = ' 세입세출외현금납부서 금12,020원(금일만이천이십원) 정리구분 보관금-소득세 건 명 2026년 구춘포역사 기간제근로자 10월분 인부임(홍평일:1,653,940원) '
  + ' 세입세출외현금납부서 금1,200원(금일천이백원) 정리구분 보관금-지방소득세 건 명 인부임(홍평일:1,653,940원)';
assert.deepStrictEqual(W.parsePayNotice(txt), [{ kind: 'income', amount: 12020, name: '홍평일', gross: 1653940 }, { kind: 'local', amount: 1200, name: '홍평일', gross: 1653940 }]);
assert.deepStrictEqual(W.parseRrn('5102031234567'), { ok: true, birth6: '510203', birth8: '1951-02-03', y: 1951, m: 2, d: 3, hadBack: true });
assert.strictEqual(W.parseRrn('0501013123456').birth8, '2005-01-01');
assert.strictEqual(W.parseRrn(50101).birth6, '050101');
assert.strictEqual(W.parseRrn('1951-02-03').birth6, '510203');
// 스캔 읽기 규칙(글자 부분)
const SR = require('../shared/scanread.js');
assert.strictEqual(SR.fixBank('카카오뱀크'), '카카오뱅크'); assert.strictEqual(SR.fixBank('전북은헹'), '전북은행');
assert.strictEqual(SR.bestName('흥평일', ['홍평일', '김주말']), '홍평일'); assert.strictEqual(SR.bestName('ㅣ', ['홍평일']), null);
const cl = SR.parseClaim('청 구 서\n 1,653,940 1021-01-0000001 7\n총 1,653,940원\n기본급 1,353,240원\n10.1. ~ 10.31.(평얄   18   75,180원\n(주휴수당 240,560원)\n(월차수당 60,140원)\n2026. 10.');
assert.deepStrictEqual([cl.isClaim, cl.gross, cl.account, cl.days, cl.dayRate, cl.base, cl.ju, cl.wolcha, cl.kind, cl.ym], [true, 1653940, '1021-01-0000001', 18, 75180, 1353240, 240560, 60140, 'weekday', '2026-10']);
assert.deepStrictEqual(SR.parseDailyTitle('익산 구 춘포역사 주말\n기간제근로자 일일점검부\n(2026년 10월)'), { kind: 'weekend', ym: '2026-10', isDaily: true });
assert.strictEqual(SR.monthGrid('2026-10')[0][4], '2026-10-01');      // 일요일 시작: 10/1(목) = 다섯째 칸
assert.strictEqual(SR.monthGrid('2026-10', 1)[0][3], '2026-10-01');   // 월요일 시작(예전 양식): 넷째 칸
assert.strictEqual(SR.kindOfDates(['2026-10-03', '2026-10-04']), 'weekend');
// 휴관 날짜: 근무일에서 빠지지만 결근이 아니라 주휴·월차는 그대로
const cl0 = W.calcWorker(Object.assign({}, a, { tax: null }), Object.assign({}, S, { closedDates: ['2026-10-14'] }));
assert.deepStrictEqual([cl0.days, cl0.joo, cl0.wolcha], [17, 4, 1]);
// 직접 수정: 단가·주휴수당·지방소득세를 고치면 합계가 따라가고 무엇을 고쳤는지 남는다
const ed = W.calcWorker(Object.assign({}, a, { tax: null, ovr: { dayRate: 80000, juPay: 200000, localTax: 1000 } }), S);
assert.strictEqual(ed.basePay, 18 * 80000); assert.strictEqual(ed.juPay, 200000); assert.strictEqual(ed.gross, 18 * 80000 + 200000 + 60140);
assert.strictEqual(ed.ded.localTax, 1000); assert.deepStrictEqual(ed.edited.sort(), ['dayRate', 'juPay', 'localTax']);
assert.strictEqual(ed.ded.incomeTax, W.simpleTax(ed.gross, 1).tax);   // 소득세는 바뀐 산출액으로 다시 자동 산정

// ---------- 근무 기호(참고 프로그램 규칙) ----------
const A0 = Object.assign({}, a, { tax: null, ovr: {}, off: [], on: [] });
const C = (codes, extraS, extraW) => W.calcWorker(Object.assign({}, A0, { codes }, extraW || {}), Object.assign({}, S, extraS || {}));
let r;
r = C({ '2026-10-06': 'L2' }); assert.deepStrictEqual([r.basePay, r.joo, r.wolcha, r.days], [1353240 - 2 * 10740, 4, 1, 18]);        // 지각 2시간: 2시간분만 빠짐, 개근은 유지
r = C({ '2026-10-07': 'E3' }); assert.strictEqual(r.basePay, 1353240 - 3 * 10740);                                                   // 조퇴 3시간
r = C({ '2026-10-07': 'H' }); assert.deepStrictEqual([r.basePay, r.used, r.wolchaPaidDays, r.wolchaPay], [1353240, 0.5, 0.5, 30070]); // 반차: 일급 그대로, 월차 0.5일 사용
r = C({ '2026-10-08': 'A' }); assert.deepStrictEqual([r.basePay, r.days, r.wolchaPay, r.joo], [1353240, 17, 0, 4]);                  // 연차: 유급, 월차수당에서 빠짐
r = C({ '2026-10-08': 'S' }); assert.deepStrictEqual([r.basePay, r.joo, r.wolcha], [1353240 - 75180, 4, 1]);                       // 무급 병가: 일급 빠짐, 결근 아님
r = C({ '2026-10-08': 'S' }, { sickPaidDays: 60 }); assert.strictEqual(r.basePay, 1353240);                                       // 유급 병가(연 60일)
r = C({ '2026-10-08': 'S' }, { sickPaidDays: 60 }, { sickUsedBefore: 60 }); assert.strictEqual(r.basePay, 1353240 - 75180);      // 올해 유급 병가를 다 씀
r = C({ '2026-10-08': 'X' }); assert.deepStrictEqual([r.basePay, r.joo, r.wolcha], [1353240 - 75180, 3, 0]);                       // 결근: 주휴·월차 없음
r = C({}, { holidayMode: 'premium' }); assert.deepStrictEqual([r.holidayPay, r.basePay, r.days, r.gross], [112770, 1353240 - 75180, 18, 1653940 - 75180 + 112770]); // 공휴일(10/9) 근무 1.5배
r = C({}, { holidayMode: 'paid' }); assert.deepStrictEqual([r.basePay, r.days, r.joo, r.counts.P], [1353240, 17, 4, 1]);           // 공휴일 유급휴일(◈)
r = C({ '2026-10-09': 'w' }); assert.strictEqual(r.holidayPay, Math.floor(10740 * 4 * 1.5 / 10) * 10);                             // 휴일 4시간 근무
r = C({}, { snackPerDay: 5000 }); assert.deepStrictEqual([r.snack, r.gross, r.taxable, r.ded.incomeTax], [90000, 1653940 + 90000, 1653940, 12020]); // 간식비: 비과세라 소득세 그대로
r = C({}, { snackPerDay: 5000, snackTaxFree: false }); assert.strictEqual(r.taxable, 1653940 + 90000);
r = C({}, { transportPerDay: 3000 }); assert.deepStrictEqual([r.transport, r.taxable], [54000, 1653940 + 54000]);                  // 교통비: 기본은 과세
r = C({}, {}, { hire: '2026-10-01', end: '2026-12-31' }); assert.deepStrictEqual([r.daily, r.ded.incomeTax, r.ded.localTax], [true, 0, 0]); // 계약 92일 이하 → 소득세 없음
r = C({}, {}, { end: '2026-10-20' }); assert.strictEqual(r.days, 11);                                                              // 계약 종료일 뒤로는 근무일 아님
const young = W.calcWorker(Object.assign({}, b, { ins: null }), S); assert.strictEqual(young.ded.employ, Math.floor(676620 * 0.009 / 10) * 10); // 고지서 없을 때 고용보험 어림
const old65 = W.calcWorker(Object.assign({}, A0, { ins: null }), S); assert.strictEqual(old65.ded.employ, 0);                       // 65세 이상 고용보험 0
r = C({ '2026-10-08': 'A', '2026-10-13': 'A' }, { leaveMode: 'accrue' }, { leaveBefore: 3 }); assert.deepStrictEqual([r.wolchaPay, r.leaveBalance], [0, 3 + 1 - 2]); // 적립 방식
// 두 달에 걸친 주: 주휴수당은 그 주의 첫 근무일이 있는 달에 넣는다(사용자가 정함, 2026-12). 평일 근로자는 월요일 휴관이라 화~금
{ const M = (ym, codes, extraW, extraS) => W.calcWorker(Object.assign({}, A0, { codes: codes || {}, ins: null }, extraW || {}), Object.assign({}, S, { ym, hourlyByYear: { 2026: 10740, 2027: 10740 } }, extraS || {}));
  assert.deepStrictEqual(['2026-08', '2026-09', '2026-10', '2026-11', '2026-12', '2027-01'].map(m => M(m).joo), [4, 5, 4, 4, 5, 4]);   // 9/29~10/2 는 9월, 12/29~1/1 은 12월. 8/31(월)은 휴관이라 그 주는 9월에 시작한다
  let m = M('2026-09'); assert.deepStrictEqual([m.juPay, m.jooOver.ok, m.jooOver.days], [60140 * 5, true, ['2026-09-29', '2026-09-30', '2026-10-01', '2026-10-02']]); assert.strictEqual(m.jooBack, null);
  m = M('2026-10'); assert.deepStrictEqual([m.jooOver, m.jooBack.days, m.jooBack.absent], [null, ['2026-09-29', '2026-09-30', '2026-10-01', '2026-10-02'], []]);
  assert.deepStrictEqual([M('2026-09', { '2026-09-30': 'X' }).joo, M('2026-09', { '2026-10-02': 'X' }).joo, M('2026-09', { '2026-10-02': 'A' }).joo], [4, 4, 5]);   // 다음 달 날짜의 결근도 알면 빼고, 연차는 결근이 아니다
  m = M('2026-10', { '2026-10-02': 'X' }); assert.deepStrictEqual([m.joo, m.jooBack.absent], [4, ['2026-10-02']]);                                          // 10월 주수는 그대로, 9월에 넣은 주가 깨진 것만 알린다
  assert.deepStrictEqual([M('2026-10', {}, { hire: '2026-10-01' }).joo, M('2026-10', {}, { hire: '2026-10-01' }).jooBack], [5, null]);                      // 10/1 에 들어온 사람의 첫 주는 10월에 시작한다
  assert.deepStrictEqual([M('2026-10', {}, {}, { closedDates: ['2026-10-01', '2026-10-02'] }).jooBack, M('2026-09', {}, {}, { closedDates: ['2026-10-01', '2026-10-02'] }).jooOver], [null, null]);   // 다음 달 날이 모두 휴관이면 걸친 주가 아니다
  assert.strictEqual(M('2026-12', {}, {}, { holidayMode: 'paid' }).joo, 5);                                                                                  // 1/1 을 쉬어도 12/29~31 을 채웠으면 12월
  // 계약이 주 중간에 끝나면 그 주는 넣지 않는다: 1주간(일요일까지) 근로관계가 이어져야 한다 (고용노동부 임금근로시간과-1736, 2021.8.4. / 사용자가 정함)
  const E = (ym, end, codes) => M(ym, codes, { end });
  assert.deepStrictEqual([E('2026-12', '2026-12-31').joo, E('2026-12', '2027-01-02').joo, E('2026-12', '2027-01-03').joo, E('2026-12', '2027-06-30').joo], [4, 4, 5, 5]);   // 목요일·토요일에 끝나면 빼고, 일요일까지면 넣는다
  m = E('2026-12', '2026-12-31'); assert.deepStrictEqual([m.jooCut, m.jooOver, m.days], [{ days: ['2026-12-29', '2026-12-30', '2026-12-31'], end: '2026-12-31', ok: true }, null, 19]);     // 근무일(기본급)은 그대로
  m = E('2026-09', '2026-10-02'); assert.deepStrictEqual([m.joo, m.jooCut.days.length, m.jooOver], [4, 4, null]); m = E('2026-10', '2026-10-02'); assert.deepStrictEqual([m.joo, m.jooCut.days.length, m.jooBack], [0, 4, null]);   // 두 달에 걸친 마지막 주
  assert.strictEqual(E('2026-10', '2026-10-02', { '2026-10-02': 'X' }).jooBack, null);                                                                        // 어차피 넣지 않은 주라 결근해도 알리지 않는다
  assert.deepStrictEqual([E('2026-10', '2026-10-31').joo, E('2026-11', '2026-11-30').joo, E('2026-11', '2026-11-30').jooCut, E('2026-10', '2026-12-31').jooCut, M('2026-12').jooCut], [3, 4, null, null, null]);   // 10/31 은 토요일, 11/30 은 휴관인 월요일이라 뺄 주가 없다
  assert.strictEqual(m.jooFill, null);
  // 채용일부터 7일에 한 번보다 적으면 정산해 더 주어야 한다(고용노동부 빠른인터넷상담 202406101048170540429). 주말에 시작한 계약은 첫 주에 근무일이 없어, 채용일부터 7일씩 세어 마지막 주가 차면 넣는다
  const H = (ym, hire, end, codes) => M(ym, codes, { hire, end }), sumOf = (hire, end, extraS, codes) => { let t = 0; for (let y = +hire.slice(0, 4), k = +hire.slice(5, 7); y * 12 + k <= +end.slice(0, 4) * 12 + +end.slice(5, 7); k === 12 ? (y++, k = 1) : k++) t += M(y + '-' + String(k).padStart(2, '0'), codes, { hire, end }, extraS).joo; return t; };
  m = H('2026-10', '2026-08-01', '2026-10-31'); assert.deepStrictEqual([m.joo, m.jooCut, m.jooFill], [4, null, { days: ['2026-10-27', '2026-10-28', '2026-10-29', '2026-10-30'], end: '2026-10-31', start: '2026-08-01' }]);   // 토요일 ~ 토요일 92일 = 13주
  assert.deepStrictEqual([sumOf('2026-08-01', '2026-10-31'), sumOf('2027-05-01', '2027-12-31'), sumOf('2026-11-01', '2026-12-31'), sumOf('2026-08-01', '2026-10-29')], [13, 35, 8, 12]);
  assert.deepStrictEqual([H('2026-10', '2026-08-01', '2026-10-31', { '2026-10-28': 'X' }).joo, H('2026-10', '2026-08-03', '2026-10-31').joo, H('2026-10', '', '2026-10-31').joo], [3, 3, 3]);   // 결근했거나, 첫 주를 넣었거나, 시작일을 모르면 마지막 주는 빠진다
  // 시작일과 종료일을 하루씩 바꿔도 모두: 채용일부터 7일에 한 번보다 적지 않고, 한 번 넘게 더 주지도 않는다
  const dstr = d => d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
  [[1, 2, 3, 4, 5], [2, 3, 4, 5], [0, 5, 6], [2, 3, 4]].forEach(dow => { for (let a = 0; a < 14; a++) for (let len = 7; len <= 75; len++) { const s = new Date(2026, 6, 1 + a), e = new Date(2026, 6, a + len); let t = 0;
    for (let k = 7; k <= e.getMonth() + 1; k++) t += M('2026-' + String(k).padStart(2, '0'), {}, { kind: 'custom', dow, hire: dstr(s), end: dstr(e) }, { closedDow: [], holidayMode: 'work' }).joo;
    const min = Math.floor(len / 7); assert.ok(t >= min && t <= min + 1, '요일 ' + dow + ' ' + dstr(s) + '~' + dstr(e) + ': ' + t + '주, 7일씩 ' + min + '주'); } });
  // 어느 근무 요일이든 한 주는 꼭 한 달에 한 번만 들어간다: 2026~2027년을 달마다 더한 주수 = 달력에서 직접 센 주수
  const count = (dows, from, to) => { let n = 0; for (const d = new Date(from); d <= to; d.setDate(d.getDate() + 7)) { const k = dows.map(x => { const e = new Date(d); e.setDate(e.getDate() + (x + 6) % 7); return e; }).sort((p, q) => p - q)[0]; if (k.getFullYear() === 2026 || k.getFullYear() === 2027) n++; } return n; };
  [[1, 2, 3, 4, 5], [2, 3, 4, 5], [0, 5, 6], [1, 3, 5], [0, 1, 2, 3, 4, 5, 6]].forEach(dow => { let sum = 0; for (let y = 2026; y < 2028; y++) for (let k = 1; k <= 12; k++) sum += M(y + '-' + String(k).padStart(2, '0'), {}, { kind: 'custom', dow, hire: '' }, { closedDow: [] }).joo; assert.strictEqual(sum, count(dow, new Date(2025, 11, 29), new Date(2028, 0, 2)), '요일 ' + dow); }); }
// 월차(1년 미만 연차): 채용일부터 한 달을 채우고 그다음 날에도 계약이 이어질 때마다 1일, 1년에 11일까지 (근로기준법 제60조제2항, 고용노동부 임금근로시간과-2885, 2021.12.20. / 사용자가 정함)
{ const pad = n => String(n).padStart(2, '0'), ds = d => d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()), S2 = Object.assign({}, S, { hourlyByYear: { 2026: 10740, 2027: 10740 }, closedDates: [] });
  const L = (ym, hire, end, codes, extraW, extraS) => W.calcWorker(Object.assign({}, A0, { hire, end, codes: codes || {}, ins: null }, extraW || {}), Object.assign({}, S2, { ym }, extraS || {}));
  const all = (hire, end, codes, extraW) => { const a = {}; for (let y = +hire.slice(0, 4), k = +hire.slice(5, 7); y * 12 + k <= +end.slice(0, 4) * 12 + +end.slice(5, 7); k === 12 ? (y++, k = 1) : k++) a[y + '-' + pad(k)] = L(y + '-' + pad(k), hire, end, codes, extraW).wolcha; return a; }, sum = a => Object.values(a).reduce((p, q) => p + q, 0);
  // 따로 만든 셈: 채용일부터 n달 뒤(같은 날이 없는 달은 말일까지, 민법 제160조)가 계약 안에 있는 것만 11번까지
  const after = (h, n) => { let [y, k, d] = h.split('-').map(Number); k += n; y += Math.floor((k - 1) / 12); k = (k - 1) % 12 + 1; const last = new Date(y, k, 0).getDate(); return d > last ? ds(new Date(y, k, 1)) : y + '-' + pad(k) + '-' + pad(d); }, due = (h, e) => { let n = 0; for (let m = 1; m <= 11; m++) if (after(h, m) <= e) n++; return n; };
  assert.deepStrictEqual([['2026-10-01', '2026-12-31'], ['2026-03-03', '2026-12-31'], ['2026-01-01', '2026-12-31'], ['2026-10-15', '2026-12-10'], ['2026-05-01', '2026-12-31'], ['2026-01-06', '2026-12-31'], ['2026-03-01', '2027-02-28']].map(([h, e]) => sum(all(h, e))), [2, 9, 11, 1, 7, 11, 11]);
  assert.deepStrictEqual([W.leaveDays('2026-03-03', '2026-12-31'), W.leaveDays('2026-10-15', '2026-12-10'), W.leaveDays('2026-01-01', '2027-12-31'), W.leaveDays('2026-12-01', '2026-12-31'), W.leaveDays('2026-01-31', '2026-02-28'), W.leaveDays('2026-01-31', '2026-03-01')], [9, 1, 11, 0, 0, 1]);
  assert.deepStrictEqual(all('2026-10-01', '2026-12-31'), { '2026-10': 1, '2026-11': 1, '2026-12': 0 }); assert.deepStrictEqual(all('2026-10-15', '2026-12-31'), { '2026-10': 0, '2026-11': 1, '2026-12': 1 });   // 1일에 채용하면 마지막 달, 아니면 채용한 달이 빠진다
  for (let a = 0; a < 62; a += 1) for (const len of [27, 28, 29, 30, 31, 32, 59, 60, 61, 62, 92, 153, 214, 306, 334, 364, 365, 366, 400]) { const s = new Date(2026, 0, 1 + a), e = new Date(2026, 0, a + len), h = ds(s), x = ds(e); assert.strictEqual(sum(all(h, x)), due(h, x), h + '~' + x); assert.strictEqual(W.leaveDays(h, x), due(h, x)); }
  let r = L('2026-12', '2026-10-01', '2026-12-31'); assert.deepStrictEqual([r.wolcha, r.wolchaPay, r.leave.why, r.leave.from, r.leave.to], [0, 0, 'end', '2026-12-01', '2026-12-31']);
  r = L('2026-10', '2026-10-15', '2026-12-31'); assert.deepStrictEqual([r.wolcha, r.leave.why], [0, 'first']); r = L('2026-12', '2026-01-01', '2027-12-31'); assert.deepStrictEqual([r.wolcha, r.leave.why, r.leave.nth], [0, 'year', 12]); r = L('2026-10', '2026-01-06', '2026-12-31'); assert.deepStrictEqual([r.wolcha, r.leave.nth, r.leave.from, r.leave.to], [1, 9, '2026-09-06', '2026-10-05']);
  // 결근하면 그 달 월차에서 뺀다. 하루 결근이면 언제 결근해도 채용일부터 센 것보다 꼭 1일 적다
  assert.deepStrictEqual([L('2026-10', '2026-01-06', '2026-12-31', { '2026-10-14': 'X' }).wolcha, L('2026-11', '2026-01-06', '2026-12-31', { '2026-10-14': 'X' }).wolcha], [0, 1]);
  const lost = (h, e) => { for (const d = new Date(h); ds(d) <= e; d.setDate(d.getDate() + 1)) { if ([0, 1, 6].includes(d.getDay())) continue; const x = ds(d); let n = 0; for (let m = 1; m <= 11; m++) if (after(h, m) <= e && !(x >= after(h, m - 1) && x < after(h, m))) n++; assert.strictEqual(sum(all(h, e, { [x]: 'X' })), n, h + '~' + e + ' 결근 ' + x); } };
  lost('2026-10-01', '2026-12-31'); lost('2026-10-15', '2026-12-31'); lost('2026-01-06', '2026-12-31'); lost('2026-10-15', '2026-12-10'); lost('2026-01-30', '2026-06-29');
  // 여러 번 결근해도 합이 같다: 화~금을 두 번, 세 번 짝지어 모두 넣어 본다
  { const h = '2026-10-15', e = '2026-12-31', days = []; for (const d = new Date(2026, 9, 15); ds(d) <= e; d.setDate(d.getDate() + 1)) if (![0, 1, 6].includes(d.getDay())) days.push(ds(d));
    const okDays = xs => { let n = 0; for (let m = 1; m <= 2; m++) if (!xs.some(x => x >= after(h, m - 1) && x < after(h, m))) n++; assert.strictEqual(sum(all(h, e, Object.fromEntries(xs.map(x => [x, 'X'])))), n, '결근 ' + xs); };
    days.forEach((x, i) => days.slice(i + 1).forEach((y, j) => { okDays([x, y]); if (!(j % 5)) days.slice(i + j + 2).forEach((z, k) => { if (!(k % 6)) okDays([x, y, z]); }); })); }
  r = L('2026-11', '2026-10-15', '2026-12-31', { '2026-11-10': 'X', '2026-11-20': 'X' }); assert.deepStrictEqual([r.wolcha, r.leave.absent, r.leave.next], [0, ['2026-11-10'], ['2026-11-20']]);       // 서로 다른 한 달에 든 결근: 이번 달과 다음 달에서 하나씩
  r = L('2026-12', '2026-10-15', '2026-12-31', { '2026-11-10': 'X', '2026-11-20': 'X' }); assert.deepStrictEqual([r.wolcha, r.leave.why, r.leave.absent, r.leave.was], [0, 'absent', ['2026-11-20'], []]);
  r = L('2026-12', '2026-10-15', '2026-12-31', { '2026-11-20': 'X', '2026-12-01': 'X' }); assert.deepStrictEqual([r.wolcha, r.leave.absent, r.leave.was, r.leave.free], [1, [], ['2026-11-20'], ['2026-12-01']]);   // 같은 한 달에 든 결근: 지난달에 이미 뺐으므로 또 빼지 않는다
  r = L('2026-10', '2026-10-15', '2026-12-31', { '2026-10-20': 'X' }); assert.deepStrictEqual([r.leave.why, r.leave.next], ['first', ['2026-10-20']]); assert.deepStrictEqual(L('2026-10', '2026-10-15', '2026-11-10', { '2026-10-20': 'X' }).leave.next, []);
  // 기억해 둘 결근한 날: 소정근로일에 근무가 없는 날만. 휴관일(월)·연차·병가·계약 밖은 아니다
  assert.deepStrictEqual(W.missed(Object.assign({}, A0, { hire: '2026-10-15', end: '2026-12-31', codes: { '2026-12-01': 'X', '2026-10-13': 'X', '2026-10-19': 'X', '2026-10-20': 'X', '2026-10-21': '-', '2026-10-22': 'A', '2026-10-23': 'S', '2026-10-27': 'L2' } }), S2), ['2026-10-20', '2026-10-21', '2026-12-01']);
  r = L('2026-12', '2026-01-06', '2026-12-31', { '2026-12-22': 'X' }); assert.deepStrictEqual([r.wolcha, r.leave.free], [1, ['2026-12-22']]);               // 마지막 한 달(11/6~12/5)을 채운 뒤의 결근
  r = L('2026-11', '2026-10-15', '2026-12-31', { '2026-10-20': 'X' }); assert.deepStrictEqual([r.wolcha, r.leave.why, r.leave.absent], [0, 'absent', ['2026-10-20']]);   // 채용 첫 달의 결근은 다음 달에서 뺀다
  // 채용일을 모르면 달력의 한 달로 센다. 종료일이 그 달 말일이면 없고, 다음 달까지 이어지면 있다
  assert.deepStrictEqual([['2026-12', ''], ['2026-12', '2026-12-31'], ['2026-12', '2027-01-01'], ['2026-11', '2026-12-31']].map(([m, e]) => L(m, '', e).wolcha), [1, 0, 1, 1]);
  assert.deepStrictEqual([L('2026-10', '', '', {}, { kind: 'weekend' }).wolcha, L('2026-11', '', '', {}, {}, { closedDates: Array.from({ length: 30 }, (_, i) => '2026-11-' + pad(i + 1)) }).wolcha], [0, 0]); }   // 주 15시간 미만, 한 달 내내 휴관
// 5) 2026-12 에 고친 것
r = C({ '2026-10-13': 'A' }); const r17 = C({ '2026-10-13': 'A' }, {}, { ovr: { days: 17 } }); assert.deepStrictEqual([r.days, r17.basePay], [17, r.basePay]);   // 자동과 같은 날수를 적으면 금액도 같다(연차는 그대로 유급)
r = C({}, { snackPerDay: 5000 }, { ovr: { days: 10 } }); assert.strictEqual(r.snack, 50000);
r = C({}, {}, { insO: { health0: 80000 } }); assert.deepStrictEqual([r.ded.health, r.ded.employ, r.edited.includes('ins_health0')], [80000, ca.ded.employ, true]);   // 손으로 고친 보험료
{ const y = Object.assign({}, b, { ins: null }), e0 = W.calcWorker(y, S).ded.employ; assert.ok(e0 > 0); assert.strictEqual(W.calcWorker(Object.assign({}, y, { insO: { health0: 9000 } }), S).ded.employ, e0); }   // 건강보험만 적어도 고용보험 어림값은 남는다
r = C({}, {}, { hire: '2026-10-30', end: '2026-10-01' }); assert.deepStrictEqual([r.badDates, r.daily, r.contractDays], [true, false, null]);
assert.deepStrictEqual([C({}, {}, { hire: '2026-10-01', end: '2026-12-31' }).daily, C({}, {}, { hire: '2026-10-01', end: '2027-01-01' }).daily], [true, false]);   // 92일까지
assert.strictEqual(W.calcWorker(Object.assign({}, b, { ovr: { juPay: 60140 } }), S).special, true);
[['51.2.3', '1951-02-03'], ['1951.2.3', '1951-02-03'], ['1951년 2월 3일', '1951-02-03'], ['62. 1. 3.', '1962-01-03'], ['1951-02-03', '1951-02-03'], ['510203-1234567', '1951-02-03'], ['510203', '1951-02-03'], ['50203', '2005-02-03'], ['', '']].forEach(([x, y]) => assert.strictEqual(W.parseRrn(x).birth8, y, x));
assert.deepStrictEqual(['510203-1******', '5102031234567', '19510203', '1951-02-03'].map(W.birth6Of), ['510203', '510203', '510203', '510203']);
const RS = rows => W.parseRoster(rows, v => P.seomuExtractPerson(v).name);
let q = RS([['성명', '주민등록번호', '은행', '계좌번호', '구분', '입사일(선택)', '소득세(선택)'], ['박용군', '900101', '농협', '352-01-2345678', '토·일', '2026.10.15', '5000'], ['1. 이수과', '900101', '', '농협(301-0000-1111-22)', '일용'], ['선우 진', '900101', '', '', '매일'], ['문화유산과', '', '', '']]);
assert.deepStrictEqual(q.workers.map(w => [w.name, w.kind, w.hire, w.tax, w.bank, w.account]), [['박용군', 'weekend', '2026-10-15', 5000, '농협', '352-01-2345678'], ['이수과', 'weekday', '', null, '농협', '301-0000-1111-22'], ['선우진', 'weekday', '', null, '', '']]); assert.deepStrictEqual(q.skipped, ['문화유산과']);
q = RS([['성명', '계약기간', '은행·계좌'], ['홍길동', '2026.9.1.~12.31.', '국민은행 123456-01-123456']]); assert.deepStrictEqual([q.workers[0].hire, q.workers[0].end, q.workers[0].bank, q.workers[0].account], ['2026-09-01', '2026-12-31', '국민은행', '123456-01-123456']);
assert.strictEqual(RS([['과목', '예산', '집행'], ['인건비', '1000', '20'], ['재료비', '30', '4']]).workers.length, 0);                                   // 예산표는 명부가 아니다
assert.deepStrictEqual(['평일', '주말', '토,일', '토~일', '일요일', '일용직', '화~일', '주5일', '격일'].map(k => RS([['성명', '구분'], ['홍길동', k]]).workers[0].kind).join(), 'weekday,weekend,weekend,weekend,weekend,weekday,weekday,weekday,weekday');
{ // 고지서를 두 파일로 나눠 넣기
  const H = (n, t, rows) => ({ [n]: [[t], ...rows] }), A1 = W.parseInsurance(H('건강보험', '2026년 10월', [['성명', '주민등록번호', '근로자총부담금', '사업장부담금'], ['홍평일', '510203-1******', 65070, 65070]])), B1 = W.parseInsurance(H('국민연금', '2026년 10월', [['성명', '생년월일', '본인기여금', '사용자부담금'], ['홍평일', '510203', 70000, 70000]]));
  const M = W.mergeInsurance(A1, B1), i = W.matchInsurance({ name: '홍평일', birth6: '510203' }, M); assert.deepStrictEqual([i.health[0], i.pension[0], Object.keys(M.found).length], [65070, 70000, 2]);
  const A2 = W.parseInsurance(H('건강보험', '2026년 10월', [['성명', '생년월일', '근로자총부담금', '사업장부담금'], ['김새벽', '700101', 100, 100]])); assert.strictEqual(W.matchInsurance({ name: '홍평일', birth6: '510203' }, W.mergeInsurance(M, A2)).health[0], 0);
  assert.deepStrictEqual(W.parseInsurance({ '고용 근로자 명부': [['고용 근로자 명부'], ['성명', '생년월일', '은행', '계좌번호'], ['홍길동', '900101', '농협', '352']] }).found, {});
}
{ // 열 이름이 다른 고지서: 읽을 수 있으면 읽고, 한쪽이라도 못 찾으면 말없이 0원으로 두지 않는다
  const P = (heads, vals = [70000, 80000], n = '국민연금보험료') => W.parseInsurance({ [n]: [['2026년 10월 ' + n], ['성명', '생년월일', ...heads], ['홍평일', '510203', ...vals]] }), one = (p, k = 'pension') => (Object.values(p.people)[0] || {})[k], side = (p, k = 'pension') => p.trouble[k] && [p.trouble[k].side, p.trouble[k].text];
  for (const h of [['본인기여금', '사용자부담금'], ['근로자부담금', '사용자부담금'], ['본인 부담금', '사업장\n부담금'], ['근로자기여금', '기관부담금']]) assert.deepStrictEqual([one(P(h)), side(P(h))], [[70000, 80000], undefined], h.join());
  let p = P(['본인 몫', '사용자부담금']); assert.deepStrictEqual([one(p), p.found.pension, side(p)], [[0, 80000], true, [0, '국민연금 시트에서 본인 부담금 열을 찾지 못해 0원으로 둡니다.']]);
  p = P(['본인기여금', '회사 몫']); assert.deepStrictEqual([one(p), side(p)], [[70000, 0], [1, '국민연금 시트에서 기관 부담금 열을 찾지 못해 0원으로 둡니다.']]);
  p = P(['금액1', '금액2']); assert.deepStrictEqual([!!p.found.pension, side(p)], [false, [null, '국민연금 시트에서 금액 열을 찾지 못해 0원으로 둡니다.']]);
  p = P(['근로자부담금', '근로자부담금', '사용자부담금'], [1, 2, 3]); assert.strictEqual(side(p)[0], 0, '같은 이름의 열이 둘이면 고르지 않는다');
  p = P(['장기요양보험료', '근로자부담금', '사업장부담금'], [7000, 50000, 57000], '건강보험'); assert.deepStrictEqual([one(p, 'health')[0], side(p, 'health')[0]], [0, 0], '요양이 따로 있으면 건강 몫만 읽고 끝내지 않는다');
  p = P(['근로자부담금', '사업장부담금'], [57000, 57000], '건강보험'); assert.deepStrictEqual([one(p, 'health'), side(p, 'health')], [[57000, 57000], undefined]);
  p = W.parseInsurance({ '건강보험 표지': [['건강보험 고지서 표지'], ['익산시장 귀하']], '건강보험': [['2026년 10월 건강보험'], ['성명', '생년월일', '근로자총부담금', '사업장부담금'], ['홍평일', '510203', 1, 1]] }); assert.deepStrictEqual(p.trouble, {}, '표지가 있어도 읽은 시트가 있으면 알리지 않는다');
  const H = P(['근로자부담금', '사업장부담금'], [57000, 57000], '건강보험'); p = W.mergeInsurance(P(['본인 몫', '사용자부담금']), H); assert.ok(side(p) && p.found.health, '다른 고지서를 더 넣어도 못 찾은 것은 남는다'); p = W.mergeInsurance(p, P(['본인기여금', '사용자부담금'])); assert.deepStrictEqual([one(p), p.trouble], [[70000, 80000], {}], '제대로 된 것을 넣으면 사라진다');
  p = W.mergeInsurance(P(['본인기여금', '사용자부담금']), P(['금액1', '금액2'])); assert.deepStrictEqual([one(p), p.trouble], [[70000, 80000], {}], '못 읽는 파일이 먼저 읽은 금액을 지우지 않는다');
}
{ // 같은 이름이 둘이고 산재에는 생년월일이 없을 때: 넣지 않고 합계를 알려 준다. 한 사람뿐이면 전처럼 넣는다
  const mk = names => W.parseInsurance({ '건강보험': [['2026년 10월 건강보험'], ['성명', '생년월일', '근로자총부담금', '사업장부담금'], ...names.map(([n, b]) => [n, b, 100, 100])], '산재보험료': [['2026년 10월 산재보험'], ['근로자명', '보험료합계'], ...names.map(([n], i) => [n, 1000 * (i + 1)])] });
  const two = mk([['홍길동', '800101'], ['홍길동', '900202'], ['김영희', '850505']]), at = (n, b) => { const i = W.matchInsurance({ name: n, birth6: b }, two); return [i.status, i.health[0], i.accident, i.shared]; };
  assert.deepStrictEqual(at('홍길동', '800101'), ['ok', 100, 0, { accident: 3000 }]); assert.deepStrictEqual(at('김영희', '850505'), ['ok', 100, 3000, {}]);
}
console.log('wagecalc OK');
