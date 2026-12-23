/* ===== 일상경비 집행현황 탭 ===== */
function openDlg(html, onMount) {
  const d = $('#dlg'); d.innerHTML = html;
  d.onclose = null;
  /* 아래쪽 버튼 줄은 창이 길어져도 잘리지 않게 바닥에 붙여 둔다 */
  [...d.children].filter(x => !x.matches('h3,p,.muted')).slice(-1).forEach(x => { if (x.querySelector('button') && !x.querySelector('input,textarea,select,table')) x.classList.add('dlg-foot'); });
  if (!d.open) d.showModal();
  d.scrollTop = 0;
  onMount && onMount(d);
  return d;
}
function closeDlg() { const d = $('#dlg'); if (d.open) d.close(); }
/* 창 바깥(어두운 부분)을 '눌렀다 떼야' 닫힘. 창 안쪽 여백을 누르거나, 글자를 끌어서 선택하다가 바깥에서 마우스를 놓아도 닫히지 않음 */
let dlgDownOutside = false;
const outsideDlg = (d, e) => { const r = d.getBoundingClientRect(); return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom; };
$('#dlg').addEventListener('pointerdown', e => { const d = $('#dlg'); dlgDownOutside = e.target === d && outsideDlg(d, e); });
$('#dlg').addEventListener('click', e => { const d = $('#dlg'); if (e.target === d && dlgDownOutside && outsideDlg(d, e)) closeDlg(); dlgDownOutside = false; });

function barHTML(paid, sch, budget, opt = {}) {
  // 앱 전체에서 같은 막대: 파랑=지출, 줄무늬=지급예정, 세로선=경과율, 95% 이상·초과=빨강
  if (!(budget > 0)) return `<div class="ezbar${opt.lg ? ' big' : ''}"></div>`;
  const rate = pct(paid, budget), el = elapsed(), th = thr();
  const over = paid > budget || paid + sch > budget || rate >= th.hot;
  const tip = `지출 ${won(paid)}원 (${pct1(rate)})` + (sch ? `\n지급예정 ${won(sch)}원` : '') +
    (opt.res != null ? `\n교부(결의) ${won(opt.res)}원 · 교부잔액 ${won(opt.res - paid)}원` : '') + `\n잔액 ${won(budget - paid)}원` + (sch ? `\n예정 반영 잔액 ${won(budget - paid - sch)}원 · 집행률 ${pct1(pct(paid + sch, budget))}` : '');
  return easyBar({ rate, gap: sch, budget, noMark: !!opt.noMark, res: opt.res }, el, !!opt.lg, over ? 'bad' : '', true, tip);
}
function statusBadges(l) {
  const c = calc(l); let h = '';
  if (l.budget > 0 && l.spent > l.budget) h += '<span class="badge bad">초과</span>';
  else if (l.budget > 0 && c.rateAll >= 99.5) h += '<span class="badge good">소진</span>';
  else if (l.budget > 0 && elapsed() - c.rateAll > 20) h += '<span class="badge warn" data-tip="기준일 경과율보다 집행률이 20%p 이상 낮습니다(불용 우려)">집행 저조</span>';
  return h;
}

/* 지금 확인할 것: 중요도 순 */
function dailyAlerts() {
  const el = elapsed(), out = [];
  for (const l of visLines()) {
    if (!(l.budget > 0)) continue; const c = calc(l); const remAfter = c.remainAfter, sch = c.sch;
    if (l.spent + sch > l.budget) out.push({ sev: 3, tag: '초과', title: l.label + ' (' + l.group + ')', detail: `예정까지 반영하면 <b class="neg">${won(l.spent + sch - l.budget)}원 초과</b> · 예산 ${won(l.budget)}원`, act: 'goline', id: l.id, w: l.spent + sch - l.budget });
    else if (remAfter / l.budget <= (100 - thr().hot) / 100) out.push({ sev: 2, tag: '거의 소진', title: l.label + ' (' + l.group + ')', detail: `잔액 <b>${won(remAfter)}원</b> (${pct1(pct(remAfter, l.budget))}) — 집행률 ${pct1(c.rateAll)}`, act: 'goline', id: l.id, w: 1e9 - remAfter });
    else if (el - c.rateAll > thr().low) out.push({ sev: 1, tag: '집행 저조', title: l.label + ' (' + l.group + ')', detail: `집행률 ${pct1(c.rateAll)} · 경과율 ${pct1(el)} — 잔액 <b>${won(remAfter)}원</b> 불용 우려`, act: 'goline', id: l.id, w: remAfter });
    if (sch > 0) out.push({ sev: 1, tag: '지급예정', title: l.label + ' (' + l.group + ')', detail: `<b>${won(sch)}원</b> — ${esc((l.scheduled || []).map(x => x.text).filter(Boolean).join(', ') || '내용 미입력')}`, act: 'goline', id: l.id, w: sch });
  }
  for (const t of todoSummary()) {
    if (t.unpaid) out.push({ sev: 2, tag: '미납', title: t.nm + ' 미납 ' + t.unpaid + '건', detail: `고지서는 받았지만 납부 전 · 합계 <b>${won(t.amt)}원</b>`, act: 'goutil', cat: t.k, w: t.amt });
    if (t.missing) out.push({ sev: 1, tag: '미수령', title: t.nm + ' 고지서 미수령 ' + t.missing + '건', detail: '지난 달까지 아직 받지 못한 고지서', act: 'goutil', cat: t.k, w: t.missing });
  }
  return out.sort((a, b) => b.sev - a.sev || b.w - a.w).slice(0, 30);
}
function goLine(id) {
  if (UI.dsub !== 'table') { UI.dsub = 'table'; renderDaily(); }
  const tr = document.querySelector(`tr[data-rowid="${id}"]`); if (!tr) return;
  tr.scrollIntoView({ behavior: 'smooth', block: 'center' }); tr.classList.add('flash'); setTimeout(() => tr.classList.remove('flash'), 1800);
}

