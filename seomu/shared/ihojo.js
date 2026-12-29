/*@include bankcode.js*/
/* 이호조 '거래처입력' 엑셀 (관내여비·관외출장·기간제 공용)
   넣어 준 양식(거래처입력 / 거래처입력설명 / 은행코드_참고자료)의 서식과 고르기 칸은 그대로 두고 값만 채운다.
   rows: 22칸 배열의 목록(거래처명, 거래처구분, … 입금명세). 다른 양식을 쓰려면 그 파일의 ArrayBuffer 를 tpl 로 넘긴다. more(통합문서)로 시트를 더할 수 있다. */
var SEOMU_IHOJO = '/*@b64 ihojo_template.xlsx*/';
function seomuB64Buf(b) { var s = atob(b), u = new Uint8Array(s.length); for (var i = 0; i < s.length; i++) u[i] = s.charCodeAt(i); return u.buffer; }
function seomuIhojoSheet(wb) { return wb.worksheets.filter(function (s) { return /거래처/.test(s.name) && !/설명/.test(s.name); })[0]; }
async function seomuIhojoBook(rows, tpl, more) {
  await seomuNeed('exceljs', 'jszip');
  var copy = function (o) { return o ? JSON.parse(JSON.stringify(o)) : null; }, N = 22;
  var src = tpl || seomuB64Buf(SEOMU_IHOJO), wb = new ExcelJS.Workbook(); await wb.xlsx.load(src.slice(0));
  var ws = seomuIhojoSheet(wb) || wb.worksheets[0], last = ws.rowCount || 1, style = [], dv = [];
  for (var c = 1; c <= N; c++) { style[c] = copy(ws.getCell(2, c).style); dv[c] = copy(ws.getCell(2, c).dataValidation); }
  for (var r = 2; r <= last; r++) for (c = 1; c <= N; c++) { var old = ws.getCell(r, c); if (old.value != null) old.value = null; } // 양식에 남아 있던 값
  rows.forEach(function (row, i) {
    for (var c = 1; c <= N; c++) {
      var cell = ws.getCell(i + 2, c), v = row[c - 1];
      if (i + 2 > last) { cell.style = copy(style[c]) || {}; if (dv[c]) cell.dataValidation = copy(dv[c]); }
      cell.value = v === '' || v == null ? null : v;
      // 양식 설명 6번: 0원이 '-' 로 보이면(회계 서식) 올릴 때 오류가 난다 → 0 으로 보이게
      if (v === 0) cell.style = Object.assign(copy(cell.style) || {}, { numFmt: '#,##0' });
    }
  });
  if (more) more(wb); // 시트를 더할 때
  return seomuKeepFont(await wb.xlsx.writeBuffer(), src);
}
/* ExcelJS 는 저장할 때 통합문서 기본 글꼴(표준 스타일)을 Calibri 로 바꿔 버린다. 열 너비는 기본 글꼴의 글자 폭을 단위로 하므로
   그대로 두면 열이 좁아져 숫자가 ### 로 보인다 → 원래 양식(src)의 기본 글꼴로 되돌린다. */
async function seomuKeepFont(buf, src) {
  if (!(await seomuLoad('jszip'))) return buf;
  var first = /(<fonts[^>]*>)\s*(<font>[\s\S]*?<\/font>)/, a = await JSZip.loadAsync(src), b = await JSZip.loadAsync(buf);
  var m = first.exec(await a.file('xl/styles.xml').async('string')), xml = await b.file('xl/styles.xml').async('string');
  if (!m) return buf;
  b.file('xl/styles.xml', xml.replace(first, function (x, head) { return head + m[2]; }));
  return b.generateAsync({ type: 'arraybuffer', compression: 'DEFLATE' });
}
