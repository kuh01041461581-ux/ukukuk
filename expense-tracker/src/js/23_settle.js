/* ===== 결산 점검: e-호조에서 받은 자료끼리 맞춰 보고 어긋난 곳을 찾는다 =====
   ① 통계목별 조회(S.biz)  ② 지급명령 목록(S.tx)  ③ 재원별 예산(S.fund — 합본예산서·엑셀·직접 입력). 재원 확인은 24_fundwalk.js */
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
/* 통계목 하나의 재원 비율: 예산서에 적힌 세목(5자리) → 편성목(3자리) → 예산서에 안 실린 나머지('*', 추경 예산서) → 사업 전체 순으로 찾는다 */
function fundW(F, ks, code) {
  const c = String(code); return [c.slice(0, 5), c.slice(0, 3), '*'].map(n => ks.map(k => (F[k].m || {})[n] || 0)).find(L => L.some(x => x > 0)) || ks.map(k => F[k].b || 0);
}
/* v원을 비율 q 대로 원 단위로 나눈다. 반올림하고 남는 끝수는 가장 큰 재원에 넣어 합계가 늘 v 가 되게 한다 */
function fundCut(q, v) { const Q = sum(q, x => x), r = q.map(x => Q > 0 ? Math.round(v * x / Q) : 0); if (Q > 0) r[q.indexOf(Math.max(...q))] += v - sum(r, x => x); return r; }
/* 통계목별 조회 한 줄의 집행액을 재원으로 나눈다. 산출내역마다 재원이 다른 통계목이면 지급마다 따져서 더한다 */
function fundLine(biz, F, ks, e) {
  const q = fundW(F, ks, e.code), v = e.paid || 0; if (e.kind || !fundIts(biz, e.code)) return fundCut(q, v);
  const L = fundTx(biz).filter(t => t.code === e.code && t.d <= S.biz.asOf), A = sum(L, stAmt), w = ks.map(() => 0); if (!(A > 0)) return fundCut(q, v);
  L.forEach(t => fundTxCut(biz, F, ks, t).forEach((x, i) => { w[i] += x; })); return A > v ? fundCut(w.map(x => Math.max(0, x)), v) : fundCut(q, v - A).map((x, i) => x + w[i]);
}
/* 한 사업의 재원별 계산. 재원마다 b 예산현액, r 교부받은 금액, p 집행액, c 이월, 그리고
   w = 통계목별 재원표에서 온 「비율대로 나눈 집행+이월」, m = 예산서의 편성목·세목별 재원 예산 {'401': 원, '40101': 원, '*': 안 실린 나머지} */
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
  if (c.led) c.codes = c.led.L.map(e => ({ e, v: fundLine(biz, F, ks, e), multi: !!fundIts(biz, e.code) || fundW(F, ks, e.code).filter(x => x > 0).length > 1 }));   // 통계목마다 그 통계목의 재원 비율로
  if (!byW && c.led && (c.doc || !c.hasP)) c.codes.forEach(x => x.v.forEach((y, i) => { W[i] += y; }));
  const T = sum(W, x => x), even = k => use * v(k, 'b') / c.B, by = ok && T > 0 ? ks.map((k, i) => W[i] * use / T) : null;
  c.byCode = !!by && ks.some((k, i) => Math.abs(by[i] - even(k)) >= 3 * (c.led ? c.led.L.length : 1));   // 통계목마다 비율이 달라 사업 전체 비율과 다른 경우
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
  const c = c0 || fundCalc(biz), out = [], w = { k: 'fund', biz, code: '', name: '', tag: '' }, o = (S.fundOk || {})[biz] || {}, keep = o.keep && c.rows.every(r => (r.p || 0) === (o.keep[r.k] || 0));
  if ((o.fix || []).length) out.push({ ...w, sub: 'fix', v: sum(o.fix, x => Math.abs(x.amt)), t: `재원을 고칠 지출 ${cnt(o.fix.length)}`, d: '', fix: o.fix.map(x => ({ ...x, r: fundWhat(c.ks, fundTxCut(biz, S.fund[biz], c.ks, x)) })) });
  const neg = c.hasB ? c.rows.filter(r => r.left < 0).map(r => ({ k: r.k, v: -r.left })) : [], short = c.hasB ? c.P + c.C - c.B : 0, off = short <= 0 && c.move >= ST_MIN && !keep;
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
  if (c.led) [['b', c.hasB, c.B], ['p', c.hasP, c.P]].forEach(([m, has, x]) => { const d = x - c.led[m]; if (has && d && !(m === 'b' && c.doc)) out.push({ ...w, sub: 'sum', what: FUND_M[m], v: Math.abs(d), t: `재원별 ${FUND_M[m]} 합계가 통계목별 조회보다 ${won(Math.abs(d))}원 ${d > 0 ? '많습니다' : '적습니다'}`, d: `재원별 합계 ${won(x)}원 · 통계목별 조회 ${won(c.led[m])}원. ${m === 'p' && d < 0 ? '집행액을 적은 뒤에 지출이 더 있었으면 새 금액으로 고치고, 아니면 빠진 재원이 있는지 확인하세요.' : `${c.rows.some(r => r.x) && m === 'b' ? '엑셀을 받은 뒤에 추경·변경이 있었으면 새 엑셀을 넣고, 아니면 ' : ''}빠졌거나 두 번 들어간 재원이 있는지 확인하세요.`}` }); });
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