/* 비고를 '용도' 조각으로 나눠 한눈에: 쉼표·슬래시로 구분, 금액은 굵게 */
function noteChips(text, extraSched) {
  const parts = String(text || '').split(/\s*(?:,\s+|\s\/\s|\n|，|;\s+)\s*/).map(x => x.trim()).filter(Boolean);
  const fmt = t => esc(t).replace(/(\d[\d,]*\s*(?:만원|천원|원))/g, '<b class="amt">$1</b>');
  const chips = parts.map(t => `<span class="nchip">${fmt(t)}</span>`);
  (extraSched || []).forEach(x => chips.push(`<span class="nchip sch">예정 · ${esc(x.text || '')} <b class="amt">${won(x.amount)}원</b></span>`));
  return chips.join('') || '<span class="muted">비고 없음</span>';
}
function goNote(id) {
  UI.dsub = 'table'; UI._noKeep = true; renderDaily();
  const el = document.querySelector(`textarea[data-f=note][data-id="${id}"]`); if (!el) return;
  el.scrollIntoView({ block: 'center' }); el.focus();
  const tr = el.closest('tr'); tr && tr.classList.add('flash'); setTimeout(() => tr && tr.classList.remove('flash'), 1800);
}
function memoCardHTML() { return `<div class="card" style="margin-top:12px;padding:12px 16px"><h2 style="margin-bottom:6px">지급예정·메모 <span class="muted" style="font-weight:400;font-size:12px">(전체 공통 메모)</span></h2><textarea class="cellin" data-f="gmemo" rows="2" style="width:100%;text-align:left;border-color:var(--edge-dark)" placeholder="예: 남중마트 미납 759,690원, 지성솔루션 토너 490,000원">${esc(S.memo)}</textarea></div>`; }
function welcomeHTML() {
  return `<div class="card" style="text-align:center;padding:40px 20px"><h2 style="font-size:18px">처음 오셨네요 — 파일을 끌어 놓아 시작하세요</h2>
    <p class="sub">기존에 쓰던 <b>엑셀</b>(일상경비 집행현황 · 공공요금 · 통계목별 조회=실집행액)과 <b>합본예산서 PDF</b>를 이 창에 끌어 놓으면 종류를 자동으로 알아보고 채워 줍니다.</p>
    <div class="drop" style="max-width:560px;margin:14px auto"><div style="font-size:15px;font-weight:600">파일을 이 창 아무 곳에나 끌어 놓거나</div>
      <div class="row" style="justify-content:center;margin:10px 0"><button class="btn primary" data-act="pickany">파일 선택 (탐색기 열기)</button><button class="btn" data-act="addline">＋ 직접 행 추가</button></div></div>
    <p class="muted" style="margin:0">일상경비 엑셀은 '사무관리비' 탭, 공공요금 엑셀은 '${esc(S.year)}' 탭이 있으면 됩니다. 여러 파일을 한꺼번에 놓아도 됩니다.</p></div>`;
}
/* 현황 탭: 잔액을 숫자로 한눈에 */
/* ===== 원그래프(도넛): 집행 내역 구성 + 퍼센트 ===== */
const DONUT_COLORS = ['#2a78d6', '#eb6834', '#1baf7a', '#eda100', '#6250d6', '#e87ba4', '#e34948']
const DONUT_DARK = ['#3987e5', '#d95926', '#199e70', '#c98500', '#9085e9', '#d55181', '#e66767'];
function isDarkUI() { const t = document.documentElement.dataset.theme; return t === 'dark' || (!t && window.matchMedia && matchMedia('(prefers-color-scheme: dark)').matches); }
function dcol(i) { return (isDarkUI() ? DONUT_DARK : DONUT_COLORS)[i]; };
function donutSVG(items, centerTop, centerSub) {
  const total = sum(items, x => x.v) || 1, R = 62, C = 2 * Math.PI * R; let off = 0;
  const segs = items.filter(x => x.v > 0).map(x => {
    const len = x.v / total * C, gap = items.filter(y => y.v > 0).length > 1 ? 2.5 : 0, dash = Math.max(len - gap, 0.6);
    const s = `<circle class="dseg" cx="80" cy="80" r="${R}" fill="none" stroke="${x.color}" stroke-width="20" stroke-dasharray="${dash.toFixed(2)} ${(C - dash).toFixed(2)}" stroke-dashoffset="${(-off).toFixed(2)}" transform="rotate(-90 80 80)" data-tip="${esc(x.name)}\n${won(x.v)}원 (${pct1(x.v / total * 100)})"/>`;
    off += len; return s;
  }).join('');
  return `<svg class="donut" viewBox="0 0 160 160" role="img" aria-label="집행 내역 원그래프"><circle cx="80" cy="80" r="${R}" fill="none" stroke="var(--track)" stroke-width="20"/>${segs}
    <text x="80" y="76" text-anchor="middle" style="font-size:20px;font-weight:800;fill:var(--text)">${esc(centerTop)}</text><text x="80" y="96" text-anchor="middle" style="font-size:11px;fill:var(--text-2)">${esc(centerSub)}</text></svg>`;
}
function donutData(mode, T) {
  if (mode === 'rate') {
    const c = Math.max(0, T.budget - T.spent - T.sch);
    return { items: [{ name: '지출', v: T.spent, color: 'var(--accent)' }, { name: '지급예정', v: T.sch, color: 'var(--sched)' }, { name: '남은 잔액', v: c, color: '#9aa3b2' }], top: pct1(T.rate), sub: '집행률', total: T.budget };
  }
  if (mode === 'biz') {
    const rows = visLines().filter(l => l.spent > 0).map(l => ({ name: l.label, v: l.spent })).sort((a, b) => b.v - a.v);
    const top = rows.slice(0, 5), rest = sum(rows.slice(5), x => x.v);
    const items = top.map((x, i) => ({ ...x, color: dcol(i) })); if (rest > 0) items.push({ name: '기타 ' + (rows.length - 5) + '개', v: rest, color: '#9aa3b2' });
    return { items, top: won(T.spent / 1e6 | 0) + '백만', sub: '지출 합계', total: T.spent };
  }
  const items = GROUPS.map((g, i) => ({ name: g, v: sum(visLines().filter(l => l.group === g), l => l.spent), color: dcol(i) })).filter(x => x.v > 0);
  return { items, top: won(T.spent / 1e6 | 0) + '백만', sub: '지출 합계', total: T.spent };
}
function donutCard(T) {
  const mode = UI.donut || 'group'; const d = donutData(mode, T);
  const tot = sum(d.items, x => x.v) || 1;
  return `<div class="card donutc"><div class="row" style="justify-content:space-between;margin-bottom:6px"><h2 style="margin:0">집행 내역</h2>
    <div class="pills noprint" role="group" aria-label="원그래프 기준">${[['group', '구분별'], ['biz', '사업별'], ['rate', '예산 대비']].map(([k, n]) => `<button class="pill sm" aria-pressed="${mode === k}" data-act="donut" data-v="${k}">${n}</button>`).join('')}</div></div>
    <div class="donutwrap">${donutSVG(d.items, d.top, d.sub)}
      <div class="dleg">${d.items.map(x => `<div class="dl"><i style="background:${x.color}"></i><span class="dn" title="${esc(x.name)}">${esc(x.name)}</span><b class="dp">${pct1(x.v / tot * 100)}</b><span class="dv">${won(x.v)}</span></div>`).join('') || '<div class="muted">집행 내역이 없습니다</div>'}</div></div></div>`;
}

