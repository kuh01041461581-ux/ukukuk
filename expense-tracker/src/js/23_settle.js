/* ===== 결산 점검: e-호조에서 받은 자료끼리 맞춰 보고 어긋난 곳을 찾는다 =====
   ① 통계목별 조회(S.biz)  ② 지급명령 목록(S.tx)  ③ 재원별 금액(S.fund — 엑셀 또는 직접 입력) */
UI.st = { k: '', q: '', open: {} };
const FUNDS = ['국비', '균특', '기금', '특교세', '도비', '조정교부금', '시비', '지방채', '기타'];
const FUND_M = { b: '예산현액', r: '교부받은 금액', p: '집행액', c: '다음연도 이월' };
const ST_KIND = { fund: '재원', over: '예산 초과', order: '단계 역전', tx: '지급명령', input: '입력값' };
let ST_TX = new Map();   // 사업|통계목 → 통계목별 조회와 견준 지급 목록
const ST_MIN = 10000;   // 부담비율과의 차이가 이보다 작으면 끝수(원·천원 단위 절사)로 본다

/* ---- 계산 ---- */
const stKey = (biz, code) => normName(biz) + '|' + code;
const stAmt = t => t.amt + (t.ded || 0);   // 실지급액에 공제액(원천세 등)을 더한 금액 = 세출 집행액
function stAgg(list) {   // 같은 사업·통계목이 여러 줄이면 합친다
  const m = new Map();
  (list || []).forEach(e => { const k = stKey(e.biz, e.code) + '|' + (e.kind || ''); let r = m.get(k);
    if (!r) { r = { biz: e.biz, code: e.code, name: e.name, kind: e.kind || '', budget: 0, commit: 0, resolved: 0, paid: 0 }; m.set(k, r); }
    ['budget', 'commit', 'resolved', 'paid'].forEach(f => { r[f] += e[f] || 0; }); });
  return [...m.values()];
}
/* 합이 딱 want 원이 되는 지급 찾기: 한 건 → 두 건 → 세 건. 맞는 조합이 여럿이면 우연일 수 있어 짚어 주지 않는다 */
function stPick(rows, want) {
  if (!(want > 0) || !rows.length) return null;
  const one = rows.filter(t => stAmt(t) === want); if (one.length) return { how: 'one', rows: one.slice(0, 3), n: one.length };
  const at = new Map(), hit = [], n = rows.length; rows.forEach((t, i) => { const a = stAmt(t); if (!at.has(a)) at.set(a, []); at.get(a).push(i); });
  for (let i = 0; i < n && hit.length < 2; i++) for (const j of at.get(want - stAmt(rows[i])) || []) if (j > i) hit.push([i, j]);
  if (!hit.length && n <= 150) for (let i = 0; i < n && hit.length < 2; i++) for (let j = i + 1; j < n && hit.length < 2; j++) for (const k of at.get(want - stAmt(rows[i]) - stAmt(rows[j])) || []) if (k > j) hit.push([i, j, k]);
  return hit.length === 1 ? { how: 'sum', rows: hit[0].map(i => rows[i]), n: 1 } : null;
}
/* 통계목별 조회에서 그 사업의 줄 (car: 이월예산 줄) */
const ST_NB = new WeakMap();   // 줄마다 사업명을 다시 다듬지 않도록 기억
function stLedger(biz, car) {
  const L = S.biz ? (car ? S.biz.carry : S.biz.entries) : null; if (!L) return []; let m = ST_NB.get(L);
  if (!m) { m = new Map(); L.forEach(e => { const k = normName(e.biz); if (!m.has(k)) m.set(k, []); m.get(k).push(e); }); ST_NB.set(L, m); } return m.get(normName(biz)) || [];
}
/* 금액 하나를 재원으로 나누기: 예산서에 그 편성목의 재원이 있으면 그 비율, 없으면 사업 전체 비율 */
function fundSplit(F, ks, code, v) {
  const cd = String(code).slice(0, 3), r = ks.map(k => (F[k].m || {})[cd] || 0), T = sum(r, x => x), q = T > 0 ? r : ks.map(k => F[k].b || 0), Q = sum(q, x => x);
  return q.map(x => Q > 0 ? v * x / Q : 0);
}
/* 한 사업의 재원별 계산. 재원마다 b 예산현액, r 교부받은 금액, p 집행액, c 이월, 그리고
   w = 통계목별 재원표에서 온 「비율대로 나눈 집행+이월」, m = 예산서의 편성목별 재원 예산 {'401': 원} */
