/* ============================================================
   엑셀 양식 읽기·채우기 (수료증 취합용, ExcelJS 통합문서 위에서 동작)
   원칙
     1) 양식에 이미 적힌 글자·수식·모르는 열은 지우지 않는다. 빈칸만 채운다.
     2) 열 제목은 띄어쓰기·줄바꿈·괄호·번호를 무시하고 뜻으로 알아본다("성  명", "이름(한글)", "직 급(직위)").
     3) 명단에 있는 사람은 그 줄에, 없는 사람은 빈 줄 → 표 끝 순서로 넣는다. 합계·서명란은 아래로 밀어 지킨다.
     4) 값의 모양(9급/행정9급/지방행정서기보, 2026.01.02/날짜칸)은 양식에 적힌 예를 따른다.
   Node(시험)와 브라우저에서 같이 쓴다.
   ============================================================ */
var CERTFORM = (function () {
  'use strict';
  var PN = (typeof module !== 'undefined' && typeof seomuLooksLikePerson === 'undefined')
    ? require('./personname.js') : { seomuLooksLikePerson: typeof seomuLooksLikePerson !== 'undefined' ? seomuLooksLikePerson : null };

  /* ---------- 고를 수 있는 항목(열 연결 화면에서 그대로 보여 준다) ---------- */
  var FIELDS = ['연번', '부서명', '기관명', '성명', '직급', '직렬', '직급+성명', '과정명', '이수일', '교육기간', '교육시간', '제출여부', '비고'];

  function two(n) { return String(n).padStart(2, '0'); }
  function squash(s) { return String(s == null ? '' : s).replace(/\s+/g, ''); }

  /* 셀 → 글자 (서식 글자·수식·날짜·링크 모두) */
  function valText(v) {
    if (v == null) return '';
    if (v instanceof Date) return v.getUTCFullYear() + '.' + two(v.getUTCMonth() + 1) + '.' + two(v.getUTCDate());
    if (typeof v === 'object') {
      if (v.richText) return v.richText.map(function (t) { return t.text; }).join('');
      if ('formula' in v || 'sharedFormula' in v) return valText(v.result);
      if ('text' in v) return valText(v.text);
      if (v.error) return '';
      return '';
    }
    return String(v);
  }
  function cellText(c) { return valText(c.isMerged ? c.master.value : c.value).trim(); }
  function isFormula(c) { var v = c.value; return !!(v && typeof v === 'object' && ('formula' in v || 'sharedFormula' in v)); }
  function isSlave(c) { return c.isMerged && c.master.address !== c.address; }
  function hasBorder(c) { var b = c.border; return !!(b && ((b.top && b.top.style) || (b.bottom && b.bottom.style) || (b.left && b.left.style) || (b.right && b.right.style))); }

  /* ---------- 열 제목 알아보기 ---------- */
  function normHeader(h) { return squash(h).replace(/[\*※·ㆍ:：]/g, '').replace(/^[①-⑳\d]+[.\)]?/, ''); }
  function classify(raw) {
    var full = normHeader(raw);
    if (!full || full.length > 24) return null;
    var par = (full.match(/[\(（\[]([^\)）\]]*)[\)）\]]/) || [])[1] || '';
    var h = full.replace(/[\(（\[].*?[\)）\]]/g, '') || par;
    var NAME = /(성명|이름|성함|이수자명|수료자명|교육생명|대상자명|직원명|참석자명)$|^(이수자|수료자|교육생|대상자|참석자|교육이수자)$/;
    var GRADE = /(직급|직위|직책|계급|급수)/;
    if (/(담당자|작성자|확인자|결재|강사|신청자|추천인|부서장)/.test(h)) return null;
    if (/^(연번|순번|번호|순|no\.?|일련번호|연 번)$/i.test(h)) return '연번';
    var hasName = NAME.test(h) || /(성명|이름)/.test(h), hasGrade = GRADE.test(h);
    if ((hasName && (hasGrade || GRADE.test(par))) || (hasGrade && /(성명|이름)/.test(par)) || /^직성명$/.test(h)) return '직급+성명';
    if (hasName) return '성명';
    if (/^직렬(명)?$/.test(h)) return '직렬';
    if (hasGrade || /^직렬/.test(h)) return '직급';
    if (/(제출여부|제출유무|제출|이수여부|수료여부|이수유무|이수확인|참석여부|수강여부)$/.test(h) || /^(이수|수료|참석)$/.test(h) && /[ox○×✓√]/i.test(par)) return '제출여부';
    if (/(교육|이수|인정|학습|수강|연수)(인정)?(시간|시수)/.test(h) || /^(시간|시수)$/.test(h)) return '교육시간';
    if (/(교육|연수|이수|학습|수강|수료)?기간$/.test(h)) return '교육기간';
    if (/(이수|수료|교육|발급|수강|연수|참석|완료)(이수|수료)?(일자|일시|날짜|년월일|연월일|일)$/.test(h) || /^(일자|날짜|이수연월일)$/.test(h)) return '이수일';
    if (/(과정|교육|강좌|강의|연수|프로그램)(과정)?(명|제목|명칭|내용)$/.test(h) || /^(과정|교육과정|이수과정|수료과정|교육|강좌|교육종류|교육구분)$/.test(h)) return '과정명';
    if (/(시행|주관|발급|운영|실시|교육)기관/.test(h)) return null;
    if (/^(소속)?기관(명)?$/.test(h)) return '기관명';
    if (/(부서|소속|근무처|근무지|과명|부서명)/.test(h) || /^(과|실과|실과소|과소|읍면동|실과소읍면동|팀)$/.test(h)) return '부서명';
    if (/^(비고|비고사항|메모|기타|참고)$/.test(h)) return '비고';
    return null;
  }
  /* 과정별 표(성희롱예방 | 청렴 | …)의 열 제목인가 */
  function looksCourse(raw) {
    var h = normHeader(raw);
    if (h.length < 2 || h.length > 40) return false;
    if (/(기관|장소|방법|대상|인원|시간|주관|여부|결과|점수|방식|유형|연락처|전화|메일|사번|생년|구분)/.test(h)) return false;
    return /(예방|인식|개선|청렴|부패|성희롱|성폭력|성매매|가정폭력|양성평등|안전|보안|개인정보|통일|아동학대|장애인|인권|응급|소방|긴급복지|노인학대|자살|갑질|이해충돌|교육$)/.test(h);
  }
  var KEYWORD_STOP = /(교육과정|교육|과정|연수|법정의무|의무|온라인|사이버|\d{4}년도?|\d{4}|상반기|하반기|수료증?|이수증?|이수일|여부|함께하는|위한)/g;
  function courseKey(s) { return squash(s).replace(/[^가-힣A-Za-z0-9]/g, '').replace(KEYWORD_STOP, ''); }
  function bigrams(s) { var o = [], i; for (i = 0; i < s.length - 1; i++) o.push(s.slice(i, i + 2)); return o; }
  /* 양식의 과정 제목이 수료증 과정명에 얼마나 들어 있는가 (0~1) */
  function courseScore(header, course) {
    var h = courseKey(header), c = courseKey(course);
    if (!h || !c) return 0;
    if (c.indexOf(h) >= 0) return 1;
    if (c.length >= 3 && h.indexOf(c) >= 0) return 1;
    var bh = bigrams(h); if (!bh.length) return 0;
    var hit = bh.filter(function (b) { return c.indexOf(b) >= 0; }).length;
    return hit / bh.length;
  }

  /* ---------- 표 찾기 ---------- */
  function colsOf(ws) { return Math.min(ws.columnCount || 1, 80); }
  function isWide(ws, r, nCols) { /* 여러 칸을 합친 안내문·제목 줄 */
    var seen = {}, best = 0;
    for (var c = 1; c <= nCols; c++) { var cell = ws.getCell(r, c); if (cell.isMerged) { var a = cell.master.address; if (cellText(cell)) { seen[a] = (seen[a] || 0) + 1; best = Math.max(best, seen[a]); } } }
    return best >= 4 && best >= nCols * 0.5;
  }
  function headerAt(ws, r, nCols) {
    var list = [], own = 0, last = null, row = r;
    for (var c = 1; c <= nCols; c++) {
      var cell = ws.getCell(r, c), text = cellText(cell), master = cell.isMerged ? cell.master.address : cell.address;
      if (text && classify(text)) own++;
      if (!text && r > 1) { /* 두 줄 제목인데 세로로 합치지 않은 경우: 바로 윗줄을 본다 */
        var up = ws.getCell(r - 1, c), ut = cellText(up);
        if (ut && classify(ut)) { text = ut; master = up.isMerged ? up.master.address : up.address; }
      }
      if (!text || master === last) continue;
      last = master;
      var group = '';
      if (r > 1) { var g = ws.getCell(r - 1, c); if (g.isMerged && g.master.address !== master) { var gt = cellText(g); if (gt && normHeader(gt).length <= 30) group = gt; } }
      list.push({ col: c, text: text, group: group, field: classify(text) });
    }
    if (own < 1) return null;
    var kinds = {}; list.forEach(function (x) { if (x.field) kinds[x.field] = 1; });
    var score = Object.keys(kinds).length + (kinds['성명'] || kinds['직급+성명'] ? 3 : 0);
    /* 세로로 합친 제목이면 맨 아랫줄까지가 제목 */
    for (var guard = 0; guard < 5; guard++) {
      var grow = list.some(function (x) { var a = ws.getCell(row, x.col), b = ws.getCell(row + 1, x.col); return a.isMerged && b.isMerged && a.master.address === b.master.address; });
      if (!grow) break; row++;
    }
    return { row: r, bottom: row, list: list, score: score };
  }
  var FOOT = /^(합계|총계|소계|계|총인원|총원|누계|이상|위와같이|상기|작성자|확인자|담당자|※|붙임|끝$|주\)|비고[:：]|참고[:：]|\*)/;

  function analyzeSheet(ws) {
    var nCols = colsOf(ws), nRows = ws.rowCount || 1, best = null;
    for (var r = 1; r <= Math.min(30, nRows); r++) {
      var h = headerAt(ws, r, nCols);
      if (!h) continue;
      if (!best || h.score > best.score || (h.score === best.score && h.bottom === best.bottom && r > best.row)) best = h;
      else if (r <= best.bottom && h.bottom >= best.bottom && h.score >= best.score) best = h;
    }
    if (!best) return null;
    /* 세로 병합 제목이면 맨 아랫줄에서 다시 읽는다(아랫줄에 과정명·이수일이 나뉜 경우) */
    if (best.bottom > best.row) { var low = headerAt(ws, best.bottom, nCols); if (low && (low.score >= best.score || (low.score >= best.score - 1 && low.list.length > best.list.length))) best = low; }

    var cols = best.list.map(function (x) {
      var f = x.field, course = '';
      if (x.group && !classify(x.group) && looksCourse(x.group) && (f === '이수일' || f === '교육기간' || f === '교육시간' || f === '제출여부' || !f)) course = x.group;
      else if (!f && looksCourse(x.text)) { course = x.text; f = '이수표시'; }
      return { col: x.col, text: x.text.replace(/\s+/g, ' '), field: f || '', course: course };
    });
    /* 과정 제목처럼 보이는 열이 있어도 '과정명' 열이 따로 있으면 과정별 표가 아니다 */
    if (cols.some(function (c) { return c.field === '과정명'; })) cols.forEach(function (c) { if (c.field === '이수표시') c.field = ''; c.course = c.field && c.field !== '이수표시' ? c.course : ''; });

    /* 좌우로 나란한 표: 첫 항목이 다시 나오면 새 표 */
    var blocks = [], cur = null, first = (cols.filter(function (c) { return c.field; })[0] || {}).field;
    cols.forEach(function (c) {
      if (!cur || (c.field && c.field === first && cur.some(function (x) { return x.field === first; }))) { cur = []; blocks.push(cur); }
      if (c.field && !c.course && cur.some(function (x) { return x.field === c.field && !x.course; })) c.field = ''; /* 한 표 안의 같은 항목은 첫 열만 */
      cur.push(c);
    });
    blocks = blocks.filter(function (b) { return b.some(function (c) { return c.field === '성명' || c.field === '직급+성명'; }); });
    if (!blocks.length) blocks = [cols];
    /* 끝에 하나뿐인 비고·제출여부가 어느 표에도 속하도록 두지 않는다(첫 표 기준으로만 새 열을 덧붙인다) */
    return { sheet: ws.name, headerRow: best.bottom, score: best.score, nCols: nCols, blocks: blocks };
  }
  function analyze(wb) {
    var best = null;
    wb.worksheets.forEach(function (ws) {
      if (ws.state && ws.state !== 'visible') return;
      var a = analyzeSheet(ws);
      if (a && (!best || a.score > best.score)) best = a;
    });
    if (!best) return null;
    best.sheets = wb.worksheets.map(function (w) { return w.name; });
    best.people = readPeople(wb.getWorksheet(best.sheet), best);
    return best;
  }
  function fieldCol(block, f) { return block.filter(function (c) { return c.field === f && !c.course; })[0] || null; }

  /* ---------- 이름·직급 다루기 ---------- */
  var EMP = ['한시임기제', '전문임기제', '일반임기제', '시간선택제', '단시간근로자', '무기계약직', '임기제', '기간제', '계약직', '공무직', '촉탁직', '일용직', '별정직', '단시간', '청원경찰'];
  var GRADEISH = /(\d\s*급|서기관|사무관|주사보|서기보|주사|서기|주무관|연구관|연구사|지도관|지도사|팀장|과장|국장|계장|담당관|소방[사교장위경]|청원경찰)$/;
  function isGradeWord(t) { return GRADEISH.test(t) || EMP.indexOf(t) >= 0 || /급$/.test(t) && /\d/.test(t); }
  /* "행정7급 홍길동", "홍길동(한시임기제)", "홍 길 동", "홍길동\n총무과" → {name, grade} */
  function splitName(raw) {
    var s = String(raw == null ? '' : raw).replace(/ /g, ' ').trim(), grade = '';
    if (!s) return { name: '', grade: '' };
    var par = s.match(/[\(（\[]([^\)）\]]*)[\)）\]]/);
    if (par) { if (isGradeWord(squash(par[1]))) grade = squash(par[1]); s = s.replace(/[\(（\[].*?[\)）\]]/g, ' ').trim(); }
    if (/^([가-힣]\s+){1,3}[가-힣]$/.test(s)) return { name: squash(s), grade: grade };
    var toks = s.split(/\s+/), keep = [], gr = [];
    toks.forEach(function (t) { (isGradeWord(t) && toks.length > 1 ? gr : keep).push(t); });
    if (gr.length && keep.length) grade = grade || gr.join(' ');
    if (keep.length > 1) { var p = keep.filter(function (t) { return PN.seomuLooksLikePerson ? PN.seomuLooksLikePerson(t) : /^[가-힣]{2,4}$/.test(t); }); keep = p.length ? [p[0]] : [keep.join('')]; }
    return { name: keep.join(''), grade: grade };
  }
  /* 비교용: 공백·괄호·고용형태·동명이인 구분 표시(홍길동A, 홍길동2) 제거 */
  function nameKey(s) {
    var n = splitName(s).name;
    if (/^[가-힣]{2,}[A-Za-z\d]$/.test(n)) n = n.slice(0, -1);
    EMP.forEach(function (w) { if (n.length > w.length + 1 && n.indexOf(w) >= 0) n = n.split(w).join(''); });
    return n;
  }
  var RANK = [['서기관', 4], ['사무관', 5], ['주사보', 7], ['서기보', 9], ['주사', 6], ['서기', 8]];
  function parseGrade(g) {
    var s = squash(g).replace(/^지방/, ''), m = s.match(/^(.*?)(\d)급(.*)$/), i;
    if (m) return { series: m[1], n: +m[2], tail: m[3], raw: s };
    for (i = 0; i < RANK.length; i++) if (s.length >= RANK[i][0].length && s.slice(-RANK[i][0].length) === RANK[i][0]) return { series: s.slice(0, -RANK[i][0].length), n: RANK[i][1], tail: '', raw: s };
    return { series: '', n: 0, tail: '', raw: s };
  }
  function gradeKey(g) { var p = parseGrade(g); return p.n ? p.series + p.n : p.raw; }
  function sameGrade(a, b) { /* '9급' 과 '행정9급' 은 같은 직급으로 본다 */
    if (!a || !b) return false;
    var x = parseGrade(a), y = parseGrade(b);
    if (x.n && y.n) return x.n === y.n && (!x.series || !y.series || x.series === y.series);
    return gradeKey(a) === gradeKey(b);
  }
  function gradeStyle(samples, header, hasSeries) {
    var t = { num: 0, full: 0, title: 0, local: 0 };
    samples.forEach(function (s) {
      s = squash(s); if (!s) return;
      if (/^\d급$/.test(s)) t.num++; else if (/\d급/.test(s)) t.full++;
      else if (/^지방/.test(s)) t.local++; else if (parseGrade(s).n) t.title++;
    });
    var best = Object.keys(t).sort(function (a, b) { return t[b] - t[a]; })[0];
    if (t[best]) return best;
    return hasSeries ? 'num' : 'full';
  }
  function fmtGrade(g, style) {
    var p = parseGrade(g);
    if (!p.n) return String(g || '').trim();
    if (style === 'num') return p.n + '급' + p.tail;
    var word = (RANK.filter(function (x) { return x[1] === p.n; })[0] || [''])[0];
    if ((style === 'title' || style === 'local') && word && p.series) return (style === 'local' ? '지방' : '') + p.series + word;
    return p.series + p.n + '급' + p.tail;
  }

  /* ---------- 이미 적힌 명단 읽기 ---------- */
  function rowTexts(ws, r, a) { var o = [], c; for (c = 1; c <= a.nCols; c++) { var cell = ws.getCell(r, c); if (!isSlave(cell)) { var t = cellText(cell); if (t) o.push({ c: c, t: t }); } } return o; }
  function isFooter(ws, r, a) {
    if (isWide(ws, r, a.nCols)) return true;
    return rowTexts(ws, r, a).slice(0, 3).some(function (x) { return FOOT.test(squash(x.t)); });
  }
  function nameCell(ws, r, block) { var c = fieldCol(block, '성명') || fieldCol(block, '직급+성명'); return c ? ws.getCell(r, c.col) : null; }
  function layout(ws, a) {
    var out = [], last = a.headerRow, r, end = ws.rowCount || a.headerRow;
    for (r = a.headerRow + 1; r <= end; r++) {
      var foot = isFooter(ws, r, a);
      a.blocks.forEach(function (b, bi) {
        var nc = nameCell(ws, r, b); if (!nc) return;
        if (isSlave(nc) && nc.master.row !== r) return; /* 한 사람이 두 줄을 쓰는 양식의 둘째 줄 */
        var t = cellText(nc), kind = 'free';
        if (foot) kind = 'foot';
        else if (t) { if (/^(성명|이름)$/.test(squash(t))) kind = 'foot'; else kind = 'person'; }
        else if (!hasBorder(nc)) kind = 'blank';
        else { /* 이름은 비었는데 직급·날짜가 적힌 줄은 남의 자리로 보고 쓰지 않는다 */
          var used = b.some(function (c) { return ['직급', '직렬', '이수일', '교육기간'].indexOf(c.field) >= 0 && !c.course && cellText(ws.getCell(r, c.col)) && !isFormula(ws.getCell(r, c.col)); });
          if (used) kind = 'used';
        }
        out.push({ row: r, block: bi, kind: kind });
      });
    }
    /* 표 끝: 마지막 사람·빈칸 줄. 그 아래 서명란 칸(테두리 있음)이 빈 줄로 오해되지 않게 첫 합계·안내 줄 뒤의 빈 줄은 뺀다 */
    var lastPerson = 0, firstFoot = 0;
    out.forEach(function (x) { if (x.kind === 'person') lastPerson = Math.max(lastPerson, x.row); });
    out.forEach(function (x) { if (x.kind === 'foot' && x.row > lastPerson && (!firstFoot || x.row < firstFoot)) firstFoot = x.row; });
    var firstBlank = 0;
    out.forEach(function (x) { if (x.kind === 'blank' && x.row > lastPerson && x.row > a.headerRow && (!firstBlank || x.row < firstBlank)) firstBlank = x.row; });
    var stop = Math.min(firstFoot || 1e9, firstBlank || 1e9);
    var slots = out.filter(function (x) { return (x.kind === 'person' || x.kind === 'free' || x.kind === 'used') && x.row < stop; });
    slots.forEach(function (x) { last = Math.max(last, x.row); });
    return { slots: slots, last: last, hasBelow: out.some(function (x) { return x.row > last && rowTexts(ws, x.row, a).length > 0; }) };
  }
  function readPeople(ws, a) {
    if (!a.blocks.some(function (b) { return fieldCol(b, '성명') || fieldCol(b, '직급+성명'); })) return [];
    var L = layout(ws, a), res = [];
    L.slots.filter(function (x) { return x.kind === 'person'; }).forEach(function (x) {
      var b = a.blocks[x.block], sp = splitName(cellText(nameCell(ws, x.row, b))), g = fieldCol(b, '직급'), s = fieldCol(b, '직렬'), d = fieldCol(b, '부서명');
      if (!sp.name || !/[가-힣A-Za-z]/.test(sp.name)) return;
      var gt = g ? cellText(ws.getCell(x.row, g.col)) : '', st = s ? cellText(ws.getCell(x.row, s.col)) : '';
      res.push({ row: x.row, block: x.block, name: sp.name, key: nameKey(sp.name), grade: (st && /^\d급$/.test(squash(gt)) ? st + gt : gt) || sp.grade, gradeInName: !gt && !!sp.grade, dept: d ? cellText(ws.getCell(x.row, d.col)) : '' });
    });
    return res;
  }

  /* ---------- 사람 ↔ 명단 짝짓기 ---------- */
  function nearName(a, b) { /* 스캔 오인식용: 같은 길이(3자 이상)에서 한 글자만 다름 */
    if (a.length !== b.length || a.length < 3 || a === b) return false;
    var d = 0; for (var i = 0; i < a.length; i++) if (a[i] !== b[i]) d++; return d === 1;
  }
  function deptSame(a, b) { a = squash(a); b = squash(b); return !!a && !!b && (a === b || a.slice(-b.length) === b || b.slice(-a.length) === a); }
  /* 결과: [{person|null, guess:bool}] (rows 와 같은 순서) */
  function match(people, rows) {
    var given = people.map(function () { return []; });
    var res = rows.map(function () { return { person: null, guess: false }; });
    function narrow(c, test) { var n = c.filter(test); return n.length ? n : c; }
    rows.forEach(function (r, i) {
      var k = nameKey(r.성명); if (!k) return;
      var c = people.map(function (p, pi) { return pi; }).filter(function (pi) { return people[pi].key === k; });
      if (!c.length) return;
      if (c.length > 1) c = narrow(c, function (pi) { return r.직급 && sameGrade(people[pi].grade, r.직급); });
      if (c.length > 1) c = narrow(c, function (pi) { return deptSame(people[pi].dept, r.부서명); });
      if (c.length > 1) c = narrow(c, function (pi) { return !given[pi].some(function (o) { return squash(o.과정명) === squash(r.과정명); }); });
      if (c.length > 1) c = narrow(c, function (pi) { return !given[pi].length; });
      given[c[0]].push(r); res[i].person = people[c[0]];
    });
    rows.forEach(function (r, i) { /* 스캔본만: 남은 자리 중 한 글자 다른 사람이 딱 한 명이고 직급이나 부서가 같으면 그 사람 */
      if (res[i].person || !r.usedOcr) return;
      var k = nameKey(r.성명);
      var c = people.map(function (p, pi) { return pi; }).filter(function (pi) { return !given[pi].length && nearName(people[pi].key, k) && (sameGrade(people[pi].grade, r.직급) || deptSame(people[pi].dept, r.부서명)); });
      if (c.length === 1) { given[c[0]].push(r); res[i] = { person: people[c[0]], guess: true }; }
    });
    return res;
  }

  /* ---------- 값 모양 맞추기 ---------- */
  function parseDate(s) { var m = String(s || '').match(/(\d{4})\s*[년.\-\/]\s*(\d{1,2})\s*[월.\-\/]\s*(\d{1,2})/); return m ? { y: +m[1], m: +m[2], d: +m[3] } : null; }
  function dateMaker(cells) { /* 그 열에 이미 적힌 날짜 모양을 따른다 */
    var style = 'dot', i, c, t, m;
    for (i = 0; i < cells.length; i++) {
      c = cells[i]; if (c.value instanceof Date) { style = 'cell'; break; }
      t = cellText(c);
      if ((m = t.match(/^'?(\d{2}|\d{4})(\s*[.\-\/년]\s*)(\d{1,2})(\s*[.\-\/월]\s*)(\d{1,2})(.*)$/))) { style = { yy: m[1].length === 2, a: m[2], b: m[4], end: m[6].replace(/[~∼].*$/, ''), pad: m[3].length === 2 }; break; }
      if (/yy/i.test(c.numFmt || '') && /d/i.test(c.numFmt || '')) { style = 'cell'; break; }
    }
    return function (s) {
      var d = parseDate(s); if (!d) return String(s || '');
      if (style === 'cell') return new Date(Date.UTC(d.y, d.m - 1, d.d));
      if (style === 'dot') return d.y + '.' + two(d.m) + '.' + two(d.d);
      var P = style.pad ? two : String;
      return (style.yy ? String(d.y).slice(2) : d.y) + style.a + P(d.m) + style.b + P(d.d) + style.end;
    };
  }
  function listOf(cell) { /* 드롭다운(목록) 값 */
    var dv = cell.dataValidation; if (!dv || dv.type !== 'list' || !dv.formulae) return null;
    var m = String(dv.formulae[0] || '').match(/^"(.*)"$/); return m ? m[1].split(',').map(function (s) { return s.trim(); }).filter(Boolean) : null;
  }
  var YES = /^(o|0|○|◯|●|◎|v|y|yes|√|✓|✔|제출|이수|수료|완료|참석|예)$/i, NO = /^(x|×|✕|n|no|미제출|미이수|미수료|미완료|미참석|불참|아니오)$/i;
  function markStyle(header, cells) {
    var y = '', n = '', L = null;
    cells.forEach(function (c) { L = L || listOf(c); var t = cellText(c); if (!y && YES.test(t)) y = t; if (!n && NO.test(t)) n = t; });
    if (L) { y = L.filter(function (t) { return YES.test(t); })[0] || y; n = L.filter(function (t) { return NO.test(t); })[0] || n; }
    var hint = String(header).match(/[\(（]\s*([^,\/\)）]+)\s*[,\/]\s*([^\)）]+)[\)）]/);
    if (hint && !y && YES.test(hint[1].trim())) { y = hint[1].trim(); n = n || hint[2].trim(); }
    return { yes: y || 'o', no: n || 'x' };
  }
  function snap(cell, v) { var L = listOf(cell); if (!L || typeof v !== 'string' || !v) return v; var k = squash(v); return L.filter(function (t) { return squash(t) === k; })[0] || L.filter(function (t) { return sameGrade(t, v); })[0] || v; }

  /* ---------- 줄 끼워 넣기 (아래 합계·서명란을 병합·수식째 민다) ---------- */
  function shiftFormula(f, last, n) {
    return f.replace(/("[^"]*")|(\$?[A-Z]{1,3}\$?)(\d+)(?::(\$?[A-Z]{1,3}\$?)(\d+))?(?![\d(A-Za-z])/g, function (m, q, c1, r1, c2, r2) {
      if (q) return q; r1 = +r1;
      if (c2) { r2 = +r2; return c1 + (r1 > last ? r1 + n : r1) + ':' + c2 + (r2 >= last ? r2 + n : r2); }
      return c1 + (r1 > last ? r1 + n : r1);
    });
  }
  function copyStyle(from, to) { to.style = JSON.parse(JSON.stringify(from.style || {})); }
  function openRows(ws, last, n) {
    var end = ws.rowCount, nc = ws.columnCount, r, c, merges = [];
    (ws.model.merges || []).slice().forEach(function (m) {
      var p = m.match(/^([A-Z]+)(\d+):([A-Z]+)(\d+)$/); if (!p) return;
      if (+p[2] > last) { merges.push([p[1], +p[2] + n, p[3], +p[4] + n]); ws.unMergeCells(m); }
    });
    for (r = last + 1; r <= end; r++) for (c = 1; c <= nc; c++) { var fc = ws.getCell(r, c); if (fc.value && fc.value.sharedFormula) fc.value = { formula: fc.formula, result: fc.result }; }
    for (r = end; r > last; r--) {
      var src = ws.getRow(r), dst = ws.getRow(r + n);
      dst.height = src.height;
      for (c = 1; c <= nc; c++) { var a = src.getCell(c), b = dst.getCell(c); b.value = a.value; copyStyle(a, b); if (a.dataValidation) { b.dataValidation = a.dataValidation; } if (r <= last + n) { a.value = null; a.dataValidation = undefined; } }
    }
    merges.forEach(function (m) { ws.mergeCells(m[0] + m[1] + ':' + m[2] + m[3]); });
    ws.eachRow({ includeEmpty: false }, function (row) { row.eachCell({ includeEmpty: false }, function (cell) {
      if (!isSlave(cell) && isFormula(cell) && cell.formula) { var nf = shiftFormula(cell.formula, last, n); if (nf !== cell.formula) cell.value = { formula: nf, result: cell.result }; }
    }); });
    if (ws.pageSetup && ws.pageSetup.printArea) ws.pageSetup.printArea = ws.pageSetup.printArea.replace(/([A-Z]+\$?)(\d+)$/, function (m, a, b) { return a + (+b >= last ? +b + n : b); });
  }

  /* ---------- 채우기 ----------
     rows: [{성명,직급,부서명,과정명,이수일,교육기간,교육시간,usedOcr}]
     opt : {org(header,row)→글자, dept, addSubmit:true|false|undefined, overwriteDate}
     돌려줌: {matched, guessed[], added[], missing[], noCourse[], cells} */
  function fill(wb, a, rows, opt) {
    opt = opt || {};
    var ws = wb.getWorksheet(a.sheet), people = readPeople(ws, a), M = match(people, rows), L = layout(ws, a);
    var rep = { matched: 0, guessed: [], added: [], missing: [], earlier: [], noCourse: [], people: people.length };
    var courseCols = a.blocks.some(function (b) { return b.some(function (c) { return c.course; }); });
    /* 줄마다 들어갈 수료증 모으기 */
    var jobs = [], byPerson = new Map(), extra = [];
    rows.forEach(function (r, i) {
      var p = M[i].person;
      if (p) { if (!byPerson.has(p)) { var j = { row: p.row, block: p.block, person: p, certs: [] }; byPerson.set(p, j); jobs.push(j); } byPerson.get(p).certs.push(r); if (M[i].guess) rep.guessed.push(r.성명 + ' → ' + p.name); }
      else {
        var hit = null; /* 과정별 표이거나 명단 양식이면 같은 사람은 한 줄에 모은다 */
        if ((courseCols || people.length) && r.성명) hit = extra.filter(function (e) { var o = e.certs[0]; return nameKey(o.성명) === nameKey(r.성명) && (!o.직급 || !r.직급 || sameGrade(o.직급, r.직급)) && (!o.부서명 || !r.부서명 || deptSame(o.부서명, r.부서명)); })[0];
        if (hit) hit.certs.push(r); else extra.push({ person: null, certs: [r] });
      }
    });
    rep.matched = byPerson.size;
    people.forEach(function (p) { if (!byPerson.has(p)) { rep.missing.push(p.name); jobs.push({ row: p.row, block: p.block, person: p, certs: [] }); } });
    var nameless = !a.blocks.some(function (b) { return fieldCol(b, '성명') || fieldCol(b, '직급+성명'); });
    var free = L.slots.filter(function (s) { return s.kind === 'free'; }).sort(function (x, y) { return x.block - y.block || x.row - y.row; });
    var refRow = L.slots.length ? L.slots[Math.min(1, L.slots.length - 1)].row : a.headerRow + 1;
    var short = nameless ? extra.length : Math.max(0, extra.length - free.length), addRows = Math.ceil(short / a.blocks.length);
    if (addRows > 0) {
      if (ws.rowCount > L.last && (L.hasBelow || rowsHaveMerge(ws, L.last))) openRows(ws, L.last, addRows);
      for (var k = 1; k <= addRows; k++) {
        var nr = ws.getRow(L.last + k), rr = ws.getRow(refRow); if (rr.height) nr.height = rr.height;
        for (var c = 1; c <= a.nCols; c++) { copyStyle(rr.getCell(c), nr.getCell(c)); var dv = rr.getCell(c).dataValidation; if (dv) nr.getCell(c).dataValidation = dv; }
      }
      for (var bi = 0; bi < a.blocks.length; bi++) for (k = 1; k <= addRows; k++) free.push({ row: L.last + k, block: bi, kind: 'free', isNew: true });
    }
    extra.forEach(function (e, i) { var s = free[i]; e.row = s.row; e.block = s.block; e.isNew = s.isNew; jobs.push(e); rep.added.push(e.certs[0].성명 || '(이름 없음)'); });

    /* 제출여부 열: 명단이 있는 양식에 없으면 오른쪽 끝에 붙인다 */
    var hasSubmit = a.blocks.some(function (b) { return b.some(function (c) { return c.field === '제출여부' && !c.course; }); });
    var wantSubmit = opt.addSubmit === undefined ? people.length > 0 && !courseCols && a.blocks.length === 1 : opt.addSubmit;
    var added = null;
    if (!hasSubmit && wantSubmit && a.blocks.length === 1) {
      var lastCol = Math.max.apply(null, a.blocks[0].map(function (c) { var w = c.col, cell = ws.getCell(a.headerRow, c.col); while (w < a.nCols && ws.getCell(a.headerRow, w + 1).isMerged && cell.isMerged && ws.getCell(a.headerRow, w + 1).master.address === cell.master.address) w++; return w; }));
      added = { col: lastCol + 1, text: '제출여부', field: '제출여부', course: '', isNew: true };
      var hc = ws.getCell(a.headerRow, added.col), hs = ws.getCell(a.headerRow, a.blocks[0][a.blocks[0].length - 1].col);
      copyStyle(hs, hc); hc.value = '제출여부'; ws.getColumn(added.col).width = 10;
      if (ws.pageSetup && ws.pageSetup.printArea) ws.pageSetup.printArea = ws.pageSetup.printArea.replace(/:\$?([A-Z]+)/, function (m, L0) { return ':' + (colNum(L0) < added.col ? colName(added.col) : L0); });
    }
    var tools = a.blocks.map(function (b) {
      return b.concat(added ? [added] : []).map(function (c) {
        var cells = L.slots.map(function (s) { return ws.getCell(s.row, c.col); });
        var samples = cells.map(cellText).filter(Boolean);
        return { c: c, date: dateMaker(cells), mark: markStyle(c.text, cells), grade: gradeStyle(samples, c.text, !!fieldCol(b, '직렬')), nameFirst: /^(성명|이름)/.test(normHeader(c.text)) };
      });
    });
    function uniq(list) { return list.filter(function (x, i) { return x && list.indexOf(x) === i; }); }
    function put(cell, v, force) {
      if (isSlave(cell) || isFormula(cell)) return;
      if (v === '' || v == null) return;
      if (cellText(cell) && !force) return;
      cell.value = v;
      if (v instanceof Date && !/yy/i.test(cell.numFmt || '')) cell.numFmt = 'yyyy.mm.dd';
      if (typeof v === 'string' && v.indexOf('\n') >= 0) cell.alignment = Object.assign({}, cell.alignment, { wrapText: true });
      else if (typeof v === 'string' && !(cell.alignment && cell.alignment.wrapText)) cell.alignment = Object.assign({}, cell.alignment, { shrinkToFit: true });
    }
    /* 연번: 비어 있는 칸만, 앞 번호에 이어서 */
    jobs.sort(function (x, y) { return x.block - y.block || x.row - y.row; });
    var seq = 0;
    jobs.forEach(function (j) {
      var person = j.person, certs = j.certs, one = certs[0];
      if (!certs.length && !person) return;
      var usedCourse = [];
      tools[j.block].forEach(function (t) {
        var c = t.c, cell = ws.getCell(j.row, c.col), v = '';
        if (!c.field || c.field === '비고') return;
        if (c.field === '연번') { var cur = parseInt(cellText(cell), 10); if (cur) seq = cur; else { seq++; put(cell, seq); } return; }
        if (c.course) {
          var hit = certs.filter(function (r) { return bestCourse(tools[j.block], r) === c.course; });
          if (!hit.length) return;
          hit.forEach(function (r) { if (usedCourse.indexOf(r) < 0) usedCourse.push(r); });
          if (c.field === '이수일') v = t.date(hit[hit.length - 1].이수일);
          else if (c.field === '교육기간') v = hit[0].교육기간 || hit[0].이수일;
          else if (c.field === '교육시간') v = hit[0].교육시간;
          else v = /일자|이수일|수료일|날짜/.test(c.text) ? t.date(hit[0].이수일) : t.mark.yes;
          put(cell, v, true); return;
        }
        if (c.field === '제출여부') {
          if (!certs.length && YES.test(cellText(cell))) { rep.missing = rep.missing.filter(function (n) { return n !== person.name; }); rep.earlier.push(person.name); return; } /* 지난번에 이미 낸 사람 */
          put(cell, certs.length ? t.mark.yes : (person ? t.mark.no : ''), true);
          if (c.isNew) { copyStyle(ws.getCell(j.row, a.blocks[0][a.blocks[0].length - 1].col), cell); var ok = certs.length > 0;
            cell.alignment = { horizontal: 'center', vertical: 'middle' }; cell.numFmt = 'General';
            cell.font = Object.assign({}, cell.font, { bold: true, color: { argb: ok ? 'FF16794F' : 'FFB0271E' } });
            cell.fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: ok ? 'FFE7F7EE' : 'FFFDEDED' } }; }
          return;
        }
        if (!certs.length) { if (c.field === '직급' && person && person.gradeInName) put(cell, person.grade); return; }
        var gradeAll = one.직급 || (person && person.grade) || '';
        switch (c.field) {
          case '성명': v = splitName(one.성명).name; break;
          case '직급': v = fmtGrade(person && person.gradeInName ? person.grade : gradeAll, t.grade); break;
          case '직렬': v = parseGrade(gradeAll).series; break;
          case '직급+성명': v = t.nameFirst ? splitName(one.성명).name + (gradeAll ? '(' + fmtGrade(gradeAll, t.grade) + ')' : '') : (gradeAll ? fmtGrade(gradeAll, t.grade) + ' ' : '') + splitName(one.성명).name; break;
          case '부서명': case '기관명': v = opt.org ? opt.org(c.field, one) : (one.부서명 || opt.dept || ''); break;
          case '과정명': v = uniq(certs.map(function (r) { return r.과정명; })).join('\n'); break;
          case '이수일': v = certs.length > 1 && uniq(certs.map(function (r) { return r.과정명; })).length > 1 && fieldCol(a.blocks[j.block], '과정명') ? certs.map(function (r) { return r.이수일; }).join('\n') : t.date(certs.map(function (r) { return r.이수일 || ''; }).sort().pop()); break;
          case '교육기간': v = uniq(certs.map(function (r) { return r.교육기간 || r.이수일; })).join('\n'); break;
          case '교육시간': v = uniq(certs.map(function (r) { return r.교육시간; })).join('\n'); break;
        }
        put(cell, snap(cell, v), c.field === '이수일' || c.field === '교육기간');
      });
      if (courseCols && !fieldCol(a.blocks[j.block], '과정명')) certs.forEach(function (r) { if (usedCourse.indexOf(r) < 0) rep.noCourse.push((r.성명 || '?') + ': ' + (r.과정명 || '과정명 없음')); });
    });
    /* 표 위의 "부서명 :" 빈칸 */
    if (opt.dept) for (var hr = 1; hr < a.headerRow; hr++) for (c = 1; c <= a.nCols; c++) {
      var lc = ws.getCell(hr, c); if (isSlave(lc)) continue;
      var lt = squash(cellText(lc));
      if (/^[○□◦▪\-]?(제출)?(부서|소속)(명)?[:：]$/.test(lt)) lc.value = cellText(lc).replace(/\s+$/, '') + ' ' + opt.dept;
    }
    return rep;
  }
  function bestCourse(ts, r) {
    var best = '', s = 0.49; ts.forEach(function (t) { if (!t.c.course) return; var x = courseScore(t.c.course, r.과정명); if (x > s) { s = x; best = t.c.course; } }); return best;
  }
  function rowsHaveMerge(ws, last) { return (ws.model.merges || []).some(function (m) { var p = m.match(/(\d+):/); return p && +p[1] > last; }); }
  function colNum(s) { var n = 0, i; for (i = 0; i < s.length; i++) n = n * 26 + s.charCodeAt(i) - 64; return n; }
  function colName(n) { var s = ''; while (n > 0) { s = String.fromCharCode(65 + (n - 1) % 26) + s; n = Math.floor((n - 1) / 26); } return s; }

  return { FIELDS: FIELDS, classify: classify, analyze: analyze, analyzeSheet: analyzeSheet, readPeople: readPeople, match: match, fill: fill, splitName: splitName, nameKey: nameKey, fmtGrade: fmtGrade, sameGrade: sameGrade, courseScore: courseScore, cellText: cellText, shiftFormula: shiftFormula, colName: colName };
})();
if (typeof module !== 'undefined') module.exports = CERTFORM;
