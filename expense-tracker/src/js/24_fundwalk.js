/* ===== 재원 확인 =====
   e-호조에는 재원별로 모아 보는 화면이 없고, 「지출재원변경」도 사업을 하나씩 열어야 한다. 그래서
   ① 열어 볼 사업만 추리고(fundState) ② 그 사업의 지급마다 맞는 재원별 금액을 미리 계산해 보여 주고(fundWalk)
   ③ 한 번 확인한 사업은 그 뒤에 지출이 늘었을 때만 다시 내놓고 ④ 재원별 합계를 대신 만든다(fundTotals).
   S.fundDoc { files, names, rk }   넣은 예산서·재원별 엑셀, 거기 나온 사업명(여기 있는데 S.fund 에 없으면 자체 재원만 든 사업), 사업마다 읽은 예산서의 회차(본예산 0)
   S.fundIt  { 사업명: { 통계목: [{ t 산출내역, r {재원: 원} }] } }   한 통계목 안에서 산출내역마다 재원이 다른 곳
   S.fundPk  { 지급 id: 산출내역 }   그런 통계목의 지급에 사용자가 골라 준 산출내역 ('' = 통계목 평균)
   S.fundOk  { 사업명: { d 확인한 날, asOf 그때 조회 기준일, p {통계목: 집행액}, q {통계목: 부담비율}, w {재원: 맞는 금액}, fix [고칠 지출], keep {재원: 집행액} } } */
function fundReset() { S.fund = {}; S.fundIt = {}; S.fundPk = {}; S.fundOk = {}; S.fundDoc = null; }
/* 재원이 적힌 파일에 나온 사업명 기억하기: 추경 예산서에는 바뀐 사업만 있으므로 앞서 넣은 파일에 보탠다 */
function fundSeen(file, names) { const o = S.fundDoc || { files: [], names: [], rk: {} }; S.fundDoc = { files: [...o.files.filter(f => f !== file), ...(file ? [file] : [])], names: [...new Set([...o.names, ...names])], rk: o.rk }; }
const fundDrop = (b, ks) => (ks || ['fund', 'fundIt', 'fundOk']).forEach(k => { if (S[k]) delete S[k][b]; });

/* ---- 예산서의 산출내역별 재원 ---- */
/* 세목마다의 재원: 산출내역 밑의 재원 줄을 모으고, 재원 줄이 없는 산출내역은 자체 재원으로 본다. 편성목의 재원과 딱 맞을 때만 쓰고
   아니면 편성목 비율로 계산한다. 추경 예산서는 본예산·추경 내역이 함께 있을 수 있어 뒤의 것만으로도 맞춰 본다 */
function fundLeaf(x, own) {
  const out = {}, put = (o, f) => Object.entries(f).forEach(([k, v]) => { o[k] = (o[k] || 0) + v; });
  Object.entries(x.by || {}).forEach(([cd, y]) => {
    const want = Object.keys(y.f).length ? y.f : { [own]: y.a }, subs = Object.entries(x.sub || {}).filter(([c]) => c.slice(0, 3) === cd);
    const read = pick => subs.map(([c, s]) => { const it = pick(s.d), f = {}; it.forEach(d => put(f, d.f || {})); const rest = s.a - sum(Object.values(f)); if (rest > 0) put(f, { [own]: rest }); return { c, f, it, rest }; });
    const fits = L => { const t = {}; L.forEach(s => put(t, s.f)); return L.length > 0 && L.every(s => s.rest >= 0) && [...Object.keys(want), ...Object.keys(t)].every(k => (want[k] || 0) === (t[k] || 0)); };
    const L = [D => D, D => D.filter(d => d.blk === D[D.length - 1].blk)].map(read).find(fits); if (L) L.forEach(s => { out[s.c] = s; });
  });
  return out;
}
/* 산출내역마다 비율이 다르면 그 목록, 모두 같으면 null */
function fundMix(s, nm) {
  const seen = {}, L = s.it.filter(d => d.f || s.rest > 0).map(d => {
    const r = {}; if (d.f) Object.entries(d.f).forEach(([ch, v]) => { r[nm(ch)] = (r[nm(ch)] || 0) + v; }); else r.시비 = 1;
    let t = d.t.replace(/^([○o◦●▪■□※*ㆍ·-]|(\d+|[가나다라마바사아자차카타파하])[.)])\s*/, '').trim() || d.t; seen[t] = (seen[t] || 0) + 1; if (seen[t] > 1) t += ` (${seen[t]})`; return { t, r };
  }).filter(x => sum(Object.values(x.r)) > 0), sig = x => { const T = sum(Object.values(x.r)); return FUNDS.map(k => Math.round((x.r[k] || 0) / T * 100)).join(); };
  return new Set(L.map(sig)).size > 1 ? L : null;
}
const fundIts = (b, code) => ((S.fundIt || {})[b] || {})[code];
/* 이 지급이 어느 산출내역인지: 사용자가 고른 것 → 지급 내용에 이름이 들어 있는 것이 딱 하나일 때 그것. 흔한 말과 사업명에 든 말은 근거로 쓰지 않는다 */
const FUND_GEN = /^(운영비?|구[입매]|등|지급|지원[금비]?|관리비?|유지비?|사업비?|추진|비용|물품|필요|용역비?|정비|설치|제작|개최|경비|기타|활동|배치|납부|집행)$/;
function fundItOf(b, t) {
  const L = fundIts(b, t.code); if (!L) return null; const pk = t.it !== undefined ? t.it : (S.fundPk || {})[t.id]; if (pk !== undefined) return L.find(x => x.t === pk) || null;
  const h = normQ(t.memo), nb = normQ(b), sc = L.map(x => sum([...new Set(x.t.split(/[\s()[\]·ㆍ,/~]+/).map(normQ))].filter(w => w.length > 1 && !FUND_GEN.test(w) && !nb.includes(w) && h.includes(w)), w => w.length)), m = Math.max(...sc);
  return m >= 3 && sc.filter(x => x === m).length === 1 ? L[sc.indexOf(m)] : null;
}
/* 지급 한 건의 맞는 재원별 금액 */
function fundTxCut(b, F, ks, t) { const it = fundItOf(b, t); return fundCut(it ? ks.map(k => it.r[k] || 0) : fundW(F, ks, t.code), stAmt(t)); }
const fundWhat = (ks, v) => ks.map((k, i) => v[i] ? `${k} ${won(v[i])}` : '').filter(Boolean).join(' · ');

