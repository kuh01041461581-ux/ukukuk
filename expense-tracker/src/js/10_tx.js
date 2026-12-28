/* ===== 지급명령(실집행) 건별 내역: 월별 소비량 · 어떤 항목에 썼는지 ===== */
const TX_NAME_CODE = { '사무관리비': '20101', '공공운영비': '20102', '행사운영비': '20103', '국내여비': '20201', '국외업무여비': '20203', '시책추진업무추진비': '20303', '부서운영업무추진비': '20304', '기관운영업무추진비': '20301', '연구용역비': '20701', '재료비': '20601', '시설비': '40101', '시설부대비': '40103', '자산및물품취득비': '40501' };
const TX_RE = {
  date: /지급명령일|지급일|결의일|집행일|지출일|전표일|일자|날짜/,
  biz: /세부사업|사업명/,
  code: /통계목|편성목|세목/,
  amt: /집행액|지급명령액|지급액|지출액|결의액|금액/,
  memo: /적요|지출건명|건명|내용|제목|사유|용도/,
  vendor: /거래처|채주|수령인|지급처|업체|상호|계약상대|상대방/,
};
const TX_LABEL = { date: '날짜', biz: '세부사업', code: '통계목(세목)', amt: '금액', memo: '적요(내용)', vendor: '거래처' };
const hnorm = h => String(h || '').replace(/\s/g, '');

function txAutoMap(headers) {
  const m = {}; const hs = headers.map(hnorm);
  for (const key of ['date', 'biz', 'code', 'amt', 'memo', 'vendor']) {
    let idx = -1;
    if (key === 'amt') { for (const re of [/집행액/, /지급명령액/, /지급액/, /지출액/, /결의액/, /금액/]) { idx = hs.findIndex(h => re.test(h) && !/예산|배정|누계|잔액/.test(h)); if (idx >= 0) break; } }
    else if (key === 'biz') { for (const re of [/세부사업/, /사업명/, /^사업$/, /사업/]) { idx = hs.findIndex(h => re.test(h) && !/정책|단위|관리사업|코드|번호/.test(h)); if (idx >= 0) break; } }
    else idx = hs.findIndex(h => TX_RE[key].test(h));
    m[key] = idx;
  }
  return m;
}
function normDate(v) {
  v = String(v == null ? '' : v).trim(); if (!v) return '';
  let m = v.match(/^(\d{4})[-./](\d{1,2})[-./](\d{1,2})/); if (m) return `${m[1]}-${m[2].padStart(2, '0')}-${m[3].padStart(2, '0')}`;
  m = v.match(/^(\d{4})(\d{2})(\d{2})$/); if (m) return `${m[1]}-${m[2]}-${m[3]}`;
  m = v.match(/^(\d{2})[-./](\d{1,2})[-./](\d{1,2})$/); if (m) return `20${m[1]}-${m[2].padStart(2, '0')}-${m[3].padStart(2, '0')}`;
  m = v.match(/(\d{4})\s*년\s*(\d{1,2})\s*월\s*(\d{1,2})\s*일/); if (m) return `${m[1]}-${m[2].padStart(2, '0')}-${m[3].padStart(2, '0')}`;
  return '';
}
function parseAmt(r, col) {
  const typed = r.nums.find(n => n[0] === col); if (typed) return Math.round(typed[2]);
  const t = String(r.cells[col] || '').replace(/[,원\s]/g, ''); return /^-?\d+$/.test(t) ? parseInt(t, 10) : null;
}
function txParse(rows, map) {
  const out = [], hs = ((rows[0] && rows[0].header) || []).map(hnorm), at = re => hs.findIndex(h => re.test(h));
  const iNo = at(/^지급(명령)?번호$/), iAcc = at(/^회계(구분|명)?$/), iDept = at(/^부서(명)?$/);
  const iDed = /지급액/.test(hs[map.amt] || '') ? at(/^공제(금)?액$/) : -1;   // 실지급액 + 공제액 = 세출로 잡히는 금액
  for (const r of rows) {
    const d = normDate(r.cells[map.date]); const amt = map.amt >= 0 ? parseAmt(r, map.amt) : null;
    if (!d || amt == null || amt === 0) continue;
    const codeCell = map.code >= 0 ? String(r.cells[map.code] || '') : '';
    let code = (codeCell.match(/\d{5}/) || [])[0] || ''; let name = codeCell.replace(/\d{5}/, '').trim();
    if (!code) { const m3 = codeCell.match(/(\d{3})\s*[-.]\s*(\d{2})/); if (m3) { code = m3[1] + m3[2]; name = codeCell.replace(m3[0], '').trim(); } }
    if (!code) { const k = Object.keys(TX_NAME_CODE).find(n => hnorm(codeCell).includes(n)); if (k) code = TX_NAME_CODE[k]; }
    const cell = i => i >= 0 ? String(r.cells[i] || '').trim() : '', no = cell(iNo), ded = iDed >= 0 ? parseAmt(r, iDed) : 0;
    out.push({ ...(no ? { no: [cell(iAcc), cell(iDept), no].join('/') } : {}), ...(ded ? { ded } : {}), d, biz: map.biz >= 0 ? String(r.cells[map.biz] || '').trim() : '', code, name, amt,
      memo: map.memo >= 0 ? String(r.cells[map.memo] || '').trim() : '', vendor: map.vendor >= 0 ? String(r.cells[map.vendor] || '').trim() : '' });
  }
  return out;
}
const txKey = t => [t.d, t.biz, t.code, t.amt, t.memo, t.vendor].join('|');
/* 지급번호가 있으면 번호로 맞춰 바뀐 내용은 새 파일 값으로 고치고, 없으면 내용이 똑같은 건을 같은 건으로 본다.
   한 번호에 여러 줄이 있거나 똑같은 내용이 여러 번 있으면 몇 번째 줄인지까지 구분한다. */