/* 현황 탭: 사업명과 남은 잔액이 가장 잘 보이게 */
function remCls(l) { const c = calc(l); if (l.budget <= 0) return ''; if (c.remainAfter < 0) return 'rem-bad'; if (c.remainAfter / l.budget <= 0.05) return 'rem-low'; return ''; }
function nowBarCell(spent, sch, budget, rate, el, res) {
  const th = thr(), over = budget > 0 && (rate >= th.hot || spent + sch > budget), lag = budget > 0 && !over && rate < el - th.low;
  const want = budget * Math.min(100, el) / 100;
  const tip = `지출 ${won(spent)}원 (${pct1(rate)})${sch ? `\n지급예정 ${won(sch)}원` : ''}${res != null ? `\n교부(결의) ${won(res)}원 · 교부잔액 ${won(res - spent)}원` : ''}\n지금쯤(경과율 ${pct1(el)}) ${won(want)}원은 써야 하는 기준${lag ? `\n→ ${won(Math.max(0, want - spent))}원 부족` : ''}`;
  return `<div class="nowbar" data-tip="${esc(tip)}">${easyBar({ rate, gap: sch, budget, res }, el, false, over ? 'bad' : '', !lag)}<b class="${over ? 'ov' : lag ? 'lg' : ''}">${pct1(rate)}</b></div>`;
}
/* 일상경비 항목을 사업명(가나다순)으로 묶는다. 사업 안에서는 과목 순서 */
function linesByBiz(lines) {
  const m = new Map();
  lines.forEach(l => { const n = (l.biz || l.label || '(사업명 없음)').trim(), k = normName(n) || n; if (!m.has(k)) m.set(k, { k, n, Ls: [] }); m.get(k).Ls.push(l); });
  return [...m.values()].map(b => ({ ...b, Ls: b.Ls.slice().sort((x, y) => GROUPS.indexOf(x.group) - GROUPS.indexOf(y.group)) })).sort((a, b) => a.n.localeCompare(b.n, 'ko'));
}
/* 항목 이름이 사업명·과목명과 다를 때만 덧붙인다 */
const lineSub = (l, n) => l.label && normName(l.label) !== normName(n) && l.label !== l.group ? `<span class="lsub">${esc(l.label)}</span>` : '';
function dailyNow(T, el, diff, alerts) {
  const TG = groupGrant(visLines());
  const tipG = x => `예산 ${won(x.budget)}원 · 실집행 ${won(x.spent)}원${x.sch ? ` · 지급예정 ${won(x.sch)}원` : ''}`;
  const chips = l => (l.note || (l.scheduled || []).length) ? `<div class="nchips inl" data-act="gonote" data-id="${l.id}" data-tip="누르면 비고를 고칠 수 있어요">${noteChips(l.note, l.scheduled)}</div>` : '';
  const gtag = l => `<span class="gtag gc${GROUPS.indexOf(l.group)}">${l.group}</span>`;
  const lineTr = (l, cls, nm) => { const c = calc(l), lg = lineGrant(l); return `<tr class="clk ${cls} ${remCls(l)}" data-act="goline" data-id="${l.id}" data-tip="${esc(`${tipG({ budget: l.budget, spent: l.spent, sch: c.sch })}${lg ? ` · 교부 ${won(lg.res)}원 · 교부잔액 ${won(lg.remain)}원` : ''}${c.sch ? ` · 예정 반영 잔액 ${won(c.remainAfter)}원` : ''}`)}"><td class="nm2">${nm}${statusBadges(l)}${chips(l)}</td><td class="num bud">${won(l.budget)}</td><td class="num remv ${c.remain < 0 ? 'neg' : ''}">${won(c.remain)}</td><td class="pcol">${nowBarCell(l.spent, c.sch, l.budget, c.rate, el, lg ? lg.res : undefined)}</td></tr>`; };
  // 사업명으로 묶고 그 아래에 과목별 줄. 과목이 하나뿐인 사업은 한 줄로 보인다.
  const rows = linesByBiz(visLines().filter(l => !UI.gf || l.group === UI.gf)).map(({ k, n, Ls }) => {
    if (Ls.length === 1) return lineTr(Ls[0], 'bzr', `<b class="gname">${esc(n)}</b>${gtag(Ls[0])}${lineSub(Ls[0], n)}${txGoBtn(n, Ls[0].code)}`);
    const gt = groupTotals(Ls), gg = groupGrant(Ls), col = !!(UI.gcol || {})[k];
    return `<tr class="grp bzr clk" data-act="gtoggle" data-g="${esc(k)}" data-tip="${esc(tipG(gt))}\n${col ? '누르면 과목별 줄을 펼칩니다' : '누르면 과목별 줄을 접습니다'}"><td class="nm2"><b class="gname"><span class="car">${col ? '▸' : '▾'}</span>${esc(n)}</b>${txGoBtn(n)}</td><td class="num bud">${won(gt.budget)}</td><td class="num remv ${gt.remain < 0 ? 'neg' : ''}">${won(gt.remain)}</td><td class="pcol">${nowBarCell(gt.spent, gt.sch, gt.budget, gt.rate, el, gg ? gg.res : undefined)}</td></tr>` +
      (col ? '' : Ls.map(l => lineTr(l, 'bzs', gtag(l) + lineSub(l, n) + txGoBtn(n, l.code))).join(''));
  }).join('');
  const nAl = UI.alertsAll ? 99 : 3;
  return alertBar(alerts) + dashStrip(T, el, diff, alerts) + `<div class="now">
    <div class="now-l"><div class="now-legend"><span><i class="l1"></i>쓴 돈</span>${TG ? '<span><i class="l6"></i>교부받고 아직 안 쓴 돈</span>' : ''}<span><i class="l4"></i>오늘까지 지난 기간(${pct1(el)})</span><span class="muted">막대에 마우스를 올리면 자세한 설명</span></div>${UI.gf ? `<div class="gfbar noprint"><span class="pillf">보는 중: <b>${UI.gf}</b></span><button class="btn sm" data-act="gfilter" data-g="${UI.gf}">전체 보기</button></div>` : ''}<div class="tbl-wrap fit fit-now"><table class="t nowt"><colgroup><col><col style="width:160px"><col style="width:200px"><col style="width:40%"></colgroup><thead><tr><th>사업명</th><th>예산액</th><th>잔액</th><th>집행률(%)</th></tr></thead><tbody>${rows}
      <tr class="tot"><td class="nm2">전체 합계${hiddenNote()}</td><td class="num bud">${won(T.budget)}</td><td class="num remv">${won(T.remain)}</td><td class="pcol">${nowBarCell(T.spent, T.sch, T.budget, T.rate, el, TG ? TG.res : undefined)}</td></tr></tbody></table></div></div>
    ${memoCardHTML()}</div>`;
}