function fundCalc(biz) {
  const F = (S.fund || {})[biz] || {}, ks = FUNDS.filter(k => F[k]), v = (k, m) => F[k][m] || 0, has = m => ks.some(k => F[k][m] != null);
  const c = { ks, B: sum(ks, k => v(k, 'b')), R: sum(ks, k => v(k, 'r')), P: sum(ks, k => v(k, 'p')), C: sum(ks, k => v(k, 'c')), hasB: has('b'), hasR: has('r'), hasP: has('p'), hasC: has('c'), doc: ks.some(k => F[k].m) };
  // 통계목별 조회의 같은 사업: 당해예산만 더한 값과 이월예산까지 더한 값 중 재원표에 가까운 쪽과 비교
  const cur = stLedger(biz), car = stLedger(biz, true);
  if (cur.length || car.length) c.led = [cur, [...cur, ...car]].map(L => ({ L, b: sum(L, e => e.budget || 0), p: sum(L, e => e.paid || 0) }))
    .map(x => ({ ...x, off: (c.hasB ? Math.abs(c.B - x.b) : 0) + (c.hasP ? Math.abs(c.P - x.p) : 0) })).reduce((a, x) => x.off < a.off ? x : a);
  // 비율대로면 얼마를 집행해야 하나. 집행액을 아직 안 적었으면(est) 통계목별 조회의 집행액을 나눈다
  const ok = c.hasB && c.B > 0; c.can = ok && c.hasP; c.est = ok && !c.hasP && !!c.led;
  const use = c.hasP ? c.P + c.C : c.led ? c.led.p + c.C : 0, W = ks.map(k => F[k].w || 0), byW = ks.length > 0 && ks.every(k => F[k].w != null);
  if (!byW && c.doc && c.led) c.led.L.forEach(e => fundSplit(F, ks, e.code, e.paid || 0).forEach((x, i) => { W[i] += x; }));   // 통계목마다 그 편성목의 재원 비율로
  const T = sum(W, x => x), even = k => use * v(k, 'b') / c.B, by = ok && T > 0 ? ks.map((k, i) => W[i] * use / T) : null;
  c.byCode = !!by && ks.some((k, i) => Math.abs(by[i] - even(k)) >= 1);   // 통계목마다 비율이 달라 사업 전체 비율과 다른 경우
  c.rows = ks.map((k, i) => ({ k, ...F[k], left: v(k, 'b') - v(k, 'p') - v(k, 'c'), want: c.can || c.est ? Math.round(by ? by[i] : even(k)) : null }));
  if (c.can || c.est) { const big = c.rows.reduce((a, r) => (r.b || 0) > (a.b || 0) ? r : a); big.want += use - sum(c.rows, r => r.want); }   // 반올림 끝수는 가장 큰 재원에
  c.rows.forEach(r => { r.gap = c.can ? v(r.k, 'p') + v(r.k, 'c') - r.want : 0; });
  c.back = c.rows.filter(r => !['조정교부금', '시비', '지방채', '기타'].includes(r.k) && r.r != null && r.r > (r.p || 0) + (r.c || 0)).map(r => ({ k: r.k, v: r.r - (r.p || 0) - (r.c || 0) }));   // 교부받고 남은 돈
  c.moves = []; const up = c.rows.filter(r => r.gap > 0).map(r => [r.k, r.gap]), dn = c.rows.filter(r => r.gap < 0).map(r => [r.k, -r.gap]);
  while (up.length && dn.length) { const x = Math.min(up[0][1], dn[0][1]); c.moves.push({ from: up[0][0], to: dn[0][0], v: x }); up[0][1] -= x; dn[0][1] -= x; if (!up[0][1]) up.shift(); if (!dn[0][1]) dn.shift(); }
  c.move = sum(c.moves, m => m.v);
  return c;
}
const fundRatio = c => c.B > 0 ? c.rows.filter(r => r.b).map(r => `${r.k} ${+(r.b / c.B * 100).toFixed(1)}%`).join(' : ') : '';
function fundIssues(biz, c0) {
  const c = c0 || fundCalc(biz), out = [], w = { k: 'fund', biz, code: '', name: '', tag: '' };
  const neg = c.hasB ? c.rows.filter(r => r.left < 0).map(r => ({ k: r.k, v: -r.left })) : [], short = c.hasB ? c.P + c.C - c.B : 0, off = short <= 0 && c.move >= ST_MIN;
  if (neg.length || off) {
    const f = { ...w, sub: 'ratio', v: off ? Math.max(c.move, ...neg.map(x => x.v)) : sum(neg, x => x.v), d: '' };
    if (neg.length) { f.neg = neg; f.t = neg.map(x => `${x.k}를 예산보다 ${won(x.v)}원`).join(', ') + ' 더 집행했습니다'; }
    else f.t = c.rows.filter(r => r.gap > 0).map(r => `${r.k}를 부담비율보다 ${won(r.gap)}원`).join(', ') + ' 더 집행했습니다';
    if (off) { f.moves = c.moves; f.d = `${c.moves.map(m => `${m.from} → ${m.to} ${won(m.v)}원`).join(' · ')} 만큼 재원을 바꾸면 ${c.byCode ? '통계목별 부담비율' : `부담비율(${fundRatio(c)})`}과 맞습니다.`; }
    else if (short > 0) f.d = `집행액 합계가 예산현액보다 ${won(short)}원 많아, 재원을 바꾸는 것만으로는 맞지 않습니다.`;
    const nb = normName(biz), mine = off ? (S.tx || []).filter(t => normName(t.biz) === nb) : []; let pk = stPick(mine, c.move);
    if (!pk) for (const m of c.moves) { pk = stPick(mine, m.v); if (pk) break; }
    Object.assign(f, pk); out.push(f);
  }
  c.rows.filter(r => r.r != null && (r.p || 0) > r.r).forEach(r => out.push({ ...w, sub: 'recv', src: r.k, v: r.p - r.r, t: `${r.k}는 ${won(r.r)}원을 교부받았는데 ${won(r.p)}원을 집행했습니다`, d: '아직 교부될 금액이 있는지, 재원을 잘못 고른 지출이 있는지 확인하세요.' }));
  if (c.led) [['b', c.hasB, c.B], ['p', c.hasP, c.P]].forEach(([m, has, x]) => { const d = x - c.led[m]; if (has && d && !(m === 'b' && c.doc)) out.push({ ...w, sub: 'sum', what: FUND_M[m], v: Math.abs(d), t: `재원별 ${FUND_M[m]} 합계가 통계목별 조회보다 ${won(Math.abs(d))}원 ${d > 0 ? '많습니다' : '적습니다'}`, d: `재원별 합계 ${won(x)}원 · 통계목별 조회 ${won(c.led[m])}원. ${m === 'p' && d < 0 ? '집행액을 적은 뒤에 지출이 더 있었으면 새 금액으로 고치고, 아니면 빠진 재원이 있는지 확인하세요.' : '빠졌거나 두 번 들어간 재원이 있는지 확인하세요.'}` }); });
  return out;
}
function settleCheck() {
  ST_TX = new Map(); const B = S.biz; if (!B) return null;
  const cur = stAgg(B.entries), car = stAgg(B.carry), bad = [], more = [], open = [];
  const hasC = B.entries.some(e => e.commit > 0), hasR = B.entries.some(e => e.resolved > 0);   // 그 열이 없는 파일이면 견주지 않는다
  Object.keys(S.fund || {}).forEach(b => bad.push(...fundIssues(b)));
  [...cur, ...car].forEach(e => {
    const w = { biz: e.biz, code: e.code, name: e.name, tag: e.kind };
    const st = [['집행', e.paid], ['결의', hasR ? e.resolved : 0], ['원인행위', hasC ? e.commit : 0]].find(x => x[1] > e.budget);
    if (st) bad.push({ ...w, k: 'over', v: st[1] - e.budget, t: `예산현액은 ${won(e.budget)}원인데 ${st[0]}액이 ${won(st[1])}원입니다`, d: '재원이나 통계목을 잘못 고른 지출이 섞였는지, 예산 변경이 덜 반영됐는지 확인하세요.' });
    if (hasC && hasR && e.resolved > e.commit) bad.push({ ...w, k: 'order', v: e.resolved - e.commit, t: `원인행위액 ${won(e.commit)}원보다 결의액 ${won(e.resolved)}원이 더 큽니다`, d: '취소나 감액이 한 단계에만 반영됐는지 확인하세요.' });
    if (hasR && e.paid > e.resolved) bad.push({ ...w, k: 'order', v: e.paid - e.resolved, t: `결의(교부)액 ${won(e.resolved)}원보다 집행액 ${won(e.paid)}원이 더 큽니다`, d: '반납이나 취소가 한 단계에만 반영됐는지, 다른 사업의 교부금으로 지급했는지 확인하세요.' });
    const parts = [], add = (n, v) => { if (v > 0) parts.push({ n, v }); };
    if (hasC && hasR) add('원인행위만 하고 결의 전', e.commit - e.resolved);
    if (hasR) add('결의(교부)했지만 집행 전', e.resolved - e.paid); else if (hasC) add('원인행위했지만 집행 전', e.commit - e.paid);
    if (e.kind) add(`원인행위 안 한 ${e.kind} 예산`, e.budget - Math.max(e.commit, e.resolved, e.paid));
    if (parts.length) open.push({ ...w, parts, v: sum(parts, x => x.v) });
  });
  // 지급명령 건별 합계 ↔ 통계목별 조회 집행액. 지급명령 목록에는 이월 표시가 없으므로 L(당해)~L+C(이월 포함) 사이면 맞는 것으로 본다
  const Y = String(B.asOf).slice(0, 4), led = new Map(), M = new Map();
  [...cur, ...car].forEach(e => { const k = stKey(e.biz, e.code), r = led.get(k) || { biz: e.biz, code: e.code, name: e.name, L: 0, C: 0 }; r[e.kind ? 'C' : 'L'] += e.paid; led.set(k, r); });
  (S.tx || []).forEach(t => { if (!t.code || t.d.slice(0, 4) !== Y || t.d > B.asOf) return;
    const e = led.get(stKey(t.biz, t.code)) || findEntry({ entries: [...led.values()] }, t), k = e ? stKey(e.biz, e.code) : stKey(t.biz, t.code);
    const r = M.get(k) || { biz: e ? e.biz : txBizOf(t), code: t.code, name: (e && e.name) || txCodeName(t), e, L: e ? e.L : 0, C: e ? e.C : 0, rows: [] }; r.rows.push(t); M.set(k, r); });
  const gap = (r, T) => T > r.L + r.C ? T - r.L - r.C : T < r.L ? T - r.L : 0;
  const upto = (r, d) => sum(r.rows, t => t.d <= d ? stAmt(t) : 0), off = (r, d) => { const T = upto(r, d); return gap(r, T - sum(r.rows, t => t.d === d ? stAmt(t) : 0)) && gap(r, T); };   // 받은 날 당일 지급은 아직 안 잡혔을 수 있다
  // 엑셀을 나중에 다시 저장하면 기준일이 실제보다 늦게 잡힌다. 앞선 날짜로 볼 때 세 과목 이상이 새로 맞고, 거꾸로 안 맞게 되는 과목(그 뒤 지급이 이미 조회에 있다는 뜻)이
  // 하나도 없을 때만 그 날짜까지로 견준다 — 그보다 약한 근거로 날짜를 옮기면 진짜 어긋난 곳이 가려진다
  const all = [...M.values()].filter(r => r.e), was = all.map(r => !off(r, B.asOf)), days = [...new Set(all.flatMap(r => r.rows.map(t => t.d)))].filter(d => d < B.asOf).sort().reverse();
  const fit = d => { let n = 0; for (let i = 0; i < all.length; i++) { const ok = !off(all[i], d); if (was[i] && !ok) return 0; if (ok && !was[i]) n += gap(all[i], upto(all[i], d)) ? 1 : 1.00001; } return n; };
  const cut = days.map(d => [d, fit(d)]).reduce((a, x) => x[1] > a[1] ? x : a, [B.asOf, 2.9])[0], df = [];
  M.forEach((r, k) => { r.diff = off(r, cut); r.rows = r.rows.filter(t => t.d <= cut); r.T = sum(r.rows, stAmt); if (!r.rows.length) M.delete(k); else if (r.diff) df.push(r); }); ST_TX = M;
  const minus = [...df.filter(r => r.diff < 0), ...[...led.entries()].filter(([k, r]) => r.L > 0 && !M.has(k)).map(([, r]) => ({ ...r, diff: -r.L }))], used = new Set();
  df.filter(r => r.diff > 0).forEach(r => {
    const w = { k: 'tx', biz: r.biz, code: r.code, name: r.name, tag: '', v: r.diff }, pk = stPick(r.rows, r.diff), eq = minus.filter(x => x.diff === -r.diff && !used.has(x)), q = eq.find(x => x.biz === r.biz) || eq[0];
    if (q) { used.add(q); const f = x => q.biz === r.biz ? x.name : `${x.biz} · ${x.name}`;
      bad.push({ ...w, swap: { biz: q.biz, code: q.code, name: q.name }, t: `지급명령에는 [${f(r)}]에, 통계목별 조회에는 [${f(q)}]에 ${won(r.diff)}원이 더 잡혀 있습니다`, d: '같은 돈이 서로 다른 곳에 잡힌 것으로 보입니다. 사업·통계목을 잘못 골랐거나 한쪽만 고쳤는지 확인하세요.', ...(pk || {}) }); return; }
    if (!r.e) bad.push({ ...w, t: `지급명령은 ${won(r.T)}원인데 통계목별 조회에는 이 과목이 없습니다`, d: '사업명이나 통계목을 잘못 고른 지급인지 확인하세요.' });
    else bad.push({ ...w, t: `지급명령 합계(${won(r.T)}원)가 통계목별 조회(${won(r.L + r.C)}원${r.C ? ', 이월 포함' : ''})보다 많습니다`, d: '조회에 아직 안 잡힌 지급이거나, 반납·과목경정이 지급명령 목록에 반영되지 않은 것일 수 있습니다.', ...(pk || {}) });
  });
  df.filter(r => r.diff < 0 && !used.has(r)).forEach(r => more.push({ biz: r.biz, code: r.code, name: r.name, v: -r.diff, T: r.T, L: r.L }));
  // 프로그램에 적힌 지출 ↔ 통계목별 조회
  const rc = reconcile();
  if (rc) { rc.diffs.filter(r => !r.l.hidden).forEach(r => bad.push({ k: 'input', biz: r.l.biz || r.l.label, code: r.l.code, name: r.e.name || r.l.group, tag: '', v: Math.abs(r.diff), id: r.l.id, t: `프로그램에 적힌 지출은 ${won(r.l.spent)}원, 통계목별 조회 집행액은 ${won(r.e.paid)}원입니다`, d: '' }));
    rc.missing.filter(r => !r.l.hidden && r.l.spent > 0).forEach(r => bad.push({ k: 'input', biz: r.l.biz || r.l.label, code: r.l.code, name: r.l.group, tag: '', v: r.l.spent, t: '프로그램에는 있는데 통계목별 조회에서 찾지 못한 항목입니다', d: '사업명이나 통계목 코드가 e-호조와 같은지 확인하세요.' })); }
  const o = Object.keys(ST_KIND); bad.sort((a, b) => o.indexOf(a.k) - o.indexOf(b.k) || b.v - a.v); more.sort((a, b) => b.v - a.v); open.sort((a, b) => b.v - a.v);
  return { bad, more, open, cut: cut < B.asOf ? cut : '' };
}