/* ---- 화면 ---- */
const stDay = d => `${+d.slice(5, 7)}/${+d.slice(8, 10)}`;
const stNo = t => (t.no || '').split('/').pop();
const stRowsText = x => !x.rows || !x.rows.length ? '' : (x.how === 'sum' ? `합하면 이 금액이 되는 지급 ${x.rows.length}건: ` : '금액이 같은 지급: ') + x.rows.map(t => `${stDay(t.d)} ${esc(t.memo || t.vendor || '(내용 없음)')} ${won(stAmt(t))}원${stNo(t) ? ` (지급번호 ${esc(stNo(t))})` : ''}`).join(x.how === 'sum' ? ' + ' : ' / ') + (x.n > x.rows.length ? ` 외 ${x.n - x.rows.length}건` : '');
const stName = x => `${esc(x.biz)}${x.name || x.tag ? `<span class="hint">${esc(x.name)}${x.code ? ' ' + esc(x.code) : ''}${x.tag ? ` · <b>${esc(x.tag)}</b>` : ''}</span>` : ''}`;
function stFind(L) { const q = String(UI.st.q || '').split(/\s+/).map(normQ).filter(Boolean); return L.filter(x => { const h = normQ([x.biz, x.name, x.code, x.tag, x.t, x.v, ...(x.rows || []).map(t => t.memo + ' ' + stNo(t)), ...(x.fix || []).map(t => t.memo + ' ' + t.amt)].join(' ')); return q.every(s => h.includes(s)); }); }
function stBtn(x) {
  if (x.sub === 'fix') return `<button class="btn sm" data-act="fundgo" data-b="${esc(x.biz)}">재원 확인</button>`;
  if (x.k === 'fund') return `<button class="btn sm" data-act="stfund" data-b="${esc(x.biz)}">재원표</button>`;
  if (x.k === 'input' && x.id) return `<button class="btn sm" data-act="stfix" data-id="${x.id}">e-호조 값으로</button>`;
  const k = stKey(x.biz, x.code), r = ST_TX.get(k);
  return r ? `<button class="btn sm" data-act="sttx" data-k="${esc(k)}" data-ids="${(x.rows || []).map(t => t.id).join(' ')}">지급 ${cnt(r.rows.length)}</button>` : '';
}
/* 재원을 고칠 지출: 건마다 맞는 금액 */
const stFixText = (x, br) => (x.fix || []).map(t => `${t.d ? stDay(t.d) + ' ' : ''}${esc(t.memo)}${t.d ? '' : ` (${esc(t.name)})`} ${won(t.amt)}원 → <b>${t.r}</b>`).join(br);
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
  const body = L.map(x => `<tr><td><span class="st-k ${x.k}">${ST_KIND[x.k]}</span></td><td class="st-b">${stName(x)}</td><td class="st-t"><b>${esc(x.t)}</b>${x.d ? `<div>${esc(x.d)}</div>` : ''}${x.rows && x.rows.length ? `<div class="st-r">${stRowsText(x)}</div>` : ''}${x.fix ? `<div class="st-r">${stFixText(x, '<br>')}</div>` : ''}</td><td class="num st-v">${won(x.v)}</td><td class="st-a noprint">${stBtn(x)}</td></tr>`).join('');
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
  const no = Object.keys(S.fund || {}).filter(stIsMine()).length - fundNames().length, V = fundView();
  if (!V.all.length) return `<div class="empty"><b>합본예산서 PDF</b>를 넣으면 국비·도비가 들어간 사업의 부담비율을 읽어, <b>재원별 합계</b>를 만들고 <b>e-호조에서 열어 볼 사업만</b> 추려 줍니다.<br>예산서가 없으면 시 누리집의 <b>세출현황 엑셀</b>(세부사업마다 국비·도비·시군구비 열이 있는 표)도 됩니다.<div class="row" style="justify-content:center;margin-top:12px"><button class="btn primary" data-act="fundpick">합본예산서 PDF · 재원별 엑셀 넣기</button><button class="btn" data-act="fundchoose">사업 골라서 직접 적기</button></div>${no ? `<p style="margin:10px 0 0">예산서에는 있지만 통계목별 조회에 같은 이름이 없는 사업이 ${no}개 있습니다.</p>` : ''}</div>`;
  const chip = (k, t, n) => `<button class="txchip ${V.k === k ? 'on' : ''}" data-act="fundtab" data-k="${k}" aria-pressed="${V.k === k}">${t} <b>${n}</b></button>`, own = S.fundDoc ? fundTotals().filter(x => x.ks && !x.st).length : 0;
  const cars = fundTotals().filter(x => x.car && x.p > 0), notes = [own ? `국비·도비가 없는 사업 ${own}개는 볼 필요가 없어 목록에 넣지 않았습니다.` : '', cars.length ? `이월예산으로 쓴 사업 ${cars.length}개(${won(sum(cars, x => x.p))}원)는 지난해 예산의 재원이라 여기서 계산하지 못합니다. e-호조에서 따로 확인하세요: ${cars.slice(0, 5).map(x => esc(x.biz)).join(', ')}${cars.length > 5 ? ' 등' : ''}` : '', no ? `예산서에는 있지만 통계목별 조회에 같은 이름이 없는 사업 ${no}개는 뺐습니다.` : ''].filter(Boolean);
  return `<div class="txchips" style="margin-top:0">${Object.entries(FUND_TAB).map(([k, t]) => V.n[k] || V.k === k ? chip(k, t, V.n[k] || 0) : '').join('')}${chip('', '전체', V.total)}</div>
    <div class="tbl-wrap"><table class="t stt"><thead><tr><th style="width:27%">사업명</th><th>부담비율(예산 기준)</th><th class="r" style="width:120px">집행액(원)</th><th style="width:29%">맞는 재원별 집행액</th><th style="width:170px">상태</th></tr></thead><tbody>${V.show.map(fundRow).join('') || `<tr><td colspan="5" class="empty">${V.k === 'go' ? '✓ 열어 볼 사업이 없습니다' : '조건에 맞는 사업이 없습니다'}</td></tr>`}</tbody></table></div>
    ${V.hit.length > V.show.length ? `<div class="row" style="justify-content:center;margin-top:10px"><button class="btn sm" data-act="fundall">나머지 ${V.hit.length - V.show.length}개 사업 보기</button></div>` : ''}${notes.map(t => `<p class="sub" style="margin:8px 0 0">${t}</p>`).join('')}`;
}
function fundRow(x) {
  const { b, c, I, i, st } = x;
  if (!c) return `<tr><td class="st-b">${esc(b)}</td><td class="muted">-</td><td class="num">${won(x.p)}</td><td class="muted">${st.t}</td><td class="fd-s"><button class="btn sm" data-act="fundown" data-b="${esc(b)}">시비만 있음</button> <button class="btn sm" data-act="fundnew" data-b="${esc(b)}">재원 적기</button></td></tr>`;
  const on = !!UI.st.open[b], can = c.hasB && c.led && c.led.p, P = c.hasP ? c.P : c.led ? c.led.p : null, txt = { todo: '', new: `<b>${esc(st.t)}</b>`, fix: `<b class="neg">${esc(st.t)}</b>${st.n ? ` <span class="muted">+${st.n}</span>` : ''}`, done: `<b class="st-ok">✓ ${esc(st.t)}</b>`, skip: `<span class="muted">${esc(st.t)}</span>`, none: `<span class="muted">${esc(st.t)}</span>` }[st.s];
  const want = c.rows.some(r => r.want) ? c.rows.filter(r => r.want).map(r => `<span class="nw">${r.k} ${won(r.want - (r.c || 0))}</span>`).join(' · ') : '';
  return `<tr class="clk" data-act="fundopen" data-b="${esc(b)}" id="fd-${i}"><td class="st-b"><span class="car">${on ? '▾' : '▸'}</span> ${esc(b)}</td><td class="fd-q">${fundRate(b, c) || '<span class="muted">-</span>'}</td><td class="num">${P == null ? '' : won(P)}</td><td>${want}</td><td class="fd-s">${txt ? `<div>${txt}</div>` : ''}${can ? `<button class="btn sm" data-act="fundgo" data-b="${esc(b)}">${st.s === 'todo' || st.s === 'new' ? '확인' : '건별로 보기'}</button>` : ''}</td></tr>${on ? `<tr class="stfd"><td colspan="5">${fundDetail(b, i, c, I)}</td></tr>` : ''}`;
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
    ${c.est && c.led.p ? '<div class="st-i muted">‘집행액’ 칸은 실제 재원별 집행액을 따로 알 때만 적으세요(비율과 다르게 쓴 사업, 보조금 정산서가 있는 사업 등). 적으면 비율과 얼마나 다른지, 어느 지급 때문인지 찾아 줍니다.</div>' : ''}
    ${c.doc ? `<div class="st-i muted">재원별 예산은 합본예산서에서 가져왔습니다.${c.led && c.B !== c.led.b ? ` 통계목별 조회의 예산현액보다 ${won(Math.abs(c.B - c.led.b))}원 ${c.B > c.led.b ? '많습니다' : '적습니다'}(추경·이월 등). 그사이 재원이 바뀐 사업이면 예산현액을 고쳐 주세요.` : ''}</div>` : ''}
    ${fundRough(c) ? `<div class="st-i muted">${FUND_ROUGH}</div>` : ''}
    <div class="row" style="gap:8px;margin-top:8px"><select class="fsel" data-fa="add" data-b="${esc(b)}"><option value="">＋ 재원 추가</option>${FUNDS.filter(k => !c.ks.includes(k)).map(k => `<option>${k}</option>`).join('')}</select>${c.hasB && c.B > 0 && c.led && c.led.p ? `<button class="btn sm" data-act="fundgo" data-b="${esc(b)}">지급 건별로 보기</button>` : ''}${I.some(x => x.sub === 'ratio' && x.moves) && (!c.led || c.P === c.led.p) ? `<button class="btn sm" data-act="fundkeep" data-b="${esc(b)}">비율과 달라도 이 금액이 맞음</button>` : ''}<span class="spacer"></span><button class="btn sm danger" data-act="fundoff" data-b="${esc(b)}">이 사업 빼기</button></div>`;
}
function stSrcHTML() {
  const B = S.biz, tx = (S.tx || []).filter(t => t.d.slice(0, 4) === String(B.asOf).slice(0, 4)), ds = tx.map(t => t.d).sort(), nf = fundNames().length;
  const cell = (ok, n, t, btn) => `<div class="st-s"><div class="st-sn"><span class="${ok ? 'st-ok' : 'muted'}">${ok ? '✓' : '–'}</span> ${n}</div><div class="st-st">${t}</div><div class="row" style="gap:6px">${btn}</div></div>`;
  return cell(true, '통계목별 조회', `${esc(B.asOf)} 기준 · ${B.entries.length}줄${B.carry ? (B.carry.length ? ` · 이월 ${B.carry.length}줄` : '') : '<br>다시 넣으면 이월예산도 점검합니다'}`, '<button class="btn sm" data-act="stpick">새 파일 넣기</button>')
    + cell(tx.length, '지급명령 목록', tx.length ? `${stDay(ds[0])} ~ ${stDay(ds[ds.length - 1])} · ${cnt(tx.length)}` : '넣으면 조회 금액과 건별로 맞춰 봅니다', `<button class="btn sm" data-act="stpick">${tx.length ? '새 파일 넣기' : '파일 넣기'}</button>`)
    + cell(nf, '재원별 예산', nf ? `국비·도비가 든 사업 ${nf}개${S.fundDoc && S.fundDoc.files.length ? `<br>${esc(S.fundDoc.files[S.fundDoc.files.length - 1])}${S.fundDoc.files.length > 1 ? ` 외 ${S.fundDoc.files.length - 1}개` : ''}` : ''}` : '합본예산서 PDF를 넣으면 채워집니다', `<button class="btn sm" data-act="fundpick">파일 넣기</button><button class="btn sm" data-act="fundchoose">사업 고르기</button>`);
}
function renderSettle() {
  const P = $('#p-settle'), snap = scrollSnap(P);
  if (!S.biz) { P.innerHTML = `<div class="card" style="text-align:center;padding:36px 20px"><h2 style="font-size:18px">결산 점검</h2><p class="sub">e-호조 <b>통계목별 조회</b> 엑셀을 넣으면 예산 초과, 단계별 금액이 뒤바뀐 곳, 마감 전에 정리할 돈을 찾아 드립니다.<br><b>지급명령 목록</b> 엑셀과 <b>합본예산서</b> PDF(재원별 예산)까지 넣으면 서로 맞춰 보고 어긋난 곳을 짚어 줍니다.</p><div class="row" style="justify-content:center;margin-top:14px"><button class="btn primary" data-act="stpick">통계목별 조회 엑셀 넣기</button></div><p class="muted" style="margin-top:12px">받는 방법은 [사용법] 탭의 캡처를 참고하세요.</p></div>`; return; }
  const R = settleView(), n = R.bad.length, om = sum(R.open, x => x.v), FL = fundList(), at = g => FL.filter(x => x.g === g).length, go = at('go'), need = go + at('fix') + at('ok');
  P.innerHTML = `<div class="row noprint" style="gap:10px;margin-top:12px"><input type="search" id="st-q" class="txq" placeholder="사업명 · 통계목 · 금액으로 찾기" value="${esc(UI.st.q)}">${(S.mine || []).length ? `<div class="pills" role="group" aria-label="볼 사업">${[[0, '전체 사업'], [1, '내 사업만']].map(([v, t]) => `<button class="pill sm" aria-pressed="${stMineOn() === !!v}" data-act="stmine" data-v="${v}">${t}</button>`).join('')}</div>` : ''}<span class="spacer"></span><button class="btn sm" data-act="stprint">점검표 인쇄</button></div>
    <div class="card st-top"><div class="st-sum"><div class="st-n ${n ? 'neg' : 'st-ok'}">${n ? `어긋난 곳 ${n}곳` : '어긋난 곳 없음'}</div><div class="sub">마감 전에 정리할 돈 <b>${won(om)}원</b> (${R.open.length}곳)</div>${FL.some(x => x.c) ? `<div class="row st-go"><button class="txgo" data-act="fundjump" data-to="st-sumf">사업별 국비·도비·시비 ↓</button>${go ? `<button class="txgo" data-act="fundjump" data-to="st-fund">e-호조에서 열어 볼 사업 ${go}개 ↓</button>` : ''}</div>` : ''}</div>${stSrcHTML()}</div>
    <div class="card"><h2>어긋난 곳</h2>${R.cut ? `<p class="sub" style="margin:0 0 10px">${stCutText(R)}</p>` : ''}<div id="st-list">${stListHTML(R)}</div></div>
    ${FL.some(x => x.c) ? `<div class="card" id="st-sumf"><div class="txhead"><h2 style="font-size:15px">국비·도비·시비 집행현황</h2><button class="btn sm noprint" data-act="fundcopy">사업별 재원표 복사(엑셀용)</button></div><p class="sub" style="margin:4px 0 10px">통계목별 조회 금액을 예산의 부담비율로 나눈 <b>계산값</b>입니다. ‘확인함’은 e-호조에 적힌 재원과 맞춰 본 사업입니다${need ? ` (재원이 섞인 사업 ${need}개 중 <b>${at('ok')}개</b>)` : ''}.</p><div id="st-fb">${fundNowHTML()}</div></div>` : ''}
    <div class="card" id="st-fund"><div class="txhead"><h2 style="font-size:15px">${go ? `e-호조에서 열어 볼 사업 ${go}개` : '재원 확인'}</h2>${FL.some(x => x.c) ? `<div class="row noprint" style="gap:6px"><button class="btn sm" data-act="fundprint">확인표 인쇄</button>${go ? '<button class="btn sm primary" data-act="fundstart">하나씩 확인 시작</button>' : ''}</div>` : ''}</div>${FL.some(x => x.c) ? '<p class="sub" style="margin:4px 0 10px">「지출재원변경」은 사업을 하나씩 열어야 하므로, 재원이 둘 이상 섞인 지출이 있는 사업만 추렸습니다. 한 번 확인하면 그 뒤에 지출이 늘었을 때만 다시 나옵니다.</p>' : ''}<div id="st-fl">${stFundHTML()}</div></div>
    <div class="card"><div class="txhead"><h2 style="font-size:15px">마감 전에 정리할 돈</h2><span class="muted">지출 마감은 12월 31일, 예외로 인정되는 건만 다음 해 1월 20일까지 (지방회계법 제7조)</span></div><div id="st-open" style="margin-top:10px">${stOpenHTML(R)}</div></div>`;
  scrollRestore(P, snap); restoreFocus();
}
function printSettle() {
  const R = settleView(); if (!R) return; const all = fundList().filter(x => x.c), TL = all.length ? fundTotals() : [], tot = fundSumRows(TL), F = TL.filter(x => x.st && x.p), skip = all.length - F.length;
  const nm = x => `<b>${esc(x.biz)}</b>${x.name || x.tag ? `<div class="pa-m">${esc([x.name, x.code, x.tag].filter(Boolean).join(' · '))}</div>` : ''}`;
  const h2 = t => `<h2 style="font-size:13px;margin:12px 0 4px">${t}</h2>`, z = v => v == null ? '' : won(v), C = new Map(F.map(x => [x, fundCalc(x.biz)])), any = k => [...C.values()].some(c => c[k]);
  const xs = [any('hasR') && ['교부받은 금액', r => z(r.r), c => c.hasR ? won(c.R) : ''], any('hasC') && ['다음연도 이월', r => z(r.c), c => c.hasC ? won(c.C) : ''], any('hasP') && ['직접 적은 집행액', r => z(r.p), c => c.hasP ? won(c.P) : ''], any('hasP') && ['비율과 차이', (r, c) => c.can ? won(r.gap) : '', () => '']].filter(Boolean);   // 적은 사업이 있을 때만 나오는 열
  printHTML(`${paHead('결산 점검표', `통계목별 조회 ${S.biz.asOf}`)}${h2(`1. 어긋난 곳 (${R.bad.length}곳)`)}${R.cut ? `<div class="pa-f" style="margin:0 0 4px">${stCutText(R)}</div>` : ''}<table class="pa-t"><thead><tr><th style="width:9%">구분</th><th class="l" style="width:25%">사업명 · 통계목</th><th class="l">무엇이 다른가</th><th style="width:11%">차이(원)</th><th style="width:6%">확인</th></tr></thead><tbody>${R.bad.map(x => `<tr><td>${ST_KIND[x.k]}</td><td class="l">${nm(x)}</td><td class="l">${esc(x.t)}${x.d ? `<div class="pa-m">${esc(x.d)}</div>` : ''}${x.rows && x.rows.length ? `<div class="pa-m">${stRowsText(x)}</div>` : ''}${x.fix ? `<div class="pa-m">${stFixText(x, '<br>')}</div>` : ''}</td><td class="r"><b>${won(x.v)}</b></td><td class="pa-chk">□</td></tr>`).join('') || '<tr><td colspan="5">어긋난 곳이 없습니다</td></tr>'}</tbody></table>
    ${all.length ? h2('2. 재원별 합계') + `<table class="pa-t"><thead><tr><th class="l" style="width:34%">재원</th><th>예산현액</th><th>집행액</th><th>집행잔액</th><th>집행률</th></tr></thead><tbody>${[...tot, { k: '합계', b: sum(TL, x => x.b), p: sum(TL, x => x.p), all: true }].map(r => `<tr class="${r.all ? 'pa-tot' : ''}"><td class="l">${esc(r.k)}</td><td class="r">${won(r.b)}</td><td class="r">${won(r.p)}</td><td class="r">${won(r.b - r.p)}</td><td class="r">${r.b ? pct1(r.p / r.b * 100) : ''}</td></tr>`).join('')}</tbody></table>` + h2('3. 사업별 재원') + `<table class="pa-t"><thead><tr><th class="l" style="width:28%">사업명</th><th>재원</th><th>예산현액</th><th>집행액</th><th>집행잔액</th>${xs.map(x => `<th>${x[0]}</th>`).join('')}<th style="width:15%">e-호조 확인</th></tr></thead><tbody>${F.map(x => { const c = C.get(x); return x.ks.map((k, i) => `<tr>${i ? '' : `<td class="l" rowspan="${x.ks.length + 1}"><b>${esc(x.biz)}</b></td>`}<td>${k}</td><td class="r">${won(x.B[i])}</td><td class="r">${won(x.P[i])}</td><td class="r">${won(x.B[i] - x.P[i])}</td>${xs.map(y => `<td class="r">${y[1](c.rows[i], c)}</td>`).join('')}${i ? '' : `<td rowspan="${x.ks.length + 1}">${{ done: '✓ ', fix: '', new: '' }[x.st.s] || ''}${x.st.s === 'todo' ? '□' : esc(x.st.t)}</td>`}</tr>`).join('') + `<tr class="pa-tot"><td>계</td><td class="r">${won(x.b)}</td><td class="r">${won(x.p)}</td><td class="r">${won(x.b - x.p)}</td>${xs.map(y => `<td class="r">${y[2](c)}</td>`).join('')}</tr>`; }).join('')}</tbody></table>` : ''}
    ${h2(`${all.length ? 4 : 2}. 마감 전에 정리할 돈 (${R.open.length}곳 · ${won(sum(R.open, x => x.v))}원)`)}<table class="pa-t"><thead><tr><th class="l" style="width:32%">사업명 · 통계목</th><th class="l">남아 있는 이유</th><th style="width:13%">금액(원)</th><th style="width:6%">확인</th></tr></thead><tbody>${R.open.map(x => `<tr><td class="l">${nm(x)}</td><td class="l">${x.parts.map(p => `${p.n} ${won(p.v)}원`).join(' · ')}</td><td class="r"><b>${won(x.v)}</b></td><td class="pa-chk">□</td></tr>`).join('') || '<tr><td colspan="4">정리할 돈이 없습니다</td></tr>'}</tbody></table>
    <div class="pa-f">금액 단위: 원${all.length ? ' · 재원별 예산현액과 집행액은 통계목별 조회 금액을 예산서의 부담비율로 나눈 값입니다' : ''}${skip ? ` · 아직 집행이 없거나 재원별 예산이 없는 사업 ${skip}개는 뺐습니다` : ''}</div>`, true);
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
      off.forEach(n => fundDrop(n)); const add = [...sel].filter(n => !had.includes(n)); add.forEach(fundSet); UI.st.open = Object.fromEntries(add.map(n => [n, true])); save(); closeDlg(); renderSettle(); const f = $('#st-fund'); if (f) f.scrollIntoView({ block: 'start' }); };
  });
}

/* ---- 재원별 엑셀: 열 이름으로 맞추고, 틀리면 열마다 고른다 ---- */
const FI = { rows: [], heads: [], map: [], file: '', unit: 1, only: true, same: undefined, tot: new Map() };   // tot: 사업마다 재원별 예산현액을 더한 값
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
  const bi = FI.map.indexOf('biz'), si = FI.map.indexOf('src'), ci = FI.heads.findIndex(h => /통계목|편성목/.test(h)), G = new Map(), out = {}; let last = ''; FI.tot = new Map(); if (bi < 0) return out;
  const nm = new Map((S.biz ? [...S.biz.entries, ...(S.biz.carry || [])] : []).map(e => [normName(e.biz), e.biz]));
  for (const r of FI.rows) {
    let b = String(r.cells[bi] || '').trim(); if (b) last = b; else if (si >= 0 || ci >= 0) b = last; if (!b || FI_SUM.test(hnorm(b))) continue;
    let src = ''; if (si >= 0) { const s = String(r.cells[si] || '').trim(); if (!s || FI_SUM.test(hnorm(s))) continue; src = fundSrc(s) || '기타'; }
    const vals = []; FI.map.forEach((m, i) => { if (!m || m === 'biz' || m === 'src') return; const [s, k] = m.includes(':') ? m.split(':') : [src, m], a = parseAmt(r, i); if (s && a != null) vals.push([s, k, a * FI.unit]); });
    const code = ci >= 0 ? hnorm(r.cells[ci]) : ''; if (vals.length) { const k = nm.get(normName(b)) || b; if (!G.has(k)) G.set(k, []); G.get(k).push({ code: FI_SUM.test(code) ? '' : code, vals }); }
  }
  G.forEach((L, b) => { const by = new Map(); (L.some(x => x.code) ? L.filter(x => x.code) : L).forEach(x => { const o = by.get(x.code) || {}; by.set(x.code, o); x.vals.forEach(([s, k, a]) => { o[s] = o[s] || {}; o[s][k] = (o[s][k] || 0) + a; }); });   // 통계목별 줄이 있으면 소계 줄은 더하지 않는다
    const F = fundMerge([...by.values()]); FI.tot.set(b, sum(Object.values(F), r => r.b || 0));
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
const fundTouch = (b, m) => { Object.values(S.fund[b] || {}).forEach(r => { delete r.w; if (m === 'b') { delete r.m; delete r.x; } }); if (m === 'b') fundDrop(b, ['fundIt']); save(); };   // 손으로 고치면 통계목별 계산은 버린다(예산을 고치면 예산서의 편성목별 재원도)
/* 사업명 띄어쓰기가 조금 달라도 같은 사업으로: 이미 있는 이름 → 통계목별 조회의 이름 → 그대로 */
const fundKey = b => { const n = normName(b), k = Object.keys(S.fund || {}).find(x => normName(x) === n), e = stLedger(b)[0] || stLedger(b, true)[0]; return k || (e ? e.biz : b); };
function fundRekey() { Object.keys(S.fund || {}).forEach(b => { const e = stLedger(b)[0] || stLedger(b, true)[0]; if (e && e.biz !== b && !S.fund[e.biz]) ['fund', 'fundIt', 'fundOk'].forEach(k => { if (S[k] && S[k][b]) { S[k][e.biz] = S[k][b]; delete S[k][b]; } }); }); }
/* 합본예산서(세출예산사업명세서)의 재원 줄 → 재원별 예산. 손으로 적었거나 엑셀로 넣은 예산은 건드리지 않는다 */
const FUND_CH = { 국: '국비', 균: '균특', 기: '기금', 특: '특교세', 도: '도비', 조: '조정교부금', 채: '지방채' };
function fundFromBudget(doc) {
  const own = doc.own, nm = ch => ch === own ? '시비' : /[시군구]/.test(ch) ? '도비' : FUND_CH[ch] || '기타', M = {}, none = () => ({ F: {}, it: {} });
  const read = x => { const z = none(), at = ch => z.F[nm(ch)] = z.F[nm(ch)] || { b: 0, m: {} }, put = (cd, f) => Object.entries(f).forEach(([ch, v]) => { const r = at(ch); r.m[cd] = (r.m[cd] || 0) + v; });
    Object.entries(x.f).forEach(([ch, v]) => { at(ch).b += v; });
    Object.entries(x.by).forEach(([cd, y]) => put(cd, Object.keys(y.f).length ? y.f : { [own]: y.a }));   // 재원 줄이 없는 편성목은 자체 재원
    Object.entries(fundLeaf(x, own)).forEach(([cd, s]) => { put(cd, s.f); const m = fundMix(s, nm); if (m) z.it[cd] = m; }); return fundJoin(x.prev ? read(x.prev) : none(), z); };
  (doc.funds || []).forEach(x => { if (Object.keys(x.f).every(ch => ch === own)) return; const z = read(x), o = M[x.biz]; if (!o) { M[x.biz] = z; return; }   // 단위사업만 다르고 이름이 같은 사업은 더한다
    Object.entries(z.F).forEach(([s, r]) => { const t = o.F[s] = o.F[s] || { b: 0, m: {} }; t.b += r.b; Object.entries(r.m).forEach(([c, v]) => { t.m[c] = (t.m[c] || 0) + v; }); }); Object.assign(o.it, z.it); });
  S.fund = S.fund || {}; S.fundIt = S.fundIt || {}; UI.st.fk = undefined; let n = 0, keep = 0; const L = Object.entries(M), rk = doc.rk || 0;
  if ((doc.funds || []).length) fundSeen(doc.file, doc.entries.map(e => e.biz));   // 재원이 적힌 예산서에 있는데 S.fund 에 없는 사업은 자체 재원만 든 사업
  L.forEach(([biz, z]) => { const k = fundKey(biz), o = S.fund[k] || {}, q = normName(k), R = S.fundDoc.rk, r0 = R[q] || 0; if (Object.values(o).some(r => r.b != null && !r.m) && !fundAgree(k, z.F, o)) { keep++; return; }
    const w = { F: Object.fromEntries(Object.entries(o).filter(([, r]) => r.m).map(([s, r]) => [s, { b: r.b || 0, m: { ...r.m } }])), it: S.fundIt[k] || {} }, on = Object.keys(w.F).length > 0;
    const j = !on ? z : r0 > rk ? fundJoin(z, w) : fundJoin(w, z); R[q] = on ? Math.max(r0, rk) : rk;   // 앞선 예산서를 나중에 넣거나 같은 것을 다시 넣어도 결과가 같게 회차 순서로 잇는다
    Object.values(o).forEach(r => ['b', 'm', 'w', 'x'].forEach(m => delete r[m])); Object.entries(j.F).forEach(([s, r]) => { o[s] = { ...o[s], ...r }; }); Object.keys(o).forEach(s => { if (!Object.keys(o[s]).length) delete o[s]; }); S.fund[k] = o; delete S.fundIt[k]; if (Object.keys(j.it).length) S.fundIt[k] = j.it; n++; });
  if (n) save(); const kept = keep ? `재원별 금액을 따로 넣은 ${keep}개는 예산서와 달라 그대로 두었습니다` : '';
  return n ? `국비·도비가 들어간 사업 ${n}개의 재원별 예산을 채웠습니다${kept ? ` (${kept})` : ''}` : kept;   // 화면에 보일 안내 글
}
/* 예산서의 재원(D)과 따로 넣은 사업별 재원 합계(X)가 맞는지. 맞으면 통계목마다 재원이 적힌 예산서를 쓴다. 통계목별 조회의 예산현액을 예산서 비율로 나눠 더한 값을
   국·도·시 묶음으로 견준다(공개 엑셀은 균특·기금도 국비에 넣는다). xl: 엑셀에서 온 금액 — 이월예산까지 더한 합계면 올해 비율을 알 수 없으므로 예산서를 쓴다 */
function fundAgree(b, D, X, xl) {
  const xs = FUNDS.filter(k => X[k]), ks = FUNDS.filter(k => D[k]), cur = stLedger(b), car = stLedger(b, true), T = sum(xs, k => X[k].b || 0), near = (x, y) => Math.abs(x - y) <= Math.max(ST_MIN, T * 0.002);
  if (xs.some(k => !D[k] && ['r', 'p', 'c'].some(m => X[k][m]))) return false;   // 집행액 등을 적은 재원이 예산서에 없으면 이름이 달라 합칠 수 없다
  if ((xl || xs.some(k => X[k].x)) && car.length && !near(T, sum(cur, e => e.budget || 0))) return true;
  const grp = (L, v) => { const g = [0, 0, 0]; L.forEach((k, i) => { g[/^(국비|균특|기금|특교세)$/.test(k) ? 0 : /^(도비|조정교부금)$/.test(k) ? 1 : 2] += v[i]; }); return g; }, want = grp(xs, xs.map(k => X[k].b || 0));
  const by = L => grp(ks, L.reduce((a, e) => { const v = fundCut(fundW(D, ks, e.code), e.budget || 0); return a.map((x, i) => x + v[i]); }, ks.map(() => 0)));
  return (cur.length ? [by(cur), by([...cur, ...car])] : [grp(ks, ks.map(k => D[k].b || 0))]).some(g => g.every((x, i) => near(x, want[i])));
}
/* 앞선 예산서(a)에 다음 회차 예산서(z)를 잇는다. 추경 예산서에는 바뀐 편성목·산출내역만 실리므로 안 실린 편성목은 합계가 맞을 때 앞선 것에서 가져오고,
   맞춰 볼 것이 없으면 '사업 전체 − 실린 편성목'을 나머지('*')로 둔다. 세목을 다 읽지 못한 편성목은 비율이 그대로일 때만 앞선 세목별 재원을 쓴다 */
function fundJoin(a, z) {
  Object.values(z.F).forEach(r => { delete r.m['*']; }); const ks = [...new Set([...Object.keys(a.F), ...Object.keys(z.F)])], at = (o, k, c) => o.F[k] ? o.F[k].m[c] || 0 : 0, cs = (o, n) => [...new Set(Object.values(o.F).flatMap(r => Object.keys(r.m)))].filter(c => c.length === n);
  const Z = cs(z, 3), Z5 = cs(z, 5), A = cs(a, 3), A5 = cs(a, 5), gone = A.filter(c => !Z.includes(c)), rest = ks.map(k => (z.F[k] ? z.F[k].b : 0) - sum(Z, c => at(z, k, c)));
  const take = c => { ks.forEach(k => { const v = at(a, k, c); if (v) (z.F[k] = z.F[k] || { b: 0, m: {} }).m[c] = v; }); if (a.it[c]) z.it[c] = a.it[c]; }, sig = (o, c) => { const v = ks.map(k => at(o, k, c)), T = sum(v, x => x); return v.map(x => Math.round(x / T * 1000)).join(); };
  if (rest.some(Boolean)) {
    if (gone.length && rest.every((v, i) => v === sum(gone, c => at(a, ks[i], c)))) gone.forEach(c => [c, ...A5.filter(d => d.startsWith(c))].forEach(take));
    else if (rest.every(v => v >= 0)) ks.forEach((k, i) => { if (rest[i]) z.F[k].m['*'] = rest[i]; });
  }
  Z.filter(c => A.includes(c) && !Z5.some(d => d.startsWith(c)) && sig(a, c) === sig(z, c)).forEach(c => A5.filter(d => d.startsWith(c)).forEach(take)); return z;
}
/* 그 사업의 지급을 건마다 부담비율대로 나눠 보여 준다 — e-호조는 재원을 지출 건마다 적으므로 한 건씩 견줄 수 있게 */
const fundTx = b => { const n = normName(b), y = String(S.biz.asOf).slice(0, 4); return (S.tx || []).filter(t => normName(t.biz) === n && t.d.slice(0, 4) === y); };
function fundApply(map, xl) {   // 새 파일에 있는 금액 종류(예산·집행 등)는 통째로 바꾸고, 없는 종류는 남겨 둔다. xl: 사업마다 합계만 있는 엑셀이면 그 합계와 맞는 예산서 재원은 그대로 둔다
  S.fund = S.fund || {}; UI.st.fk = undefined; let kept = 0;
  Object.entries(map).forEach(([b, F0]) => { let F = F0; const o = S.fund[b] = S.fund[b] || {}, hasB = Object.values(F).some(r => r.b != null);
    if (xl && hasB) { if (Object.values(o).some(r => r.m) && fundAgree(b, o, F, true)) { kept++; F = Object.fromEntries(Object.entries(F).map(([s, r]) => [s, { ...r }])); Object.values(F).forEach(r => { delete r.b; }); } else F = Object.fromEntries(Object.entries(F).map(([s, r]) => [s, { ...r, x: 1 }])); }
    const ms = new Set(['w', ...Object.values(F).flatMap(r => Object.keys(r))]); if (ms.has('b')) { ms.add('m'); ms.add('x'); fundDrop(b, ['fundIt']); }
    Object.values(o).forEach(r => ms.forEach(m => delete r[m])); Object.entries(F).forEach(([s, r]) => { o[s] = { ...o[s], ...r }; }); Object.keys(o).forEach(s => { if (!Object.keys(o[s]).length) delete o[s]; }); });
  save(); return kept;
}
/* 통계목별 조회 자체에 재원 열이 있던 경우 */
function fundFromLedger(list) {
  const m = {}; (list || []).forEach(x => { const s = fundSrc(x.src) || '기타', by = m[x.biz] = m[x.biz] || {}, o = by[x.code] = by[x.code] || {}, r = o[s] = o[s] || { b: 0, p: 0 }; r.b += x.budget || 0; r.p += x.paid || 0; });
  const out = {}; Object.entries(m).forEach(([b, by]) => { const F = fundMerge(Object.values(by)); if (Object.keys(F).some(s => s !== '시비')) out[b] = F; }); if (Object.keys(out).length) { fundSeen(S.biz && S.biz.file, Object.keys(m)); fundApply(out); }
}
function openFundImport(rows, file) {
  const g = fundGrid(rows); Object.assign(FI, { rows: g.rows, heads: g.heads, file, unit: 1, only: true, same: undefined }); fundAuto(); FI.ord = FI.heads.map((h, i) => i).sort((a, b) => !!FI.map[b] - !!FI.map[a]);   // 맞춘 열을 앞에 보인다
  if (S.biz) { const M = fundRead(), L = Object.keys(M).filter(b => S.biz.entries.some(e => e.biz === b)), a = sum(L, b => sum(Object.values(M[b]), r => r.b || r.p || 0)), t = sum(S.biz.entries.filter(e => L.includes(e.biz)), e => e.budget || 0); if (a > 0 && t / a > 300) FI.unit = 1000; }   // 천원 단위로 만든 표
  drawFundImport();
}
/* 시 전체 사업이 담긴 표(누리집 세출현황 등)면 통계목별 조회에 있는 사업만 넣는다. 그런 공개 자료는 추경 뒤에 증감액만 실리거나 재원이 비어 있는 사업이 있어,
   예산현액 합계가 통계목별 조회와 같은 사업만 믿는다. names: 넣고 나면 재원을 아는 사업(시비만 있는 사업 포함) */
function fundPicked() {
  const M = fundRead(), all = Object.keys(M), isIn = b => stLedger(b).length || stLedger(b, true).length, known = all.filter(isIn), some = known.length > 0 && known.length < all.length, hasB = FI.map.some(x => /^b$|:b$/.test(x));
  const bud = L => sum(L, e => e.budget || 0), diff = b => { const T = FI.tot.get(b), a = bud(stLedger(b)), c = a + bud(stLedger(b, true)); return ![a, c].some(v => Math.abs(v - T) <= Math.max(FI.unit * 5, 10)); };
  const off = hasB ? new Set([...FI.tot.keys()].filter(b => isIn(b) && diff(b))) : new Set(), same = FI.same === undefined ? some : FI.same, ok = b => (!some || !FI.only || isIn(b)) && !(same && off.has(b));
  return { M: Object.fromEntries(all.filter(ok).map(b => [b, M[b]])), known: known.length, rest: all.length - known.length, some, same, off: known.filter(b => off.has(b)).length, names: hasB ? [...FI.tot.keys()].filter(b => FI.tot.get(b) > 0 && ok(b)) : [] };
}
function drawFundImport() {
  const K = fundPicked(), M = K.M, bs = Object.keys(M), tot = k => sum(bs, b => sum(Object.values(M[b]), r => r[k] || 0));
  const opt = v => { const o = (x, n) => `<option value="${x}" ${v === x ? 'selected' : ''}>${n}</option>`, ms = Object.entries(FUND_M); return o('', '(안 씀)') + o('biz', '사업명') + o('src', '재원 이름') + `<optgroup label="재원 이름 열이 따로 있을 때">${ms.map(([m, n]) => o(m, n)).join('')}</optgroup>` + FUNDS.map(s => `<optgroup label="${s}">${ms.map(([m, n]) => o(s + ':' + m, `${s} ${n}`)).join('')}</optgroup>`).join(''); };
  const cols = FI.ord.filter(i => FI.heads[i] || FI.rows.slice(0, 5).some(r => r.cells[i]));
  openDlg(`<div class="fiwrap"><h3>재원별 금액 불러오기 <span class="muted" style="font-weight:400;font-size:12px">${esc(FI.file)}</span></h3>
    <p class="sub" style="margin:0 0 8px">열 이름을 보고 자동으로 맞췄습니다. 다르게 읽힌 열은 아래에서 바꾸세요.</p>
    <div class="tbl-wrap fi-map"><table class="t"><thead><tr>${cols.map(i => `<th class="${FI.rows.slice(0, 5).some(r => r.nums.some(x => x[0] === i)) ? 'r' : ''}">${esc(FI.heads[i] || `열${i + 1}`)}</th>`).join('')}</tr></thead><tbody><tr>${cols.map(i => `<td><select class="fsel" data-fim="${i}">${opt(FI.map[i])}</select></td>`).join('')}</tr>${FI.rows.slice(0, 3).map(r => `<tr>${cols.map(i => { const v = r.nums.find(x => x[0] === i); return `<td class="${v ? 'num' : ''}">${v ? won(v[2]) : esc(r.cells[i] || '')}</td>`; }).join('')}</tr>`).join('')}</tbody></table></div>
    <div class="row" style="margin:10px 0 6px;gap:14px"><span><b>${bs.length}개</b> 사업</span><span>예산현액 <b>${won(tot('b'))}원</b></span><span>집행액 <b>${won(tot('p'))}원</b></span>${K.some ? `<label><input type="checkbox" data-fik ${FI.only ? 'checked' : ''}> 통계목별 조회에 있는 사업만 <span class="muted">(나머지 ${K.rest}개 ${FI.only ? '제외' : '포함'})</span></label>` : S.biz && bs.length && !K.known ? '<span class="neg">통계목별 조회와 이름이 같은 사업이 없습니다</span>' : ''}${K.off ? `<label><input type="checkbox" data-fis ${K.same ? 'checked' : ''}> 예산현액이 통계목별 조회와 같은 사업만 <span class="muted">(다른 ${K.off}개 ${K.same ? '제외' : '포함'})</span></label>` : ''}<span class="spacer"></span><label class="muted">엑셀 금액 단위 <select class="fsel" data-fiu><option value="1" ${FI.unit === 1 ? 'selected' : ''}>원</option><option value="1000" ${FI.unit === 1000 ? 'selected' : ''}>천원</option></select></label></div>
    <div class="tbl-wrap" style="max-height:26vh"><table class="t"><thead><tr><th>사업명</th><th>재원</th>${Object.values(FUND_M).map(n => `<th class="r">${n}</th>`).join('')}</tr></thead><tbody>${bs.slice(0, 6).flatMap(b => FUNDS.filter(s => M[b][s]).map((s, i) => `<tr><td>${i ? '' : esc(b)}</td><td>${s}</td>${Object.keys(FUND_M).map(m => `<td class="num">${M[b][s][m] == null ? '' : won(M[b][s][m])}</td>`).join('')}</tr>`)).join('') || `<tr><td colspan="6" class="empty">${K.off && K.same ? '예산현액이 통계목별 조회와 같은 사업이 없습니다. 추경 증감액만 실린 표일 수 있으니 합본예산서를 넣어 주세요.' : '읽은 사업이 없습니다. 위에서 사업명 열과 재원 금액 열을 골라 주세요.'}</td></tr>`}</tbody></table></div>
    <div class="row" style="justify-content:flex-end;gap:8px;margin-top:12px"><button class="btn" data-fia="close">닫기</button><button class="btn primary" data-fia="apply" ${bs.length ? '' : 'disabled'}>${bs.length}개 사업 넣기</button></div></div>`, d => { d.classList.add('pfbox'); d.onclose = () => d.classList.remove('pfbox'); });
}
$('#dlg').addEventListener('change', e => { if (!$('.fiwrap')) return; const t = e.target; if (t.dataset.fim !== undefined) { const v = t.value; if (v) FI.map = FI.map.map(x => x === v ? '' : x); FI.map[+t.dataset.fim] = v; drawFundImport(); } else if (t.dataset.fiu !== undefined) { FI.unit = +t.value; drawFundImport(); } else if (t.dataset.fik !== undefined) { FI.only = t.checked; drawFundImport(); } else if (t.dataset.fis !== undefined) { FI.same = t.checked; drawFundImport(); } });
$('#dlg').addEventListener('click', e => { const b = e.target.closest('[data-fia]'); if (!b) return; if (b.dataset.fia === 'apply') { const K = fundPicked(), n = Object.keys(K.M).length, code = FI.heads.some(h => /통계목|편성목/.test(h)); if (K.names.length) fundSeen(FI.file, K.names); const kept = fundApply(K.M, !code); closeDlg(); showTab('settle'); toast(`재원별 금액 ${n}개 사업을 넣었습니다${kept ? ` (${kept}개는 통계목마다 재원이 적힌 예산서 금액과 맞아 그대로 두었습니다)` : ''}`); } else closeDlg(); });

/* ---- 동작 ---- */
$('#p-settle').addEventListener('click', e => {
  const b = e.target.closest('[data-act]'); if (!b) return; const a = b.dataset.act, n = b.dataset.b;
  if (a === 'stpick') pickFiles('.xlsx,.xlsm,.xls,.pdf', 'settle');
  else if (a === 'fundpick') pickFiles('.pdf,.xlsx,.xlsm,.xls', 'fund');
  else if (a === 'fundall') { UI.st.all = true; $('#st-fl').innerHTML = stFundHTML(); }
  else if (a === 'fundtab') { UI.st.fk = b.dataset.k; UI.st.all = false; $('#st-fl').innerHTML = stFundHTML(); }
  else if (a === 'fundgo') { const L = fundQueue(), i = L.indexOf(n), c = fundCalc(n); if (c.led && c.hasB) i < 0 ? fundWalk([n]) : fundWalk(L, i); else fundShow(n); }
  else if (a === 'fundstart') fundWalk(fundList().filter(x => x.g === 'go').map(x => x.b));
  else if (a === 'fundjump') $('#' + b.dataset.to).scrollIntoView({ block: 'start' });
  else if (a === 'fundone') fundWalk([n]);
  else if (a === 'fundbiz') { UI.st.fbAll = true; $('#st-fb').innerHTML = fundNowHTML(); }
  else if (a === 'fundsee' || a === 'fundms') { const k = b.dataset.k; UI.st[a === 'fundsee' ? 'fv' : 'fm'] = k; $('#st-fb').innerHTML = fundNowHTML(); $$('#st-fb .pill').find(x => x.dataset.act === a && x.dataset.k === k).focus({ preventScroll: true }); }
  else if (a === 'fundprint') printFund();
  else if (a === 'fundcopy') fundCopy();
  else if (a === 'fundkeep') { const c = fundCalc(n); S.fundOk = S.fundOk || {}; S.fundOk[n] = { ...S.fundOk[n], d: today(), keep: Object.fromEntries(c.rows.map(r => [r.k, r.p || 0])) }; save(); renderSettle(); toast('이 금액이 맞는 것으로 적어 두었습니다'); }
  else if (a === 'fundown') { S.fund = S.fund || {}; S.fund[n] = { 시비: { b: sum(stLedger(n), e => e.budget || 0) } }; save(); renderSettle(); }
  else if (a === 'fundnew') { fundSet(n); save(); fundShow(n); }
  else if (a === 'fundchoose') fundChoose();
  else if (a === 'stprint') printSettle();
  else if (a === 'stkind') { UI.st.k = b.dataset.k; renderSettle(); }
  else if (a === 'sttx') stTxDlg(b.dataset.k, b.dataset.ids.split(' ').filter(Boolean));
  else if (a === 'stmine') { UI.st.mine = b.dataset.v === '1'; renderSettle(); }
  else if (a === 'stfix') { if (reconApply([b.dataset.id])) { renderSettle(); toast('e-호조 집행액으로 맞췄습니다'); } }
  else if (a === 'stfund') fundShow(n);
  else if (a === 'fundopen') { UI.st.open[n] = !UI.st.open[n]; renderSettle(); }
  else if (a === 'funddel') { delete S.fund[n][b.dataset.s]; fundTouch(n, 'b'); renderSettle(); }
  else if (a === 'fundoff') { if (confirm(`‘${n}’의 재원 금액을 지웁니다. 계속할까요?`)) { fundDrop(n); save(); renderSettle(); } }
  else if (a === 'fundrest') { const c = fundCalc(n), m = b.dataset.m; S.fund[n].시비[m] = c.led[m] - (m === 'b' ? c.B : c.P); fundTouch(n, m); renderSettle(); }
});
$('#p-settle').addEventListener('input', e => { if (e.target.id !== 'st-q') return; UI.st.q = e.target.value; const R = settleView(); $('#st-list').innerHTML = stListHTML(R); $('#st-open').innerHTML = stOpenHTML(R); $('#st-fl').innerHTML = stFundHTML(); if ($('#st-fb')) $('#st-fb').innerHTML = fundNowHTML(); });   // 검색창은 그대로 두고 결과만 바꾼다(한글 입력이 끊기지 않게)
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