/* 지금 확인할 것: 표를 가리지 않도록 맨 위 한 줄 알림 + 눌러서 보는 팝업 */
function alertBar(alerts) {
  if (!alerts.length || UI.abarOff) return '';
  const top = alerts[0], sev = alerts.some(a => a.sev >= 3) ? 'bad' : 'warn';
  return `<div class="abar ${sev} noprint" role="status"><span class="badge ${top.sev >= 3 ? 'bad' : 'warn'}">${top.tag}</span><span class="ab-t"><b>지금 확인할 것 ${alerts.length}건</b> · ${esc(top.title)}${alerts.length > 1 ? ` 외 ${alerts.length - 1}건` : ''}</span><button class="btn sm" data-act="alertdlg">모두 보기</button><button class="ab-x" data-act="abaroff" aria-label="알림 닫기" data-tip="이번 실행 동안 숨깁니다">✕</button></div>`;
}
function alertDialog() {
  const al = dailyAlerts();
  openDlg(`<h3>지금 확인할 것 <span class="muted" style="font-size:13px">${al.length}건</span></h3><div class="aldlg">${al.map((x, i) => `<div class="alert sev${x.sev} one"><span class="badge ${x.sev >= 3 ? 'bad' : x.sev === 2 ? 'warn' : 'gray'}">${x.tag}</span><span class="al-main"><b>${esc(x.title)}</b><span class="al-d">${x.detail || ''}</span></span><button class="btn sm" data-ai="${i}">보기</button></div>`).join('') || '<div class="empty">✓ 확인할 항목이 없습니다</div>'}</div><div class="row" style="justify-content:flex-end;margin-top:10px"><button class="btn" data-ai="x">닫기</button></div>`, d => {
    d.onclick = e => { const b = e.target.closest('[data-ai]'); if (!b) return; closeDlg(); const x = al[+b.dataset.ai]; if (!x) return;
      const t = document.createElement('button'); t.dataset.act = x.act; t.dataset.id = x.id || ''; t.dataset.cat = x.cat || ''; t.hidden = true; $('#p-daily').appendChild(t); t.click(); t.remove(); };
  });
}

/* 분석 · 연말 예상: 지금 속도로 쓰면 연말에 얼마가 남는가 (현황에 없는 정보만) */
function projOf(budget, spent, el) {
  const e = Math.max(el, 1), proj = Math.max(spent, spent / e * 100);   // 지금까지 쓴 속도가 연말까지 이어진다고 가정
  return { proj, left: budget - proj, rate: budget > 0 ? proj / budget * 100 : 0 };
}
function dailyAnalysisTab(T, el) {
  const all = visLines().filter(l => l.budget > 0), pj = l => projOf(l.budget, l.spent, el);
  const gcards = GROUPS.map((g, gi) => { const Ls = all.filter(l => l.group === g); if (!Ls.length) return '';
    const b = sum(Ls, l => l.budget), sp = sum(Ls, l => l.spent), p = projOf(b, sp, el);
    return `<div class="card g4 gc${gi}" style="cursor:default"><div class="g4-h"><span class="g4-n">${g}</span></div>
      <div class="g4-k">지금 속도로 쓰면 연말에</div><div class="g4-v ${p.left < 0 ? 'neg' : ''}">${won(Math.abs(p.left))}<small>원 ${p.left < 0 ? '부족' : '남음(불용)'}</small></div>
      <div class="g4g"><div class="g4s"><span>예산</span><b>${won(b)}</b></div><div class="g4s"><span>연말 예상 집행</span><b>${won(p.proj)}</b></div></div></div>`; }).join('');
  const rows = [...all].map(l => ({ l, p: pj(l) })).sort((a, b) => b.p.left - a.p.left);
  const tr = ({ l, p }) => { const cur = pct(l.spent, l.budget), pr = Math.min(100, p.rate), over = p.left < 0;
    return `<tr class="clk" data-act="goline" data-id="${l.id}"><td class="nm2">${esc(l.label)}<span class="hint">${l.group}</span></td><td class="num bud">${won(l.budget)}</td><td class="num">${won(p.proj)}</td>
      <td class="num remv ${over ? 'neg' : ''}">${over ? '−' : ''}${won(Math.abs(p.left))}</td>
      <td class="pcol"><div class="nowbar"><div class="ezbar"><i class="f" style="width:${Math.min(100, cur).toFixed(1)}%"></i><i class="rs" style="left:${Math.min(100, cur).toFixed(1)}%;width:${Math.max(0, pr - Math.min(100, cur)).toFixed(1)}%"></i></div><b class="${over ? 'ov' : ''}">${pct1(p.rate)}</b></div></td></tr>`; };
  const top = txTopHTML();
  return `<div class="g4row" style="grid-template-columns:repeat(4,minmax(0,1fr));margin-top:12px">${gcards}</div>
    <div class="card" style="margin-top:12px"><h2 style="margin-bottom:2px">사업별 연말 예상 <span class="muted" style="font-weight:400;font-size:12px">지금까지 쓴 속도(경과율 ${pct1(el)})가 연말까지 이어진다고 가정한 계산입니다 · 불용 우려가 큰 사업부터</span></h2>
      <div class="now-legend"><span><i class="l1"></i>지금까지 쓴 돈</span><span><i class="l6"></i>연말까지 더 쓸 것으로 예상되는 돈</span><span class="muted">행을 누르면 입력 표에서 고칠 수 있어요</span></div>
      <div class="tbl-wrap"><table class="t nowt"><colgroup><col><col style="width:150px"><col style="width:150px"><col style="width:170px"><col style="width:36%"></colgroup><thead><tr><th>사업명</th><th>예산액</th><th>연말 예상 집행</th><th>예상 불용(−=부족)</th><th>예상 집행률(%)</th></tr></thead><tbody>${rows.map(tr).join('')}</tbody></table></div></div>${top}`;
}
function txTopHTML() {
  const tx = (typeof S !== 'undefined' && S.tx) || []; if (!tx.length) return `<div class="card muted" style="margin-top:12px;padding:12px 16px">월별 지출·많이 쓴 곳 TOP은 [지출 내역] 탭에서 지급명령 건별 엑셀을 불러오면 볼 수 있어요.</div>`;
  const m = {}; tx.forEach(t => { const k = t.vendor || t.memo || '(미상)'; m[k] = (m[k] || 0) + (t.amt || 0); });
  const top = Object.entries(m).sort((a, b) => b[1] - a[1]).slice(0, 8), mx = top[0] ? top[0][1] : 1;
  return `<div class="card" style="margin-top:12px"><h2>많이 쓴 곳 TOP 8 <span class="muted" style="font-weight:400;font-size:12px">지출 내역 자료 기준 · 자세한 건별 목록은 [지출 내역] 탭</span></h2>${top.map(([k, v]) => `<div class="row" style="gap:10px;margin:4px 0"><span style="width:220px;font-weight:700;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(k)}</span><div class="ezbar" style="flex:1"><i class="f" style="width:${(v / mx * 100).toFixed(1)}%"></i></div><b class="num" style="width:120px;text-align:right">${won(v)}</b></div>`).join('')}</div>`;
}