/* 내 사업만: [사업담당자 예산관리]에서 고른 사업으로 좁힌다 (사업담당자 모드면 처음부터 켜짐) */
const stMineOn = () => (S.mine || []).length > 0 && (UI.st.mine === undefined ? !!(S.opt && S.opt.mgr) : UI.st.mine);
const stIsMine = () => { const m = new Set((S.mine || []).map(normName)), on = stMineOn(); return biz => !on || m.has(normName(biz)); };
function settleView() { const R = settleCheck(), f = stIsMine(); if (R) ['bad', 'more', 'open'].forEach(k => { R[k] = R[k].filter(x => f(x.biz)); }); return R; }
const stCutText = R => R.cut ? `통계목별 조회가 ${stDay(R.cut)}까지의 금액과 맞아서, 지급명령도 ${stDay(R.cut)} 지급분까지만 견줬습니다. 그 뒤는 통계목별 조회를 새로 받아 넣으면 견줍니다.` : '';
/* 예산서에서 자동으로 온 사업은 통계목별 조회에 있는 것만 보여 준다(다른 과 사업까지 담긴 예산서가 있어서) */
const fundAutoOnly = b => { const L = Object.values(S.fund[b]); return L.some(r => r.m) && !L.some(r => r.p != null || r.r != null || r.c != null); };
const fundNames = () => Object.keys(S.fund || {}).filter(stIsMine()).filter(b => !fundAutoOnly(b) || stLedger(b).length || stLedger(b, true).length).sort((a, b) => a.localeCompare(b, 'ko'));
/* 어긋난 사업 → 집행액을 적은 사업 → 나머지. 적는 동안 줄이 움직이지 않게 순서를 기억하고, 나머지는 10개까지만 먼저 보여 준다 */
function fundView() {
  const names = fundNames(), key = names.join('\n'), q = String(UI.st.q || '').split(/\s+/).map(normQ).filter(Boolean);
  if (!UI.st.ord || UI.st.ordKey !== key) { const g = new Map(names.map(b => { const c = fundCalc(b); return [b, fundIssues(b, c).length ? 0 : c.hasP ? 1 : 2]; })); UI.st.ord = names.slice().sort((a, b) => g.get(a) - g.get(b)); UI.st.ordKey = key; UI.st.top = Math.max(10, names.filter(b => g.get(b) < 2).length); }
  const hit = !q.length ? UI.st.ord : UI.st.ord.filter(b => { const c = fundCalc(b), h = [b, c.P, c.led && c.led.p, ...c.rows.flatMap(r => [r.k, r.b, r.r, r.p, r.c, r.want])].map(normQ).join('|'); return q.every(s => h.includes(s)); }), show = UI.st.all || q.length ? hit : hit.filter((b, i) => i < UI.st.top || UI.st.open[b]);
  return { all: hit, show };
}