function txMerge(list) {
  S.tx = S.tx || []; const seen = new Map(), nth = (m, k) => { const n = (m.get(k) || 0) + 1; m.set(k, n); return k + '#' + n; };
  const noKey = t => t.d.slice(0, 4) + '|' + t.no, byNo = new Map(), byTxt = new Map(), c1 = new Map(), c2 = new Map();
  S.tx.forEach((t, i) => { if (t.no) byNo.set(nth(c1, noKey(t)), i); byTxt.set(nth(c2, txKey(t)), i); });
  const used = new Set(), s2 = new Map(); let added = 0;
  for (const t of list) {
    const kt = nth(s2, txKey(t)); let i = t.no ? byNo.get(nth(seen, noKey(t))) : byTxt.get(kt);
    if (i === undefined && t.no) { const o = byTxt.get(kt); if (o !== undefined && !S.tx[o].no) i = o; }   // 번호 없이 저장된 예전 내역
    if (i !== undefined && !used.has(i)) { used.add(i); S.tx[i] = { ...t, id: S.tx[i].id }; } else { S.tx.push({ id: uid('T'), ...t }); added++; }
  }
  S.tx.sort((a, b) => a.d < b.d ? -1 : a.d > b.d ? 1 : 0); return added;
}
function txLineOf(t) {
  if (t._l !== undefined) return t._l;
  const nb = normName(t.biz);
  let l = S.lines.find(x => x.code === t.code && nb && (normName(x.biz) === nb || normName(x.biz).includes(nb) || nb.includes(normName(x.biz))));
  if (!l && !nb) l = S.lines.filter(x => x.code === t.code).length === 1 ? S.lines.find(x => x.code === t.code) : null;
  Object.defineProperty(t, '_l', { value: l || null, enumerable: false, writable: true }); return t._l;
}

