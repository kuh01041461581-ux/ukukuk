/* ===== 사업담당자 예산관리: 통계목별 조회 엑셀을 넣고 내 사업만 골라 보는 탭 ===== */
UI.mgr = { q: '', sort: 'name', open: {}, pq: '', pz: true };
function mgrAgg() {   // 세부사업별 합계 (S.biz.entries → 사업)
  const B = S.biz; if (!B) return [];
  const map = new Map();
  B.entries.forEach(e => { let r = map.get(e.biz); if (!r) { r = { biz: e.biz, budget: 0, commit: 0, resolved: 0, paid: 0, items: [] }; map.set(e.biz, r); }
    r.budget += e.budget || 0; r.commit += e.commit || 0; r.resolved += e.resolved || 0; r.paid += e.paid || 0; r.items.push(e); });
  const rows = [...map.values()]; rows.forEach(r => { r.remain = r.budget - r.paid; r.rate = r.budget > 0 ? r.paid / r.budget * 100 : 0; r.hay = normQ([r.biz, ...r.items.map(e => e.name + ' ' + e.code)].join(' ')); });
  return rows;
}
function mgrMine() { const set = new Set(S.mine || []); return mgrAgg().filter(r => set.has(r.biz)); }
function mgrRows() {
  const q = normQ(UI.mgr.q); let rows = mgrMine(); if (q) rows = rows.filter(r => r.hay.includes(q));
  const by = { name: (a, b) => a.biz.localeCompare(b.biz, 'ko'), remain: (a, b) => b.remain - a.remain, rate: (a, b) => a.rate - b.rate, budget: (a, b) => b.budget - a.budget };
  return rows.sort(by[UI.mgr.sort] || by.name);
}
function renderMgr() {
  const P = $('#p-mgr'), B = S.biz;
  if (!B) { P.innerHTML = `<div class="card" style="text-align:center;padding:36px 20px"><h2 style="font-size:18px">사업담당자 예산관리</h2><p class="sub">e-호조 <b>통계목별 조회</b> 엑셀(실집행액 표시 후 다운로드)을 넣으면, 우리 과의 모든 세부사업이 올라옵니다.<br>그중 <b>내가 맡은 사업만 골라서</b> 예산·교부(결의)·집행·잔액을 보는 화면입니다.</p><div class="row" style="justify-content:center;margin-top:14px"><button class="btn primary" data-act="mgrpick">통계목별 조회 엑셀 선택</button></div><p class="muted" style="margin-top:12px">엑셀 받는 방법은 [사용법] 탭의 캡처를 참고하세요.</p></div>`; return; }
  const all = mgrAgg(), mine = mgrMine(), rows = mgrRows();
  const T = { budget: sum(mine, r => r.budget), res: sum(mine, r => r.resolved), paid: sum(mine, r => r.paid) }; T.remain = T.budget - T.paid; T.rate = T.budget > 0 ? T.paid / T.budget * 100 : 0; T.gr = T.res - T.paid;
  const el = elapsed(), th = thr(), st = easyState({ budget: T.budget, remain: T.remain, paid: T.paid, rate: T.rate }, el, th);
  const toolbar = `<div class="row noprint" style="gap:10px;flex-wrap:wrap;align-items:center"><button class="btn primary" data-act="mgrchoose">사업 고르기 (${mine.length}/${all.length}개 선택)</button>
    <input id="m-q" class="cellin" style="text-align:left;width:240px" placeholder="내 사업 안에서 검색 (사업명·목·코드)" value="${esc(UI.mgr.q)}">
    <div class="pills" role="group" aria-label="정렬">${[['name', '사업명순'], ['rate', '집행률 낮은 순'], ['remain', '잔액 많은 순'], ['budget', '예산 큰 순']].map(([k, n]) => `<button class="pill sm" aria-pressed="${UI.mgr.sort === k}" data-act="mgrsort" data-v="${k}">${n}</button>`).join('')}</div>
    <span class="muted" style="margin-left:auto">${esc(B.file)} · 기준 ${esc(B.asOf)}</span><button class="btn sm" data-act="mgrpick">엑셀 다시 불러오기</button><button class="btn sm" data-act="mgrprint">인쇄</button></div>`;
  if (!mine.length) { P.innerHTML = toolbar + `<div class="card" style="margin-top:12px;text-align:center;padding:34px 20px"><h2 style="font-size:18px">표시할 사업을 골라 주세요</h2><p class="sub">전체 ${all.length}개 세부사업 중 내가 맡은 사업에만 체크하면 됩니다. 검색으로 쉽게 찾을 수 있어요.</p><button class="btn primary" data-act="mgrchoose">사업 고르기</button></div>`; return; }
  const trs = rows.map(r => { const open = UI.mgr.open[r.biz], low = r.budget > 0 && r.remain / r.budget <= .05, s2 = easyState(r, el, th);
    let h = `<tr class="clk ${low ? 'rem-low' : ''}" data-act="mgropen" data-k="${esc(r.biz)}"><td class="nm2"><span class="car">${open ? '▾' : '▸'}</span> ${esc(r.biz)}<span class="hint">${r.items.length}개 통계목</span></td><td class="num bud">${won(r.budget)}</td><td class="num">${won(r.resolved)}</td><td class="num">${won(r.paid)}</td><td class="num remv ${r.remain < 0 ? 'neg' : ''}">${won(r.remain)}</td><td class="pcol">${nowBarCell(r.paid, 0, r.budget, r.rate, el, r.resolved)}</td></tr>`;
    if (open) h += r.items.filter(e => e.budget > 0 || e.paid > 0 || e.resolved > 0).map(e => `<tr class="sub"><td class="nm2" style="padding-left:34px;font-size:15px">${esc(e.name)}<span class="hint">${esc(e.code)}</span></td><td class="num">${won(e.budget)}</td><td class="num">${won(e.resolved)}</td><td class="num">${won(e.paid)}</td><td class="num">${won((e.budget || 0) - (e.paid || 0))}</td><td class="pcol">${e.budget > 0 ? pct1(e.paid / e.budget * 100) : ''}</td></tr>`).join('');
    return h; }).join('');
  P.innerHTML = toolbar + `<div class="g4row" style="grid-template-columns:1.3fr 1fr 1fr 1fr;margin-top:12px">
    <div class="card g4 ${st.cls} gc0" style="cursor:default"><div class="g4-h"><span class="g4-n">내 사업 남은 예산</span><span class="ezs ${st.cls}"><i>${st.sym}</i> ${st.word}</span></div><div class="g4-v ${T.remain < 0 ? 'neg' : ''}">${won(T.remain)}<small>원</small></div><div class="g4-k">${kor(T.remain)} · 집행률 <b>${pct1(T.rate)}</b></div>${easyBar({ rate: T.rate, gap: 0, budget: T.budget, res: T.res }, el, false, st.cls === 'bad' ? 'bad' : '', true)}</div>
    <div class="card g4 gc2" style="cursor:default"><div class="g4-k">예산현액</div><div class="g4-v" style="font-size:24px!important">${won(T.budget)}</div><div class="g4-k">${mine.length}개 사업</div></div>
    <div class="card g4 gc3" style="cursor:default"><div class="g4-k">교부(결의)</div><div class="g4-v" style="font-size:24px!important">${won(T.res)}</div><div class="g4-k">교부잔액 <b>${won(T.gr)}</b></div></div>
    <div class="card g4 gc1" style="cursor:default"><div class="g4-k">실집행액</div><div class="g4-v" style="font-size:24px!important">${won(T.paid)}</div><div class="g4-k">잔액 <b>${won(T.remain)}</b></div></div></div>
    <div class="now-legend" style="margin-top:12px"><span><i class="l1"></i>쓴 돈</span><span><i class="l6"></i>결의됐지만 아직 안 쓴 돈</span><span><i class="l4"></i>오늘까지 지난 기간(${pct1(el)})</span><span class="muted">사업을 누르면 통계목별로 펼쳐집니다</span></div>
    <div class="card" style="padding:0"><div class="tbl-wrap"><table class="t nowt"><colgroup><col><col style="width:150px"><col style="width:150px"><col style="width:150px"><col style="width:170px"><col style="width:30%"></colgroup><thead><tr><th>세부사업</th><th>예산현액</th><th>교부(결의)</th><th>실집행액</th><th>잔액</th><th>집행률(%)</th></tr></thead><tbody>${trs || '<tr><td colspan="6" class="empty">검색 결과가 없습니다</td></tr>'}
      <tr class="tot"><td class="nm2">합계 (${rows.length}개)</td><td class="num bud">${won(sum(rows, r => r.budget))}</td><td class="num">${won(sum(rows, r => r.resolved))}</td><td class="num">${won(sum(rows, r => r.paid))}</td><td class="num remv">${won(sum(rows, r => r.remain))}</td><td></td></tr></tbody></table></div></div>`;
  const q = $('#m-q'); if (q && UI.mgr._f) { q.focus(); q.setSelectionRange(q.value.length, q.value.length); UI.mgr._f = false; }
}
function mgrChoose() {
  const all = mgrAgg(), sel = new Set(S.mine || []);
  const list = () => { const q = normQ(UI.mgr.pq); return all.filter(r => (!UI.mgr.pz || r.budget > 0 || r.paid > 0) && (!q || r.hay.includes(q))).sort((a, b) => a.biz.localeCompare(b.biz, 'ko')); };
  const draw = () => { const L = list(); const box = $('#mc-list'); if (!box) return;
    box.innerHTML = L.map(r => `<label class="mcrow ${sel.has(r.biz) ? 'on' : ''}"><input type="checkbox" data-b="${esc(r.biz)}" ${sel.has(r.biz) ? 'checked' : ''}><span class="mcn">${esc(r.biz)}</span><span class="mcb">예산 ${won(r.budget)} · 집행 ${won(r.paid)}</span></label>`).join('') || '<div class="empty">조건에 맞는 사업이 없습니다</div>';
    $('#mc-n').textContent = `${sel.size}개 선택 · 검색 결과 ${L.length}개`; };
  openDlg(`<h3>내 사업 고르기 <span class="muted" style="font-size:13px;font-weight:400">맡은 사업에 체크하세요</span></h3>
    <div class="row" style="gap:8px;flex-wrap:wrap;margin-bottom:8px"><input id="mc-q" class="cellin" style="text-align:left;flex:1;min-width:200px" placeholder="사업명·목·코드로 검색" value="${esc(UI.mgr.pq)}"><label class="row" style="gap:5px;font-size:13px"><input type="checkbox" id="mc-z" ${UI.mgr.pz ? 'checked' : ''}> 예산·집행 0원 숨김</label></div>
    <div class="row" style="gap:6px;margin-bottom:6px"><button class="btn sm" data-mc="all">검색 결과 모두 선택</button><button class="btn sm" data-mc="none">검색 결과 모두 해제</button><span class="muted" id="mc-n" style="margin-left:auto"></span></div>
    <div id="mc-list" class="mclist"></div>
    <div class="row" style="justify-content:flex-end;gap:8px"><button class="btn primary" data-mc="done">완료</button></div>`, d => {
    draw(); $('#mc-q', d).focus();
    $('#mc-q', d).oninput = e => { UI.mgr.pq = e.target.value; draw(); };
    $('#mc-z', d).onchange = e => { UI.mgr.pz = e.target.checked; draw(); };
    d.onchange = e => { const c = e.target.closest('[data-b]'); if (!c) return; c.checked ? sel.add(c.dataset.b) : sel.delete(c.dataset.b); c.closest('.mcrow').classList.toggle('on', c.checked); $('#mc-n').textContent = `${sel.size}개 선택 · 검색 결과 ${list().length}개`; };
    d.onclick = e => { const b = e.target.closest('[data-mc]'); if (!b) return; const k = b.dataset.mc;
      if (k === 'all') { list().forEach(r => sel.add(r.biz)); draw(); } else if (k === 'none') { list().forEach(r => sel.delete(r.biz)); draw(); }
      else if (k === 'done') { S.mine = [...sel]; save(); closeDlg(); renderMgr(); } };
  });
}
function printMgr() {
  const rows = mgrRows(), T = { b: sum(rows, r => r.budget), r: sum(rows, r => r.resolved), p: sum(rows, r => r.paid) };
  printHTML(`${paHead('사업별 예산 집행현황', `${rows.length}개 사업`)}<table class="pa-t"><thead><tr><th class="l">세부사업</th><th>예산현액</th><th>교부(결의)</th><th>실집행액</th><th>잔액</th><th>집행률</th></tr></thead><tbody>${rows.map(r => `<tr><td class="l"><b>${esc(r.biz)}</b></td><td class="r">${won(r.budget)}</td><td class="r">${won(r.resolved)}</td><td class="r">${won(r.paid)}</td><td class="r"><b>${won(r.remain)}</b></td><td class="r">${pct1(r.rate)}</td></tr>`).join('')}<tr class="pa-tot"><td class="l">합계</td><td class="r">${won(T.b)}</td><td class="r">${won(T.r)}</td><td class="r">${won(T.p)}</td><td class="r">${won(T.b - T.p)}</td><td class="r">${pct1(T.b > 0 ? T.p / T.b * 100 : 0)}</td></tr></tbody></table><div class="pa-f">금액 단위: 원 · 실집행액=집행누계액 · 교부(결의)=지출결의액 · 기준 ${esc(S.biz ? S.biz.asOf : '')}</div>`, true);
}
$('#p-mgr').addEventListener('click', e => {
  const b = e.target.closest('[data-act]'); if (!b) return; const a = b.dataset.act;
  if (a === 'mgrchoose') mgrChoose();
  else if (a === 'mgrsort') { UI.mgr.sort = b.dataset.v; renderMgr(); }
  else if (a === 'mgropen') { UI.mgr.open[b.dataset.k] = !UI.mgr.open[b.dataset.k]; renderMgr(); }
  else if (a === 'mgrprint') printMgr();
  else if (a === 'mgrpick') { UI.mgrImport = true; pickFiles('.xlsx,.xlsm,.xls'); }
});
$('#p-mgr').addEventListener('input', e => { if (e.target.id === 'm-q') { UI.mgr.q = e.target.value; UI.mgr._f = true; renderMgr(); } });
