// NODE_PATH=<exceljs 가 있는 node_modules> node seomu/tests/test_certform.js — 수료증 취합 엑셀 양식 인식·채우기 (모두 가짜 이름)
const ExcelJS = require('exceljs'), assert = require('assert'), F = require('../shared/certform.js');
const B = { top: { style: 'thin' }, left: { style: 'thin' }, bottom: { style: 'thin' }, right: { style: 'thin' } };
function sheet(rows, opt = {}) { const wb = new ExcelJS.Workbook(), ws = wb.addWorksheet(opt.name || '명단'); rows.forEach((r, i) => r.forEach((v, j) => { const c = ws.getCell(i + 1, j + 1); if (v !== null) c.value = v; if (i >= (opt.top || 0) && (!opt.end || i < opt.end)) c.border = B; })); return { wb, ws }; }
const cert = (n, g, d, c, t, x) => Object.assign({ 성명: n, 직급: g, 부서명: d, 과정명: c || '장애인식개선교육', 이수일: t || '2026.10.02' }, x);
const reload = async wb => { const w = new ExcelJS.Workbook(); await w.xlsx.load(await wb.xlsx.writeBuffer()); return w; };
const row = (ws, r) => ws.getRow(r).values.slice(1).map(v => v && v.richText ? v.richText.map(x => x.text).join('') : v);
const T = [], t = (n, f) => T.push([n, f]);