/* (옛) 그래프 탭 */
function dailyChartTab(T, el) {
  const byG = g => visLines().filter(l => l.group === g);
  let h = `<div class="gcards" style="margin-top:0">${GROUPS.map(g => {
    const Ls = byG(g); if (!Ls.length) return ''; const gt = groupTotals(Ls); const gd = gt.rate - el;
    return `<div class="kpi gcard"><div class="row" style="justify-content:space-between"><b>${g}</b><span class="pace ${gd < -10 ? 'slow' : gd > 5 ? 'fast' : 'ok'}" data-tip="기준일 경과율(${pct1(el)})과의 차이">${gd >= 0 ? '▲' : '▼'} ${Math.abs(gd).toFixed(0)}%p</span></div>
      <div class="g-v">${pct1(gt.rate)}</div>${barHTML(gt.spent, gt.sch, gt.budget)}
      <div class="g-s"><span>지출 ${won(gt.spent)}</span><span>예산 ${won(gt.budget)}</span></div>
      <div class="g-r ${gt.remain < 0 ? 'neg' : ''}">잔액 <b>${won(gt.remain)}원</b>${gt.sch ? `<span class="muted"> · 예정 반영 ${won(gt.remainAfter)}</span>` : ''}</div></div>`;
  }).join('')}</div>
  <div class="card">
    <div class="row" style="justify-content:space-between;margin-bottom:6px"><h2 style="margin:0">항목별 집행률</h2>
      <div class="pills noprint" role="group" aria-label="정렬">${[['group', '구분별'], ['low', '집행률 낮은 순'], ['rem', '잔액 적은 순']].map(([k, n]) => `<button class="pill" aria-pressed="${UI.dailySort === k}" data-act="sortd" data-v="${k}">${n}</button>`).join('')}</div></div>
    <div class="legend"><span><i class="lg-paid"></i>지출액</span><span><i class="lg-sch"></i>지급예정</span><span><i class="lg-rem"></i>잔액</span><span><i class="lg-mark"></i>기준일 경과율 ${pct1(el)}</span></div>`;
  const chartRow = (l, tag) => { const c = calc(l); const bad = l.budget > 0 && c.rateAll >= 100, low = !bad && l.budget > 0 && el - c.rateAll > 20;
    return `<div class="chart-row clickable ${bad ? 'is-bad' : low ? 'is-low' : ''}" data-act="goline" data-id="${l.id}"><div class="nm" title="${esc(l.label)}">${tag ? `<span class="gtag">${esc(l.group)}</span>` : ''}${esc(l.label)}${statusBadges(l)}</div>${barHTML(l.spent, c.sch, l.budget)}
      <div class="st"><b class="pct ${bad ? 'neg' : ''}">${pct1(c.rate)}</b><span class="rem">잔액 ${won(c.remain)}</span></div></div>`; };
  if (UI.dailySort === 'group') {
    for (const g of GROUPS) { const Ls = byG(g); if (!Ls.length) continue; const gt = groupTotals(Ls);
      h += `<div class="chart-group"><span>${g}</span><span class="muted">지출 ${won(gt.spent)} / 예산 ${won(gt.budget)}원 · <b>${pct1(gt.rate)}</b></span></div>` + Ls.map(l => chartRow(l, false)).join(''); }
  } else {
    const key = UI.dailySort === 'low' ? l => calc(l).rateAll : l => calc(l).remainAfter;
    h += [...visLines()].sort((x, y) => key(x) - key(y)).map(l => chartRow(l, true)).join('');
  }
  return h + '</div>';
}
function renderDaily() {
  const P = $('#p-daily'); const snap = scrollSnap(P);
  if (!S.lines.length && (S.tx || []).length) { UI.dsub = 'tx'; P.innerHTML = `<div class="note-box noprint" style="margin-top:12px">예산·잔액까지 보려면 [파일 불러오기]에서 통계목별 조회 엑셀을 넣어 주세요. 지출 내역은 지금 바로 볼 수 있습니다.</div>` + dailyTxTab(); scrollRestore(P, snap); restoreFocus(); return; }
  if (!S.lines.length) { P.innerHTML = welcomeHTML(); return; }
  if (!visLines().length) { P.innerHTML = `<div class="card"><div class="empty">모든 항목이 숨겨져 있습니다.<br><br><button class="btn primary" data-act="editlist">목록 편집</button></div></div>`; return; }
  const T = groupTotals(visLines()), el = elapsed(), diff = T.rate - el;
  UI.dailySort = UI.dailySort || 'group'; UI.dsub = UI.dsub || 'now'; UI.alertsAll = !!UI.alertsAll;
  const SUBS = [['now', '현황 · 잔액'], ['chart', '분석 · 연말 예상'], ['tx', '지출 내역'], ['table', '입력 표']];
  let h = `<div class="row noprint subbar">
    <div class="pills subtabs" role="tablist">${SUBS.map(([k, n]) => `<button class="pill" role="tab" aria-pressed="${UI.dsub === k}" data-act="dsub" data-v="${k}">${n}</button>`).join('')}</div>
    <span class="spacer"></span><span class="muted">${esc(S.year)}년 · ${esc(S.asOf)} 기준</span>
    <button class="btn sm" data-act="editlist" data-tip="안 쓰는 항목은 숨기고 보고 싶은 것만 고릅니다">목록 편집${S.lines.some(l => l.hidden) ? ` <span class="badge gray">숨김 ${S.lines.filter(l => l.hidden).length}</span>` : ''}</button><button class="btn sm" data-act="addline">＋ 행 추가</button><button class="btn sm" data-act="copytsv" data-tip="엑셀·한글에 붙여넣을 수 있게 표를 복사합니다">표 복사</button><button class="btn sm" data-act="print">인쇄</button>
  </div>`;
  if (UI.dsub === 'now') h += dailyNow(T, el, diff, dailyAlerts());
  else if (UI.dsub === 'tx') h += dailyTxTab();
  else if (UI.dsub === 'chart') h += dailyAnalysisTab(T, el);
  else h += dailyTable();
  P.innerHTML = h; $$('textarea.cellin', P).forEach(autoGrow); scrollRestore(P, snap); restoreFocus();
}