/* ---- 화면 ---- */
const stDay = d => `${+d.slice(5, 7)}/${+d.slice(8, 10)}`;
const stNo = t => (t.no || '').split('/').pop();
const stRowsText = x => !x.rows || !x.rows.length ? '' : (x.how === 'sum' ? `합하면 이 금액이 되는 지급 ${x.rows.length}건: ` : '금액이 같은 지급: ') + x.rows.map(t => `${stDay(t.d)} ${esc(t.memo || t.vendor || '(내용 없음)')} ${won(stAmt(t))}원${stNo(t) ? ` (지급번호 ${esc(stNo(t))})` : ''}`).join(x.how === 'sum' ? ' + ' : ' / ') + (x.n > x.rows.length ? ` 외 ${x.n - x.rows.length}건` : '');
const stName = x => `${esc(x.biz)}${x.name || x.tag ? `<span class="hint">${esc(x.name)}${x.code ? ' ' + esc(x.code) : ''}${x.tag ? ` · <b>${esc(x.tag)}</b>` : ''}</span>` : ''}`;
function stFind(L) { const q = String(UI.st.q || '').split(/\s+/).map(normQ).filter(Boolean); return L.filter(x => { const h = normQ([x.biz, x.name, x.code, x.tag, x.t, x.v, ...(x.rows || []).map(t => t.memo + ' ' + stNo(t))].join(' ')); return q.every(s => h.includes(s)); }); }
function stBtn(x) {
  if (x.k === 'fund') return `<button class="btn sm" data-act="stfund" data-b="${esc(x.biz)}">재원표</button>`;
  if (x.k === 'input' && x.id) return `<button class="btn sm" data-act="stfix" data-id="${x.id}">e-호조 값으로</button>`;
  const k = stKey(x.biz, x.code), r = ST_TX.get(k);
  return r ? `<button class="btn sm" data-act="sttx" data-k="${esc(k)}" data-ids="${(x.rows || []).map(t => t.id).join(' ')}">지급 ${cnt(r.rows.length)}</button>` : '';
}
/* 그 과목의 지급 목록: 차이 금액과 같은 지급을 맨 위에 색칠 */
function stTxDlg(k, ids) {
  const r = ST_TX.get(k); if (!r) return; const hit = new Set(ids), no = r.rows.some(stNo), L = r.rows.slice().reverse().sort((a, b) => hit.has(b.id) - hit.has(a.id));
  openDlg(`<h3>${esc(r.biz)} <span class="muted" style="font-weight:400;font-size:13px">${esc(r.name)}</span></h3>
    <p class="sub" style="margin:0 0 8px">지급명령 ${cnt(L.length)} <b>${won(sum(L, stAmt))}원</b>${r.e ? ` · 통계목별 조회 집행액 <b>${won(r.L)}원</b>${r.C ? ` (이월 ${won(r.C)}원 별도)` : ''}` : ''}${hit.size ? '<br>색칠한 줄이 차이 금액과 맞는 지급입니다.' : ''}</p>
    <div class="tbl-wrap"><table class="t txt stt"><thead><tr><th>지급일</th>${no ? '<th>지급번호</th>' : ''}<th>내용</th><th class="r">금액(원)</th></tr></thead><tbody>${L.map(t => `<tr class="${hit.has(t.id) ? 'st-hit' : ''}"><td class="txd">${t.d}</td>${no ? `<td class="txd">${esc(stNo(t))}</td>` : ''}<td class="txm">${esc(t.memo)}${t.vendor ? `<span class="hint">${esc(t.vendor)}</span>` : ''}</td><td class="num"><b>${won(stAmt(t))}</b></td></tr>`).join('')}</tbody></table></div>
    <div class="row" style="justify-content:flex-end"><button class="btn primary" data-sd="close">닫기</button></div>`, d => { d.onclick = e => { if (e.target.closest('[data-sd]')) closeDlg(); }; });
}
function stListHTML(R) {
  const all = stFind(R.bad), L = UI.st.k ? all.filter(x => x.k === UI.st.k) : all;
  const chip = (k, n, c) => `<button class="txchip ${UI.st.k === k ? 'on' : ''}" data-act="stkind" data-k="${k}" aria-pressed="${UI.st.k === k}">${n} <b>${c}</b></button>`;
  const body = L.map(x => `<tr><td><span class="st-k ${x.k}">${ST_KIND[x.k]}</span></td><td class="st-b">${stName(x)}</td><td class="st-t"><b>${esc(x.t)}</b>${x.d ? `<div>${esc(x.d)}</div>` : ''}${x.rows && x.rows.length ? `<div class="st-r">${stRowsText(x)}</div>` : ''}</td><td class="num st-v">${won(x.v)}</td><td class="st-a noprint">${stBtn(x)}</td></tr>`).join('');
  return `${R.bad.length ? `<div class="txchips" style="margin-top:0">${chip('', '전체', all.length)}${Object.entries(ST_KIND).map(([k, n]) => { const c = all.filter(x => x.k === k).length; return c ? chip(k, n, c) : ''; }).join('')}</div>` : ''}
    <div class="tbl-wrap"><table class="t stt"><thead><tr><th style="width:92px">구분</th><th style="width:25%">사업명 · 통계목</th><th>무엇이 다른가</th><th class="r" style="width:130px">차이(원)</th><th class="noprint" style="width:132px"></th></tr></thead><tbody>${body || `<tr><td colspan="5" class="empty">${R.bad.length ? '조건에 맞는 곳이 없습니다' : '✓ 지금 넣은 자료에서는 어긋난 곳이 없습니다'}</td></tr>`}</tbody></table></div>`;
}
function stOpenHTML(R) {
  const L = stFind(R.open), M = stFind(R.more);
  return `<div class="tbl-wrap st-scr"><table class="t stt"><thead><tr><th style="width:32%">사업명 · 통계목</th><th>남아 있는 이유</th><th class="r" style="width:140px">금액(원)</th><th class="noprint" style="width:132px"></th></tr></thead><tbody>${L.map(x => `<tr><td class="st-b">${stName(x)}</td><td class="st-t">${x.parts.map(p => `${p.n} <b>${won(p.v)}원</b>`).join(' · ')}</td><td class="num st-v">${won(x.v)}</td><td class="st-a noprint">${x.tag ? '' : stBtn(x)}</td></tr>`).join('') || '<tr><td colspan="4" class="empty">✓ 정리할 돈이 없습니다</td></tr>'}</tbody></table></div>
    ${M.length ? `<details class="st-more"><summary>참고: 통계목별 조회 금액이 지급명령 합계보다 많은 곳 ${M.length}곳</summary><p class="sub">과에서 직접 계약·지출한 돈(일반지출)이 함께 있으면 정상입니다. 일상경비로만 쓴 과목이라면 지급명령 목록에 빠진 건이 있는지 보세요.${(d => d && d < S.biz.asOf ? ` 지금 넣은 지급명령 목록은 ${stDay(d)} 지급분까지입니다.` : '')((S.tx || []).reduce((m, t) => t.d > m ? t.d : m, ''))}</p>
      <div class="tbl-wrap"><table class="t stt"><thead><tr><th>사업명 · 통계목</th><th class="r" style="width:150px">통계목별 조회</th><th class="r" style="width:150px">지급명령 합계</th><th class="r" style="width:140px">차이(원)</th></tr></thead><tbody>${M.map(x => `<tr><td class="st-b">${stName(x)}</td><td class="num">${won(x.L)}</td><td class="num">${won(x.T)}</td><td class="num st-v">${won(x.v)}</td></tr>`).join('')}</tbody></table></div></details>` : ''}`;
}
function stFundHTML() {
  const no = Object.keys(S.fund || {}).filter(stIsMine()).length - fundNames().length, hid = no ? `예산서에는 있지만 통계목별 조회에 같은 이름이 없는 사업 ${no}개는 표에 넣지 않았습니다.` : '';
  if (!fundNames().length) return `<div class="empty"><b>합본예산서 PDF</b>를 넣으면 국비·도비가 들어간 사업의 재원별 예산이 자동으로 채워지고, 집행액을 부담비율대로 나누면 얼마인지 보여 줍니다.<br>e-호조에서 본 재원별 집행액까지 적으면 <b>어느 재원에서 어느 재원으로 얼마를 바꿔야 하는지</b> 계산합니다.<div class="row" style="justify-content:center;margin-top:12px"><button class="btn primary" data-act="fundpick">합본예산서 PDF · 재원별 엑셀 넣기</button><button class="btn" data-act="fundchoose">사업 골라서 직접 적기</button></div>${hid ? `<p style="margin:10px 0 0">${hid}</p>` : ''}</div>`;
  const V = fundView(), names = V.show, id = new Map(fundNames().map((b, i) => [b, i]));
  return `<div class="tbl-wrap"><table class="t stt"><thead><tr><th style="width:32%">사업명</th><th>부담비율(예산 기준)</th><th class="r" style="width:130px">집행액(원)</th><th style="width:36%">점검 결과</th></tr></thead><tbody>${names.map(b => {
    const i = id.get(b), c = fundCalc(b), I = fundIssues(b, c), on = !!UI.st.open[b], res = I.length ? `<b class="neg">${esc(I[0].moves ? I[0].moves.map(m => `${m.from}→${m.to} ${won(m.v)}원`)[0] + (I[0].moves.length > 1 ? ` 외 ${I[0].moves.length - 1}건` : '') : I[0].t)}</b>${I.length > 1 ? ` <span class="muted">+${I.length - 1}</span>` : ''}` : c.can ? '<b class="st-ok">✓ 맞음</b>' : c.est ? (c.led.p ? `<span class="muted">비율대로면</span> ${c.rows.filter(r => r.want).map(r => `${r.k} ${won(r.want)}`).join(' · ')}` : '<span class="muted">아직 집행이 없습니다</span>') : '<span class="muted">예산현액과 집행액을 적으면 점검합니다</span>';
    return `<tr class="clk" data-act="fundopen" data-b="${esc(b)}" id="fd-${i}"><td class="st-b"><span class="car">${on ? '▾' : '▸'}</span> ${esc(b)}</td><td class="stq">${esc(fundRatio(c)) || '<span class="muted">-</span>'}</td><td class="num ${c.hasP ? '' : 'muted'}">${c.hasP ? won(c.P) : c.led ? won(c.led.p) : ''}</td><td>${res}</td></tr>${on ? `<tr class="stfd"><td colspan="4">${fundDetail(b, i, c, I)}</td></tr>` : ''}`; }).join('') || '<tr><td colspan="4" class="empty">조건에 맞는 사업이 없습니다</td></tr>'}</tbody></table></div>${V.all.length > names.length ? `<div class="row" style="justify-content:center;margin-top:10px"><button class="btn sm" data-act="fundall">나머지 ${V.all.length - names.length}개 사업 보기</button></div>` : ''}${hid ? `<p class="sub" style="margin:8px 0 0">${hid}</p>` : ''}`;
}
function fundDetail(b, i, c, I) {
  const inp = (r, m) => `<input class="cellin" data-f="${m}" data-b="${esc(b)}" data-s="${r.k}" data-nav="fd-${i}-${m}-${r.k}" value="${r[m] == null ? '' : won(r[m])}" inputmode="numeric" aria-label="${esc(b)} ${r.k} ${FUND_M[m]}">`;
  const own = c.rows.find(r => r.k === '시비'), rest = m => { const d = c.led ? c.led[m] - (m === 'b' ? c.B : c.P) : 0; return own && own[m] == null && d > 0 && (m === 'b' ? c.hasB : c.hasP) ? `<button class="txgo" style="margin:4px 0 0" data-act="fundrest" data-b="${esc(b)}" data-m="${m}">나머지 ${won(d)} 시비에 넣기</button>` : ''; };
  const cmp = (m, x, has) => `<td class="num ${has && x !== c.led[m] ? 'neg' : ''}">${won(c.led[m])}${rest(m)}</td>`;
  return `<table class="t stf"><thead><tr><th>재원</th>${Object.values(FUND_M).map(n => `<th class="r">${n}</th>`).join('')}<th class="r">집행잔액</th><th class="r">비율대로면 집행액</th><th class="r">차이</th><th></th></tr></thead><tbody>
    ${c.rows.map(r => `<tr><td><b>${r.k}</b></td>${Object.keys(FUND_M).map(m => `<td>${inp(r, m)}</td>`).join('')}<td class="num ${c.hasB && r.left < 0 ? 'neg' : ''}">${c.hasB && (c.hasP || c.hasC) ? won(r.left) : ''}</td><td class="num">${r.want == null ? '' : won(r.want - (r.c || 0))}</td><td class="num ${Math.abs(r.gap) >= ST_MIN ? 'neg' : 'muted'}">${!c.can ? '' : r.gap ? (r.gap > 0 ? '+' : '−') + won(Math.abs(r.gap)) : '0'}</td><td><button class="ab-x" data-act="funddel" data-b="${esc(b)}" data-s="${r.k}" aria-label="${r.k} 줄 지우기" data-tip="이 재원 줄 지우기">✕</button></td></tr>`).join('')}
    <tr class="tot"><td>계</td><td class="num">${c.hasB ? won(c.B) : ''}</td><td class="num">${c.hasR ? won(c.R) : ''}</td><td class="num">${c.hasP ? won(c.P) : ''}</td><td class="num">${c.hasC ? won(c.C) : ''}</td><td class="num">${c.hasB && (c.hasP || c.hasC) ? won(c.B - c.P - c.C) : ''}</td><td></td><td></td><td></td></tr>
    ${c.led ? `<tr class="stf-l"><td>통계목별 조회</td>${cmp('b', c.B, c.hasB)}<td></td>${cmp('p', c.P, c.hasP)}<td colspan="5"></td></tr>` : ''}</tbody></table>
    ${c.back.length ? `<div class="st-i">교부받고 남은 돈(결산 때까지 남으면 반납): ${c.back.map(x => `<b>${x.k} ${won(x.v)}원</b>`).join(' · ')}</div>` : ''}
    ${I.map(x => `<div class="st-i"><b>${esc(x.t)}</b>${x.d ? ` — ${esc(x.d)}` : ''}${x.rows && x.rows.length ? `<div class="st-r">${stRowsText(x)}</div>` : ''}</div>`).join('')}
    ${c.est && c.led.p ? `<div class="st-i"><b>e-호조에서 본 재원별 집행액</b>을 위 ‘집행액’ 칸에 적으면 어긋난 재원과 금액을 찾아 줍니다. 비율대로 집행했다면 ${c.rows.filter(r => r.want).map(r => `${r.k} <b>${won(r.want)}원</b>`).join(' · ')}이어야 합니다.</div>` : ''}
    ${c.doc ? `<div class="st-i muted">재원별 예산은 합본예산서에서 가져왔습니다.${c.led && c.B !== c.led.b ? ` 통계목별 조회의 예산현액보다 ${won(Math.abs(c.B - c.led.b))}원 ${c.B > c.led.b ? '많습니다' : '적습니다'}(추경·이월 등). 그사이 재원이 바뀐 사업이면 예산현액을 고쳐 주세요.` : ''}</div>` : ''}
    ${c.move >= ST_MIN && !c.byCode && !c.doc && S.biz && S.biz.entries.filter(e => normName(e.biz) === normName(b) && e.budget > 0).length > 1 ? '<div class="st-i muted">사업 전체의 부담비율로 계산했습니다. 통계목마다 재원이 다른 사업이면 통계목 열이 있는 재원별 엑셀을 넣어 주세요.</div>' : ''}
    <div class="row" style="gap:8px;margin-top:8px"><select class="fsel" data-fa="add" data-b="${esc(b)}"><option value="">＋ 재원 추가</option>${FUNDS.filter(k => !c.ks.includes(k)).map(k => `<option>${k}</option>`).join('')}</select>${c.hasB && c.B > 0 && fundTx(b).length ? `<button class="btn sm" data-act="fundtx" data-b="${esc(b)}">지급 ${cnt(fundTx(b).length)} 재원별로 나눠 보기</button>` : ''}<span class="spacer"></span><button class="btn sm danger" data-act="fundoff" data-b="${esc(b)}">이 사업 빼기</button></div>`;
}
function stSrcHTML() {
  const B = S.biz, tx = (S.tx || []).filter(t => t.d.slice(0, 4) === String(B.asOf).slice(0, 4)), ds = tx.map(t => t.d).sort(), fn = fundNames(), nf = fn.length, np = fn.filter(b => Object.values(S.fund[b]).some(r => r.p != null)).length;
  const cell = (ok, n, t, btn) => `<div class="st-s"><div class="st-sn"><span class="${ok ? 'st-ok' : 'muted'}">${ok ? '✓' : '–'}</span> ${n}</div><div class="st-st">${t}</div><div class="row" style="gap:6px">${btn}</div></div>`;
  return cell(true, '통계목별 조회', `${esc(B.asOf)} 기준 · ${B.entries.length}줄${B.carry ? (B.carry.length ? ` · 이월 ${B.carry.length}줄` : '') : '<br>다시 넣으면 이월예산도 점검합니다'}`, '<button class="btn sm" data-act="stpick">새 파일 넣기</button>')
    + cell(tx.length, '지급명령 목록', tx.length ? `${stDay(ds[0])} ~ ${stDay(ds[ds.length - 1])} · ${cnt(tx.length)}` : '넣으면 조회 금액과 건별로 맞춰 봅니다', `<button class="btn sm" data-act="stpick">${tx.length ? '새 파일 넣기' : '파일 넣기'}</button>`)
    + cell(np, '재원별 금액', nf ? (np ? `예산 ${nf}개 사업 · 집행액 ${np}개 사업` : `예산 ${nf}개 사업 · 집행액을 적으면 맞춰 봅니다`) : '합본예산서 PDF를 넣으면 채워집니다', `<button class="btn sm" data-act="fundpick">파일 넣기</button><button class="btn sm" data-act="fundchoose">사업 고르기</button>`);
}
function renderSettle() {
  if (UI._noKeep) UI.st.ord = null;   // 탭을 새로 열 때만 어긋난 사업을 다시 위로 올린다
  const P = $('#p-settle'), snap = scrollSnap(P);
  if (!S.biz) { P.innerHTML = `<div class="card" style="text-align:center;padding:36px 20px"><h2 style="font-size:18px">결산 점검</h2><p class="sub">e-호조 <b>통계목별 조회</b> 엑셀을 넣으면 예산 초과, 단계별 금액이 뒤바뀐 곳, 마감 전에 정리할 돈을 찾아 드립니다.<br><b>지급명령 목록</b> 엑셀과 <b>합본예산서</b> PDF(재원별 예산)까지 넣으면 서로 맞춰 보고 어긋난 곳을 짚어 줍니다.</p><div class="row" style="justify-content:center;margin-top:14px"><button class="btn primary" data-act="stpick">통계목별 조회 엑셀 넣기</button></div><p class="muted" style="margin-top:12px">받는 방법은 [사용법] 탭의 캡처를 참고하세요.</p></div>`; return; }
  const R = settleView(), n = R.bad.length, om = sum(R.open, x => x.v);
  P.innerHTML = `<div class="row noprint" style="gap:10px;margin-top:12px"><input type="search" id="st-q" class="txq" placeholder="사업명 · 통계목 · 금액으로 찾기" value="${esc(UI.st.q)}">${(S.mine || []).length ? `<div class="pills" role="group" aria-label="볼 사업">${[[0, '전체 사업'], [1, '내 사업만']].map(([v, t]) => `<button class="pill sm" aria-pressed="${stMineOn() === !!v}" data-act="stmine" data-v="${v}">${t}</button>`).join('')}</div>` : ''}<span class="spacer"></span><button class="btn sm" data-act="stprint">점검표 인쇄</button></div>
    <div class="card st-top"><div class="st-sum"><div class="st-n ${n ? 'neg' : 'st-ok'}">${n ? `어긋난 곳 ${n}곳` : '어긋난 곳 없음'}</div><div class="sub">마감 전에 정리할 돈 <b>${won(om)}원</b> (${R.open.length}곳)</div></div>${stSrcHTML()}</div>
    <div class="card"><h2>어긋난 곳</h2>${R.cut ? `<p class="sub" style="margin:0 0 10px">${stCutText(R)}</p>` : ''}<div id="st-list">${stListHTML(R)}</div></div>
    <div class="card" id="st-fund"><div class="txhead"><h2 style="font-size:15px">재원별 맞춰보기</h2><span class="muted">사업을 누르면 재원표가 펼쳐집니다 · 만원 미만 차이는 끝수로 봅니다</span></div><div id="st-fl" style="margin-top:10px">${stFundHTML()}</div></div>
    <div class="card"><div class="txhead"><h2 style="font-size:15px">마감 전에 정리할 돈</h2><span class="muted">지출 마감은 12월 31일, 예외로 인정되는 건만 다음 해 1월 20일까지 (지방회계법 제7조)</span></div><div id="st-open" style="margin-top:10px">${stOpenHTML(R)}</div></div>`;
  scrollRestore(P, snap); restoreFocus();
}
function printSettle() {
  const R = settleView(); if (!R) return; fundView(); const all = UI.st.ord, names = all.filter(b => { const c = fundCalc(b); return c.hasP || (c.hasB && !(c.est && !c.led.p)); }), skip = all.length - names.length;
  const nm = x => `<b>${esc(x.biz)}</b>${x.name || x.tag ? `<div class="pa-m">${esc([x.name, x.code, x.tag].filter(Boolean).join(' · '))}</div>` : ''}`;
  const h2 = t => `<h2 style="font-size:13px;margin:12px 0 4px">${t}</h2>`;
  printHTML(`${paHead('결산 점검표', `통계목별 조회 ${S.biz.asOf}`)}${h2(`1. 어긋난 곳 (${R.bad.length}곳)`)}${R.cut ? `<div class="pa-f" style="margin:0 0 4px">${stCutText(R)}</div>` : ''}<table class="pa-t"><thead><tr><th style="width:9%">구분</th><th class="l" style="width:25%">사업명 · 통계목</th><th class="l">무엇이 다른가</th><th style="width:11%">차이(원)</th><th style="width:6%">확인</th></tr></thead><tbody>${R.bad.map(x => `<tr><td>${ST_KIND[x.k]}</td><td class="l">${nm(x)}</td><td class="l">${esc(x.t)}${x.d ? `<div class="pa-m">${esc(x.d)}</div>` : ''}${x.rows && x.rows.length ? `<div class="pa-m">${stRowsText(x)}</div>` : ''}</td><td class="r"><b>${won(x.v)}</b></td><td class="pa-chk">□</td></tr>`).join('') || '<tr><td colspan="5">어긋난 곳이 없습니다</td></tr>'}</tbody></table>
    ${names.length ? h2('2. 재원별 금액') + `<table class="pa-t"><thead><tr><th class="l" style="width:26%">사업명</th><th>재원</th>${Object.values(FUND_M).map(n => `<th>${n}</th>`).join('')}<th>집행잔액</th><th>비율대로면 집행액</th><th>차이</th></tr></thead><tbody>${names.map(b => { const c = fundCalc(b), z = v => v == null ? '' : won(v); return c.rows.map((r, i) => `<tr>${i ? '' : `<td class="l" rowspan="${c.rows.length + 1}"><b>${esc(b)}</b></td>`}<td>${r.k}</td><td class="r">${z(r.b)}</td><td class="r">${z(r.r)}</td><td class="r">${z(r.p)}</td><td class="r">${z(r.c)}</td><td class="r">${c.hasB && (c.hasP || c.hasC) ? won(r.left) : ''}</td><td class="r">${r.want == null ? '' : won(r.want - (r.c || 0))}</td><td class="r">${c.can ? won(r.gap) : ''}</td></tr>`).join('') + `<tr class="pa-tot"><td>계</td><td class="r">${won(c.B)}</td><td class="r">${c.hasR ? won(c.R) : ''}</td><td class="r">${c.hasP ? won(c.P) : c.led ? won(c.led.p) : ''}</td><td class="r">${c.hasC ? won(c.C) : ''}</td><td class="r">${c.hasP || c.hasC ? won(c.B - c.P - c.C) : ''}</td><td></td><td></td></tr>`; }).join('')}</tbody></table>` : ''}
    ${h2(`${names.length ? 3 : 2}. 마감 전에 정리할 돈 (${R.open.length}곳 · ${won(sum(R.open, x => x.v))}원)`)}<table class="pa-t"><thead><tr><th class="l" style="width:32%">사업명 · 통계목</th><th class="l">남아 있는 이유</th><th style="width:13%">금액(원)</th><th style="width:6%">확인</th></tr></thead><tbody>${R.open.map(x => `<tr><td class="l">${nm(x)}</td><td class="l">${x.parts.map(p => `${p.n} ${won(p.v)}원`).join(' · ')}</td><td class="r"><b>${won(x.v)}</b></td><td class="pa-chk">□</td></tr>`).join('') || '<tr><td colspan="4">정리할 돈이 없습니다</td></tr>'}</tbody></table>
    <div class="pa-f">금액 단위: 원 · 집행잔액 = 예산현액 − 집행액 − 다음연도 이월 · 비율대로면 집행액 = 재원별 예산현액 비율로 나눈 집행액${skip ? ` · 아직 집행이 없는 사업 ${skip}개는 뺐습니다` : ''}</div>`, true);
}

