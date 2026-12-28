'use strict';
/* ===== 공통 도구 ===== */
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const won = n => (n == null || isNaN(n)) ? '' : Math.round(n).toLocaleString('ko-KR');
const pct = (a, b) => b ? (a / b * 100) : 0;
const pct1 = v => (Math.round(v * 10) / 10).toFixed(1) + '%';
const sum = (arr, f) => arr.reduce((s, x) => s + (f ? f(x) : x || 0), 0);
const MON = ['1월', '2월', '3월', '4월', '5월', '6월', '7월', '8월', '9월', '10월', '11월', '12월'];

/* 입력칸: '1,234' '12000+3400' 같은 간단한 계산식 허용 */
function parseNum(s) {
  if (s == null) return null;
  s = String(s).replace(/[,원\s]/g, '');
  if (s === '') return null;
  if (!/^[\d.+\-*/()]+$/.test(s)) return NaN;
  try { const v = Function('"use strict";return (' + s + ')')(); return isFinite(v) ? Math.round(v) : NaN; } catch (e) { return NaN; }
}

function toast(msg) {
  const t = $('#toast'); t.textContent = msg; t.classList.add('on');
  clearTimeout(toast._t); toast._t = setTimeout(() => t.classList.remove('on'), 2200);
}
const IS_EXE = !!window.__EXE__;
const api = () => window.pywebview && window.pywebview.api;
function waitApi() {
  return new Promise((res, rej) => {
    const ok = () => api() && api().load_state; if (ok()) return res();
    let n = 0, done = false;
    const fin = f => { if (done) return; done = true; clearInterval(t); window.removeEventListener('pywebviewready', onr); f(); };
    const onr = () => { if (ok()) fin(res); };
    window.addEventListener('pywebviewready', onr);
    const t = setInterval(() => { if (ok()) fin(res); else if (++n > 600) fin(() => rej(new Error('프로그램 내부 연결을 찾지 못했습니다'))); }, 20);
  });
}
async function download(name, text, type = 'application/json') {
  if (IS_EXE && !window.__HTTP__) { try { const r = await api().save_text(name, text); if (r && r.ok) toast('저장했습니다: ' + r.path); else if (r && r.error) toast('저장 실패: ' + r.error); } catch (e) { toast('저장 실패'); } return; }
  const blob = new Blob([text], { type: type + ';charset=utf-8' });
  const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = name;
  document.body.appendChild(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 500);
}
function copyText(text, okMsg) {
  const done = () => toast(okMsg || '복사했습니다');
  if (navigator.clipboard && window.isSecureContext !== false) navigator.clipboard.writeText(text).then(done, fallback); else fallback();
  function fallback() {
    const ta = document.createElement('textarea'); ta.value = text; document.body.appendChild(ta); ta.select();
    try { document.execCommand('copy'); done(); } catch (e) { toast('복사하지 못했습니다'); } ta.remove();
  }
}

/* ===== 상태 / 저장 ===== */
const KEY = 'ilsang-gyeongbi-v1';
let S = null;                       // 전체 데이터
const UI = { tab: 'daily', util: { cat: 'elec', sub: 'pay', mode: 'month', month: null, filter: 'all', q: '', showInactive: false, series: { elec: true, water: true, tel: true } }, imp: null };

