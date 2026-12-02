/* ===== 대시보드: ① 일상경비 첫 화면 상단 카드 ② 과 요약 보고서(대시보드) ===== */

/* ① 일상경비 첫 화면: 전체 요약 3칸 + 4대 과목(사무관리비·공공운영비·업무추진비·여비) 큰 카드 */
function dashStrip(T, el, diff, alerts) {
  const th = thr(), over = T.budget > 0 && (T.rate >= th.hot || T.spent + T.sch > T.budget), lag = T.budget > 0 && !over && T.rate < el - th.low;
  const verdict = over ? ['bad', '▲', '거의 다 썼어요'] : lag ? ['warn', '▲', '쓰는 속도가 느려요'] : ['ok', '●', '잘 쓰고 있어요'];
  const top = alerts[0], TG = groupGrant(visLines());
  const stat = (k, v, cls) => `<div class="g4s"><span>${k}</span><b class="${cls || ''}">${v}</b></div>`;
  const cards = GROUPS.map(g => { const Ls = visLines().filter(l => l.group === g); if (!Ls.length) return ''; const gt = groupTotals(Ls), gg = groupGrant(Ls);
    const st = easyState({ budget: gt.budget, remain: gt.remain, paid: gt.spent, rate: gt.rate }, el, th);
    return `<div class="card g4 ${st.cls}"><div class="g4-h"><span class="g4-n">${g}</span><span class="ezs ${st.cls}"><i>${st.sym}</i> ${st.word}</span></div>
      <div class="g4-v ${gt.remain < 0 ? 'neg' : ''}">${won(gt.remain)}<small>원 남음</small></div>
      <div class="g4-k">${kor(gt.remain)} · 집행률 <b>${pct1(gt.rate)}</b></div>
      ${easyBar({ rate: gt.rate, gap: gt.sch, budget: gt.budget, res: gg ? gg.res : undefined }, el, false, st.cls === 'bad' ? 'bad' : '', true)}
      <div class="g4g">${stat('예산', won(gt.budget))}${gg ? stat('교부(결의)', won(gg.res)) : ''}${stat('실집행', won(gt.spent))}${gg ? stat('교부잔액', won(gg.remain), gg.remain < 0 ? 'neg' : '') : ''}</div>
      ${gg && !gg.all ? `<div class="g4-n2">※ ${gg.n}/${Ls.length}개 항목만 교부(결의) 자료가 있어요</div>` : ''}</div>`; }).join('');
  return `<div class="dstrip">
    <div class="card dk hero ${verdict[0]}"><div class="dk-l">전체 남은 예산${hiddenNote()}</div><div class="dk-big ${T.remain < 0 ? 'neg' : ''}">${won(T.remain)}<small>원</small></div>
      <div class="dk-s">${kor(T.remain)} · 지급예정 ${won(T.sch)}원 반영 후 <b>${won(T.remainAfter)}원</b></div>
      ${TG ? `<div class="dk-s">원래 예산 ${won(T.budget)}원 중 <b>교부(결의) ${won(TG.res)}원</b> · 교부잔액 <b>${won(TG.remain)}원</b>${TG.ungranted ? ` · 아직 교부 전 ${won(TG.ungranted)}원` : ''}</div>` : ''}</div>
    <div class="card dk"><div class="dk-l">집행률</div><div class="dk-big2">${pct1(T.rate)}</div>${easyBar({ rate: T.rate, gap: T.sch, budget: T.budget, res: TG ? TG.res : undefined }, el, false, over ? 'bad' : '', !lag)}
      <div class="dk-s"><span class="ezs ${verdict[0]}"><i>${verdict[1]}</i> ${verdict[2]}</span> 경과율 ${pct1(el)} 대비 <b>${diff >= 0 ? '▲' : '▼'} ${Math.abs(diff).toFixed(1)}%p</b></div></div>
    <div class="card dk ${top ? 'alertc' : ''}"><div class="dk-l">지금 확인할 것</div><div class="dk-big2">${alerts.length}<small>건</small></div>${top ? `<div class="dk-s"><span class="badge ${top.sev >= 3 ? 'bad' : top.sev === 2 ? 'warn' : 'gray'}">${top.tag}</span> <b>${esc(top.title)}</b></div><button class="btn sm noprint" data-act="${top.act}" data-id="${top.id || ''}" data-cat="${top.cat || ''}" style="margin-top:6px">보기</button>` : '<div class="dk-s">✓ 확인할 항목이 없습니다</div>'}</div></div>
    <div class="g4row">${cards}</div>`;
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
