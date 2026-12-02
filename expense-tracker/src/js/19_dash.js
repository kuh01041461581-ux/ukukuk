/* ===== 대시보드: ① 일상경비 첫 화면 상단 카드 ② 과 요약 보고서(대시보드) ===== */

/* ① 일상경비 첫 화면: 전체 요약 3칸 + 4대 과목(사무관리비·공공운영비·업무추진비·여비) 큰 카드 */
function dashStrip(T, el, diff, alerts) {
  const th = thr(), over = T.budget > 0 && (T.rate >= th.hot || T.spent + T.sch > T.budget), lag = T.budget > 0 && !over && T.rate < el - th.low;
  const verdict = over ? ['bad', '▲', '거의 다 썼어요'] : lag ? ['warn', '▲', '쓰는 속도가 느려요'] : ['ok', '●', '잘 쓰고 있어요'];
  const top = alerts[0], TG = groupGrant(visLines());
  const stat = (k, v, cls) => `<div class="g4s"><span>${k}</span><b class="${cls || ''}">${v}</b></div>`;
  const cards = GROUPS.map((g, gi) => { const Ls = visLines().filter(l => l.group === g); if (!Ls.length) return ''; const gt = groupTotals(Ls), gg = groupGrant(Ls);
    const st = easyState({ budget: gt.budget, remain: gt.remain, paid: gt.spent, rate: gt.rate }, el, th), open = !!(UI.g4open || {})[g], on = UI.gf === g;
    return `<div class="card g4 ${st.cls} gc${gi}${on ? ' sel' : ''}" data-act="gfilter" data-g="${g}" data-tip="${on ? '누르면 전체 보기로 돌아갑니다' : '누르면 아래 표에 ' + g + '만 보입니다'}"><div class="g4-h"><span class="g4-n">${g}</span><span class="ezs ${st.cls}"><i>${st.sym}</i> ${st.word}</span></div>
      <div class="g4-v ${gt.remain < 0 ? 'neg' : ''}">${won(gt.remain)}<small>원 남음</small></div>
      <div class="g4-k">집행률 <b>${pct1(gt.rate)}</b></div>
      ${easyBar({ rate: gt.rate, gap: gt.sch, budget: gt.budget, res: gg ? gg.res : undefined }, el, false, st.cls === 'bad' ? 'bad' : '', true)}
      <div class="g4g">${stat('예산', won(gt.budget))}${stat('집행', won(gt.spent))}${open && gg ? stat('교부', won(gg.res)) + stat('교부잔액', won(gg.remain), gg.remain < 0 ? 'neg' : '') : ''}</div>
      ${gg ? `<button class="g4m noprint" data-act="g4more" data-g="${g}">${open ? '접기 ▴' : '교부 자세히 ▾'}</button>` : ''}
      ${open && gg && !gg.all ? `<div class="g4-n2">※ ${gg.n}/${Ls.length}개만 교부 자료 있음</div>` : ''}</div>`; }).join('');
  return `<div class="g4row g5">${cards}${donutCard(T)}</div>`;
}

/* ② 과 요약 보고서 — 대시보드: 위에서 아래로 "결론 → 그림 → 근거" */
function renderDash(D) {
  const { T, el, th, nats, rows } = D; const st = easyState(T, el, th), diff = T.rate - el;
  const slow = [...rows].filter(r => r.budget > 0 && ['warn', 'gray'].includes(easyState(r, el, th).cls)).sort((a, b) => a.rate - b.rate || b.budget - a.budget);
  return `<div class="dash2">
    ${reconNotice()}
    <div class="d2-top">
      <div class="card d2-hero ${st.cls}"><div class="d2-q">올해 예산 (예산현액)</div><div class="d2-big">${fu(T.budget)}<small>${ul()}</small></div>
        <div class="d2-line">실집행액 <b>${fuw(T.paid)}</b> (<b>${pct1(T.rate)}</b>) · 남은 예산 <b>${fuw(T.remain)}</b></div>
        ${easyBar(T, el, true, st.cls)}
        <div class="ez-scale"><span>0</span><span class="ez-now" style="left:${Math.min(100, el).toFixed(1)}%">▲ 연 경과율 ${Math.round(el)}%</span><span>100%</span></div>
        <div class="ez-verdict"><span class="ezs ${st.cls} lg"><i>${st.sym}</i> ${st.word}</span><span class="ez-why">경과율 대비 <b>${dlt(diff)}</b>${T.dlt != null && D.prev ? ` · 직전 자료(${esc(D.prev.asOf)}) 대비 ${dlt(T.dlt)}` : ''}${T.gap > 0 ? ` · 계약·결의 후 미집행 ${fuw(T.gap)}` : ''}</span></div></div>
      <div class="card repsum"><h2>요약</h2><ul>${repSummaryText(D)}</ul></div></div>
    <div class="d2-two">${gvTreemapCard(D, 1.55)}${gvBarsCard(D, { rows: slow, limit: 7, title: '쓰는 속도가 느린 사업', note: '쓴 비율이 낮은 순', empty: '✓ 쓰는 속도가 느린 사업이 없어요' })}</div>
    <div class="d2-two"><div class="card"><h2>성질별 (통계목 대분류)</h2>${nats.map(n => repBarRow(n.name, n, true)).join('')}</div>${repTrend() || `<div class="card"><h2>집행 추이</h2><div class="muted" style="padding:10px 0">통계목별 조회를 한 번 더 불러오면(다른 날짜) 추이 그래프가 나타납니다.</div></div>`}</div>
    <div class="row noprint" style="gap:8px;justify-content:flex-end;margin:4px 0 16px"><button class="btn" data-act="repview" data-v="full">상세 표 보기</button><button class="btn primary" data-act="godoc">제출용 보고서 출력 →</button></div></div>`;
}