function dailyTable() {
  const all = visLines(), T = groupTotals(all), TG = groupGrant(all), byG = g => all.filter(l => l.group === g);
  let h = `<div class="card" id="daily-table">
    <h2>${esc(S.year)} 일상경비 집행현황 <span class="muted" style="font-weight:400;font-size:12px">${esc(S.asOf)} 기준 · 지출액·예산·비고 칸을 눌러 바로 수정 (Enter = 다음 칸)</span></h2>
    <div class="tbl-wrap fit fit-d"><table class="t">
    <thead><tr><th>연번</th><th>사업명</th><th>총예산액</th><th data-tip="원래 예산에서 교부(결의)받은 금액. 비워 두면 e-호조 결의액을 씁니다. 직접 입력하면 그 값이 우선합니다">교부(결의)</th><th>분기별(1/4)</th><th>지출액</th><th>지급예정</th><th>잔액</th><th>집행률</th><th>비고</th><th class="noprint"></th></tr></thead><tbody>`;
  for (const g of GROUPS) {
    const L = byG(g); if (!L.length) continue; const gt = groupTotals(L), gg = groupGrant(L);
    h += `<tr class="grp"><td colspan="2"><b class="gname">${g}</b></td><td class="num">${won(gt.budget)}</td><td class="num">${gg ? won(gg.res) : ''}</td><td class="num">${won(gt.budget / 4)}</td><td class="num">${won(gt.spent)}</td><td class="num">${won(gt.sch)}</td><td class="num ${gt.remain < 0 ? 'neg' : ''}">${won(gt.remain)}</td>
      <td><div class="rate">${barHTML(gt.spent, gt.sch, gt.budget)}<b>${pct1(gt.rate)}</b></div></td><td></td><td class="noprint"></td></tr>`;
    L.forEach((l, i) => {
      const c = calc(l), lg = lineGrant(l); const e = l.ehojo; const unpaid = e ? Math.max(0, (e.commit || 0) - (e.paid || 0)) : 0;
      const sub = (l.group === '업무추진비' || l.group === '여비') ? `<span class="hint">${esc(l.biz)}</span>` : '';
      h += `<tr data-rowid="${l.id}">
        <td style="text-align:center">${i + 1}</td>
        <td class="name">${esc(l.label)}${statusBadges(l)}${sub}</td>
        <td><input class="cellin" data-f="budget" data-id="${l.id}" data-nav="b-${l.id}" value="${won(l.budget)}" inputmode="numeric"></td>
        <td><input class="cellin" data-f="grant" data-id="${l.id}" data-nav="g-${l.id}" value="${l.grant != null ? won(l.grant) : ''}" placeholder="${lg ? won(lg.res) : '-'}" inputmode="numeric" aria-label="${esc(l.label)} 교부(결의)">${lg ? `<span class="hint">${lg.manual ? '직접 입력' : 'e-호조 결의액'} · 교부잔액 ${won(lg.remain)}</span>` : ''}</td>
        <td class="num">${won(l.budget / 4)}</td>
        <td><input class="cellin" data-f="spent" data-id="${l.id}" data-nav="s-${l.id}" value="${won(l.spent)}" inputmode="numeric" aria-label="${esc(l.label)} 지출액">
            ${e ? `<span class="hint num" data-tip="e-호조 ${esc(e.asOf || '')} 기준\n원인행위 ${won(e.commit)}\n결의 ${won(e.resolved)}\n지출 ${won(e.paid)}">e-호조 ${esc((e.asOf || '').slice(5))}</span>` : ''}</td>
        <td class="num"><div class="sch-cell">${c.sch ? won(c.sch) : '<span class="muted">-</span>'}<button class="btn sm noprint" data-act="sch" data-id="${l.id}">${(l.scheduled || []).length ? '✎' : '＋'}</button></div>
            ${unpaid ? `<span class="hint" data-tip="원인행위(계약)는 했지만 아직 지출되지 않은 금액입니다">미지출 계약 ${won(unpaid)}</span>` : ''}</td>
        <td class="num ${c.remain < 0 ? 'neg' : ''}">${won(c.remain)}${c.sch ? `<span class="hint">예정 반영 ${won(c.remainAfter)}</span>` : ''}</td>
        <td><div class="rate">${barHTML(l.spent, c.sch, l.budget)}<b>${pct1(c.rate)}</b></div></td>
        <td class="notecol"><div class="nchips sm">${noteChips(l.note, [])}</div><textarea class="cellin" data-f="note" data-id="${l.id}" rows="1" placeholder="비고 (어떤 항목에 쓰는지)">${esc(l.note)}</textarea>${(l.scheduled || []).length ? `<span class="hint">예정: ${esc(l.scheduled.map(x => x.text + ' ' + won(x.amount)).join(', '))}</span>` : ''}</td>
        <td class="noprint"><button class="btn sm" data-act="editline" data-id="${l.id}" aria-label="행 편집">⚙</button></td></tr>`;
    });
  }
  h += `<tr class="tot"><td colspan="2">합계</td><td class="num">${won(T.budget)}</td><td class="num">${TG ? won(TG.res) : ''}</td><td class="num">${won(T.budget / 4)}</td><td class="num">${won(T.spent)}</td><td class="num">${won(T.sch)}</td><td class="num">${won(T.remain)}</td>
    <td><div class="rate">${barHTML(T.spent, T.sch, T.budget)}<b>${pct1(T.rate)}</b></div></td><td></td><td class="noprint"></td></tr>
  </tbody></table></div></div>`;
  return h;
}

