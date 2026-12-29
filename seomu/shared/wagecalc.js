/* ============================================================
   기간제 인부임 계산 (화면 없이 계산만 — Node 에서도 시험한다)
   규칙은 사용자가 준 2026.10 지급명세서에서 그대로 읽어 냈다.
     일급        = 최저시급 × 1일 소정근로시간(7)                     75,180 = 10,740 × 7
     주휴수당    = 주 소정근로시간/40 × 8 × 시급 (10원 미만 절사)       28h/주 → 60,140
                   · 주 15시간 이상이고 소정근로일을 개근한 주만 센다. 두 달에 걸친 주는 그 주가 시작한 달에 넣고, 계약이 일요일 전에 끝나는 마지막 주는 넣지 않는다
     월차수당    = 주휴 대상자가 한 달 소정근로일을 모두 채우면 1일(단가는 주휴와 같음), 근속 1년 미만일 때만
     지방소득세  = 소득세의 10% (10원 미만 절사)                       12,020 → 1,200
   주 15시간 미만(예: 주말 이틀 14h)은 주휴·월차 없음.
   ============================================================ */
var WAGE = (function () {
  'use strict';
  var P2 = function (n) { return String(n).padStart(2, '0'); };
  var floor10 = function (n) { return Math.floor(n / 10) * 10; };
  var DOW_KO = ['일', '월', '화', '수', '목', '금', '토'];
  var holidays = (typeof SEOMU_HOLIDAYS !== 'undefined') ? SEOMU_HOLIDAYS : {};

  function parseYm(ym) { var m = /^(\d{4})-(\d{1,2})$/.exec(String(ym || '')); return m ? { y: +m[1], m: +m[2] } : null; }
  function iso(y, m, d) { return y + '-' + P2(m) + '-' + P2(d); }
  function isoOf(dt) { return iso(dt.getFullYear(), dt.getMonth() + 1, dt.getDate()); }
  function dateOf(s) { var a = s.split('-'); return new Date(+a[0], a[1] - 1, +a[2]); }
  function daysInMonth(y, m) { return new Date(y, m, 0).getDate(); }
  function monthDates(ym) {
    var p = parseYm(ym), out = [];
    for (var d = 1; d <= daysInMonth(p.y, p.m); d++) out.push({ iso: iso(p.y, p.m, d), d: d, dow: new Date(p.y, p.m - 1, d).getDay() });
    return out;
  }
  function holidayName(isoStr) { return holidays[isoStr] || ''; }

  /* ---------- 주민번호 / 생년월일 ----------
     뒷자리는 읽자마자 버린다: 앞 6자리와 성별 숫자 1개(세기 판단용)만 남긴다. */
  function parseRrn(raw) {
    var s = String(raw == null ? '' : raw).replace(/[^0-9]/g, '');
    var res = { ok: false, birth6: '', birth8: '', y: 0, m: 0, d: 0, hadBack: false };
    if (!s) return res;
    var yy, mm, dd, cent = 0, ymd = /^\s*(\d{4}|\d{2})\s*[.\-\/년]\s*(\d{1,2})\s*[.\-\/월]\s*(\d{1,2})\s*[일.]?(\s+\d\d:\d\d)?\s*$/.exec(String(raw));
    if (ymd) {                                  // 1951.2.3 / 51. 2. 3. / 1951년 2월 3일
      yy = +ymd[1].slice(-2); mm = +ymd[2]; dd = +ymd[3];
      cent = ymd[1].length === 4 ? +ymd[1].slice(0, 2) * 100 : yy > (new Date().getFullYear() % 100) ? 1900 : 2000;
    } else if (s.length >= 12) {                       // 주민번호 전체 (엑셀이 앞 0을 지운 12자리 포함)
      s = s.padStart(13, '0');
      var g = +s[6];
      cent = (g === 1 || g === 2 || g === 5 || g === 6) ? 1900 : (g === 3 || g === 4 || g === 7 || g === 8) ? 2000 : (g === 9 || g === 0) ? 1800 : 0;
      yy = +s.slice(0, 2); mm = +s.slice(2, 4); dd = +s.slice(4, 6); res.hadBack = true;
    } else if (s.length === 7) {                // 앞6 + 성별
      var g2 = +s[6]; cent = (g2 === 1 || g2 === 2 || g2 === 5 || g2 === 6) ? 1900 : (g2 === 3 || g2 === 4 || g2 === 7 || g2 === 8) ? 2000 : 1800;
      yy = +s.slice(0, 2); mm = +s.slice(2, 4); dd = +s.slice(4, 6); res.hadBack = true;
    } else if (s.length === 8) {                // YYYYMMDD
      yy = +s.slice(2, 4); cent = +s.slice(0, 2) * 100; mm = +s.slice(4, 6); dd = +s.slice(6, 8);
    } else if (s.length === 6 || s.length === 5) { // yymmdd (엑셀이 앞 0을 지운 5자리 포함)
      s = s.padStart(6, '0'); yy = +s.slice(0, 2); mm = +s.slice(2, 4); dd = +s.slice(4, 6);
      cent = yy > (new Date().getFullYear() % 100) ? 1900 : 2000;
    } else return res;
    if (!(mm >= 1 && mm <= 12 && dd >= 1 && dd <= 31)) return res;
    res.ok = true; res.y = cent + yy; res.m = mm; res.d = dd;
    res.birth6 = P2(yy) + P2(mm) + P2(dd); res.birth8 = res.y + '-' + P2(mm) + '-' + P2(dd);
    return res;
  }
  /* 고지서의 생년월일 칸(980706, 19980706, 1998-07-06, 엑셀 날짜) → 'yymmdd' */
  function birth6Of(v) {
    if (v instanceof Date) { v = new Date(v.getTime() + 90000); return P2(v.getFullYear() % 100) + P2(v.getMonth() + 1) + P2(v.getDate()); }
    var ymd = /^\s*(\d{4}|\d{2})\s*[.\-\/년]\s*(\d{1,2})\s*[.\-\/월]\s*(\d{1,2})/.exec(String(v == null ? '' : v));
    if (ymd) return ymd[1].slice(-2) + P2(+ymd[2]) + P2(+ymd[3]);
    var s = String(v == null ? '' : v).replace(/[^0-9]/g, '');
    if (s.length === 8) return s.slice(2);
    if (s.length === 5) return '0' + s;
    if (s.length === 6 || s.length === 7) return s.slice(0, 6);      // 510203-1****** 처럼 뒷자리를 가린 것
    if (s.length === 12 || s.length === 13) return s.padStart(13, '0').slice(0, 6);
    return '';
  }
  function dateOnly(v) {   // 취득일자·고용일 → 'YYYY-MM-DD'
    if (v instanceof Date) return isoOf(new Date(v.getTime() + 90000)); // 엑셀 날짜가 52초 모자라 전날로 밀리는 것 보정
    var ymd = /^\s*(\d{4}|\d{2})\s*[.\-\/년]\s*(\d{1,2})\s*[.\-\/월]\s*(\d{1,2})/.exec(String(v == null ? '' : v)); // 2026.9.1 / 26. 9. 1.
    if (ymd) { var Y = ymd[1].length === 2 ? '20' + ymd[1] : ymd[1]; return Y === '9999' ? '' : Y + '-' + P2(+ymd[2]) + '-' + P2(+ymd[3]); }
    var s = String(v == null ? '' : v).replace(/[^0-9]/g, '');
    if (s.length === 8 && s !== '99991231') return s.slice(0, 4) + '-' + s.slice(4, 6) + '-' + s.slice(6, 8);
    return '';
  }

  /* ---------- 근무일 ---------- */
  function scheduledDow(w, S) {
    var closed = S.closedDow || [];
    var base = w.kind === 'weekend' ? [0, 6] : w.kind === 'custom' ? (w.dow || []) : [1, 2, 3, 4, 5];
    return base.filter(function (x) { return closed.indexOf(x) < 0; });
  }
  /* 쉬는 날(근무일에서 빠지지만 결근이 아님 → 주휴·월차 개근 판단에서도 빼고 본다):
     공휴일 제외를 켠 경우의 공휴일 + 설정에서 지정한 휴관 날짜 */
  function isOffHoliday(isoStr, S) { return (!!S.excludeHoliday && !!holidayName(isoStr)) || ((S.closedDates || []).indexOf(isoStr) >= 0); }

  /* ---------- 날짜별 근무 기호 (참고 프로그램 '기간제 인건비 프로그램'의 출퇴근 기호를 따름) ----------
     O 정상(○) · Ln 지각 n시간(▼n) · En 조퇴 n시간(△n) · X 결근(Ｘ) · A 연차·월차 사용(★) · H 반차(연차 0.5일)
     S 병가 · P 유급휴일(◈, 공휴일 쉬고 일급 지급) · W 휴일근무(■, 1.5배) · w 휴일 4시간 근무(□, 1.5배) · '' 근무 없음 */
  var CODE_INFO = {
    O: { sym: '○', label: '정상', att: 1 }, X: { sym: 'Ｘ', label: '결근', absent: 1 }, A: { sym: '★', label: '연차' }, H: { sym: '◐', label: '반차', att: 1 },
    S: { sym: '병', label: '병가' }, P: { sym: '◈', label: '유급휴일' }, W: { sym: '■', label: '휴일근무', att: 1 }, w: { sym: '□', label: '휴일 4시간', att: 1 },
    L: { sym: '▼', label: '지각', att: 1 }, E: { sym: '△', label: '조퇴', att: 1 }
  };
  function codeKey(c) { return c ? c.charAt(0) : ''; }
  function codeSym(c) { var k = codeKey(c), i = CODE_INFO[k]; return i ? i.sym + ((k === 'L' || k === 'E') ? c.slice(1) : '') : ''; }
  function contractRange(w, S) {
    var start = w.hire ? String(w.hire) : '', end = w.end ? String(w.end) : '';
    return { start: start, end: end };
  }
  function holidayMode(S) { return S.holidayMode || (S.excludeHoliday ? 'off' : 'work'); }
  /* 설정·근로 요일로 정해지는 기본 기호 */
  function defaultCode(w, S, d, dows, rng) {
    if (dows.indexOf(d.dow) < 0) return '';
    if (rng.start && d.iso < rng.start) return '';
    if (rng.end && d.iso > rng.end) return '';
    if ((S.closedDates || []).indexOf(d.iso) >= 0) return '';
    if (holidayName(d.iso)) { var m = holidayMode(S); return m === 'premium' ? 'W' : m === 'paid' ? 'P' : m === 'off' ? '' : 'O'; }
    return 'O';
  }
  function codeOn(w, S, d, dows, rng) {
    var c = defaultCode(w, S, d, dows, rng), codes = w.codes || {};
    if ((w.off || []).indexOf(d.iso) >= 0) c = c ? 'X' : '';      // 예전 방식(휴무 표시) 호환
    if ((w.on || []).indexOf(d.iso) >= 0) c = 'O';
    if (codes[d.iso] != null) c = codes[d.iso] === '-' ? '' : codes[d.iso];
    return c;
  }
  function dayCodes(w, S) {
    var dows = scheduledDow(w, S), rng = contractRange(w, S), out = {};
    monthDates(S.ym).forEach(function (d) { out[d.iso] = codeOn(w, S, d, dows, rng); });
    return out;
  }
  /* 출근한 날(도장 찍는 날): 정상·지각·조퇴·반차·휴일근무 */
  function workDates(w, S) {
    var c = dayCodes(w, S); return Object.keys(c).filter(function (k) { var i = CODE_INFO[codeKey(c[k])]; return i && i.att; }).sort();
  }
  /* 소정근로일(개근 판단 기준): 기본 기호가 근무인 날(유급휴일·쉬는 날 제외) */
  function scheduledDatesInMonth(w, S) {
    var dows = scheduledDow(w, S), rng = contractRange(w, S);
    return monthDates(S.ym).filter(function (d) { var c = defaultCode(w, S, d, dows, rng); return c && c !== 'P'; }).map(function (d) { return d.iso; });
  }
  /* 결근(개근을 깨는 날): Ｘ 또는 소정근로일인데 근무 없음. 지각·조퇴·연차·반차·병가는 결근이 아님 */
  function isAbsent(code) { return !code || codeKey(code) === 'X'; }
  /* 주휴수당 받는 주: 소정근로일을 결근 없이 채운 주(월~일). 두 달에 걸친 주는 첫 소정근로일이 있는 달에 한 번만 넣는다.
     다음 달 날짜는 아직 모르므로 기호를 적지 않았으면 출근으로 본다.
     마지막 주: 계약이 그 주 일요일 전에 끝나면 넣지 않는다. 1주간 근로관계가 이어져야 생긴다(고용노동부 임금근로시간과-1736, 2021.8.4.).
     첫 주: 주 중간에 채용되어도 넣는다. 꼭 유급이어야 하는 것은 아니지만, 채용일부터 7일에 한 번보다 적으면 정산해 더 주어야 한다(고용노동부 빠른인터넷상담 202406101048170540429).
     첫 주를 넣으면 마지막 주를 빼도 그보다 적어지지 않는다. 계약이 주말에 시작해 첫 주에 소정근로일이 없을 때만 한 주 모자랄 수 있어, 채용일부터 7일씩 세어 마지막 주가 차면 넣는다.
     over = 다음 달로 넘어가는 주 {days, ok}, back = 지난달에 시작한 주 {days, absent: 이 달에 들어 처음 결근해 깨졌으면 그 날짜},
     cut = 계약이 끝나 넣지 않은 주 {days, end, ok: 시작한 달에 결근이 없었는지}, fill = 주 중간에 끝나지만 7일을 채워 넣은 주 {days, end, start} */
  function jooWeeks(w, S) {
    var dows = scheduledDow(w, S), rng = contractRange(w, S), ym = S.ym, r = { n: 0, over: null, back: null, cut: null, fill: null }; if (!dows.length) return r;
    var at = function (d, n) { return new Date(d.getFullYear(), d.getMonth(), d.getDate() + n); }, wday = function (d) { return (d.getDay() + 6) % 7; };   // 월 0 ~ 일 6
    var isos = function (a) { return a.map(function (d) { return d.iso; }); };
    var daysOf = function (mon) {                                                    // 그 주의 소정근로일
      var a = []; for (var k = 0; k < 7; k++) { var t = at(mon, k), d = { iso: isoOf(t), dow: t.getDay() }, dc = defaultCode(w, S, d, dows, rng); if (dc && dc !== 'P') a.push(d); } return a;
    };
    var seven = function () {                                                        // 첫 주에 소정근로일이 없던 계약: 채용일부터 7일씩 세면 마지막 주가 차는지
      if (!rng.start) return false; var s = dateOf(rng.start); return wday(dateOf(rng.end)) >= wday(s) - 1 && !daysOf(at(s, -wday(s))).length;
    };
    var p = parseYm(ym), last = new Date(p.y, p.m - 1, daysInMonth(p.y, p.m)), ws = new Date(p.y, p.m - 1, 1);
    for (ws = at(ws, -wday(ws)); ws <= last; ws = at(ws, 7)) {
      var ds = daysOf(ws), days = isos(ds); if (!days.length) continue;
      var absent = isos(ds.filter(function (d) { return isAbsent(codeOn(w, S, d, dows, rng)); })), from = days[0].slice(0, 7), to = days[days.length - 1].slice(0, 7);
      if (from > ym || to < ym) continue;
      if (rng.end && rng.end < isoOf(at(ws, 6))) {
        if (!seven()) { r.cut = { days: days, end: rng.end, ok: !absent.some(function (d) { return d.slice(0, 7) === from; }) }; continue; }
        if (from === ym && !absent.length) r.fill = { days: days, end: rng.end, start: rng.start };
      }
      if (from === ym) { if (!absent.length) r.n++; if (to !== ym) r.over = { days: days, ok: !absent.length }; }
      else r.back = { days: days, absent: absent.length && absent[0].slice(0, 7) === ym ? absent : [] };
    }
    return r;
  }
  /* 표시해 둔 결근한 날(소정근로일만) */
  function missed(w, S) {
    var dows = scheduledDow(w, S), rng = contractRange(w, S), marks = Object.assign({}, w.codes); (w.off || []).forEach(function (x) { marks[x] = 'X'; });
    return Object.keys(marks).sort().filter(function (x) { var d = { iso: x, dow: dateOf(x).getDay() }, dc = defaultCode(w, S, d, dows, rng); return dc && dc !== 'P' && isAbsent(codeOn(w, S, d, dows, rng)); });
  }
  /* s 부터 k달 뒤. 같은 날이 없는 달은 말일까지 채운다(민법 제160조) */
  function addMonths(s, k) { var h = s.split('-').map(Number), t = new Date(h[0], h[1] - 1 + k, 1), y = t.getFullYear(), m = t.getMonth() + 1; return isoOf(new Date(y, m - 1, Math.min(h[2], daysInMonth(y, m) + 1))); }
  /* 계약 기간을 모두 개근하면 생기는 월차 일수 */
  function leaveDays(hire, end) { var n = 0; while (n < 11 && addMonths(hire, n + 1) <= end) n++; return n; }
  /* 월차(입사 1년 미만 연차): 채용일부터 한 달을 채우고 그다음 날에도 계약이 이어질 때마다 1일, 1년에 11일까지
     (근로기준법 제60조제2항, 고용노동부 임금근로시간과-2885, 2021.12.20. / 사용자가 정함). 한 달을 채우는 날이 든 달에 넣고, 채용일을 모르면 1일에 채용한 것으로 본다.
     결근은 출근부와 맞게 그 달 월차에서 뺀다. 한 달을 채운 뒤에 결근했으면 다음 한 달 것이지만 이 달에서 미리 빼고, 다음 달에는 또 빼지 않는다.
     이 달에 뺄 월차가 이미 없으면(채용 첫 달이거나 그 전 결근으로 빠짐) 다음 달에서 뺀다. 그래서 다 더하면 채용일부터 한 달씩 센 것과 같다.
     why = '' 생김 | first 아직 한 달이 안 됨 | year 11일을 다 줌 | none 소정근로일 없음 | absent 결근 | end 계약이 끝남, nth = 채용 뒤 몇 번째 한 달(from~to)인지
     absent = 이 달 월차를 뺀 결근, was = 지난달에 미리 뺀 결근, next = 다음 달에서 뺄 결근, free = 이 달 결근인데 월차와 상관없는 날 */
  function monthLeave(w, S) {
    var p = parseYm(S.ym), rng = contractRange(w, S), dows = scheduledDow(w, S), h = rng.start ? rng.start.split('-').map(Number) : [p.y, p.m, 1], mid = h[2] > 1 ? 1 : 0;
    var after = function (k) { return addMonths(iso(h[0], h[1], h[2]), k); };
    var n = (p.y - h[0]) * 12 + p.m - h[1] + 1 - mid, r = { n: 0, why: '', nth: n, from: '', to: '', absent: [], was: [], next: [], free: [] };
    if (n < 0 || n > 11) { r.why = n < 0 ? 'first' : 'year'; return r; }
    var all = missed(w, S), cut = function (a, b) { return all.filter(function (d) { return d >= a && d < b; }); }, own, rest = [], ahead = false;
    for (var k = 1 - mid; k <= n; k++) {                                             // k번째 한 달 안의 결근(own)과, 그 달 말일까지 남은 날의 결근(rest)
      r.was = ahead ? rest : []; own = k && !ahead ? cut(after(k - 1), after(k)) : [];
      rest = k < 11 && (!rng.end || after(k + 1) <= rng.end) ? cut(after(k), isoOf(new Date(h[0], h[1] - 1 + k + mid, 1))) : []; ahead = k > 0 && !own.length && rest.length > 0;
    }
    r.absent = ahead ? rest : own; r.next = ahead ? [] : rest;
    r.free = cut(iso(p.y, p.m, 1), isoOf(new Date(p.y, p.m, 1))).filter(function (d) { return r.absent.indexOf(d) < 0 && r.next.indexOf(d) < 0; });
    if (!n) { r.why = 'first'; return r; }
    var next = after(n), t = dateOf(r.from = after(n - 1)), x = dateOf(next), some = false; r.to = isoOf(new Date(x.getFullYear(), x.getMonth(), x.getDate() - 1));
    for (; !some && t < x; t.setDate(t.getDate() + 1)) { var dc = defaultCode(w, S, { iso: isoOf(t), dow: t.getDay() }, dows, rng); some = !!dc && dc !== 'P'; }
    r.why = !some ? 'none' : r.absent.length ? 'absent' : rng.end && rng.end < next ? 'end' : ''; r.n = r.why ? 0 : 1; return r;
  }
  function yearsBetween(fromIso, toIso) {
    var a = new Date(fromIso), b = new Date(toIso); var y = b.getFullYear() - a.getFullYear();
    if (b.getMonth() < a.getMonth() || (b.getMonth() === a.getMonth() && b.getDate() < a.getDate())) y--;
    return y;
  }

  /* ---------- 소득세: 근로소득 간이세액표(소득세법 시행령 별표 2) ----------
     월급여액(비과세 제외, 4대보험 공제 전 금액) 천원 구간 × 공제대상가족 수(본인 포함, 8~20세 자녀는 1명당 1명 더)로 찾는다.
     샘플로 확인: 월급여 1,653,940원 → 1,650~1,660천원 구간, 가족 1명 = 12,020원 */
  function simpleTax(gross, fam) {
    var T = (typeof SEOMU_TAXTABLE !== 'undefined') ? SEOMU_TAXTABLE : null;
    fam = Math.max(1, Math.floor(+fam || 1));
    var r = { tax: 0, row: null, fam: fam, known: true };
    if (!T) { r.known = false; return r; }
    var k = gross / 1000;
    if (k < T.rows[0][0]) return r;                                       // 770천원 미만 = 0원
    var last = T.rows[T.rows.length - 1];
    if (k >= last[1]) { r.known = false; r.row = [last[1], null]; return r; } // 10,000천원 이상은 표 밖 → 직접 입력
    var lo = 0, hi = T.rows.length - 1;
    while (lo < hi) { var mid = (lo + hi + 1) >> 1; if (T.rows[mid][0] <= k) lo = mid; else hi = mid - 1; }
    var row = T.rows[lo]; r.row = [row[0], row[1]];
    if (fam <= 11) r.tax = row[1 + fam];
    else r.tax = Math.max(0, row[12] - (row[11] - row[12]) * (fam - 11));    // 11명 초과: 별표 2 제4호
    return r;
  }

  /* 8세 이상 20세 이하 자녀가 있으면 표의 금액에서 뺀다: 별표 2 제3호 (1명 20,830원, 2명 45,830원, 그다음부터 1명에 33,330원) */
  function childCredit(n) { n = Math.max(0, Math.floor(+n || 0)); return !n ? 0 : n === 1 ? 20830 : 45830 + (n - 2) * 33330; }

  /* ---------- 근로자 한 명 계산 ---------- */
  function hourlyOf(S) { var p = parseYm(S.ym); return +((S.hourlyByYear || {})[p.y]) || +S.hourly || 0; }

  function ageAt(birth8, isoDate) { if (!birth8) return null; return yearsBetween(birth8, isoDate); }
  function calcWorker(w, S) {
    var hourly = hourlyOf(S), hpd = +S.hoursPerDay || 7;
    var dayRate = Math.round(hourly * hpd);
    var codes = dayCodes(w, S), dates = Object.keys(codes);
    var cnt = function (k) { return dates.filter(function (d) { return codeKey(codes[d]) === k; }).length; };
    var worked = workDates(w, S);
    var wd = scheduledDow(w, S).length, weeklyHours = wd * hpd;
    var juEligible = weeklyHours >= 15;
    var juUnit = juEligible ? floor10(Math.min(weeklyHours, 40) / 40 * 8 * hourly) : 0;
    var weeks = juEligible ? jooWeeks(w, S) : { n: 0 }, joo = weeks.n;
    var p = parseYm(S.ym), monthEnd = iso(p.y, p.m, daysInMonth(p.y, p.m));
    var firstYear = !(w.hire) || yearsBetween(w.hire, monthEnd) < 1;
    var leave = juEligible ? monthLeave(w, S) : { n: 0, why: 'none', absent: [], was: [], next: [], free: [] }, wolcha = leave.n;
    // 연차(월차) 사용 · 병가
    var used = cnt('A') + 0.5 * cnt('H'), sickDays = cnt('S');
    var sickLeft = Math.max(0, (+S.sickPaidDays || 0) - (+w.sickUsedBefore || 0)), sickPaid = Math.min(sickDays, sickLeft);
    // 유급 시간: 정상·연차·반차·유급휴일 = 하루, 지각·조퇴 n시간 = 하루 − n, 유급 병가 = 하루, 결근·무급 병가 = 0
    var hours = 0, sickCount = 0;
    dates.forEach(function (d) {
      var c = codes[d], k = codeKey(c), n = +c.slice(1) || 0;
      if (k === 'O' || k === 'A' || k === 'H' || k === 'P') hours += hpd;
      else if (k === 'L' || k === 'E') hours += Math.max(0, hpd - n);
      else if (k === 'S') { if (sickCount < sickPaid) hours += hpd; sickCount++; }
    });
    var holW = cnt('W'), holw = cnt('w');
    /* 직접 수정한 값(w.ovr)이 있으면 그 값을, 없으면 자동 값을 쓴다. edited 에 무엇을 고쳤는지 남긴다 */
    var ovr = w.ovr || {}, edited = [], has = function (k) { return ovr[k] != null && ovr[k] !== ''; };
    var pick = function (k, auto) { if (has(k)) { edited.push(k); return +ovr[k]; } return auto; };
    var autoJu = juUnit, autoRate = dayRate;
    var days = pick('days', worked.length);
    joo = pick('joo', joo); wolcha = pick('wolcha', wolcha);
    dayRate = pick('dayRate', dayRate); juUnit = pick('juUnit', juUnit);
    var leaveMode = S.leaveMode || 'pay';
    var wolchaPaidDays = leaveMode === 'pay' ? Math.max(0, wolcha - used) : 0;     // 매월 수당으로 줄 때: 이 달에 쓴 연차만큼은 빼고(이미 유급으로 쉼)
    var leaveBalance = (+w.leaveBefore || 0) + (leaveMode === 'pay' ? 0 : wolcha) - (leaveMode === 'pay' ? Math.max(0, used - wolcha) : used);
    var extraHours = +w.extraHours || 0;
    var baseAuto = Math.round((hours + (days - worked.length) * hpd) * dayRate / hpd);   // 근무일수를 직접 적으면 달력과 다른 날수만큼만 더하고 뺀다(유급 연차·병가는 그대로)
    var basePay = pick('basePay', baseAuto), juPay = pick('juPay', joo * juUnit), wolchaPay = pick('wolchaPay', wolchaPaidDays * juUnit), extraPay = pick('extraPay', Math.round(extraHours * hourly));
    var holidayPay = pick('holidayPay', floor10(dayRate * holW * 1.5) + floor10(hourly * 4 * holw * 1.5));
    var attDays = days;
    var snack = pick('snack', Math.round((+S.snackPerDay || 0) * attDays)), transport = pick('transport', Math.round((+S.transportPerDay || 0) * attDays));
    var otherAllow = pick('otherAllow', 0), holidayBonus = pick('holidayBonus', 0);
    var allow = holidayPay + snack + transport + otherAllow + holidayBonus;
    var gross = basePay + juPay + wolchaPay + extraPay + allow;
    // 비과세: 간식비(식대 성격, 월 20만원까지) · 교통비(비과세로 지정한 경우, 월 20만원까지)
    var nonTax = (S.snackTaxFree !== false ? Math.min(snack, 200000) : 0) + (S.transportTaxFree ? Math.min(transport, 200000) : 0);
    var taxable = gross - nonTax;
    var ins = w.ins || null, insOk = !!(ins && ins.found);
    var age = ageAt(w.birth8, monthEnd);
    var rng = contractRange(w, S), contractDays = (rng.start && rng.end) ? Math.round((new Date(rng.end) - new Date(rng.start)) / 86400000) : null;
    var badDates = contractDays != null && contractDays < 0; if (badDates) contractDays = null;      // 종료일이 시작일보다 빠름
    var daily = contractDays != null && contractDays + 1 <= 92;     // 참고 프로그램: 근무기간 92일 이하 → 일용근로(소득세·주민세 없음). 첫날과 마지막 날을 다 센다
    var kids = Math.max(0, Math.floor(+w.kids || 0)), st = simpleTax(taxable, Math.max(+w.fam || 1, kids + 1));   // 가족 수에는 자녀도 들어 있다(본인 + 자녀보다 적을 수 없음)
    var credit = childCredit(kids), tableTax = Math.max(0, st.tax - credit);
    var manual = (w.tax != null && w.tax !== '');
    var taxPct = (S.taxPct != null && S.taxPct !== '') ? +S.taxPct : 100;          // 간이세액표의 80/100/120% 중 선택(원천징수 선택)
    var taxAuto = daily ? 0 : floor10(tableTax * taxPct / 100);
    var incomeTax = manual ? (+w.tax || 0) : taxAuto, localAuto = floor10(incomeTax * 0.1);
    if (manual) edited.push('tax');
    var localTax = pick('localTax', localAuto);
    // 4대보험: 고지서 값. 고지서를 아직 안 넣었으면 고용보험만 (과세 급여 × 0.9%, 65세 이상 0) 으로 어림
    var employEst = (!ins && S.estimateEmploy !== false) ? floor10(taxable * 0.009) * (age != null && age >= 65 ? 0 : 1) : null;
    // w.insO: 손으로 고친 보험료(health0 = 건강 근로자 부담, health1 = 사업장 부담 …). 고지서를 다시 넣어도 남고, 비우면 고지서 값으로 돌아간다
    var insO = w.insO || {}, typed = function (k, auto) { if (insO[k] == null || insO[k] === '') return auto; edited.push('ins_' + k); return +insO[k] || 0; };
    var h = [typed('health0', ins ? ins.health[0] : 0), typed('health1', ins ? ins.health[1] : 0)], pe = [typed('pension0', ins ? ins.pension[0] : 0), typed('pension1', ins ? ins.pension[1] : 0)];
    var em = [typed('employ0', ins ? ins.employ[0] : employEst || 0), typed('employ1', ins ? ins.employ[1] : 0)], ac = typed('accident', ins ? ins.accident : 0);
    var ded = { health: h[0], pension: pe[0], employ: em[0], incomeTax: incomeTax, localTax: localTax };
    var dedTotal = ded.health + ded.pension + ded.employ + ded.incomeTax + ded.localTax;
    var er = { health: h[1], pension: pe[1], employ: em[1], accident: ac };
    var erTotal = er.health + er.pension + er.employ + er.accident;
    var care = ins && ins.care != null ? Math.min(ins.care, ded.health) : null;
    return {
      leave: leave, firstYear: firstYear, jooOver: weeks.over || null, jooBack: weeks.back || null, jooCut: weeks.cut || null, jooFill: weeks.fill || null, juRaw: Math.min(weeklyHours, 40) / 40 * 8 * hourly,
      hourly: hourly, hoursPerDay: hpd, dayRate: dayRate, worked: worked, days: days, weeklyDays: wd, weeklyHours: weeklyHours,
      juEligible: juEligible, juUnit: juUnit, joo: joo, wolcha: wolcha, wolchaPaidDays: wolchaPaidDays, extraHours: extraHours,
      basePay: basePay, juPay: juPay, wolchaPay: wolchaPay, extraPay: extraPay, gross: gross,
      holidayPay: holidayPay, snack: snack, transport: transport, otherAllow: otherAllow, holidayBonus: holidayBonus, allow: allow,
      nonTax: nonTax, taxable: taxable, paidHours: hours, codes: codes,
      counts: { O: cnt('O'), L: cnt('L'), E: cnt('E'), X: cnt('X'), A: cnt('A'), H: cnt('H'), S: cnt('S'), P: cnt('P'), W: holW, w: holw },
      used: used, sickDays: sickDays, sickPaid: sickPaid, leaveMode: leaveMode, leaveBalance: leaveBalance,
      age: age, contractDays: contractDays, badDates: badDates, daily: daily, employEst: employEst, care: care,
      ded: ded, dedTotal: dedTotal, net: gross - dedTotal, er: er, erTotal: erTotal, total: gross + erTotal,
      special: [joo, wolchaPaidDays, juPay, wolchaPay, extraPay, extraHours, allow].some(function (v) { return v !== 0; }),   // 지난달 몫을 빼느라 음수일 때도 줄이 있어야 합계가 맞는다
      tax: { auto: taxAuto, manual: manual, row: st.row, fam: st.fam, known: st.known, pct: taxPct, base: taxable, daily: daily, table: st.tax, kids: kids, credit: Math.min(credit, st.tax) },
      edited: edited, autoDayRate: autoRate, autoJuUnit: autoJu, localAuto: localAuto, baseAuto: baseAuto
    };
  }
  function calcAll(workers, S) {
    var rows = workers.map(function (w) { return { w: w, c: calcWorker(w, S) }; });
    var t = { gross: 0, ded: 0, net: 0, er: 0, total: 0, days: 0, joo: 0, wolcha: 0 };
    rows.forEach(function (r) { t.gross += r.c.gross; t.ded += r.c.dedTotal; t.net += r.c.net; t.er += r.c.erTotal; t.total += r.c.total; t.days += r.c.days; t.joo += r.c.joo; t.wolcha += r.c.wolcha; });
    return { rows: rows, totals: t };
  }

  /* ---------- 4대보험 고지서 ---------- */
  var norm = function (v) { return String(v == null ? '' : v).replace(/[\s\r\n]+/g, ''); };
  var num = function (v) { if (typeof v === 'number') return v; var n = parseFloat(String(v == null ? '' : v).replace(/[^0-9.\-]/g, '')); return isNaN(n) ? 0 : n; };

  function findHeaderRow(rows) {
    for (var i = 0; i < Math.min(rows.length, 40); i++) {
      var r = rows[i] || [];
      for (var j = 0; j < r.length; j++) { var t = norm(r[j]); if (t === '성명' || t === '근로자명' || t === '이름') return i; }
    }
    return -1;
  }
  function colOf(rows, hdr, re, from, to) {
    for (var i = Math.max(0, from != null ? from : hdr - 1); i <= Math.min(rows.length - 1, to != null ? to : hdr + 2); i++) {
      var r = rows[i] || [];
      for (var j = 0; j < r.length; j++) if (re.test(norm(r[j]))) return j;
    }
    return -1;
  }
  function detectKind(sheetName, rows) {
    var n = norm(sheetName), h = findHeaderRow(rows);
    if (h >= 0 && (rows[h] || []).some(function (c) { return /계좌/.test(norm(c)); })) return '';      // 계좌가 있으면 고지서가 아니라 명부
    if (/건강/.test(n)) return 'health';
    if (/국민연금/.test(n)) return 'pension';
    if (/고용/.test(n)) return 'employ';
    if (/산재/.test(n)) return 'accident';
    var title = '';
    for (var i = 0; i < Math.min(rows.length, 5); i++) (rows[i] || []).forEach(function (c) { if (typeof c === 'string') title += c; });
    if (/건강/.test(title)) return 'health';
    if (/국민연금/.test(title)) return 'pension';
    if (/고용/.test(title)) return 'employ';
    if (/산재/.test(title)) return 'accident';
    return '';
  }
  function titleYm(rows) {
    for (var i = 0; i < Math.min(rows.length, 6); i++) for (var j = 0; j < (rows[i] || []).length; j++) {
      var m = /(20\d\d)\s*[.\-년]\s*(\d{1,2})/.exec(String(rows[i][j] == null ? '' : rows[i][j])); if (m) return m[1] + '-' + P2(+m[2]);
    }
    return '';
  }
  var KIND_NAME = { health: '건강보험', pension: '국민연금', employ: '고용보험', accident: '산재보험' }, KIND_WORD = { health: '건강|장기요양|요양', pension: '국민연금|연금', employ: '고용', accident: '산재' };
  /* 양식에 정해진 이름이 없을 때, 흔히 쓰는 이름(근로자부담금, 사업장부담금)으로 찾는다.
     어느 금액인지 분명하지 않으면(같은 이름이 둘, 아래에 세부 칸, 다른 보험도 함께 적은 표) 고르지 않고 -1 */
  function shareCol(rows, hdr, kind, who) {
    var re = new RegExp('^(' + who + ')(총)?(부담금|부담액|부담분|기여금|보험료|실업급여)$'), ko = /[가-힣]/, at = -1, n = 0;
    var others = Object.keys(KIND_WORD).filter(function (k) { return k !== kind; }).map(function (k) { return KIND_WORD[k]; }).join('|');
    if (colOf(rows, hdr, new RegExp('^(' + others + ')(보험)?(료)?$')) >= 0) return -1;
    for (var i = Math.max(0, hdr - 1); i <= Math.min(rows.length - 1, hdr + 2); i++) (rows[i] || []).forEach(function (c, j) {
      if (!re.test(norm(c)) || j === at) return;
      var below = rows[i + 1] || [], split = ko.test(norm(below[j])) || (norm(rows[i][j + 1]) === '' && ko.test(norm(below[j + 1])));
      at = j; n += split ? 2 : 1;
    });
    return n === 1 ? at : -1;
  }
  var WORKER = '근로자|본인|개인|가입자|피보험자', OFFICE = '사용자|사업장|사업주|기관|회사';
  /* sheets: { 시트이름: 2차원 배열 }  →  { people: {키: {...}}, found: {health:true,...}, ym, trouble }
     trouble: { 보험: { side: 0 본인 · 1 기관 · null 둘 다, text } } 시트는 있는데 금액을 읽지 못한 것 */
  function parseInsurance(sheets) {
    var people = {}, found = {}, ym = '', trouble = {};
    function fail(kind, side, what) { trouble[kind] = { side: side, text: KIND_NAME[kind] + ' 시트에서 ' + what + ' 열을 찾지 못해 0원으로 둡니다.' }; }
    function get(name, b6) {
      var k = name + '|' + b6;
      return people[k] || (people[k] = { name: name, birth6: b6, dept: '', hire: '', health: [0, 0], pension: [0, 0], employ: [0, 0], accident: 0, rows: 0 });
    }
    Object.keys(sheets).forEach(function (sn) {
      var rows = sheets[sn] || [], kind = detectKind(sn, rows);
      if (!kind) return;
      var hdr = findHeaderRow(rows); if (hdr < 0) { if (!trouble[kind]) fail(kind, null, '성명'); return; }
      ym = ym || titleYm(rows);
      var cName = colOf(rows, hdr, /^(성명|근로자명|이름)$/, hdr, hdr), cBirth = colOf(rows, hdr, /^(생년월일|주민등록번호|주민번호)/), cDept = colOf(rows, hdr, /^부서명$/);
      var cHire = colOf(rows, hdr, /^(취득일자|고용일)$/);
      var cols = {};
      if (kind === 'health') {
        cols.emp = colOf(rows, hdr, /근로자총부담금/); cols.er = colOf(rows, hdr, /사업장부담금/);
        cols.care = colOf(rows, hdr, /^장기요양고지보험료/);
        if (cols.emp < 0) { cols.emp = colOf(rows, hdr, /고지보험료계/); if (cols.er < 0) cols.er = cols.emp; }
        if (cols.emp < 0 && colOf(rows, hdr, /요양/) < 0) cols.emp = shareCol(rows, hdr, kind, WORKER); // 요양을 따로 적은 표의 '근로자부담금'은 건강 몫만일 수 있다
      } else if (kind === 'pension') {
        cols.emp = colOf(rows, hdr, /본인기여금/); cols.er = colOf(rows, hdr, /사용자부담금/);
        if (cols.emp < 0) cols.emp = shareCol(rows, hdr, kind, WORKER);
      } else if (kind === 'employ') {
        var g = colOf(rows, hdr, /보험료합계/, hdr, hdr + 1);
        if (g >= 0) {
          var sub = rows[hdr + 1] || [];
          for (var k = g; k < g + 3; k++) { var s = norm(sub[k]); if (/근로자/.test(s)) cols.emp = k; else if (/사업주/.test(s)) (cols.er = cols.er == null ? [k] : cols.er.concat(k)); }
        }
        if (cols.emp == null) cols.emp = shareCol(rows, hdr, kind, WORKER);
      } else if (kind === 'accident') {
        cols.er = colOf(rows, hdr, /보험료합계/, hdr, hdr + 1);
      }
      if (cols.er == null || cols.er < 0) cols.er = shareCol(rows, hdr, kind, OFFICE);
      var noEmp = kind !== 'accident' && cols.emp < 0, noEr = cols.er < 0;
      if (noEr && (noEmp || kind === 'accident')) { if (!trouble[kind]) fail(kind, null, '금액'); return; }
      if (noEmp) fail(kind, 0, '본인 부담금'); else if (noEr) fail(kind, 1, '기관 부담금');
      found[kind] = true;
      for (var i = hdr + 1; i < rows.length; i++) {
        var r = rows[i] || [], nm = String(r[cName] == null ? '' : r[cName]).trim();
        if (!nm || !/[가-힣]/.test(nm) || /^(합계|소계|계)$/.test(norm(nm))) continue;
        var b6 = cBirth >= 0 ? birth6Of(r[cBirth]) : '';
        var p = get(nm, b6); p.rows++; p.seen = p.seen || {}; if (p.seen[kind]) p.dup = true; p.seen[kind] = 1;
        if (cDept >= 0 && r[cDept]) p.dept = String(r[cDept]).trim();
        if (cHire >= 0) { var h = dateOnly(r[cHire]); if (h && (!p.hire || h < p.hire)) p.hire = h; }
        if (kind === 'health') { p.health[0] += num(r[cols.emp]); p.health[1] += num(r[cols.er]); if (cols.care >= 0) p.care = (p.care || 0) + num(r[cols.care]); }
        else if (kind === 'pension') { p.pension[0] += num(r[cols.emp]); p.pension[1] += num(r[cols.er]); }
        else if (kind === 'employ') { p.employ[0] += num(r[cols.emp]); p.employ[1] += [].concat(cols.er).reduce(function (a, c) { return a + num(r[c]); }, 0); }
        else if (kind === 'accident') { p.accident += num(r[cols.er]); }
      }
    });
    Object.keys(trouble).forEach(function (k) { if (found[k] && trouble[k].side == null) delete trouble[k]; }); // 표지 같은 시트
    return { people: people, found: found, ym: ym, trouble: trouble };
  }
  /* 고지서 여러 개 합치기. 같은 달이면 새 파일에 든 보험만 갈아 끼우고 나머지는 둔다. both: 한꺼번에 넣은 것이라 같은 보험도 사람을 합친다. 다른 달이면 새것으로 바꾼다 */
  function mergeInsurance(a, b, both) {
    if (!a || (a.ym && b.ym && a.ym !== b.ym)) return b;
    Object.keys(b.trouble).forEach(function (kd) { if (b.trouble[kd].side != null || !a.found[kd]) a.trouble[kd] = b.trouble[kd]; });
    Object.keys(b.found).forEach(function (kd) {
      if (a.trouble[kd] && !b.trouble[kd] && (!both || a.trouble[kd].side == null)) delete a.trouble[kd];
      a.found[kd] = true; if (both) return;
      Object.keys(a.people).forEach(function (k) {
        var q = a.people[k]; if (!q.seen || !q.seen[kd]) return;
        delete q.seen[kd]; q[kd] = kd === 'accident' ? 0 : [0, 0]; if (kd === 'health') delete q.care;
        if (!Object.keys(q.seen).length) delete a.people[k];
      });
    });
    Object.keys(b.people).forEach(function (k) {
      var p = b.people[k], q = a.people[k]; if (!q) { a.people[k] = p; return; }
      Object.keys(p.seen || {}).forEach(function (kd) { q[kd] = p[kd]; q.seen[kd] = 1; });
      if (p.care != null) q.care = p.care; if (p.hire && (!q.hire || p.hire < q.hire)) q.hire = p.hire; if (p.dept) q.dept = p.dept; q.dup = q.dup || p.dup;
    });
    a.ym = a.ym || b.ym; return a;
  }
  /* 근로자 ↔ 고지서 사람 찾기: 이름 + 생년월일(6자리). 생년월일이 없으면 이름이 하나뿐일 때만 */
  function matchInsurance(w, parsed) {
    var keys = Object.keys(parsed.people), exact = [], sameName = [];
    keys.forEach(function (k) {
      var p = parsed.people[k]; if (norm(p.name) !== norm(w.name)) return;
      if (w.birth6 && p.birth6 === w.birth6) exact.push(p); else sameName.push(p);
    });
    var hit = null, status = 'none', msg = '', bare = sameName.filter(function (p) { return !p.birth6; }), shared = {};
    if (exact.length) {   // 생년월일 칸이 없는 시트(산재 등)의 같은 이름도 같이. 다만 같은 이름이 또 있으면 누구 것인지 알 수 없으므로 넣지 않고 shared 에 합계만 적는다
      hit = exact.concat(bare.length === sameName.length ? bare : []); status = 'ok';
      if (hit.length === exact.length) bare.forEach(function (p) { Object.keys(p.seen || {}).forEach(function (k) { var v = k === 'accident' ? p.accident : p[k][0] + p[k][1]; if (v) shared[k] = (shared[k] || 0) + v; }); });
    }
    else if (!w.birth6 && sameName.length === 1) { hit = sameName; status = 'nameonly'; msg = '생년월일 없이 이름만으로 찾음'; }
    else if (sameName.length) { status = 'birthdiff'; msg = '이름은 같지만 생년월일이 달라 넣지 않음(' + sameName.map(function (p) { return p.birth6 || '-'; }).join(', ') + ')'; }
    else { msg = '고지서에 없음'; }
    var ins = { found: !!hit, health: [0, 0], pension: [0, 0], employ: [0, 0], accident: 0, hire: '', seen: {}, status: status, msg: msg, shared: shared };
    if (hit) hit.forEach(function (p) {
      ins.health[0] += p.health[0]; ins.health[1] += p.health[1]; ins.pension[0] += p.pension[0]; ins.pension[1] += p.pension[1];
      ins.employ[0] += p.employ[0]; ins.employ[1] += p.employ[1]; ins.accident += p.accident;
      if (p.hire && (!ins.hire || p.hire < ins.hire)) ins.hire = p.hire; ins.dept = p.dept; ins.rows = (ins.rows || 0) + p.rows;
      if (p.care != null) ins.care = (ins.care || 0) + p.care; Object.keys(p.seen || {}).forEach(function (k) { ins.seen[k] = 1; });
    });
    ins.dup = !!hit && hit.some(function (p) { return p.dup; });
    return ins;
  }

  /* ---------- 근로자 명부 엑셀 ---------- */
  var ROSTER_HEAD = {
    name: /^(성명|이름|근로자명|근로자|근로자성명|성함)$/, rrn: /^(주민등록번호|주민번호|주민등록|생년월일|생년)$/,
    bank: /^(은행|은행명|금융기관|입금은행)$/, acct: /^(계좌번호|계좌|입금계좌|입금계좌번호|은행계좌|은행계좌번호|은행및계좌번호|계좌은행)$/, kind: /^(구분|근무구분|근무형태|근무|평일주말)$/,
    hire: /^(입사일|채용일|채용일자|임용일|계약일|계약시작|고용일|취득일|입사일자|근무시작일|계약시작일|시작일)$/, end: /^(근무종료일|계약종료|만료일|종료일자|계약종료일|계약만료일|종료일|퇴사일)$/,
    period: /^(계약기간|근무기간|근로기간|사역기간|근로계약기간)$/, tax: /^(소득세|근로소득세)$/, note: /^(비고)$/,
    fam: /^(공제대상가족|공제대상가족수|부양가족|부양가족수|가족수|가족|공제가족)$/, kids: /^(자녀|자녀수|8세이상20세이하자녀|8~20세자녀)$/
  };
  /* '입사일(선택)', '은행·계좌' 처럼 덧붙은 말과 가운뎃점을 뺀 머리글 */
  function headText(c) { return norm(c).replace(/[\(（\[][^\)）\]]*[\)）\]]/g, '').replace(/[·ㆍ\/,.]/g, ''); }
  function splitBankAccount(s) {   // '전북은행 1021-01-…', '농협(301-…)'
    s = String(s == null ? '' : s).trim(); if (!s) return { bank: '', acct: '' };
    var m = /^(.*?[가-힣A-Za-z]+)\s*[\(（:：]?\s*([0-9][0-9\-\s]{5,})[\)）]?$/.exec(s);
    if (m) return { bank: m[1].trim(), acct: m[2].replace(/\s+/g, '') };
    return { bank: '', acct: s };
  }
  function periodOf(v) {   // '2026.9.1 ~ 2026.12.31', '2026.9.1.~12.31.'
    var p = String(v == null ? '' : v).split(/[~∼〜]|부터/), a = dateOnly(p[0]), b = dateOnly(p[1]);
    if (a && !b && p[1]) { var m = /^\s*(\d{1,2})\s*[.\-\/월]\s*(\d{1,2})/.exec(p[1]); if (m) { b = a.slice(0, 5) + P2(+m[1]) + '-' + P2(+m[2]); if (b < a) b = (+a.slice(0, 4) + 1) + b.slice(4); } }
    return { a: a, b: b };
  }
  /* 사람 이름 거르기에는 안 걸렸지만 생년월일이나 계좌가 있는 줄: 번호·괄호·끝 숫자만 떼고 그대로 쓴다('1. 박철수', '선우 진', 'TRAN VAN A') */
  function plainName(raw) {
    var s = String(raw).split(/\r?\n/)[0].replace(/^\s*\d+\s*[.)]\s*/, '').replace(/[\(（\[].*?[\)）\]]/g, '').replace(/\d+\s*$/, '').replace(/\s+/g, ' ').trim();
    if (/^[가-힣\s]+$/.test(s)) s = s.replace(/\s/g, '');
    return s.length >= 2 && s.length <= 30 && /[가-힣A-Za-z]/.test(s) ? s : '';
  }
  var NOT_PERSON = /보험료$|^국민연금$|소득세$|^(합계|총계|소계|계|총인원)$/;
  /* rows → { workers, skipped: 이름이 아니라고 보고 뺀 칸, cols: 있던 열, header: 머리글이 있었나 } */
  function parseRoster(rows, personFilter) {
    var hdr = -1, map = {};
    for (var i = 0; i < Math.min(rows.length, 30) && hdr < 0; i++) {
      var m = {}, cnt = 0;
      (rows[i] || []).forEach(function (c, j) { var t = norm(c), h = headText(c); Object.keys(ROSTER_HEAD).forEach(function (k) { if (m[k] == null && (ROSTER_HEAD[k].test(t) || ROSTER_HEAD[k].test(h))) { m[k] = j; cnt++; } }); });
      if (m.name != null && cnt >= 2) { hdr = i; map = m; }
    }
    var start = hdr + 1;
    if (hdr < 0) { map = { name: 0, rrn: 1, bank: 2, acct: 3 }; start = 0; }
    var out = [], skipped = [], at = function (row, k) { var v = map[k] == null ? '' : row[map[k]]; return v == null ? '' : v; };
    for (var r = start; r < rows.length; r++) {
      var row = rows[r] || [], raw = row[map.name];
      if (raw == null || String(raw).trim() === '' || NOT_PERSON.test(norm(raw))) continue;
      var rr = parseRrn(at(row, 'rrn')), bank = String(at(row, 'bank')).trim(), acct = String(at(row, 'acct')).trim();
      if (acct && (!bank || /[가-힣A-Za-z]/.test(acct))) { var sp = splitBankAccount(acct); if (sp.bank) { bank = bank || sp.bank; acct = sp.acct; } }
      var sure = rr.ok || acct.replace(/\D/g, '').length >= 8;
      if (hdr < 0 && !sure) continue;                                        // 머리글이 없는 표는 생년월일이나 계좌가 있는 줄만
      var name = personFilter ? personFilter(raw) : String(raw).trim();
      if (!name && sure) name = plainName(raw);
      if (!name) { var t2 = String(raw).replace(/\s+/g, ' ').trim(); if (skipped.indexOf(t2) < 0) skipped.push(t2); continue; }
      var kind = /주말|토\s*[·ㆍ,.\/~\-&및]*\s*일|[토일]요일/.test(String(at(row, 'kind'))) ? 'weekend' : 'weekday', pr = periodOf(at(row, 'period'));
      var tax = at(row, 'tax') !== '' ? num(at(row, 'tax')) : null;
      var fam = at(row, 'fam') !== '' ? Math.max(1, num(at(row, 'fam'))) : 1, kids = at(row, 'kids') !== '' ? Math.max(0, num(at(row, 'kids'))) : 0;
      out.push({ name: name, birth6: rr.birth6, birth8: rr.birth8, rrnOk: rr.ok, bank: bank, account: acct, kind: kind, hire: dateOnly(at(row, 'hire')) || pr.a, end: dateOnly(at(row, 'end')) || pr.b, tax: tax, fam: fam, kids: kids, note: String(at(row, 'note')) });
    }
    return { workers: out, skipped: skipped, cols: map, header: hdr >= 0 };
  }

  /* ---------- 납부서 PDF 글자 → 소득세 / 지방소득세 ---------- */
  function parsePayNotice(text) {
    var out = [], parts = String(text).split(/세입세출외현금납부서/);
    parts.forEach(function (pg) {
      var kind = /보관금\s*-\s*지방소득세/.test(pg) ? 'local' : /보관금\s*-\s*소득세/.test(pg) ? 'income' : '';
      if (!kind) return;
      var amt = /금\s*([0-9][0-9,]*)\s*원\s*[\(（]/.exec(pg), who = /인부임\s*[\(（]\s*([가-힣]{2,4})\s*[:：]\s*([0-9][0-9,]*)\s*원/.exec(pg);
      if (!amt || !who) return;
      out.push({ kind: kind, amount: +amt[1].replace(/,/g, ''), name: who[1], gross: +who[2].replace(/,/g, '') });
    });
    return out;
  }

  var api = {
    floor10: floor10, DOW_KO: DOW_KO, parseYm: parseYm, monthDates: monthDates, holidayName: holidayName, isoOf: isoOf, iso: iso,
    parseRrn: parseRrn, birth6Of: birth6Of, scheduledDow: scheduledDow, workDates: workDates, scheduledDatesInMonth: scheduledDatesInMonth, missed: missed, leaveDays: leaveDays,
    calcWorker: calcWorker, calcAll: calcAll, simpleTax: simpleTax, dayCodes: dayCodes, CODE_INFO: CODE_INFO, codeKey: codeKey, codeSym: codeSym, ageAt: ageAt, hourlyOf: hourlyOf, parseInsurance: parseInsurance, matchInsurance: matchInsurance, mergeInsurance: mergeInsurance, childCredit: childCredit,
    parseRoster: parseRoster, parsePayNotice: parsePayNotice, splitBankAccount: splitBankAccount
  };
  if (typeof module !== 'undefined') module.exports = api;
  return api;
})();