/* ---- 불러오기 창 ---- */
const TXI = { rows: [], file: '', map: {}, headers: [], settle: false };
function openTxImport(rows, file, settle) {   // settle: 결산 점검에서 열었으면 끝나고 그 화면으로 돌아간다
  TXI.settle = !!settle;
  // 시트 하나만 사용: 날짜·금액 열이 있는 시트 우선
  const bySheet = {}; rows.forEach(r => (bySheet[r.sheet] = bySheet[r.sheet] || []).push(r));
  const best = Object.values(bySheet).sort((a, b) => b.length - a.length)[0] || [];
  TXI.rows = best; TXI.file = file; TXI.headers = (best[0] && best[0].header && best[0].header.length) ? best[0].header : (best[0] ? best[0].cells.map((_, i) => '열' + (i + 1)) : []);
  TXI.map = txAutoMap(TXI.headers); drawTxImport();
}
function drawTxImport() {
  const parsed = txParse(TXI.rows, TXI.map); const sumAmt = sum(parsed, t => t.amt); const ds = parsed.map(t => t.d).sort();
  
  const sel = key => `<select class="fsel" data-txm="${key}"><option value="-1">(없음)</option>${TXI.headers.map((h, i) => `<option value="${i}" ${TXI.map[key] === i ? 'selected' : ''}>${esc(hnorm(h) || ('열' + (i + 1)))}</option>`).join('')}</select>`;
  const need = TXI.map.date < 0 || TXI.map.amt < 0;
  openDlg(`<div class="txiwrap"><div class="row" style="justify-content:space-between"><h3 style="margin:0">지급명령 내역 불러오기 <span class="muted" style="font-weight:400;font-size:12px">${esc(TXI.file)}</span></h3><button class="btn sm" data-txa="close">✕</button></div>
    <p class="sub" style="margin:6px 0 10px">열 이름을 보고 자동으로 맞췄습니다. 틀리면 아래에서 바꾸세요. 같은 내역을 여러 번 불러와도 중복되지 않습니다.</p>
    <div class="txmap">${['date', 'amt', 'memo', 'vendor', 'biz', 'code'].map(k => `<label class="fld" style="margin:0">${TX_LABEL[k]}${sel(k)}</label>`).join('')}</div>
    ${need ? '<p class="note-box" style="margin-top:10px">날짜와 금액 열을 찾지 못했습니다. 위에서 직접 골라 주세요.</p>' : ''}
    <div class="kpis" style="margin:12px 0 8px"><div class="kpi"><div class="k">읽은 건수</div><div class="v">${parsed.length.toLocaleString('ko-KR')}건</div></div><div class="kpi"><div class="k">금액 합계</div><div class="v">${won(sumAmt)}원</div></div><div class="kpi"><div class="k">기간</div><div class="v" style="font-size:15px">${ds[0] || '-'} ~ ${ds[ds.length - 1] || '-'}</div></div><div class="kpi"><div class="k">사업 · 통계목</div><div class="v">${new Set(parsed.map(t => t.biz)).size}개 · ${new Set(parsed.map(t => t.code || t.name)).size}종</div></div></div>
    <div class="tbl-wrap" style="max-height:26vh;overflow:auto"><table class="t"><thead><tr><th>날짜</th><th>세부사업</th><th>통계목</th><th>적요</th><th>거래처</th><th>금액</th></tr></thead><tbody>${parsed.slice(0, 8).map(t => `<tr><td>${t.d}</td><td>${esc(t.biz)}</td><td>${esc(t.code)} ${esc(t.name)}</td><td>${esc(t.memo)}</td><td>${esc(t.vendor)}</td><td class="num">${won(t.amt)}</td></tr>`).join('') || '<tr><td colspan="6" class="empty">읽을 수 있는 줄이 없습니다</td></tr>'}</tbody></table></div>
    <div class="row" style="justify-content:flex-end;margin-top:12px"><button class="btn" data-txa="close">닫기</button><button class="btn primary" data-txa="apply" ${parsed.length ? '' : 'disabled'}>${parsed.length.toLocaleString('ko-KR')}건 불러오기</button></div></div>`,
    d => { d.classList.add('pfbox'); d.onclose = () => d.classList.remove('pfbox'); });
}
$('#dlg').addEventListener('change', e => { const k = e.target.dataset.txm; if (!k || !$('.txiwrap')) return; TXI.map[k] = +e.target.value; drawTxImport(); });
$('#dlg').addEventListener('click', e => {
  const b = e.target.closest('[data-txa]'); if (!b) return;
  if (b.dataset.txa === 'close') { closeDlg(); return; }
  if (b.dataset.txa === 'apply') { const added = txMerge(txParse(TXI.rows, TXI.map)); save(); closeDlg(); if (TXI.settle) showTab('settle'); else { UI.dsub = 'tx'; showTab('daily'); } toast(`${added.toLocaleString('ko-KR')}건을 새로 불러왔습니다 (전체 ${(S.tx || []).length.toLocaleString('ko-KR')}건)`); }
});