/* ---- 사업마다 열어 볼 필요가 있는지 ---- */
const FUND_TAB = { go: '열어 볼 사업', fix: '고칠 사업', unk: '재원 모름', ok: '확인함', no: '안 봐도 됨' };
const FUND_IN = { todo: 'go', new: 'go', fix: 'fix', none: 'unk', done: 'ok', skip: 'no' };
const fwKey = e => e.code + (e.kind || '');
const fundShare = r => { const T = sum(Object.values(r)), L = FUNDS.filter(k => r[k] > 0); return L.length > 1 ? L.map(k => `${k} ${+(r[k] / T * 100).toFixed(1)}%`).join(' : ') : L.length ? `${L[0]}만` : ''; };
const nwAll = s => String(s).split(' : ').map(x => `<span class="nw">${esc(x)}</span>`).join(' : ');
const fundRateOf = (b, c, code) => fundIts(b, code) ? '산출내역마다 다름' : fundShare(Object.fromEntries(fundW(S.fund[b], c.ks, code).map((v, i) => [c.ks[i], v])));
/* 목록에 보일 부담비율: 집행한 통계목 가운데 재원이 섞인 것의 비율. 사업 전체 비율은 시비만 든 통계목 때문에 실제와 달라 보인다 */
function fundRate(b, c) {
  const m = new Map(); (c.codes || []).filter(x => x.multi && x.e.paid).forEach(x => { const s = fundRateOf(b, c, x.e.code); if (!m.has(s)) m.set(s, new Set()); m.get(s).add(x.e.name); });
  return m.size > 1 ? [...m].map(([s, n]) => `<div>${esc([...n][0])}${n.size > 1 ? ` 외 ${n.size - 1}` : ''} ${nwAll(s)}</div>`).join('') : nwAll([...m.keys()][0] || fundRatio(c));
}
const fundHot = c => Object.fromEntries(c.ks.map((k, i) => [k, sum(c.codes.filter(x => x.multi), x => x.v[i])]));   // 재원이 섞인 통계목만 더한 맞는 금액
const fundSig = (b, c) => Object.fromEntries(c.codes.filter(x => x.multi).map(x => { const it = fundIts(b, x.e.code); return [fwKey(x.e), it ? it.map(y => `${y.t} ${fundShare(y.r)}`).join('|') : fundRateOf(b, c, x.e.code)]; }));
function fundState(b, c0, I0) {
  const c = c0 || fundCalc(b), I = (I0 || fundIssues(b, c)).filter(x => x.sub !== 'fix'), o = (S.fundOk || {})[b] || {}, only = k => k + (/[특금]$/.test(k) ? '으로만' : '로만');
  if ((o.fix || []).length) return { s: 'fix', t: `고칠 지출 ${cnt(o.fix.length)}` };
  if (I.length) { const x = I[0]; return { s: 'fix', t: x.moves ? `${x.moves[0].from}→${x.moves[0].to} ${won(x.moves[0].v)}원${x.moves.length > 1 ? ` 외 ${x.moves.length - 1}건` : ''}` : x.t, n: I.length - 1 }; }
  if (!c.led || !c.led.p) return { s: 'skip', t: '아직 집행이 없습니다' };
  if (!c.hasB || !(c.B > 0)) return { s: 'none', t: '재원별 예산을 적어 주세요' };
  const ks = c.ks.filter(k => S.fund[b][k].b > 0); if (ks.length < 2) return { s: 'skip', t: `${only(ks[0])} 된 사업입니다` };
  const hot = c.codes.filter(x => x.multi && x.e.paid);
  if (!hot.length) { const one = new Set(c.codes.filter(x => x.e.paid).map(x => c.ks[x.v.findIndex(Boolean)])); return { s: 'skip', t: one.size === 1 ? `${only([...one][0])} 편성된 통계목에서만 썼습니다` : '쓴 통계목마다 재원이 하나뿐입니다' }; }
  if (c.hasP && c.can) return { s: 'done', t: o.keep ? '비율과 다르지만 확인함' : '적은 금액이 비율과 맞음' };
  if (!o.p) return { s: 'todo', t: '' };
  const now = {}, multi = new Set(c.codes.filter(x => x.multi).map(x => fwKey(x.e))); c.codes.forEach(x => { const k = fwKey(x.e); now[k] = (now[k] || 0) + (x.e.paid || 0); });
  const df = [...multi].map(k => (now[k] || 0) - (o.p[k] || 0)), v = sum(df), sig = fundSig(b, c), w = fundHot(c);
  if (Object.keys(sig).some(k => (o.q || {})[k] && o.q[k] !== sig[k])) return { s: 'new', re: true, t: `${stDay(o.d)} 확인 뒤 부담비율이 바뀜` };   // 지난 지급까지 다시 봐야 한다
  if (df.some(Boolean)) return { s: 'new', v, t: `${stDay(o.d)} 확인 뒤 ${v ? `${won(Math.abs(v))}원 ${v > 0 ? '늘어남' : '줄어듦'}` : '통계목별 금액이 바뀜'}` };
  if (c.ks.some(k => Math.abs(w[k] - ((o.w || {})[k] || 0)) >= ST_MIN)) return { s: 'new', re: true, t: `${stDay(o.d)} 확인 뒤 맞는 금액이 바뀜` };   // 산출내역을 다시 고른 경우 등
  return { s: 'done', t: `${stDay(o.d)} 확인` };
}
/* 화면에 늘어놓을 사업: 순서는 e-호조 통계목별 조회 순서. 예산서를 넣었으면 거기 없는 사업도 ‘재원 모름’으로 함께 */
function fundList() {
  if (!S.biz) return []; const at = new Map(), on = stIsMine(); [...S.biz.entries, ...(S.biz.carry || [])].forEach(e => { const n = normName(e.biz); if (!at.has(n)) at.set(n, at.size); });
  const L = fundNames().map(b => { const c = fundCalc(b), I = fundIssues(b, c); return { b, c, I, st: fundState(b, c, I) }; }), had = new Set([...(S.fundDoc ? S.fundDoc.names : []), ...Object.keys(S.fund || {})].map(normName));
  if (S.fundDoc) S.biz.entries.forEach(e => { const n = normName(e.biz); if (had.has(n) || !on(e.biz)) return; had.add(n); const p = sum(stLedger(e.biz), x => x.paid || 0); if (p) L.push({ b: e.biz, p, st: { s: 'none', t: '넣은 자료에 재원이 없는 사업입니다' } }); });
  const o = x => { const v = at.get(normName(x.b)); return v === undefined ? 1e9 : v; }; return L.sort((x, y) => o(x) - o(y) || x.b.localeCompare(y.b, 'ko')).map((x, i) => ({ ...x, i, g: FUND_IN[x.st.s] }));
}
function fundView() {
  const q = String(UI.st.q || '').split(/\s+/).map(normQ).filter(Boolean), txt = x => [x.b, x.p, ...(x.c ? [x.c.P, x.c.led && x.c.led.p, ...x.c.rows.flatMap(r => [r.k, r.b, r.r, r.p, r.c, r.want])] : [])].map(normQ).join('|');
  const all = fundList(), found = q.length ? all.filter(x => { const h = txt(x); return q.every(s => h.includes(s)); }) : all, n = {}; found.forEach(x => { n[x.g] = (n[x.g] || 0) + 1; });
  const k = UI.st.fk !== undefined ? UI.st.fk : q.length ? '' : Object.keys(FUND_TAB).find(g => n[g]) || '', hit = found.filter(x => !k || x.g === k || UI.st.open[x.b]);   // 펼쳐 놓은 줄은 적는 동안 상태가 바뀌어도 그대로 둔다
  return { all, n, k, hit, total: found.length, show: UI.st.all || q.length || k === 'go' || k === 'fix' ? hit : hit.filter((x, i) => i < 10 || UI.st.open[x.b]) };
}
/* 사업 전체 비율밖에 모르는데 쓴 통계목이 여럿이면, 통계목마다 재원이 다를 수 있다고 알린다 */
const fundRough = c => !c.doc && !c.byCode && c.hasB && !!c.codes && new Set(c.codes.filter(x => x.e.paid).map(x => x.e.code)).size > 1, FUND_ROUGH = '사업 전체의 부담비율로 나눈 금액입니다. 시비로만 된 통계목이 섞인 사업이면 합본예산서 PDF를 넣어 주세요. 통계목마다 따로 나눕니다.';
/* 다음에 열어 볼 사업들(지금 화면에 보이는 묶음) */
const fundQueue = () => { const V = fundView(); return V.hit.filter(x => x.c && x.c.hasB && x.c.led && x.c.led.p && (!V.k || x.g === V.k)).map(x => x.b); };