t('열 제목 알아보기', () => {
  const m = { '성  명': '성명', '이름(한글)': '성명', '직 급\n(직위)': '직급', '소속(부서)명': '부서명', '실과소': '부서명', '기관명': '기관명', '교육 과정명': '과정명', '교육명': '과정명', '교육이수일': '이수일', '수료일자': '이수일', '교육일시': '이수일', '교육기간': '교육기간', '이수시간': '교육시간', '제출여부(O/X)': '제출여부', '연 번': '연번', 'No.': '연번', '비 고': '비고', '직급 성명': '직급+성명', '성명(직급)': '직급+성명', '직렬': '직렬', '교육기관': null, '확인자 성명': null, '생년월일': null, '사번': null };
  for (const k in m) assert.strictEqual(F.classify(k), m[k], k);
});
t('띄어 쓴 제목·서식 글자·직급 모양(지방행정서기보)', async () => {
  const { wb, ws } = sheet([['교육 이수자 명단 (부서별 제출)'], ['연번', { richText: [{ text: '성  ' }, { text: '명' }] }, '직 급', '소 속', '교육명', '이수일', '사번', '비고'],
    [1, '홍 길 동', '지방행정서기보', '총무과', null, null, 'A100', '휴직예정'], [2, '김영희', null, '총무과', null, null, 'A101', null], [3, null, null, null, null, null, null, null]], { top: 1 });
  ws.mergeCells('A1:H1');
  const a = F.analyze(wb); assert.strictEqual(a.headerRow, 2); assert.deepStrictEqual(a.people.map(p => p.name), ['홍길동', '김영희']);
  const r = F.fill(wb, a, [cert('김영희', '행정8급', '총무과'), cert('이새롬', '사회복지9급', '복지과')], {});
  const w = (await reload(wb)).worksheets[0];
  assert.deepStrictEqual(row(w, 3), [1, '홍 길 동', '지방행정서기보', '총무과', , , 'A100', '휴직예정', 'x'].map(x => x));
  assert.deepStrictEqual(row(w, 4).slice(0, 7), [2, '김영희', '지방행정서기', '총무과', '장애인식개선교육', '2026.10.02', 'A101']);
  assert.deepStrictEqual(row(w, 5).slice(0, 5), [3, '이새롬', '지방사회복지서기보', '복지과', '장애인식개선교육']);
  assert.deepStrictEqual([r.matched, r.added, r.missing], [1, ['이새롬'], ['홍길동']]);
});
t('명단보다 사람이 많으면 합계·서명란을 밀고, 앞사람 자리는 그대로', async () => {
  const { wb, ws } = sheet([['연번', '부서명', '성명', '직급', '이수일'], [1, '총무과', '홍길동', '9급', null], [2, '총무과', '김영희', '8급', null], ['합계', null, { formula: 'COUNTA(C2:C3)', result: 2 }, null, null], ['위와 같이 제출합니다.']], { end: 4 });
  ws.mergeCells('A5:E5'); ws.getRow(3).height = 31;
  F.fill(wb, F.analyze(wb), [cert('김영희', '행정8급', '총무과'), cert('박하나', '세무7급', '세무과'), cert('최두리', '행정6급', '세무과')], {});
  const w = (await reload(wb)).worksheets[0];
  assert.deepStrictEqual(row(w, 2).slice(0, 4), [1, '총무과', '홍길동', '9급']); assert.deepStrictEqual(row(w, 3).slice(0, 5), [2, '총무과', '김영희', '8급', '2026.10.02']);
  assert.deepStrictEqual(row(w, 4).slice(0, 5), [3, '세무과', '박하나', '7급', '2026.10.02']); assert.strictEqual(w.getCell('C5').value, '최두리');
  assert.strictEqual(w.getCell('A6').value, '합계'); assert.strictEqual(w.getCell('C6').formula, 'COUNTA(C2:C5)'); assert.strictEqual(w.getCell('A7').value, '위와 같이 제출합니다.'); assert.ok(w.getCell('E7').isMerged);
  assert.ok(w.getCell('C5').border.top);
});
t('두 줄 제목(세로 병합) + 과정별 표 + 부서 세로 병합', async () => {
  const { wb, ws } = sheet([['법정의무교육 이수현황'], ['연번', '부서', '직급', '성명', '이수과정', null, null, '비고'], [null, null, null, null, '장애인\n인식개선', '성희롱 예방교육', '청렴교육', null],
    [1, '총무과', '행정7급', '홍길동', null, null, null, null], [2, null, '행정9급', '김영희', null, null, null, null], [3, '세무과', '세무8급', '박하나', null, null, null, null]], { top: 1 });
  ws.mergeCells('A1:H1'); ['A2:A3', 'B2:B3', 'C2:C3', 'D2:D3', 'E2:G2', 'H2:H3', 'B4:B5'].forEach(m => ws.mergeCells(m));
  const a = F.analyze(wb); assert.strictEqual(a.headerRow, 3); assert.strictEqual(a.people.length, 3); assert.strictEqual(a.people[1].dept, '총무과');
  const r = F.fill(wb, a, [cert('홍길동', '행정7급', '총무과', '사회적 장애인식개선교육 「깨닫다」'), cert('홍길동', '행정7급', '총무과', '2026년 직장 내 성희롱 예방 교육'), cert('김영희', '행정9급', '총무과', '청렴 교육 기본과정'), cert('김영희', '행정9급', '총무과', '엑셀 활용')], {});
  const w = (await reload(wb)).worksheets[0];
  assert.deepStrictEqual([w.getCell('E4').value, w.getCell('F4').value, w.getCell('G4').value], ['o', 'o', null]); assert.deepStrictEqual([w.getCell('E5').value, w.getCell('G5').value], [null, 'o']);
  assert.strictEqual(w.getCell('B4').value, '총무과'); assert.strictEqual(w.rowCount, 6); assert.deepStrictEqual(r.noCourse, ['김영희: 엑셀 활용']);
});
t('좌우로 나란한 표', async () => {
  const { wb } = sheet([['연번', '성명', '이수일', '연번', '성명', '이수일'], [1, null, null, 3, null, null], [2, null, null, 4, null, null]]);
  F.fill(wb, F.analyze(wb), ['가나다', '나다라', '다라마'].map(n => cert('홍' + n.slice(1), '', '', '', '')), {});
  const w = (await reload(wb)).worksheets[0];
  assert.deepStrictEqual(row(w, 2).slice(0, 5), [1, '홍나다', '2026.10.02', 3, '홍라마']); assert.strictEqual(w.getCell('B3').value, '홍다라');
});
t('동명이인·한 사람이 수료증 여러 장·동명 구분 표시', async () => {
  const { wb } = sheet([['연번', '부서명', '직급', '성명', '과정명', '이수일'], [1, '총무과', '행정7급', '홍길동A', null, null], [2, '세무과', '한시임기제', '홍길동B', null, null]]);
  const a = F.analyze(wb);
  const r = F.fill(wb, a, [cert('홍길동', '한시임기제', '세무과'), cert('홍길동', '행정7급', '총무과', '청렴교육', '2026.10.05'), cert('홍길동', '행정7급', '총무과', '안전교육', '2026.11.01')], {});
  const ws = wb.worksheets[0];
  assert.strictEqual(ws.rowCount, 3); assert.strictEqual(ws.getCell('E2').value, '청렴교육\n안전교육'); assert.strictEqual(ws.getCell('F2').value, '2026.10.05\n2026.11.01'); assert.strictEqual(ws.getCell('E3').value, '장애인식개선교육'); assert.deepStrictEqual(r.added, []);
});
t('직렬+급수 나눈 칸, 날짜 칸, 드롭다운, 한 칸 직급+성명', async () => {
  let { wb, ws } = sheet([['직렬', '직급', '성명', '이수일', '제출여부'], [null, null, null, null, null]]);
  ws.getCell('D2').numFmt = 'yyyy-mm-dd'; ws.getCell('E2').dataValidation = { type: 'list', formulae: ['"제출,미제출"'] };
  F.fill(wb, F.analyze(wb), [cert('홍길동', '지방행정서기보', '')], {});
  assert.deepStrictEqual([ws.getCell('A2').value, ws.getCell('B2').value, ws.getCell('E2').value], ['행정', '9급', '제출']); assert.ok(ws.getCell('D2').value instanceof Date);
  ({ wb, ws } = sheet([['소속', '직급 및 성명', '이수일자'], ['총무과', '행정7급 홍길동', "26. 9. 1."], ['총무과', '행정9급 김영희', null], [null, null, null]]));
  F.fill(wb, F.analyze(wb), [cert('김영희', '', '총무과'), cert('박하나', '행정8급', '세무과')], {});
  assert.strictEqual(ws.getCell('C3').value, '26. 10. 2.'); assert.strictEqual(ws.getCell('B4').value, '행정8급 박하나'); assert.strictEqual(ws.getCell('B2').value, '행정7급 홍길동');
});
t('스캔 오인식 한 글자는 직급·부서가 같을 때만', () => {
  const p = [{ name: '홍길동', key: '홍길동', grade: '9급', dept: '총무과' }];
  assert.ok(F.match(p, [cert('홍길둥', '행정9급', '', '', '', { usedOcr: true })])[0].guess);
  assert.strictEqual(F.match(p, [cert('홍길둥', '행정9급', '총무과')])[0].person, null);
  assert.strictEqual(F.match(p, [cert('홍길둥', '행정7급', '세무과', '', '', { usedOcr: true })])[0].person, null);
});
t('두 번째 취합 때 이미 낸 사람은 유지, 안내 시트가 앞에 있어도 명단 시트를 고름', async () => {
  const wb = new ExcelJS.Workbook(); wb.addWorksheet('작성요령').getCell('A1').value = '성명은 한글로 적습니다';
  const ws = wb.addWorksheet('명단'); [['부서명 :'], ['성명', '이수일', '제출여부'], ['홍길동', '2026.09.01', 'o'], ['김영희', null, 'x']].forEach((r, i) => r.forEach((v, j) => { ws.getCell(i + 1, j + 1).value = v; if (i) ws.getCell(i + 1, j + 1).border = B; }));
  const a = F.analyze(wb); assert.strictEqual(a.sheet, '명단');
  const r = F.fill(wb, a, [cert('김영희', '', '')], { dept: '총무과' });
  assert.deepStrictEqual([ws.getCell('C3').value, ws.getCell('B3').value, ws.getCell('C4').value, ws.getCell('A1').value], ['o', '2026.09.01', 'o', '부서명 : 총무과']); assert.deepStrictEqual([r.missing, r.earlier], [[], ['홍길동']]);
});
t('안 낸 사람은 제출여부 열이 없어도 이수일로 알아본다, X 라고 적힌 사람은 안 낸 것', async () => {
  const { wb } = sheet([['연번', '성명', '이수일', '제출여부'], [1, '홍길동', '2026.09.01', null], [2, '김영희', null, null], [3, '박하나', '2026.09.01', '미제출'], [4, '최두리', null, 'O']]);
  assert.deepStrictEqual(F.analyze(wb).people.map(p => p.done), [true, false, false, true]);
  const two = sheet([['연번', '성명', '이수일'], [1, '홍길동', '2026.09.01'], [2, '김영희', null]]);
  const r = F.fill(two.wb, F.analyze(two.wb), [], { addSubmit: false }); assert.deepStrictEqual([r.missing, r.earlier], [['김영희'], ['홍길동']]); assert.strictEqual(two.ws.getCell('D1').value, null);
});
t('비고는 표에 적은 말만 빈칸에, 이미 적힌 비고는 그대로', async () => {
  const { wb, ws } = sheet([['연번', '성명', '과정명', '비고'], [1, '홍길동', null, null], [2, '김영희', null, '휴직']]);
  F.fill(wb, F.analyze(wb), [cert('홍길동', '', '', '', '', { 비고: '재교육' }), cert('김영희', '', '', '', '', { 비고: '무시' })], {});
  assert.deepStrictEqual([ws.getCell('D2').value, ws.getCell('D3').value], ['재교육', '휴직']);
});
t('긴 과정명: 조금 길면 글자를 줄이고, 많이 길면 줄을 바꾸고 줄을 높인다', async () => {
  const { wb, ws } = sheet([['연번', '성명', '과정명'], [1, '홍길동', null], [2, '김영희', null], [3, '박하나', null]]); ws.getColumn(3).width = 24;
  F.fill(wb, F.analyze(wb), [cert('홍길동', '', '', '청렴교육'), cert('김영희', '', '', '장애인식개선교육 심화과정'), cert('박하나', '', '', '2026년 고용노동부와 보건복지부가 함께하는 직장 내 장애인 인식개선교육(법정의무교육)')], { addSubmit: false });
  const al = c => ws.getCell(c).alignment || {}; assert.deepStrictEqual([al('C2').shrinkToFit, al('C2').wrapText], [undefined, undefined]); assert.strictEqual(al('C3').shrinkToFit, true); assert.deepStrictEqual([al('C4').shrinkToFit, al('C4').wrapText], [undefined, true]);
  assert.ok(ws.getRow(4).height >= 60, '줄 높이 ' + ws.getRow(4).height); assert.ok(!ws.getRow(2).height); assert.strictEqual(ws.rowCount, 4);
});
t('덧붙인 제출여부 열: 두 줄 제목은 합치고, 빈 줄과 합계 줄까지 테두리를 잇는다', async () => {
  const { wb, ws } = sheet([['연번', '성명', '직급'], [null, null, null], [1, '홍길동', '9급'], [2, null, null], ['합계', null, null]]); ['A1:A2', 'B1:B2', 'C1:C2', 'A5:B5'].forEach(m => ws.mergeCells(m));
  const a = F.analyze(wb); assert.strictEqual(a.headerRow, 2); F.fill(wb, a, [cert('홍길동', '행정9급', '')], {}); const w = (await reload(wb)).worksheets[0];
  assert.strictEqual(w.getCell('D1').value, '제출여부'); assert.strictEqual(w.getCell('D2').master.address, 'D1'); ['D3', 'D4', 'D5'].forEach(c => assert.ok((w.getCell(c).border || {}).right, c)); assert.strictEqual(w.getCell('D3').value, 'o');
});
(async () => { let bad = 0; for (const [n, f] of T) try { await f(); console.log('  ok  ' + n); } catch (e) { bad++; console.log('  NG  ' + n + '\n' + e.stack.split('\n').slice(0, 14).join('\n')); } console.log(bad ? 'certform FAIL ' + bad : 'certform OK'); process.exit(bad ? 1 : 0); })();