/* ---- 재원별 금액 적기 ---- */
function fundSet(b) { S.fund = S.fund || {}; return S.fund[b] || (S.fund[b] = { 국비: {}, 도비: {}, 시비: {} }); }
function fundChoose() {
  const had = Object.keys(S.fund || {}), sel = new Set(had), sub = n => /보조|국비|도비|균특|기금/.test(n) ? 1 : 0; let q = '';
  const names = [...new Set([...(S.biz ? [...S.biz.entries, ...(S.biz.carry || [])] : []).map(e => e.biz), ...had])].sort((a, b) => sub(b) - sub(a) || a.localeCompare(b, 'ko'));
  const list = () => names.filter(n => normQ(n).includes(normQ(q)));
  const draw = () => { $('#mc-list').innerHTML = list().map(n => `<label class="mcrow ${sel.has(n) ? 'on' : ''}"><input type="checkbox" data-b="${esc(n)}" ${sel.has(n) ? 'checked' : ''}><span class="mcn">${esc(n)}</span></label>`).join('') || '<div class="empty">조건에 맞는 사업이 없습니다</div>'; $('#mc-n').textContent = `${sel.size}개 선택`; };
  openDlg(`<h3>재원을 맞춰 볼 사업 고르기</h3><p class="sub" style="margin:0 0 8px">국비·도비가 들어간 사업에 체크하세요. 이름에 ‘보조’가 있는 사업을 위에 모았습니다.</p>
    <div class="row" style="gap:8px;margin-bottom:8px"><input id="mc-q" class="cellin" style="text-align:left;flex:1;min-width:200px" placeholder="사업명으로 검색"><span class="muted" id="mc-n"></span></div>
    <div id="mc-list" class="mclist"></div><div class="row" style="justify-content:flex-end;gap:8px"><button class="btn" data-mc="close">취소</button><button class="btn primary" data-mc="done">완료</button></div>`, d => {
    draw(); $('#mc-q', d).oninput = e => { q = e.target.value; draw(); };
    d.onchange = e => { const c = e.target.closest('[data-b]'); if (!c) return; c.checked ? sel.add(c.dataset.b) : sel.delete(c.dataset.b); c.closest('.mcrow').classList.toggle('on', c.checked); $('#mc-n').textContent = `${sel.size}개 선택`; };
    d.onclick = e => { const b = e.target.closest('[data-mc]'); if (!b) return; if (b.dataset.mc === 'close') { closeDlg(); return; }
      const off = had.filter(n => !sel.has(n)), kept = off.filter(n => Object.values(S.fund[n]).some(r => Object.values(r).some(v => v != null)));
      if (kept.length && !confirm(`재원 금액을 적어 둔 사업 ${kept.length}개를 뺍니다. 적은 금액도 지워집니다. 계속할까요?`)) return;
      off.forEach(n => delete S.fund[n]); const add = [...sel].filter(n => !had.includes(n)); add.forEach(fundSet); UI.st.open = Object.fromEntries(add.map(n => [n, true])); save(); closeDlg(); renderSettle(); const f = $('#st-fund'); if (f) f.scrollIntoView({ block: 'start' }); };
  });
}