/* ---- 재원별 합계: 통계목별 조회의 모든 사업을 재원으로 나눈다. 합계는 늘 통계목별 조회와 같다 ---- */
function fundTotals() {
  const on = stIsMine(), grp = L => { const m = new Map(); (L || []).forEach(e => { if (!on(e.biz)) return; const n = normName(e.biz); if (!m.has(n)) m.set(n, { biz: e.biz, L: [] }); m.get(n).L.push(e); }); return m; };
  const cur = grp(S.biz.entries), car = grp(S.biz.carry), key = new Map(Object.keys(S.fund || {}).map(b => [normName(b), b])), doc = S.fundDoc && new Set(S.fundDoc.names.map(normName)), out = [];
  const amt = L => ({ b: sum(L, e => e.budget || 0), p: sum(L, e => e.paid || 0) });
  new Set([...cur.keys(), ...car.keys()]).forEach(n => {
    const C = cur.get(n), A = car.get(n), b = key.get(n), c = b && fundCalc(b); let inCar = false;
    if (c && c.hasB && c.B > 0 && c.led) {
      const add = (a, v) => a.map((x, i) => x + v[i]), zero = c.ks.map(() => 0), typed = c.hasP && c.P === c.led.p && !fundIssues(b, c).some(x => x.sub !== 'fix'); inCar = c.led.L.some(e => e.kind);
      out.push({ biz: b, b: c.led.b, p: c.led.p, ks: c.ks, adj: c.B !== c.led.b, st: fundState(b, c),
        B: c.B === c.led.b ? c.rows.map(r => r.b || 0) : c.led.L.reduce((a, e) => add(a, fundCut(fundW(S.fund[b], c.ks, e.code), e.budget || 0)), zero),
        P: typed ? c.rows.map(r => r.p || 0) : c.codes.reduce((a, x) => add(a, x.v), zero) });
    } else if (C) { const v = amt(C.L); out.push({ biz: C.biz, ...v, ...(doc && doc.has(n) ? { ks: ['시비'], B: [v.b], P: [v.p] } : { unk: true }) }); }
    if (A && !inCar) out.push({ biz: A.biz, ...amt(A.L), car: true });
  });
  return out;
}
const fundUsed = L => FUNDS.filter(k => L.some(x => x.ks && x.ks.some((s, i) => s === k && (x.B[i] || x.P[i]))));
function fundSumRows(L) {   // 화면과 인쇄에 함께 쓰는 줄: 재원마다 한 줄 + 나누지 못한 돈
  const R = fundUsed(L).map(k => { const at = m => sum(L, x => { const i = x.ks ? x.ks.indexOf(k) : -1; return i < 0 ? 0 : x[m][i]; }); return { k, b: at('B'), p: at('P') }; }), rest = (f, t) => { const M = L.filter(f); if (M.length) R.push({ k: t(M.length), b: sum(M, x => x.b), p: sum(M, x => x.p), etc: true }); };
  rest(x => x.unk, n => `재원을 모르는 사업 ${n}개`); rest(x => x.car, n => `이월예산 ${n}개 사업 (지난해 예산의 재원)`); return R;
}
function fundSumHTML() {
  const L = fundTotals(), R = fundSumRows(L), T = { b: sum(L, x => x.b), p: sum(L, x => x.p) }, tr = (r, cls) => `<tr class="${cls}"><td class="st-b">${esc(r.k)}</td><td class="num">${won(r.b)}</td><td class="num">${won(r.p)}</td><td class="num">${won(r.b - r.p)}</td><td class="num">${r.b ? pct1(r.p / r.b * 100) : ''}</td></tr>`;
  return `<div class="tbl-wrap"><table class="t stt fs-t"><thead><tr><th style="width:34%">재원</th><th class="r">예산현액(원)</th><th class="r">집행액(원)</th><th class="r">집행잔액(원)</th><th class="r" style="width:90px">집행률</th></tr></thead><tbody>${R.map(r => tr(r, r.etc ? 'etc' : '')).join('')}${tr({ k: '합계', ...T }, 'tot')}</tbody></table></div>${fundNotes(L)}`;
}
function fundNotes(L) {   // 표 아래 안내: 재원을 모르는 사업을 줄이는 법, 예산현액이 예산서와 다른 사업
  const adj = L.filter(x => x.adj).length, was = Object.values(S.fund || {}).some(F => Object.values(F).some(r => r.m));
  return `${L.some(x => x.unk) && !S.fundDoc ? `<p class="sub" style="margin:8px 0 0">${was ? '합본예산서 PDF를 한 번 다시 넣어 주세요. 시비로만 된 사업을 가려내고, 통계목마다 재원을 더 정확히 나눕니다.' : '합본예산서 PDF를 넣으면 시비로만 된 사업을 가려내어 ‘재원을 모르는 사업’이 줄어듭니다.'} <button class="txgo noprint" style="margin:0 0 0 4px" data-act="fundpick">예산서 넣기</button></p>` : ''}
    ${adj ? `<p class="sub" style="margin:8px 0 0">추경·이월로 예산현액이 예산서와 달라진 사업 ${adj}개는 예산현액도 같은 비율로 나눴습니다.</p>` : ''}`;
}
/* 사업별 표: 사업마다 한 줄, 재원마다 한 열. 국비·도비가 든 사업만 늘어놓고 나머지는 묶어서 한 줄로 둔다. 찾을 때는 모든 사업에서 찾는다 */
const FUND_MS = { p: '집행액', b: '예산현액', l: '집행잔액' }, FUND_ST = { done: '확인함', fix: '고칠 것 있음', todo: '확인 전', new: '확인 뒤 바뀜' };
const fundStText = x => !x.st ? '' : x.st.s === 'skip' ? x.p ? '안 봐도 됨' : '집행 없음' : FUND_ST[x.st.s] || '';
function fundBizHTML() {
  const L = fundTotals(), ks = fundUsed(L), m = UI.st.fm || 'p', q = String(UI.st.q || '').split(/\s+/).map(normQ).filter(Boolean), n = ks.length + 4, pick = (b, p) => m === 'b' ? b : m === 'p' ? p : b - p;
  const at = (x, k) => { const i = x.ks ? x.ks.indexOf(k) : -1; return i >= 0 && (x.B[i] || x.P[i]) ? i : -1; }, val = (x, k) => { const i = at(x, k); return i < 0 ? 0 : pick(x.B[i], x.P[i]); }, num = (v, b) => `<td class="num ${v < 0 ? 'neg' : ''}">${b ? `<b>${won(v)}</b>` : won(v)}</td>`;
  const cells = M => { const b = sum(M, x => x.b), p = sum(M, x => x.p); return `${num(pick(b, p), true)}${ks.map(k => M.some(x => at(x, k) >= 0) ? num(sum(M, x => val(x, k))) : '<td></td>').join('')}<td class="num">${b > 0 ? pct1(p / b * 100) : ''}</td>`; };
  const mix = x => !!x.st && x.ks.some(k => k !== '시비'), own = L.filter(x => x.ks && !mix(x)), unk = L.filter(x => x.unk), car = L.filter(x => x.car), tail = x => x.car ? '이월예산 (지난해 예산의 재원)' : x.unk ? '재원 모름' : mix(x) ? '' : '시비만';
  const hay = x => [x.biz, x.b, x.p, x.b - x.p, ...ks.flatMap(k => { const i = at(x, k); return i < 0 ? [] : [k, x.B[i], x.P[i], x.B[i] - x.P[i]]; })].map(normQ).join('|'), hit = q.length ? L.filter(x => { const h = hay(x); return q.every(s => h.includes(s)); }) : L.filter(mix), show = UI.st.fbAll || q.length ? hit : hit.slice(0, 10);
  const row = x => { const s = fundStText(x), go = mix(x) && x.p; return `<tr${go ? ` class="clk" data-act="fundone" data-b="${esc(x.biz)}"` : ''}><td class="st-b">${esc(x.biz)}${tail(x) ? `<span class="hint">${tail(x)}</span>` : ''}</td>${cells([x])}<td class="fb-s">${s ? `<span class="${{ done: 'st-ok', fix: 'neg' }[x.st.s] || 'muted'}">${x.st.s === 'done' ? '✓ ' : ''}${s}</span>` : ''}</td></tr>`; };
  const group = (M, t, c) => M.length ? `<tr class="${c}"><td class="st-b">${t}</td>${cells(M)}<td></td></tr>` : '';
  return `<div class="tbl-wrap"><table class="t stt fs-t fb-t"><thead><tr><th>사업명</th><th class="r">계</th>${ks.map(k => `<th class="r">${k}</th>`).join('')}<th class="r">집행률</th><th>e-호조 확인</th></tr></thead><tbody>${show.map(row).join('') || `<tr><td colspan="${n}" class="empty">조건에 맞는 사업이 없습니다</td></tr>`}${hit.length > show.length ? `<tr class="etc"><td colspan="${n}"><button class="txgo" style="margin:0" data-act="fundbiz">나머지 ${hit.length - show.length}개 사업 보기</button></td></tr>` : ''}
    ${q.length ? group(hit, `찾은 사업 ${hit.length}개`, 'tot') : group(own, `시비로만 된 사업 ${own.length}개`, 'etc') + group(unk, `재원을 모르는 사업 ${unk.length}개`, 'etc') + group(car, `이월예산 ${car.length}개 사업`, 'etc') + group(L, '합계', 'tot')}</tbody></table></div>${fundNotes(L)}`;
}
/* 「국비·도비·시비 집행현황」 카드의 속: 사업별 표 또는 재원별 합계 */
function fundNowHTML() {
  const v = UI.st.fv || 'biz', pill = (act, on, k, t) => `<button class="pill sm" aria-pressed="${on === k}" data-act="${act}" data-k="${k}">${t}</button>`;
  return `<div class="row noprint fb-bar"><div class="pills" role="group" aria-label="보는 방법">${pill('fundsee', v, 'biz', '사업별')}${pill('fundsee', v, 'sum', '재원별 합계')}</div>${v === 'biz' ? `<div class="pills" role="group" aria-label="볼 금액">${Object.entries(FUND_MS).map(([k, t]) => pill('fundms', UI.st.fm || 'p', k, t)).join('')}</div><span class="muted">단위: 원</span>` : ''}</div>${v === 'biz' ? fundBizHTML() : fundSumHTML()}`;
}
function fundCopy() {
  const L = fundTotals(), ks = fundUsed(L), at = (x, k) => { const i = x.ks ? x.ks.indexOf(k) : -1; return i < 0 ? ['', '', ''] : [x.B[i], x.P[i], x.B[i] - x.P[i]]; }, R = fundSumRows(L);
  const rows = [['사업명', '예산현액', '집행액', '집행잔액', ...ks.flatMap(k => ['예산현액', '집행액', '집행잔액'].map(m => `${k} ${m}`)), '비고'],
    ...L.map(x => [x.biz.replace(/\s+/g, ' '), x.b, x.p, x.b - x.p, ...ks.flatMap(k => at(x, k)), x.car ? '이월예산(재원 따로 확인)' : x.unk ? '재원 모름' : fundStText(x)]),
    ['합계', sum(L, x => x.b), sum(L, x => x.p), sum(L, x => x.b - x.p), ...ks.flatMap(k => { const r = R.find(x => x.k === k); return [r.b, r.p, r.b - r.p]; }), '']];
  copyText(rows.map(r => r.join('\t')).join('\n'), `사업 ${L.length}줄을 복사했습니다. 엑셀에 붙여 넣으세요`);
}