/* ---- 화면 ---- */
const txCodeKey = t => t.code || normName(t.name) || '(통계목 없음)';
const txCodeName = t => (t.name || '').replace(/^[-\s]+/, '') || t.code || '(통계목 없음)';
const txBizOf = t => t.biz || '(사업명 없음)';
const txNew = () => ({ biz: '', code: '', month: null, q: '' });   // biz '' = 전체 사업
function txFind() {   // 검색어에 맞는 내역(사업·통계목·월은 화면에서 거른다)
  const q = String(UI.tx.q || '').split(/\s+/).map(normQ).filter(Boolean); if (!q.length) return S.tx || [];
  return (S.tx || []).filter(t => { const hay = normQ([t.memo, t.vendor, t.biz, t.name, t.code, (t.no || '').split('/').pop(), String(t.amt)].join(' ')); return q.every(x => hay.includes(x)); });
}
function txMonthChart(list, sel) {
  const tot = Array(12).fill(0), cnt = Array(12).fill(0); list.forEach(t => { const m = +t.d.slice(5, 7) - 1; tot[m] += t.amt; cnt[m]++; });
  const maxV = Math.max(1, ...tot); const mag = Math.pow(10, Math.floor(Math.log10(maxV))); let nice = mag; for (const f of [1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 10]) { if (maxV <= f * mag) { nice = f * mag; break; } }
  const W = 760, H = 230, L = 50, R = 8, Tp = 22, B = 26, iw = W - L - R, ih = H - Tp - B, slot = iw / 12, bw = slot * 0.62;
  let g = ''; for (let i = 0; i <= 4; i++) { const y = Tp + ih - ih * i / 4; g += `<line class="gd" x1="${L}" x2="${W - R}" y1="${y}" y2="${y}"/><text x="${L - 6}" y="${y + 4}" text-anchor="end">${manKey(nice * i / 4)}</text>`; }
  tot.forEach((v, m) => {
    const x = L + slot * m + (slot - bw) / 2, h = v / nice * ih, y = Tp + ih - h, r = Math.min(5, bw / 2), dim = sel != null && sel !== m;
    if (v) g += `<path class="barflat txbar" data-act="txmonth" data-m="${m}" style="opacity:${dim ? .35 : 1};cursor:pointer" d="M${x},${Tp + ih}V${y + r}Q${x},${y} ${x + r},${y}H${x + bw - r}Q${x + bw},${y} ${x + bw},${y + r}V${Tp + ih}Z" fill="var(--accent)" data-tip="${MON[m]}\n${won(v)}원 (${cnt[m]}건)\n누르면 이 달만 보기"/>`;
    g += `<text x="${x + bw / 2}" y="${H - 8}" text-anchor="middle" ${sel === m ? 'style="fill:var(--text);font-weight:700"' : ''}>${m + 1}월</text>`;
    if (v && bw > 20) g += `<text x="${x + bw / 2}" y="${y - 5}" text-anchor="middle" style="fill:var(--text)">${manKey(v)}</text>`;
  });
  return `<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="월별 지급명령 금액">${g}<line class="ax" x1="${L}" x2="${W - R}" y1="${Tp + ih}" y2="${Tp + ih}"/></svg>`;
}
/* 현황 표의 사업·과목 줄에 붙는 [내역 n건] 단추 */
let _txIdx = null, _txSrc = null;
function txGoBtn(biz, code) {
  const tx = S.tx || []; if (!tx.length) return '';
  if (_txSrc !== tx || _txIdx.n !== tx.length) { _txSrc = tx; _txIdx = { n: tx.length, m: new Map() }; tx.forEach(t => { const b = normName(t.biz); [b, b + '|' + t.code].forEach(k => { const r = _txIdx.m.get(k) || { c: 0, b: txBizOf(t), k: txCodeKey(t) }; r.c++; _txIdx.m.set(k, r); }); }); }
  const r = _txIdx.m.get(normName(biz) + (code ? '|' + code : '')); if (!r) return '';
  return `<button class="txgo noprint" data-act="gotx" data-b="${esc(r.b)}" data-k="${code ? esc(r.k) : ''}" data-tip="지출 내역 탭에서 이 ${code ? '과목' : '사업'}의 집행내역을 봅니다">내역 ${cnt(r.c)}</button>`;
}
function txAgg(list, keyf, namef) {
  const m = new Map(); list.forEach(t => { const k = keyf(t); const r = m.get(k) || { k, n: namef(t), code: t.code || '', amt: 0, cnt: 0, rows: [] }; r.amt += t.amt; r.cnt++; r.rows.push(t); m.set(k, r); });
  return [...m.values()];
}
const cnt = n => n.toLocaleString('ko-KR') + '건';
function dailyTxTab() {
  UI.tx = UI.tx || txNew(); const u = UI.tx;
  if (!(S.tx || []).length) return `<div class="card" style="margin-top:12px;text-align:center;padding:34px 20px"><h2 style="font-size:17px">지급명령 내역을 불러오면 사업별로 나눠 보여 드립니다</h2>
    <p class="sub">e-호조에서 <b>지급명령(실집행) 내역</b>을 엑셀로 내려받아 올리세요. 엑셀의 사업명(문화유적지 보존관리 등)대로 자동으로 묶습니다.</p>
    <div class="row" style="justify-content:center;margin-top:12px"><button class="btn primary" data-act="txpick">지급명령 내역 엑셀 불러오기</button></div></div>`;
  const inMonth = t => u.month == null || +t.d.slice(5, 7) - 1 === u.month;
  const found = txFind(), base = found.filter(inMonth);
  const byName = (a, b) => a.n.localeCompare(b.n, 'ko');
  const bizs = txAgg(base, txBizOf, txBizOf).sort(byName);
  if (u.biz && !bizs.some(b => b.k === u.biz)) bizs.push({ k: u.biz, n: u.biz, amt: 0, cnt: 0, rows: [] });
  const inBiz = t => !u.biz || txBizOf(t) === u.biz;
  const mine = base.filter(inBiz);
  const codes = txAgg(mine, txCodeKey, txCodeName).sort((a, b) => a.code.localeCompare(b.code));
  if (u.code && !codes.some(c => c.k === u.code)) u.code = '';
  const inCode = t => !u.code || txCodeKey(t) === u.code;
  const list = mine.filter(inCode), total = sum(list, t => t.amt);
  const hasV = (S.tx || []).some(t => t.vendor), cols = hasV ? 5 : 4;
  const row = t => `<tr><td class="txd">${t.d}</td><td class="txm">${esc(t.memo)}</td>${hasV ? `<td>${esc(t.vendor)}</td>` : ''}<td class="muted txc">${esc(txCodeName(t))}</td><td class="num"><b>${won(t.amt)}</b></td></tr>`;
  const newest = rows => rows.slice().reverse().map(row).join('');
  // 한 사업을 고르면 그 내역만, 전체면 사업명 머리줄 아래로 묶어서
  const body = u.biz ? newest(list) : txAgg(list, txBizOf, txBizOf).sort(byName).map(b => `<tr class="txh clk" data-act="txbiz" data-k="${esc(b.k)}"><td colspan="${cols - 1}"><b>${esc(b.n)}</b> <span class="muted">${cnt(b.cnt)}</span></td><td class="num"><b>${won(b.amt)}</b></td></tr>${newest(b.rows)}`).join('');
  const bizBtn = (k, n, c, a) => `<button class="txb ${u.biz === k ? 'on' : ''}" data-act="txbiz" data-k="${esc(k)}" aria-pressed="${u.biz === k}"><span class="n">${esc(n)}</span><span class="c">${cnt(c)}</span><span class="a">${won(a)}</span></button>`;
  const chip = (k, n, a) => `<button class="txchip ${u.code === k ? 'on' : ''}" data-act="txcode" data-k="${esc(k)}" aria-pressed="${u.code === k}">${esc(n)} <b>${won(a)}</b></button>`;
  const chartBase = found.filter(t => inBiz(t) && inCode(t));
  const top = txAgg(list, t => (t.vendor || t.memo || '(내용 없음)').slice(0, 22), t => (t.vendor || t.memo || '(내용 없음)').slice(0, 22)).sort((a, b) => b.amt - a.amt).slice(0, 8), topMax = top.length ? top[0].amt : 1;
  return `<div class="row noprint txbar-top">
      <input type="search" data-txf="q" data-nav="txq" value="${esc(u.q)}" placeholder="사업명 · 내용 · 금액 · 지급번호 검색" class="txq">
      <label class="muted">월 <select class="fsel" data-txf="month"><option value="">전체</option>${MON.map((m, i) => `<option value="${i}" ${u.month === i ? 'selected' : ''}>${m}</option>`).join('')}</select></label>
      <span class="spacer"></span>
      <button class="btn sm" data-act="txpick">내역 불러오기</button><button class="btn sm danger" data-act="txclear">내역 지우기</button></div>
    <div class="txsplit">
      <div class="card txside"><h2>사업명 <span class="muted" style="font-weight:400;font-size:12px">${bizs.length}개</span></h2><div class="txblist">${bizBtn('', '전체 사업', base.length, sum(base, t => t.amt))}${bizs.map(b => bizBtn(b.k, b.n, b.cnt, b.amt)).join('')}</div></div>
      <div class="card txmain"><div class="txhead"><h2>${esc(u.biz || '전체 사업')}</h2><div class="txsum"><b>${won(total)}원</b> <span class="muted">${u.month != null ? MON[u.month] + ' · ' : ''}${cnt(list.length)}</span></div></div>
        <div class="txchips">${chip('', '전체', sum(mine, t => t.amt))}${codes.map(c => chip(c.k, c.n, c.amt)).join('')}</div>
        <div class="tbl-wrap fit-tx"><table class="t txt"><thead><tr><th>지급일</th><th>내용</th>${hasV ? '<th>거래처</th>' : ''}<th>통계목</th><th>금액</th></tr></thead><tbody>${body || `<tr><td colspan="${cols}" class="empty">조건에 맞는 내역이 없습니다</td></tr>`}</tbody></table></div></div></div>
    <div class="txgrid">
      <div class="card" style="margin:0"><h2>월별 지출 <span class="muted" style="font-weight:400;font-size:12px">${esc(u.biz || '전체 사업')} · 막대를 누르면 그 달만 봅니다</span></h2>${txMonthChart(chartBase, u.month)}</div>
      <div class="card" style="margin:0"><h2>많이 쓴 곳 <span class="muted" style="font-weight:400;font-size:12px">${hasV ? '거래처' : '내용'} 기준 상위 8</span></h2>
        ${top.map(r => `<div class="usage"><div class="un" title="${esc(r.n)}">${esc(r.n)}</div><div class="bar"><span class="seg paid" style="width:${Math.max(0, r.amt / topMax * 100).toFixed(1)}%"></span></div><div class="uv"><b>${won(r.amt)}</b><span class="muted"> ${pct(r.amt, total).toFixed(0)}%</span></div></div>`).join('') || '<div class="empty">내역이 없습니다</div>'}</div></div>`;
}
function txRedraw() {   // 사업 목록의 스크롤 위치는 유지
  const o = $('#p-daily .txblist'), y = o ? o.scrollTop : 0; UI._noKeep = true; renderDaily(); const n = $('#p-daily .txblist'); if (n) n.scrollTop = y;
}
$('#p-daily').addEventListener('change', e => {
  if (e.target.dataset.txf !== 'month') return; UI.tx.month = e.target.value === '' ? null : +e.target.value; txRedraw();
});
$('#p-daily').addEventListener('input', e => { if (e.target.dataset.txf !== 'q') return; UI.tx.q = e.target.value;
  // 검색창은 그대로 두고 아래 결과만 바꾼다(다시 그리면 한글 입력이 끊긴다)
  const T = document.createElement('div'); T.innerHTML = dailyTxTab(); ['.txsplit', '.txgrid'].forEach(k => { const o = $('#p-daily ' + k), n = T.querySelector(k); if (o && n) o.replaceWith(n); });
});
$('#p-daily').addEventListener('click', e => {
  const b = e.target.closest('[data-act]'); if (!b) return; const a = b.dataset.act;
  if (a === 'txbiz') { UI.tx.biz = b.dataset.k; UI.tx.code = ''; txRedraw(); }
  else if (a === 'gotx') { UI.tx = { ...txNew(), biz: b.dataset.b, code: b.dataset.k }; UI.dsub = 'tx'; UI._noKeep = true; renderDaily(); window.scrollTo(0, 0); }
  else if (a === 'txcode') { UI.tx.code = b.dataset.k; txRedraw(); }
  else if (a === 'txmonth') { UI.tx.month = UI.tx.month === +b.dataset.m ? null : +b.dataset.m; txRedraw(); }
  else if (a === 'txpick') pickFiles('.xlsx,.xlsm,.xls', 'tx');
  else if (a === 'txclear') { if (confirm(`불러온 지급명령 내역 ${(S.tx || []).length.toLocaleString('ko-KR')}건을 모두 지웁니다. 계속할까요?`)) { S.tx = []; UI.tx = txNew(); save(); renderDaily(); } }
});