/* ---- 재원별 엑셀: 열 이름으로 맞추고, 틀리면 열마다 고른다 ---- */
const FI = { rows: [], heads: [], map: [], file: '', unit: 1, only: true };
const FI_SUM = /^(총|합|소|누)?계$|합계|소계|총계/;
function fundSrc(s) {
  s = hnorm(s).replace(/[()]/g, ''); const one = { 국: '국비', 균: '균특', 기: '기금', 특: '특교세', 도: '도비', 시: '시비', 군: '시비', 구: '시비' }[s]; if (one) return one;
  return ([[/균특|지특|광특|균형발전/, '균특'], [/기금/, '기금'], [/특별교부세|특교/, '특교세'], [/조정교부금|특별교부금/, '조정교부금'], [/지방채/, '지방채'], [/시[·ㆍ,/]?도비|도비|광역/, '도비'], [/국비|국고/, '국비'], [/시군구비|시비|군비|구비|자체재원|일반재원/, '시비'], [/^기타(재원)?$/, '기타']].find(x => x[0].test(s)) || [])[1] || '';
}
function fundMet(s) {
  s = hnorm(s); if (/잔액|잔여|차액|비율|[율률%]$|전년도|증감|반납|예정|배정|원인행위|번호|코드/.test(s)) return '-';   // 쓰지 않는 금액
  return /이월/.test(s) ? 'c' : /교부(받은)?(금)?액|교부누계|수령|수납/.test(s) ? 'r' : /집행|지출|지급|결산액|결의/.test(s) ? 'p' : /예산|교부결정|확정|내시|사업비/.test(s) ? 'b' : '';
}
const fundIsHead = c => c.filter(x => /세부사업|사업명|재원|예산|집행|지출|교부|이월/.test(x) || fundSrc(x)).length;
function looksLikeFund(rows) {
  const g = fundGrid(rows), src = g.heads.some(h => /재원/.test(h)), kinds = new Set(g.heads.map(fundSrc).filter(Boolean));
  return g.heads.some(h => /세부사업|사업명/.test(h)) && (src || kinds.size >= 2) && !g.heads.some(h => TX_RE.date.test(h));
}
function fundGrid(rows) {   // 머리글 줄(두 줄로 나뉜 것 포함)과 자료 줄을 가른다
  const by = {}; rows.forEach(r => (by[r.sheet] = by[r.sheet] || []).push(r));
  const best = Object.values(by).map(L => {
    const cand = [{ c: (L[0].header || []).map(hnorm), at: -1 }, ...L.slice(0, 8).map((r, i) => ({ c: r.nums.length ? [] : r.cells.map(hnorm), at: i }))].map(x => ({ ...x, s: fundIsHead(x.c) }));
    const top = cand.reduce((a, x) => x.s > a.s ? x : a), first = cand.find(x => x.s >= 2) || top; let at = first.at + 1, heads = first.c.slice();
    const bi = heads.findIndex(h => /세부사업|사업명/.test(h)), below = r => { const c = r.cells.map(hnorm); return !r.nums.length && !c.some(x => /^\d[\d,]*$/.test(x)) && (fundIsHead(c) >= 1 || (bi >= 0 && !c[bi] && c.some(x => FI_SUM.test(x)))); };
    while (L[at] && below(L[at])) {   // 둘째·셋째 머리글: 병합된 윗줄 이름을 오른쪽으로 이어 붙임
      let last = ''; const sub = L[at].cells.map(hnorm); heads = sub.map((s, i) => { if (heads[i]) last = heads[i]; return s ? (heads[i] || last) + s : heads[i] || ''; }); at++; }
    return { heads, rows: L.slice(at), s: top.s };
  });
  return best.reduce((a, x) => x.s > a.s ? x : a, { heads: [], rows: [], s: -1 });
}
function fundAuto() {
  const H = FI.heads, bi = H.findIndex(h => /세부사업|사업명|보조사업/.test(h) && !/코드|번호|정책|단위/.test(h)), si = H.findIndex(h => /^(예산|지출)?재원(구분|유형|종류)?(명|별|코드명)?$/.test(h));
  let near = '';   // 「집행액 | 국비 | 도비 | 시비」: 재원 이름만 있는 열은 바로 앞 금액 열의 뜻을 따른다
  const raw = H.map((h, i) => {
    if (i === bi) return 'biz'; if (i === si) return 'src';
    const s = fundSrc(h), own = fundMet(h), m = own || (s ? near : ''); if (!s && own) near = own;
    return m === '-' ? '' : si >= 0 ? m : s && !FI_SUM.test(h) ? s + ':' + m : '';
  });
  if (si < 0 && !raw.some(x => /:./.test(x))) { const d = /집행|지출|결산/.test(FI.file) ? 'p' : 'b'; raw.forEach((x, i) => { if (/:$/.test(x)) raw[i] = x + d; }); }
  const rank = h => [/예산현액|집행누계/, /집행/, /예산액|지출/, /지급/, /결의/].findIndex(re => re.test(h)), best = {};
  raw.forEach((x, i) => { if (!x || /:$/.test(x) || x === 'biz' || x === 'src') return; const r = rank(H[i]) < 0 ? 9 : rank(H[i]); if (!best[x] || r < best[x][1]) best[x] = [i, r]; });
  FI.map = raw.map((x, i) => x === 'biz' || x === 'src' ? x : best[x] && best[x][0] === i ? x : '');
}
function fundRead() {
  const bi = FI.map.indexOf('biz'), si = FI.map.indexOf('src'), ci = FI.heads.findIndex(h => /통계목|편성목/.test(h)), G = new Map(), out = {}; let last = ''; if (bi < 0) return out;
  const nm = new Map((S.biz ? [...S.biz.entries, ...(S.biz.carry || [])] : []).map(e => [normName(e.biz), e.biz]));
  for (const r of FI.rows) {
    let b = String(r.cells[bi] || '').trim(); if (b) last = b; else if (si >= 0 || ci >= 0) b = last; if (!b || FI_SUM.test(hnorm(b))) continue;
    let src = ''; if (si >= 0) { const s = String(r.cells[si] || '').trim(); if (!s || FI_SUM.test(hnorm(s))) continue; src = fundSrc(s) || '기타'; }
    const vals = []; FI.map.forEach((m, i) => { if (!m || m === 'biz' || m === 'src') return; const [s, k] = m.includes(':') ? m.split(':') : [src, m], a = parseAmt(r, i); if (s && a != null) vals.push([s, k, a * FI.unit]); });
    const code = ci >= 0 ? hnorm(r.cells[ci]) : ''; if (vals.length) { const k = nm.get(normName(b)) || b; if (!G.has(k)) G.set(k, []); G.get(k).push({ code: FI_SUM.test(code) ? '' : code, vals }); }
  }
  G.forEach((L, b) => { const by = new Map(); (L.some(x => x.code) ? L.filter(x => x.code) : L).forEach(x => { const o = by.get(x.code) || {}; by.set(x.code, o); x.vals.forEach(([s, k, a]) => { o[s] = o[s] || {}; o[s][k] = (o[s][k] || 0) + a; }); });   // 통계목별 줄이 있으면 소계 줄은 더하지 않는다
    const F = fundMerge([...by.values()]);
    Object.keys(F).forEach(s => { if (!Object.values(F[s]).some(Boolean)) delete F[s]; }); if (Object.keys(F).some(s => s !== '시비')) out[b] = F; });   // 시비만 있는 사업은 맞춰 볼 재원이 없다
  return out;
}
/* 통계목별 재원 → 사업 하나로. w = 통계목마다 그 통계목의 재원 비율로 나눈 (집행+이월): 비율이 다른 통계목이 섞여도 맞게 견준다 */
function fundMerge(list) {
  const F = {};
  list.forEach(o => { const ks = Object.keys(o), use = s => (o[s].p || 0) + (o[s].c || 0), B = sum(ks, s => o[s].b || 0), U = sum(ks, use);
    ks.forEach(s => { const r = F[s] = F[s] || {}; Object.keys(o[s]).forEach(k => { r[k] = (r[k] || 0) + o[s][k]; }); if (list.length > 1) r.w = (r.w || 0) + (B > 0 ? U * (o[s].b || 0) / B : use(s)); }); });
  return F;
}
const fundTouch = (b, m) => { Object.values(S.fund[b] || {}).forEach(r => { delete r.w; if (m === 'b') delete r.m; }); save(); };   // 손으로 고치면 통계목별 계산은 버린다(예산을 고치면 예산서의 편성목별 재원도)
/* 사업명 띄어쓰기가 조금 달라도 같은 사업으로: 이미 있는 이름 → 통계목별 조회의 이름 → 그대로 */
const fundKey = b => { const n = normName(b), k = Object.keys(S.fund || {}).find(x => normName(x) === n), e = stLedger(b)[0] || stLedger(b, true)[0]; return k || (e ? e.biz : b); };
function fundRekey() { Object.keys(S.fund || {}).forEach(b => { const e = stLedger(b)[0] || stLedger(b, true)[0]; if (e && e.biz !== b && !S.fund[e.biz]) { S.fund[e.biz] = S.fund[b]; delete S.fund[b]; } }); }
/* 합본예산서(세출예산사업명세서)의 재원 줄 → 재원별 예산. 손으로 적었거나 엑셀로 넣은 예산은 건드리지 않는다 */
const FUND_CH = { 국: '국비', 균: '균특', 기: '기금', 특: '특교세', 도: '도비', 조: '조정교부금', 채: '지방채' };
function fundFromBudget(doc) {
  const L = doc.funds || [], own = doc.own, nm = ch => ch === own ? '시비' : /[시군구]/.test(ch) ? '도비' : FUND_CH[ch] || '기타', M = {};
  L.forEach(x => { if (Object.keys(x.f).every(ch => ch === own)) return; const o = M[x.biz] = M[x.biz] || {}, at = ch => { const s = nm(ch); return o[s] = o[s] || { b: 0, m: {} }; };
    Object.entries(x.f).forEach(([ch, v]) => { at(ch).b += v; });
    Object.entries(x.by).forEach(([cd, y]) => { const f = Object.keys(y.f).length ? y.f : { [own]: y.a }; Object.entries(f).forEach(([ch, v]) => { const r = at(ch); r.m[cd] = (r.m[cd] || 0) + v; }); }); });   // 재원 줄이 없는 편성목은 자체 재원
  S.fund = S.fund || {}; UI.st.ord = null; let n = 0, keep = 0;
  Object.entries(M).forEach(([biz, F]) => { const k = fundKey(biz), o = S.fund[k] || {}; if (Object.values(o).some(r => r.b != null && !r.m)) { keep++; return; }
    Object.values(o).forEach(r => { delete r.b; delete r.m; delete r.w; }); Object.entries(F).forEach(([s, r]) => { o[s] = { ...o[s], ...r }; }); Object.keys(o).forEach(s => { if (!Object.keys(o[s]).length) delete o[s]; }); S.fund[k] = o; n++; });
  if (n) save(); const kept = keep ? `직접 넣은 ${keep}개는 그대로 두었습니다` : '';
  return n ? `국비·도비가 들어간 사업 ${n}개의 재원별 예산을 채웠습니다${kept ? ` (${kept})` : ''}` : kept ? `재원별 예산은 ${kept}` : '';   // 화면에 보일 안내 글
}
/* 그 사업의 지급을 건마다 부담비율대로 나눠 보여 준다 — e-호조는 재원을 지출 건마다 적으므로 한 건씩 견줄 수 있게 */
const fundTx = b => { const n = normName(b), y = String(S.biz.asOf).slice(0, 4); return (S.tx || []).filter(t => normName(t.biz) === n && t.d.slice(0, 4) === y); };
function fundTxDlg(b) {
  const F = S.fund[b], c = fundCalc(b), ks = c.ks.filter(k => F[k].b), big = ks.reduce((a, k) => F[k].b > F[a].b ? k : a, ks[0]), L = fundTx(b).slice().sort((x, y) => y.d < x.d ? -1 : 1), no = L.some(stNo);
  const cut = t => { const v = fundSplit(F, ks, t.code, stAmt(t)).map(Math.round); v[ks.indexOf(big)] += stAmt(t) - sum(v, x => x); return v; }, R = L.map(t => [t, cut(t)]);
  openDlg(`<h3>${esc(b)} <span class="muted" style="font-weight:400;font-size:13px">지급 건별 재원</span></h3><p class="sub" style="margin:0 0 8px">지급 한 건을 부담비율대로 나누면 얼마인지 계산한 값입니다. e-호조에서 그 건의 재원별 금액이 이와 다르면 재원을 잘못 고른 지출일 수 있습니다.</p>
    <div class="tbl-wrap" style="max-height:52vh"><table class="t txt stt"><thead><tr><th>지급일</th>${no ? '<th>지급번호</th>' : ''}<th>내용</th><th class="r">금액(원)</th>${ks.map(k => `<th class="r">${k}</th>`).join('')}</tr></thead><tbody>${R.map(([t, v]) => `<tr><td class="txd">${t.d}</td>${no ? `<td class="txd">${esc(stNo(t))}</td>` : ''}<td class="txm">${esc(t.memo)}<span class="hint">${esc(txCodeName(t))}</span></td><td class="num"><b>${won(stAmt(t))}</b></td>${v.map(x => `<td class="num">${won(x)}</td>`).join('')}</tr>`).join('')}</tbody>
    <tfoot><tr class="tot"><td>계</td>${no ? '<td></td>' : ''}<td></td><td class="num">${won(sum(L, stAmt))}</td>${ks.map((k, i) => `<td class="num">${won(sum(R, x => x[1][i]))}</td>`).join('')}</tr></tfoot></table></div>
    <div class="row" style="justify-content:flex-end;margin-top:12px"><button class="btn primary" data-sd="close">닫기</button></div>`, d => { d.classList.add('pfbox'); d.onclose = () => d.classList.remove('pfbox'); d.onclick = e => { if (e.target.closest('[data-sd]')) closeDlg(); }; });
}
function fundApply(map) {   // 새 파일에 있는 금액 종류(예산·집행 등)는 통째로 바꾸고, 없는 종류는 남겨 둔다
  S.fund = S.fund || {}; UI.st.ord = null;
  Object.entries(map).forEach(([b, F]) => { const o = S.fund[b] = S.fund[b] || {}, ms = new Set(['w', ...Object.values(F).flatMap(r => Object.keys(r))]); if (ms.has('b')) ms.add('m');
    Object.values(o).forEach(r => ms.forEach(m => delete r[m])); Object.entries(F).forEach(([s, r]) => { o[s] = { ...o[s], ...r }; }); Object.keys(o).forEach(s => { if (!Object.keys(o[s]).length) delete o[s]; }); });
  save();
}
/* 통계목별 조회 자체에 재원 열이 있던 경우 */
function fundFromLedger(list) {
  const m = {}; (list || []).forEach(x => { const s = fundSrc(x.src) || '기타', by = m[x.biz] = m[x.biz] || {}, o = by[x.code] = by[x.code] || {}, r = o[s] = o[s] || { b: 0, p: 0 }; r.b += x.budget || 0; r.p += x.paid || 0; });
  const out = {}; Object.entries(m).forEach(([b, by]) => { const F = fundMerge(Object.values(by)); if (Object.keys(F).some(s => s !== '시비')) out[b] = F; }); if (Object.keys(out).length) fundApply(out);
}
function openFundImport(rows, file) {
  const g = fundGrid(rows); Object.assign(FI, { rows: g.rows, heads: g.heads, file, unit: 1, only: true }); fundAuto();
  if (S.biz) { const M = fundRead(), L = Object.keys(M).filter(b => S.biz.entries.some(e => e.biz === b)), a = sum(L, b => sum(Object.values(M[b]), r => r.b || r.p || 0)), t = sum(S.biz.entries.filter(e => L.includes(e.biz)), e => e.budget || 0); if (a > 0 && t / a > 300) FI.unit = 1000; }   // 천원 단위로 만든 표
  drawFundImport();
}
/* 시 전체 사업이 담긴 표(누리집 재정공개 등)면 통계목별 조회에 있는 사업만 넣는다 */
function fundPicked() {
  const M = fundRead(), all = Object.keys(M), known = all.filter(b => stLedger(b).length || stLedger(b, true).length), some = known.length > 0 && known.length < all.length;
  return { M: some && FI.only ? Object.fromEntries(known.map(b => [b, M[b]])) : M, known: known.length, rest: all.length - known.length, some };
}
function drawFundImport() {
  const K = fundPicked(), M = K.M, bs = Object.keys(M), tot = k => sum(bs, b => sum(Object.values(M[b]), r => r[k] || 0));
  const opt = v => { const o = (x, n) => `<option value="${x}" ${v === x ? 'selected' : ''}>${n}</option>`, ms = Object.entries(FUND_M); return o('', '(안 씀)') + o('biz', '사업명') + o('src', '재원 이름') + `<optgroup label="재원 이름 열이 따로 있을 때">${ms.map(([m, n]) => o(m, n)).join('')}</optgroup>` + FUNDS.map(s => `<optgroup label="${s}">${ms.map(([m, n]) => o(s + ':' + m, `${s} ${n}`)).join('')}</optgroup>`).join(''); };
  const cols = FI.heads.map((h, i) => i).filter(i => FI.heads[i] || FI.rows.slice(0, 5).some(r => r.cells[i]));
  openDlg(`<div class="fiwrap"><h3>재원별 금액 불러오기 <span class="muted" style="font-weight:400;font-size:12px">${esc(FI.file)}</span></h3>
    <p class="sub" style="margin:0 0 8px">열 이름을 보고 자동으로 맞췄습니다. 다르게 읽힌 열은 아래에서 바꾸세요.</p>
    <div class="tbl-wrap fi-map"><table class="t"><thead><tr>${cols.map(i => `<th class="${FI.rows.slice(0, 5).some(r => r.nums.some(x => x[0] === i)) ? 'r' : ''}">${esc(FI.heads[i] || `열${i + 1}`)}</th>`).join('')}</tr></thead><tbody><tr>${cols.map(i => `<td><select class="fsel" data-fim="${i}">${opt(FI.map[i])}</select></td>`).join('')}</tr>${FI.rows.slice(0, 3).map(r => `<tr>${cols.map(i => { const v = r.nums.find(x => x[0] === i); return `<td class="${v ? 'num' : ''}">${v ? won(v[2]) : esc(r.cells[i] || '')}</td>`; }).join('')}</tr>`).join('')}</tbody></table></div>
    <div class="row" style="margin:10px 0 6px;gap:14px"><span><b>${bs.length}개</b> 사업</span><span>예산현액 <b>${won(tot('b'))}원</b></span><span>집행액 <b>${won(tot('p'))}원</b></span>${K.some ? `<label><input type="checkbox" data-fik ${FI.only ? 'checked' : ''}> 통계목별 조회에 있는 사업만 <span class="muted">(나머지 ${K.rest}개 ${FI.only ? '제외' : '포함'})</span></label>` : S.biz && bs.length && !K.known ? '<span class="neg">통계목별 조회와 이름이 같은 사업이 없습니다</span>' : ''}<span class="spacer"></span><label class="muted">엑셀 금액 단위 <select class="fsel" data-fiu><option value="1" ${FI.unit === 1 ? 'selected' : ''}>원</option><option value="1000" ${FI.unit === 1000 ? 'selected' : ''}>천원</option></select></label></div>
    <div class="tbl-wrap" style="max-height:26vh"><table class="t"><thead><tr><th>사업명</th><th>재원</th>${Object.values(FUND_M).map(n => `<th class="r">${n}</th>`).join('')}</tr></thead><tbody>${bs.slice(0, 6).flatMap(b => FUNDS.filter(s => M[b][s]).map((s, i) => `<tr><td>${i ? '' : esc(b)}</td><td>${s}</td>${Object.keys(FUND_M).map(m => `<td class="num">${M[b][s][m] == null ? '' : won(M[b][s][m])}</td>`).join('')}</tr>`)).join('') || '<tr><td colspan="6" class="empty">읽은 사업이 없습니다. 위에서 사업명 열과 재원 금액 열을 골라 주세요.</td></tr>'}</tbody></table></div>
    <div class="row" style="justify-content:flex-end;gap:8px;margin-top:12px"><button class="btn" data-fia="close">닫기</button><button class="btn primary" data-fia="apply" ${bs.length ? '' : 'disabled'}>${bs.length}개 사업 넣기</button></div></div>`, d => { d.classList.add('pfbox'); d.onclose = () => d.classList.remove('pfbox'); });
}
$('#dlg').addEventListener('change', e => { if (!$('.fiwrap')) return; const t = e.target; if (t.dataset.fim !== undefined) { const v = t.value; if (v) FI.map = FI.map.map(x => x === v ? '' : x); FI.map[+t.dataset.fim] = v; drawFundImport(); } else if (t.dataset.fiu !== undefined) { FI.unit = +t.value; drawFundImport(); } else if (t.dataset.fik !== undefined) { FI.only = t.checked; drawFundImport(); } });
$('#dlg').addEventListener('click', e => { const b = e.target.closest('[data-fia]'); if (!b) return; if (b.dataset.fia === 'apply') { const M = fundPicked().M; fundApply(M); closeDlg(); showTab('settle'); toast(`재원별 금액 ${Object.keys(M).length}개 사업을 넣었습니다`); } else closeDlg(); });