/* ---- 하나씩 확인하는 창 ---- */
const FW = { L: [], i: 0, desc: true, fix: new Map(), own: [] };
function fundWalk(L, i) { if (!L.length) return; Object.assign(FW, { L, i: Math.max(0, i || 0), n: { ok: 0, fix: 0, skip: 0 }, dirty: false }); fwDraw(); }
function fwLoad() {
  const b = FW.L[FW.i], c = fundCalc(b), o = (S.fundOk || {})[b] || {}, st = fundState(b, c), fix = o.fix || [], ids = new Set(fundTx(b).map(t => t.id));
  Object.assign(FW, { b, c, o, st, F: S.fund[b], I: fundIssues(b, c).filter(x => x.sub !== 'fix'), all: false, since: st.s === 'new' && !st.re ? o.asOf : '', at: c.ks.map((k, j) => j).filter(j => S.fund[b][c.ks[j]].b > 0), fix: new Map(fix.map(x => [x.id, x])), own: fix.filter(x => !ids.has(x.id)) });
}
const fwHead = () => FW.at.map(j => `<th class="r">${FW.c.ks[j]}</th>`).join(''), fwCells = v => FW.at.map(j => `<td class="num">${won(v[j])}</td>`).join('');
function fwCode() {   // 통계목별 집행액과 맞는 금액
  const { b, c, o, since } = FW, G = new Map();
  c.codes.forEach(x => { const k = fwKey(x.e), r = G.get(k) || { e: x.e, p: 0, v: c.ks.map(() => 0), res: 0, multi: x.multi, was: (o.p || {})[k] || 0 }; r.p += x.e.paid || 0; r.res += x.e.resolved || 0; x.v.forEach((y, j) => { r.v[j] += y; }); G.set(k, r); });
  const L = [...G.values()].filter(r => r.p || (since && r.was));
  return `<table class="t stt"><thead><tr><th>통계목</th><th class="r">집행액(원)</th>${since ? '<th class="r">확인 뒤 늘어난 금액</th>' : ''}${fwHead()}</tr></thead><tbody>${L.map(r => `<tr class="${r.multi ? '' : 'etc'}"><td class="st-t"><b>${esc(r.e.name)}</b> <span class="muted">${esc(r.e.code)}${r.e.kind ? ` · ${esc(r.e.kind)}` : ''}</span><span class="hint" style="display:block">${fundIts(b, r.e.code) ? '산출내역마다 재원이 다릅니다. 아래에서 지급마다 산출내역을 확인하세요.' : fundRateOf(b, c, r.e.code)}</span></td><td class="num"><b>${won(r.p)}</b>${r.res > r.p ? `<span class="hint">결의(교부) ${won(r.res)}</span>` : ''}</td>${since ? `<td class="num">${r.p === r.was ? '' : (r.p > r.was ? '+' : '−') + won(Math.abs(r.p - r.was))}</td>` : ''}${fwCells(r.v)}</tr>`).join('')}</tbody>
    ${L.length > 1 ? `<tfoot><tr class="tot"><td>계</td><td class="num">${won(sum(L, r => r.p))}</td>${since ? `<td class="num">${won(sum(L, r => r.p - r.was))}</td>` : ''}${fwCells(c.ks.map((k, j) => sum(L, r => r.v[j])))}</tr></tfoot>` : ''}</table>`;
}
/* 지급명령 목록에 없는 집행액(과에서 바로 지출한 돈 등): 통계목마다 남는 금액 */
function fwRest() {
  const { b, c, o, since, all } = FW, T = fundTx(b), G = new Map(), part = since && !all; c.codes.forEach(x => { if (x.e.kind || !(x.multi || all)) return; const r = G.get(x.e.code) || { e: x.e, p: 0 }; r.p += x.e.paid || 0; G.set(x.e.code, r); });
  return [...G.values()].map(r => { const M = T.filter(t => t.code === r.e.code && t.d <= S.biz.asOf), v = part ? r.p - ((o.p || {})[r.e.code] || 0) - sum(M.filter(t => t.d > since), stAmt) : r.p - sum(M, stAmt), day = part ? sum(M.filter(t => t.d === since), stAmt) : 0; return { code: r.e.code, name: r.e.name, amt: v >= day ? v - day : v }; }).filter(x => x.amt > 0);
}
function fwList() {
  const { b, c, F, since, all } = FW, T = fundTx(b), M = new Map(c.codes.map(x => [x.e.code, x.multi])), multi = t => M.has(t.code) ? M.get(t.code) : fundW(F, c.ks, t.code).filter(x => x > 0).length > 1, seen = t => since && t.d < since;
  const old = T.filter(seen).length, solo = T.filter(t => !seen(t) && !multi(t)).length, rest = fwRest(), L = T.filter(t => all || FW.fix.has(t.id) || (!seen(t) && multi(t))).sort((x, y) => (x.d < y.d ? -1 : x.d > y.d ? 1 : 0) * (FW.desc ? -1 : 1));
  const short = r => { const T = sum(Object.values(r)), v = FW.at.map(j => Math.round((r[c.ks[j]] || 0) / T * 100)); return v.filter(Boolean).length > 1 ? v.join(':') : `${c.ks[FW.at[v.findIndex(Boolean)]]}만`; }, solo1 = new Set(c.codes.filter(x => x.e.paid).map(x => x.e.code)).size === 1;   // 통계목이 하나뿐이면 줄마다 적지 않는다
  const pick = t => { const it = fundIts(b, t.code); if (!it) return ''; const on = fundItOf(b, t), my = (S.fundPk || {})[t.id] !== undefined; return `<select class="fsel fw-it ${on || my ? '' : 'ask'}" data-fwit="${t.id}" aria-label="산출내역"><option value="">${on || my ? '통계목 평균으로 계산' : '산출내역을 고르세요 (지금은 통계목 평균)'}</option>${it.map(x => `<option value="${esc(x.t)}" ${on === x ? 'selected' : ''}>${esc(x.t)} (${short(x.r)})</option>`).join('')}</select>`; };
  const tr = (t, own) => { const on = FW.fix.has(t.id), no = own ? '' : stNo(t); return `<tr class="${on ? 'st-hit' : ''}"><td class="txd">${t.d ? stDay(t.d) : ''}</td><td class="txm">${esc(t.memo)}<div class="fw-m"><span class="hint">${[own ? esc(t.name) : solo1 && !all ? '' : esc(txCodeName(t)), no ? `지급번호 ${esc(no)}` : ''].filter(Boolean).join(' · ')}</span>${own ? '' : pick(t)}</div></td><td class="num"><b>${won(stAmt(t))}</b></td>${fwCells(fundTxCut(b, F, c.ks, t))}<td class="fw-b"><button class="txgo fw-x" data-fw="mark" data-id="${t.id}" aria-pressed="${on}">${on ? '✓ 다름' : '다름'}</button></td></tr>`; };
  const hid = [old && `이미 확인한 지급 ${cnt(old)}`, solo && `재원이 하나뿐인 통계목의 지급 ${cnt(solo)}`].filter(Boolean).join(', ');
  return `<div class="txhead" style="margin:12px 0 6px"><b>지급 건별 맞는 금액 <span class="muted" style="font-weight:500">${cnt(L.length + FW.own.length)}</span></b>${L.length > 1 ? `<button class="txgo" style="margin:0" data-fw="sort">${FW.desc ? '늦은 날짜부터' : '이른 날짜부터'} ↕</button>` : ''}</div>
    <div class="tbl-wrap"><table class="t txt stt"><thead><tr><th style="width:62px">지급일</th><th>내용</th><th class="r">금액(원)</th>${fwHead()}<th style="width:76px">e-호조와</th></tr></thead><tbody>${FW.own.map(t => tr(t, true)).join('')}${L.map(t => tr(t)).join('')}${rest.map(x => `<tr class="etc"><td></td><td class="txm">지급명령 목록에 없는 지출<div class="fw-m"><span class="hint">${esc(x.name)} · 과에서 바로 지출한 돈 등</span></div></td><td class="num"><b>${won(x.amt)}</b></td>${fwCells(fundCut(fundW(F, c.ks, x.code), x.amt))}<td></td></tr>`).join('') || (L.length || FW.own.length ? '' : `<tr><td colspan="${4 + FW.at.length}" class="empty">보여 줄 지급이 없습니다</td></tr>`)}</tbody></table></div>
    ${hid ? `<div class="st-i">${hid}은 ${all ? '볼 필요가 없습니다' : '뺐습니다'}. <button class="txgo" style="margin:0 0 0 4px" data-fw="all">${all ? '다시 빼기' : '모두 보기'}</button></div>` : ''}`;
}
function fwOpts() {   // 금액 나눠 보기: 비율이 하나뿐이면 고를 것도 없다
  const { b, c, F } = FW, L = [], seen = new Set(), sig = x => { const T = sum(x.q); return x.q.map(v => Math.round(v / T * 1000)).join(); };
  c.codes.forEach(({ e, multi }) => { if (!multi || seen.has(e.code)) return; seen.add(e.code); const it = fundIts(b, e.code); if (it) it.forEach(y => L.push({ code: e.code, name: e.name, it: y.t, t: `${e.name} · ${y.t}`, q: c.ks.map(k => y.r[k] || 0) })); else L.push({ code: e.code, name: e.name, t: e.name, q: fundW(F, c.ks, e.code) }); });
  if (!L.length) L.push({ code: '', name: '', t: '사업 전체', q: c.ks.map(k => F[k].b || 0) }); return new Set(L.map(sig)).size > 1 ? L : L.slice(0, 1);
}
/* 넣은 글에서 금액들. 여러 줄을 복사해 붙이면(줄바꿈은 빈칸이 된다) 하나씩 떼어 읽는다. 못 읽으면 null */
function fwAmts(s) {
  const L = String(s).trim().split(/\s+/).filter(Boolean), one = parseNum(s);
  if (L.length > 1 && !/[+*/()]|-\s/.test(s)) return L.every(x => /^-?\d[\d,]*원?$/.test(x)) ? L.map(parseNum).filter(Boolean) : null; return one == null ? [] : Number.isNaN(one) ? null : one ? [one] : [];
}
function fwCalc() {
  const A = fwAmts($('#fw-a').value), s = $('#fw-c'), x = FW.opts[s ? +s.value : 0], ks = FW.c.ks, cut = v => fundCut(x.q, v), btn = i => `<button class="txgo fw-x" data-fw="calc" data-i="${i}">다름</button>`; FW.calc = (A || []).map(v => ({ ...x, amt: v }));
  $('#fw-r').innerHTML = !A ? '<span class="neg">금액만 넣을 수 있습니다. 표에서 복사할 때는 금액 열만 복사하세요</span>' : !A.length ? '<span class="muted">아래 목록에 없거나 다르게 묶인 건은 그 금액을 넣어 보세요. 여러 줄을 복사해 붙여도 됩니다</span>' : A.length === 1 ? `<b>${fundWhat(ks, cut(A[0]))}</b> ${btn(0)}` : `<b>${cnt(A.length)} · 합계 ${won(sum(A, v => v))}원</b>`;
  $('#fw-m').innerHTML = !A || A.length < 2 ? '' : `<div class="tbl-wrap"><table class="t stt"><thead><tr><th class="r">넣은 금액(원)</th>${fwHead()}<th style="width:76px">e-호조와</th></tr></thead><tbody>${A.map((v, i) => `<tr><td class="num"><b>${won(v)}</b></td>${fwCells(cut(v))}<td class="fw-b">${btn(i)}</td></tr>`).join('')}</tbody></table></div>`;
}
function fwNote() {
  const { b, c, o, st, I } = FW, out = [], car = c.led.L.some(e => e.kind) ? 0 : sum(stLedger(b, true), e => e.paid || 0);
  if (st.s === 'new') out.push(`<b>${esc(st.t)}</b>${FW.since ? ' — 그 뒤의 지급만 보여 줍니다.' : ' — 모든 지급을 다시 보세요.'}`);
  else if (o.d && st.s === 'done') out.push(`<b class="st-ok">✓ ${stDay(o.d)}에 확인한 사업입니다.</b> <button class="txgo" data-fw="undo">확인 취소</button>`);
  if ((o.fix || []).length) out.push('<b>고칠 지출을 적어 둔 사업입니다.</b> e-호조에서 고쳤으면 [다 고쳤음]을 누르세요.');
  I.forEach(x => out.push(`<b>${esc(x.t)}</b>${x.d ? ` — ${esc(x.d)}` : ''}${x.rows && x.rows.length ? `<div class="st-r">${stRowsText(x)}</div>` : ''}`));
  if (fundRough(c)) out.push(FUND_ROUGH);
  if (car) out.push(`이월예산에서 쓴 ${won(car)}원은 지난해 예산의 재원이라 아래에 넣지 않았습니다.`);
  return out.map(x => `<div class="st-i">${x}</div>`).join('');
}
function fwFoot() {
  const n = FW.fix.size, many = FW.L.length > 1, last = FW.i >= FW.L.length - 1, nx = !many ? '' : last ? ' · 끝내기' : ' · 다음 사업', see = FW.st.s === 'skip';
  return `<button class="btn" data-fw="close">닫기</button>${many ? `<button class="btn" data-fw="prev" ${FW.i ? '' : 'disabled'}>앞 사업</button>${last ? '' : '<button class="btn" data-fw="skip">건너뛰기</button>'}` : ''}<span class="spacer"></span>`
    + (n ? `<button class="btn" data-fw="ok">다 고쳤음${nx}</button><button class="btn primary" data-fw="fix">고칠 지출 ${cnt(n)} 적어 두기${nx}</button>` : see ? '' : `<button class="btn primary" data-fw="ok">${FW.I.length || (FW.o.fix || []).length ? '다 고쳤음' : '맞음'}${nx}</button>`);
}
function fwDraw() {
  fwLoad(); const { b, c } = FW; FW.opts = fwOpts(); FW.calc = null;
  openDlg(`<h3 class="fw-h">${esc(b)}<button class="txgo" data-fw="copy">사업명 복사</button></h3>
    <p class="sub fw-s">${FW.L.length > 1 ? `<b>${FW.i + 1} / ${FW.L.length}</b> · ` : ''}집행액 <b>${won(c.led.p)}원</b> (통계목별 조회 ${esc(S.biz.asOf)}) <button class="txgo" data-fw="edit">재원 예산 고치기</button></p>
    ${fwNote()}<p class="sub fw-s">e-호조 <b>「지출재원변경」</b>에서 이 사업을 열고, 건마다 재원별 금액이 아래와 같은지 보세요. 끝자리 몇 원은 달라도 됩니다.</p>
    <div class="tbl-wrap" id="fw-code">${fwCode()}</div>
    <div class="fw-calc"><label for="fw-a">e-호조에 나온 금액 나눠 보기</label><input id="fw-a" class="cellin" inputmode="numeric" placeholder="예: 1,500,000">${FW.opts.length > 1 ? `<select id="fw-c" class="fsel" aria-label="통계목">${FW.opts.map((x, j) => `<option value="${j}">${esc(x.t)}</option>`).join('')}</select>` : ''}<span id="fw-r"></span></div><div id="fw-m"></div>
    <div id="fw-list">${fwList()}</div><div class="row" id="fw-foot" style="gap:8px">${fwFoot()}</div>`, d => {
    d.classList.add('pfbox'); fwCalc(); fwFocus(); d.oninput = e => { if (e.target.id === 'fw-a') fwCalc(); };
    d.onclose = () => { d.classList.remove('pfbox'); d.onclick = d.oninput = d.onchange = d.onkeydown = null; if (FW.dirty && UI.tab === 'settle') renderSettle(); };   // 바뀐 것이 있을 때만 다시 그린다
    d.onclick = e => { const x = e.target.closest('[data-fw]'); if (x) fwAct(x.dataset.fw, x); };
    d.onchange = e => { const t = e.target; if (t.id === 'fw-c') fwCalc(); else if (t.dataset.fwit) { S.fundPk = S.fundPk || {}; S.fundPk[t.dataset.fwit] = t.value; fwSave(); FW.c = fundCalc(FW.b); $('#fw-code').innerHTML = fwCode(); fwPart(); } };
    d.onkeydown = e => { if (e.key === 'Enter' && e.target.id === 'fw-a') { e.preventDefault(); e.target.select(); } };   // 이어서 다음 금액을 치면 바로 바뀐다
  });
}
const fwSave = () => { FW.dirty = true; save(); };
const fwFocus = () => { const x = $('#fw-foot .primary') || $('#fw-foot .btn'); if (x) x.focus({ preventScroll: true }); };
function fwPart() { const w = $('#fw-list .tbl-wrap'), y = w ? w.scrollTop : 0; $('#fw-list').innerHTML = fwList(); $('#fw-foot').innerHTML = fwFoot(); const n = $('#fw-list .tbl-wrap'); if (n) n.scrollTop = y; }   // 보던 자리는 그대로
function fwNext() {
  if (FW.i < FW.L.length - 1) { FW.i++; fwDraw(); return; }
  const n = FW.n, many = FW.L.length > 1; closeDlg(); if (many) toast(`끝까지 봤습니다 — ${[n.ok && `맞음 ${n.ok}`, n.fix && `고칠 사업 ${n.fix}`, n.skip && `건너뜀 ${n.skip}`].filter(Boolean).join(' · ')}`);
}
function fundConfirm(b, fix) {
  const o = (S.fundOk || {})[b] || {}; let c = fundCalc(b);
  if (!fix.length && c.hasP && fundIssues(b, c).some(x => x.sub !== 'fix' && x.what !== FUND_M.b)) { Object.values(S.fund[b]).forEach(r => { delete r.p; }); c = fundCalc(b); }   // 어긋났던 금액은 고쳐졌으니 지운다
  const p = {}; c.codes.forEach(x => { const k = fwKey(x.e); p[k] = (p[k] || 0) + (x.e.paid || 0); });
  S.fundOk = S.fundOk || {}; S.fundOk[b] = { d: today(), asOf: S.biz.asOf, p, q: fundSig(b, c), w: fundHot(c), ...(o.keep ? { keep: o.keep } : {}), ...(fix.length ? { fix } : {}) }; fwSave();
}
function fwAct(a, el) {
  const b = FW.b;
  if (a === 'close') closeDlg();
  else if (a === 'copy') copyText(b, '사업명을 복사했습니다');
  else if (a === 'edit') { closeDlg(); fundShow(b); }
  else if (a === 'all') { FW.all = !FW.all; fwPart(); }
  else if (a === 'sort') { FW.desc = !FW.desc; fwPart(); }
  else if (a === 'mark') {
    const id = el.dataset.id, t = fundTx(b).find(x => x.id === id), own = FW.own.find(x => x.id === id);
    if (FW.fix.has(id)) { FW.fix.delete(id); if (own) FW.own = FW.own.filter(x => x !== own); } else FW.fix.set(id, own || { id, d: t.d, memo: t.memo, amt: stAmt(t), code: t.code, name: txCodeName(t) }); fwPart();
    const x = $$('#fw-list [data-fw=mark]').find(y => y.dataset.id === id); if (x) x.focus({ preventScroll: true });
  } else if (a === 'calc') { const x = FW.calc[+el.dataset.i]; if (!x) return; const t = { id: uid('A'), d: '', memo: '직접 넣은 금액', amt: x.amt, code: x.code, name: x.t, ...(x.it ? { it: x.it } : {}) }; FW.own.push(t); FW.fix.set(t.id, t); $('#fw-a').value = FW.calc.filter(y => y !== x).map(y => won(y.amt)).join(' '); fwCalc(); fwPart(); $('#fw-a').focus(); }
  else if (a === 'undo') { fundDrop(b, ['fundOk']); fwSave(); fwDraw(); }
  else if (a === 'prev') { if (FW.i) { FW.i--; fwDraw(); } }
  else if (a === 'skip') { FW.n.skip++; fwNext(); }
  else if (a === 'ok' || a === 'fix') { fundConfirm(b, a === 'fix' ? [...FW.fix.values()] : []); FW.n[a]++; fwNext(); }
}
/* 목록에서 그 사업의 재원표를 펼쳐 보여 준다 */
function fundShow(b) { UI.st.open = { [b]: true }; renderSettle(); const r = $$('#st-fund tr.clk').find(x => x.dataset.b === b); if (r) r.scrollIntoView({ block: 'center' }); }