function deepCopy(o) { return JSON.parse(JSON.stringify(o)); }
function emptyState() { return { version: 1, dept: '', tx: [], year: new Date().getFullYear(), asOf: today(), memo: '', lines: [], util: { elec: emptySec('elec'), water: emptySec('water'), tel: emptySec('tel') }, utilBudget: { elec: null, water: null, tel: null } }; }
function emptySec(k) { const d = { elec: ['전기요금', '계약번호', '납부번호(지로·가상계좌)'], water: ['상하수도요금', '수전번호', '납부번호(지로·가상계좌)'], tel: ['통신요금(U-안전관리시스템)', '고객번호', '납부계좌(농협)'] }[k]; return { key: k, title: d[0], no1Label: d[1], no2Label: d[2], items: [], forwards: [], tips: [], budget: null }; }
function loadState() {
  try { const raw = localStorage.getItem(KEY); if (raw) { const d = JSON.parse(raw); if (d && d.lines && d.util) return d; } } catch (e) { }
  return window.__SEED__ ? deepCopy(window.__SEED__) : emptyState();
}
function today() { const d = new Date(); return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0'); }
let saveTimer = null;
function save() {
  S.updatedAt = new Date().toISOString();
  clearTimeout(saveTimer);
  saveTimer = setTimeout(() => {
    const ok = () => { const n = new Date(); $('#sv').textContent = '자동 저장됨 ' + String(n.getHours()).padStart(2, '0') + ':' + String(n.getMinutes()).padStart(2, '0'); };
    if (IS_EXE) { api().save_state(JSON.stringify(S)).then(r => { if (r && r.ok) ok(); else $('#sv').textContent = '⚠ 저장 실패: ' + ((r && r.error) || ''); }, () => { $('#sv').textContent = '⚠ 저장 실패'; }); return; }
    try { localStorage.setItem(KEY, JSON.stringify(S)); ok(); }
    catch (e) { $('#sv').textContent = '⚠ 브라우저에 저장하지 못했습니다 — [설정]에서 백업 파일을 저장하세요'; }
  }, 150);
}
function uid(p) { return p + Math.random().toString(36).slice(2, 8); }

/* 기준일 경과율 */
function elapsed() {
  const d = new Date((S.asOf || today()) + 'T00:00:00'); if (isNaN(d)) return 0;
  const y = d.getFullYear(), start = new Date(y, 0, 1), end = new Date(y + 1, 0, 1);
  return ((d - start) / 86400000 + 1) / ((end - start) / 86400000) * 100;
}

/* ===== 일상경비 계산 ===== */
const GROUPS = ['사무관리비', '공공운영비', '업무추진비', '여비'];
function calc(l) {
  const sch = sum(l.scheduled || [], x => x.amount);
  const remain = l.budget - l.spent;
  return { sch, remain, remainAfter: remain - sch, rate: pct(l.spent, l.budget), rateAll: pct(l.spent + sch, l.budget) };
}
function groupTotals(lines) {
  const budget = sum(lines, l => l.budget), spent = sum(lines, l => l.spent), sch = sum(lines, l => calc(l).sch);
  return { budget, spent, sch, remain: budget - spent, remainAfter: budget - spent - sch, rate: pct(spent, budget), rateAll: pct(spent + sch, budget) };
}

/* 교부(결의): 직접 입력한 교부액(l.grant)이 있으면 그것, 없으면 e-호조 결의액. 교부잔액 = 교부 − 실집행, 미교부 = 예산 − 교부 */
function lineGrant(l) { const g = l.grant != null ? l.grant : (l.ehojo ? (l.ehojo.resolved || 0) : null); if (g == null) return null; return { res: g, remain: g - l.spent, ungranted: Math.max(0, l.budget - g), manual: l.grant != null }; }
function groupGrant(Ls) {
  const has = Ls.map(l => [l, lineGrant(l)]).filter(x => x[1]); if (!has.length) return null;
  const res = sum(has, x => x[1].res), sp = sum(has, x => x[0].spent), bud = sum(has, x => x[0].budget);
  return { res, remain: res - sp, ungranted: Math.max(0, bud - res), n: has.length, all: has.length === Ls.length };
}

/* ===== 공공요금 계산 ===== */
const CATS = [['elec', '전기요금'], ['water', '상하수도요금'], ['tel', '통신요금']];
const CATCOLOR = { elec: 'var(--c-elec)', water: 'var(--c-water)', tel: 'var(--c-tel)' };
function itemTotal(it) { return sum(it.amt || []); }
function monthTotal(sec, m, incInactive = true) { return sum(sec.items.filter(i => incInactive || !i.inactive), i => i.amt[m]); }
function catTotal(sec) { let t = 0; for (let m = 0; m < 12; m++) t += monthTotal(sec, m); return t; }
function lastFilled(sec) { let L = -1; sec.items.forEach(i => { for (let m = 0; m < 12; m++) if ((i.rcv[m] === 1) || (i.amt[m] > 0)) L = Math.max(L, m); }); return L; }
/* 월별 상태: rcv 0 미수령 / 1 수령 / 2 청구없음, paid = 납부 완료 여부 */
function ensurePaid(sec) {
  const last = lastFilled(sec);
  sec.items.forEach(it => {
    if (!Array.isArray(it.paid) || it.paid.length !== 12) {
      // 예전 데이터: 가장 최근 달 이전은 납부 완료, 가장 최근 달은 '미납'으로 두어 확인하게 함
      it.paid = Array.from({ length: 12 }, (_, m) => it.rcv[m] === 1 && m < last);
    }
  });
}
function stateOf(it, m) { const r = it.rcv[m] || 0; return r === 2 ? 2 : r === 0 ? 0 : (it.paid[m] ? 3 : 1); }   // 0 미수령 · 1 수령(미납) · 3 납부완료 · 2 청구없음
function needsAction(it, m) { return !it.inactive && (stateOf(it, m) === 0 || stateOf(it, m) === 1); }
function missingCount(sec, m) { return sec.items.filter(i => !i.inactive && stateOf(i, m) === 0).length; }
function unpaidItems(sec, m) { return sec.items.filter(i => !i.inactive && stateOf(i, m) === 1); }
function unpaidAmount(sec, m) { return sum(unpaidItems(sec, m), i => i.amt[m]); }
function actionCount(sec, m) { return sec.items.filter(i => needsAction(i, m)).length; }
function activeCount(sec) { return sec.items.filter(i => !i.inactive).length; }
function setRcv(it, m, v) { it.rcv[m] = v; if (v !== 1) it.paid[m] = false; }
function setPaid(it, m, b) { it.paid[m] = !!b; if (b && it.rcv[m] !== 1) it.rcv[m] = 1; }
function setAmt(it, m, v) {
  it.amt[m] = v;
  if (v && v > 0) { if (it.rcv[m] !== 1) it.rcv[m] = 1; } else if (v == null && it.rcv[m] === 1) { it.rcv[m] = 0; it.paid[m] = false; }
}
function cycle4(it, m) { const n = { 0: 1, 1: 3, 3: 2, 2: 0 }[stateOf(it, m)]; if (n === 0) setRcv(it, m, 0); else if (n === 1) { it.rcv[m] = 1; it.paid[m] = false; } else if (n === 3) { it.rcv[m] = 1; it.paid[m] = true; } else setRcv(it, m, 2); }
/* 선택할 기본 월: 확인(수령·납부)이 필요한 가장 빠른 달 */
function defaultMonth(sec) {
  for (let m = 0; m < 12; m++) if (actionCount(sec, m) > 0) return m;
  return 11;
}
/* 전체 요약: 종류별 미수령(지난 달까지)·미납 건수와 금액 */
function todoSummary() {
  return CATS.filter(([k]) => S.util[k]).map(([k, nm]) => {
    const sec = S.util[k], L = lastFilled(sec); let missing = 0, unpaid = 0, amt = 0;
    sec.items.forEach(it => { if (it.inactive) return; for (let m = 0; m < 12; m++) { const st = stateOf(it, m); if (st === 0 && m <= L) missing++; if (st === 1) { unpaid++; amt += it.amt[m] || 0; } } });
    return { k, nm, missing, unpaid, amt };
  });
}
/* 검색: 띄어쓰기로 나눈 낱말이 모두 들어 있으면 일치 (번호의 - 와 금액의 쉼표는 무시) */
const normQ = s => String(s || '').toLowerCase().replace(/[\s\-]|,(?=\d{3})/g, '');
function matchItem(it, q, extra) {
  const terms = String(q || '').split(/\s+/).map(normQ).filter(Boolean); if (!terms.length) return true;
  const hay = normQ([it.name, it.no1, it.no2, it.memo, it.forward, it.carrier, extra].join(' '));
  return terms.every(t => hay.includes(t));
}

/* 말풍선 */
document.addEventListener('mouseover', e => {
  const t = e.target.closest('[data-tip]'); const tip = $('#tip');
  if (!t) { tip.style.display = 'none'; return; }
  tip.textContent = t.dataset.tip; tip.style.display = 'block';
});
document.addEventListener('mousemove', e => {
  const tip = $('#tip'); if (tip.style.display === 'none') return;
  const w = tip.offsetWidth, h = tip.offsetHeight;
  tip.style.left = Math.min(e.clientX + 14, innerWidth - w - 8) + 'px';
  tip.style.top = (e.clientY + 18 + h > innerHeight ? e.clientY - h - 12 : e.clientY + 18) + 'px';
});

function matchFwd(f, q, extra) {
  const terms = String(q || '').split(/\s+/).map(normQ).filter(Boolean); if (!terms.length) return true;
  const hay = normQ([f.name, f.numbers, f.to, f.memo, extra].join(' '));
  return terms.every(t => hay.includes(t));
}
/* 다시 그려도 스크롤 위치 유지 (체크·금액 입력처럼 '그 자리에서' 하는 작업용).
   탭·월·종류 전환처럼 화면이 바뀌는 작업은 UI._noKeep = true 로 맨 위부터 보이게 한다. */
function scrollSnap(P) { if (UI._noKeep) { UI._noKeep = false; return null; } return { win: window.scrollY, fits: $$('.fit', P).map(e => [e.scrollTop, e.scrollLeft]), dlg: null }; }
function scrollRestore(P, snap) {
  if (!snap) return;
  $$('.fit', P).forEach((e, i) => { if (snap.fits[i]) { e.scrollTop = snap.fits[i][0]; e.scrollLeft = snap.fits[i][1]; } });
  if (Math.abs(window.scrollY - snap.win) > 1) window.scrollTo(0, snap.win);
}

/* 다음 입력칸으로 포커스 이동 (렌더 후 복원) */
let pendingFocus = null;
function restoreFocus() {
  if (!pendingFocus) return; const el = document.querySelector('[data-nav="' + pendingFocus + '"]'); pendingFocus = null;
  if (el) { el.focus(); if (el.select) el.select(); }
}
function enterNext(e, attr) {
  if (e.key !== 'Enter' || e.isComposing) return;
  const inputs = $$('[data-nav^="' + attr + '"]'); const i = inputs.indexOf(e.target);
  if (i >= 0 && inputs[i + 1]) pendingFocus = inputs[i + 1].dataset.nav;
  e.target.blur();
}
function autoGrow(ta) { ta.style.height = 'auto'; ta.style.height = ta.scrollHeight + 'px'; }