/* ---- 동작 ---- */
$('#p-settle').addEventListener('click', e => {
  const b = e.target.closest('[data-act]'); if (!b) return; const a = b.dataset.act, n = b.dataset.b;
  if (a === 'stpick') pickFiles('.xlsx,.xlsm,.xls,.pdf', 'settle');
  else if (a === 'fundpick') pickFiles('.pdf,.xlsx,.xlsm,.xls', 'fund');
  else if (a === 'fundall') { UI.st.all = true; $('#st-fl').innerHTML = stFundHTML(); }
  else if (a === 'fundtx') fundTxDlg(n);
  else if (a === 'fundchoose') fundChoose();
  else if (a === 'stprint') printSettle();
  else if (a === 'stkind') { UI.st.k = b.dataset.k; renderSettle(); }
  else if (a === 'sttx') stTxDlg(b.dataset.k, b.dataset.ids.split(' ').filter(Boolean));
  else if (a === 'stmine') { UI.st.mine = b.dataset.v === '1'; renderSettle(); }
  else if (a === 'stfix') { if (reconApply([b.dataset.id])) { renderSettle(); toast('e-호조 집행액으로 맞췄습니다'); } }
  else if (a === 'stfund') { UI.st.open = { [n]: true }; renderSettle(); const r = $$('#st-fund tr.clk').find(x => x.dataset.b === n); if (r) r.scrollIntoView({ block: 'center' }); }
  else if (a === 'fundopen') { UI.st.open[n] = !UI.st.open[n]; renderSettle(); }
  else if (a === 'funddel') { delete S.fund[n][b.dataset.s]; fundTouch(n, 'b'); renderSettle(); }
  else if (a === 'fundoff') { if (confirm(`‘${n}’의 재원 금액을 지웁니다. 계속할까요?`)) { delete S.fund[n]; save(); renderSettle(); } }
  else if (a === 'fundrest') { const c = fundCalc(n), m = b.dataset.m; S.fund[n].시비[m] = c.led[m] - (m === 'b' ? c.B : c.P); fundTouch(n, m); renderSettle(); }
});
$('#p-settle').addEventListener('input', e => { if (e.target.id !== 'st-q') return; UI.st.q = e.target.value; const R = settleView(); $('#st-list').innerHTML = stListHTML(R); $('#st-open').innerHTML = stOpenHTML(R); $('#st-fl').innerHTML = stFundHTML(); });   // 검색창은 그대로 두고 결과만 바꾼다(한글 입력이 끊기지 않게)
$('#p-settle').addEventListener('change', e => {
  const t = e.target; if (t.dataset.fa === 'add') { if (t.value) { S.fund[t.dataset.b][t.value] = {}; fundTouch(t.dataset.b, 'b'); renderSettle(); } return; }
  const m = t.dataset.f; if (!m) return; const v = parseNum(t.value);
  if (Number.isNaN(v)) toast('숫자나 계산식(예: 1,000,000+250,000)만 입력할 수 있습니다'); else { const r = S.fund[t.dataset.b][t.dataset.s]; if (v == null) delete r[m]; else r[m] = v; fundTouch(t.dataset.b, m); }
  setTimeout(() => { const n = document.activeElement && document.activeElement.dataset ? document.activeElement.dataset.nav : ''; if (n && !pendingFocus) pendingFocus = n; renderSettle(); }, 0);   // Tab 으로 옮긴 칸을 유지
});
$('#p-settle').addEventListener('keydown', e => {   // Enter: 같은 열의 아래 칸 → 다음 열
  const t = e.target; if (e.key !== 'Enter' || e.isComposing || !t.matches('.stf .cellin')) return;
  const L = Object.keys(FUND_M).flatMap(m => $$('input', t.closest('table')).filter(x => x.dataset.f === m)), nx = L[L.indexOf(t) + 1]; if (nx) pendingFocus = nx.dataset.nav;
  t.blur(); setTimeout(restoreFocus, 0);
});
$('#p-settle').addEventListener('focusin', e => { if (e.target.matches('.stf .cellin')) { const v = parseNum(e.target.value); e.target.value = v == null || isNaN(v) ? '' : String(v); e.target.select(); } });