/* ---- 확인표 인쇄: 종이에 적어 가며 e-호조와 맞춰 볼 때 ---- */
function printFund() {
  const L = fundQueue(); if (!L.length) { toast('인쇄할 사업이 없습니다'); return; } const V = fundView(), C = L.map(b => [b, fundCalc(b)]), ks = FUNDS.filter(k => C.some(([b]) => (S.fund[b][k] || {}).b > 0)), n = 2 + ks.length + 1;
  const cells = (c, v) => ks.map(k => { const i = c.ks.indexOf(k); return `<td class="r">${i < 0 || !v[i] ? '' : won(v[i])}</td>`; }).join('');
  const body = C.map(([b, c]) => {
    FW.L = [b]; FW.i = 0; fwLoad(); FW.all = false; const F = S.fund[b], G = new Map(); c.codes.forEach(x => { if (!x.e.paid) return; const k = fwKey(x.e), r = G.get(k) || { e: x.e, p: 0, v: c.ks.map(() => 0), multi: x.multi }; r.p += x.e.paid; x.v.forEach((y, i) => { r.v[i] += y; }); G.set(k, r); });
    const rest = fwRest(), T = fundTx(b).filter(t => !FW.since || t.d >= FW.since).sort((x, y) => x.d < y.d ? -1 : x.d > y.d ? 1 : 0), known = new Set(c.codes.map(x => x.e.code));
    const by = t => { if (!fundIts(b, t.code)) return ''; const it = fundItOf(b, t); return ` <span class="pa-m">— ${it ? esc(it.t) : '산출내역 모름(통계목 평균)'}</span>`; }, pay = t => `<tr><td class="l pa-in">${stDay(t.d)} ${esc(t.memo)}${stNo(t) ? ` <span class="pa-m">(${esc(stNo(t))})</span>` : ''}${by(t)}</td><td class="r">${won(stAmt(t))}</td>${cells(c, fundTxCut(b, F, c.ks, t))}<td class="pa-chk">□</td></tr>`;
    return `<tr class="pa-grp"><td class="l" colspan="${n}"><b>${esc(b)}</b> · 집행액 ${won(c.led.p)}원${FW.st.s === 'new' ? ` · ${esc(FW.st.t)}` : ''}</td></tr>` + [...G.values()].map(r => `<tr><td class="l"><b>${esc(r.e.name)}</b> ${esc(r.e.code)} <span class="pa-m">${fundRateOf(b, c, r.e.code)}</span></td><td class="r"><b>${won(r.p)}</b></td>${cells(c, r.v)}<td></td></tr>`
      + (r.multi ? T.filter(t => t.code === r.e.code && !r.e.kind).map(pay).join('') + rest.filter(x => x.code === r.e.code && !r.e.kind).map(x => `<tr><td class="l pa-in">지급명령 목록에 없는 지출</td><td class="r">${won(x.amt)}</td>${cells(c, fundCut(fundW(F, c.ks, x.code), x.amt))}<td class="pa-chk">□</td></tr>`).join('') : '')).join('') + T.filter(t => !known.has(t.code)).map(pay).join('');
  }).join('');
  printHTML(`${paHead('재원 확인표', `${V.k ? FUND_TAB[V.k] + ' ' : ''}${L.length}개 · 통계목별 조회 ${S.biz.asOf}`)}<table class="pa-t"><thead><tr><th class="l">사업명 · 통계목 · 지급</th><th style="width:12%">금액(원)</th>${ks.map(k => `<th style="width:11%">${k}</th>`).join('')}<th style="width:6%">확인</th></tr></thead><tbody>${body}</tbody></table>
    <div class="pa-f">재원별 금액은 예산서의 부담비율로 나눈 값입니다. e-호조 「지출재원변경」에서 사업을 하나씩 열어 건마다 맞춰 보세요. 끝자리 몇 원은 달라도 됩니다.</div>`, true);
}