/* 입력 처리 */
$('#p-daily').addEventListener('change', e => {
  const t = e.target, f = t.dataset.f; if (!f) return;
  if (f === 'gmemo') { S.memo = t.value; save(); return; }
  const l = S.lines.find(x => x.id === t.dataset.id); if (!l) return;
  if (f === 'note') { l.note = t.value; save(); autoGrow(t); return; }
  const v = parseNum(t.value);
  if (f === 'grant' && t.value.trim() === '') { l.grant = null; save(); renderDaily(); return; }
  if (v === null || Number.isNaN(v)) { if (t.value.trim() !== '') toast('숫자나 계산식(예: 1,000,000+250,000)만 입력할 수 있습니다'); renderDaily(); return; }
  l[f] = v; save(); renderDaily();
});
$('#p-daily').addEventListener('keydown', e => { if (e.target.matches('input.cellin')) enterNext(e, e.target.dataset.nav.slice(0, 2)); });
$('#p-daily').addEventListener('input', e => { if (e.target.matches('textarea.cellin')) autoGrow(e.target); });
$('#p-daily').addEventListener('focusin', e => { if (e.target.matches('input.cellin')) { const v = parseNum(e.target.value); e.target.value = v == null || isNaN(v) ? '' : String(v); e.target.select(); } });
$('#p-daily').addEventListener('click', e => {
  const b = e.target.closest('[data-act]'); if (!b) return; const a = b.dataset.act;
  if (a === 'sch') schDialog(b.dataset.id);
  else if (a === 'editline') lineDialog(b.dataset.id);
  else if (a === 'addline') lineDialog(null);
  else if (a === 'editlist') listDialog();
  else if (a === 'pickany') pickFiles('.xlsx,.xlsm,.xls,.pdf');
  else if (a === 'dsub') { UI.dsub = b.dataset.v; UI._noKeep = true; renderDaily(); window.scrollTo(0, 0); }
  else if (a === 'donut') { UI.donut = b.dataset.v; UI._noKeep = true; renderDaily(); }
  else if (a === 'alertsall') { UI.alertsAll = !UI.alertsAll; renderDaily(); }
  else if (a === 'sortd') { UI.dailySort = b.dataset.v; UI._noKeep = true; renderDaily(); }
  else if (a === 'alertdlg') alertDialog();
  else if (a === 'abaroff') { UI.abarOff = true; renderDaily(); }
  else if (a === 'gfilter') { UI.gf = UI.gf === b.dataset.g ? null : b.dataset.g; UI._noKeep = true; renderDaily(); }
  else if (a === 'gtoggle') { UI.gcol = UI.gcol || {}; UI.gcol[b.dataset.g] = !UI.gcol[b.dataset.g]; renderDaily(); }
  else if (a === 'g4more') { UI.g4open = UI.g4open || {}; UI.g4open[b.dataset.g] = !UI.g4open[b.dataset.g]; renderDaily(); }
  else if (a === 'goline') goLine(b.dataset.id);
  else if (a === 'gonote') goNote(b.dataset.id);
  else if (a === 'goutil') { const u = UI.util; u.cat = b.dataset.cat; u.sub = 'pay'; u.filter = 'todo'; u.q = ''; u.month = defaultMonth(S.util[u.cat]); showTab('util'); }
  else if (a === 'copytsv') copyText(dailyTSV(), '표를 복사했습니다 — 엑셀·한글에 붙여넣으세요');
  else if (a === 'print') printDaily();
});

function dailyTSV() {
  const rows = [['구분', '연번', '사업명', '총예산액', '분기별', '지출액', '지급예정', '잔액', '집행률', '비고']];
  for (const g of GROUPS) {
    const L = visLines().filter(l => l.group === g); if (!L.length) continue; const gt = groupTotals(L);
    rows.push([g, '', '', gt.budget, Math.round(gt.budget / 4), gt.spent, gt.sch, gt.remain, pct1(gt.rate), '']);
    L.forEach((l, i) => { const c = calc(l); rows.push([g, i + 1, l.label, l.budget, Math.round(l.budget / 4), l.spent, c.sch, c.remain, pct1(c.rate), l.note.replace(/\s+/g, ' ')]); });
  }
  const T = groupTotals(visLines()); rows.push(['합계', '', '', T.budget, Math.round(T.budget / 4), T.spent, T.sch, T.remain, pct1(T.rate), '']);
  return rows.map(r => r.join('\t')).join('\n');
}

/* 지급예정 입력창 */
function schDialog(id) {
  const l = S.lines.find(x => x.id === id); const list = deepCopy(l.scheduled || []);
  const e = l.ehojo; const unpaid = e ? Math.max(0, (e.commit || 0) - (e.paid || 0)) : 0;
  const draw = () => {
    openDlg(`<h3>${esc(l.label)} <span class="muted" style="font-size:12px">(${esc(l.group)})</span> — 지급예정</h3>
      <p class="muted" style="margin:0 0 10px">아직 지출하지 않았지만 곧 지급할 금액을 적어 두세요. 잔액·집행률에 '예정 반영'으로 따로 표시됩니다.</p>
      ${unpaid ? `<p class="note-box">e-호조에 원인행위(계약)는 되어 있으나 아직 지출되지 않은 금액: <b>${won(unpaid)}원</b> <button class="btn sm" data-d="fillunpaid">예정으로 추가</button></p>` : ''}
      <div id="sl">${list.map((x, i) => `<div class="sch-row"><input data-i="${i}" data-k="text" value="${esc(x.text)}" placeholder="내용 (예: 남중마트 청소용품)"><input data-i="${i}" data-k="amount" class="num" value="${won(x.amount)}" inputmode="numeric" placeholder="금액">
        <button class="btn sm" data-d="paid" data-i="${i}" data-tip="지출액에 더하고 예정에서 뺍니다">지출로 반영</button><button class="btn sm danger" data-d="del" data-i="${i}" aria-label="삭제">✕</button></div>`).join('') || '<div class="empty">등록된 지급예정이 없습니다</div>'}</div>
      <div class="row" style="justify-content:space-between;margin-top:10px"><button class="btn" data-d="add">＋ 항목 추가</button><span>합계 <b>${won(sum(list, x => x.amount))}원</b></span></div>
      <div class="row" style="justify-content:flex-end;margin-top:14px"><button class="btn" data-d="cancel">닫기</button><button class="btn primary" data-d="save">저장</button></div>`, d => {
      d.onclick = ev => {
        const b = ev.target.closest('[data-d]'); if (!b) return; const k = b.dataset.d, i = +b.dataset.i; sync(d);
        if (k === 'add') { list.push({ id: uid('S'), text: '', amount: 0 }); draw(); }
        else if (k === 'del') { list.splice(i, 1); draw(); }
        else if (k === 'paid') { l.spent += list[i].amount || 0; toast(`지출액에 ${won(list[i].amount)}원을 더했습니다`); list.splice(i, 1); l.scheduled = list; save(); closeDlg(); renderDaily(); }
        else if (k === 'fillunpaid') { list.push({ id: uid('S'), text: 'e-호조 미지출 계약분', amount: unpaid }); draw(); }
        else if (k === 'cancel') closeDlg();
        else if (k === 'save') { l.scheduled = list.filter(x => x.text.trim() || x.amount); save(); closeDlg(); renderDaily(); }
      };
    });
  };
  const sync = d => $$('#sl input', d).forEach(inp => { const it = list[+inp.dataset.i]; if (!it) return; if (inp.dataset.k === 'text') it.text = inp.value; else { const v = parseNum(inp.value); it.amount = v && !isNaN(v) ? v : 0; } });
  draw();
}

/* 행 추가/수정 */
function lineDialog(id) {
  const isNew = !id; const l = isNew ? { id: uid('L'), group: '사무관리비', label: '', biz: '', code: '20101', budget: 0, spent: 0, note: '', scheduled: [], ehojo: null } : S.lines.find(x => x.id === id);
  openDlg(`<h3>${isNew ? '행 추가' : '행 편집'}</h3>
    <label class="fld">구분<select id="lg">${GROUPS.map(g => `<option ${g === l.group ? 'selected' : ''}>${g}</option>`).join('')}</select></label>
    <label class="fld">표시 이름 (표·그래프에 보이는 사업명)<input id="ll" value="${esc(l.label)}"></label>
    <label class="fld">예산서의 세부사업명 (예산서 불러오기 때 이 이름으로 찾습니다)<input id="lb" value="${esc(l.biz)}"></label>
    <label class="fld">편성목 코드 5자리 (사무관리비 20101 · 공공운영비 20102 · 시책추진 20303 · 부서운영 20304 · 국내여비 20201)<input id="lc" value="${esc(l.code)}" maxlength="5"></label>
    <label class="fld">총예산액(원)<input id="lm" value="${won(l.budget)}" inputmode="numeric"></label>
    <div class="row" style="justify-content:space-between;margin-top:14px"><span>${isNew ? '' : '<button class="btn danger" data-d="del">이 행 삭제</button>'}</span>
    <span class="row"><button class="btn" data-d="cancel">취소</button><button class="btn primary" data-d="save">저장</button></span></div>`, d => {
    d.onclick = ev => {
      const b = ev.target.closest('[data-d]'); if (!b) return; const k = b.dataset.d;
      if (k === 'cancel') closeDlg();
      else if (k === 'del') { if (confirm(`'${l.label}' 행을 삭제할까요? (지출·예정·비고도 함께 삭제됩니다)`)) { S.lines = S.lines.filter(x => x.id !== l.id); save(); closeDlg(); renderDaily(); } }
      else if (k === 'save') {
        l.group = $('#lg', d).value; l.label = $('#ll', d).value.trim() || '(이름 없음)'; l.biz = $('#lb', d).value.trim() || l.label; l.code = $('#lc', d).value.trim();
        const m = parseNum($('#lm', d).value); l.budget = m && !isNaN(m) ? m : 0;
        if (isNew) S.lines.push(l);
        S.lines.sort((a, b) => GROUPS.indexOf(a.group) - GROUPS.indexOf(b.group));  // 안정 정렬: 구분별로 모음
        save(); closeDlg(); renderDaily();
      }
    };
  });
}

/* 목록 편집: 불러온 항목 중 볼 것만 고르기 (숨겨도 자료는 남아 있고, 다시 불러오면 값은 계속 갱신됨) */
function visLines() { return S.lines.filter(l => !l.hidden); }
function listDialog() {
  const rowsHTML = (q) => GROUPS.map(g => {
    const Ls = S.lines.filter(l => l.group === g && (!q || normQ([l.label, l.biz, l.code].join(' ')).includes(q))); if (!Ls.length) return '';
    return `<tr class="grp"><td colspan="4"><b>${g}</b> <span class="muted">${Ls.length}개</span></td></tr>` + Ls.map(l => `<tr><td><input type="checkbox" data-h="${l.id}" ${l.hidden ? '' : 'checked'} aria-label="${esc(l.label)} 표시"></td><td class="nm2">${esc(l.label)}<span class="hint">${esc(l.code)}${l.biz && l.biz !== l.label ? ' · ' + esc(l.biz) : ''}</span></td><td class="num sm">${won(l.budget)}</td><td class="num sm">${won(l.spent)}</td></tr>`).join('');
  }).join('') || '<tr><td colspan="4" class="empty">없음</td></tr>';
  openDlg(`<h3>보고 싶은 항목만 고르기</h3><p class="sub" style="margin:0 0 8px">체크한 항목만 화면·합계·그래프에 나옵니다. 숨긴 항목의 자료는 지워지지 않고, 나중에 다시 체크하면 돌아옵니다.</p>
    <div class="row" style="gap:6px;flex-wrap:wrap;margin-bottom:8px"><input id="lq" class="cellin" style="text-align:left;width:200px" placeholder="사업명 검색"><button class="btn sm" data-d="all">전체 표시</button><button class="btn sm" data-d="none">전체 숨김</button><button class="btn sm" data-d="zero" data-tip="예산도 지출도 0원인 항목을 숨깁니다">예산·지출 0원 숨김</button></div>
    <div class="tbl-wrap" style="max-height:52vh;overflow:auto"><table class="t"><thead><tr><th>표시</th><th>사업명</th><th>예산</th><th>지출</th></tr></thead><tbody id="lbody">${rowsHTML('')}</tbody></table></div>
    <div class="row" style="justify-content:space-between;margin-top:10px"><span class="muted" id="lcnt"></span><span class="row"><button class="btn" data-d="cancel">취소</button><button class="btn primary" data-d="save">적용</button></span></div>`, d => {
    const pend = {}; S.lines.forEach(l => pend[l.id] = !!l.hidden);
    const cnt = () => { const n = S.lines.filter(l => !pend[l.id]).length; $('#lcnt', d).textContent = `표시 ${n} / 전체 ${S.lines.length}`; };
    const redraw = () => { $('#lbody', d).innerHTML = rowsHTML(normQ($('#lq', d).value)); $$('[data-h]', d).forEach(c => { c.checked = !pend[c.dataset.h]; }); cnt(); };
    cnt();
    $('#lq', d).oninput = redraw;
    d.onchange = e => { const c = e.target.closest('[data-h]'); if (c) { pend[c.dataset.h] = !c.checked; cnt(); } };
    d.onclick = ev => {
      const b = ev.target.closest('[data-d]'); if (!b) return; const k = b.dataset.d;
      if (k === 'cancel') closeDlg();
      else if (k === 'all') { S.lines.forEach(l => { pend[l.id] = false; }); redraw(); }
      else if (k === 'none') { S.lines.forEach(l => { pend[l.id] = true; }); redraw(); }
      else if (k === 'zero') { S.lines.forEach(l => { if (!(l.budget > 0) && !(l.spent > 0)) pend[l.id] = true; }); redraw(); }
      else if (k === 'save') { S.lines.forEach(l => { if (pend[l.id]) l.hidden = true; else delete l.hidden; }); save(); closeDlg(); renderDaily(); toast(`표시 ${S.lines.filter(l => !l.hidden).length}개 / 숨김 ${S.lines.filter(l => l.hidden).length}개`); }
    };
  });
}

function hiddenNote() { const n = S.lines.filter(l => l.hidden).length; return n ? ` <span class="badge gray" data-tip="목록 편집에서 숨긴 항목은 합계에서 빠집니다">숨김 ${n}개 제외</span>` : ''; }
