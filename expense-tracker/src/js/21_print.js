/* ===== 진짜 자료 인쇄: 화면을 찍는 게 아니라, 인쇄용 표를 새로 만들어 인쇄 =====
   (화면은 스크롤 영역·버튼·입력칸 때문에 잘리고 항목 이름·번호가 빠지므로 별도 문서를 만든다) */
function printHTML(html, landscape) {
  ['printarea', 'pa-page'].forEach(id => { const o = document.getElementById(id); if (o) o.remove(); });
  const st = document.createElement('style'); st.id = 'pa-page'; st.textContent = `@page{size:A4 ${landscape ? 'landscape' : 'portrait'};margin:10mm}`;
  const pa = document.createElement('div'); pa.id = 'printarea'; pa.innerHTML = html;
  document.head.appendChild(st); document.body.appendChild(pa); document.body.classList.add('pm');
  const done = () => { window.removeEventListener('afterprint', done); document.body.classList.remove('pm'); pa.remove(); st.remove(); };
  window.addEventListener('afterprint', done);
  setTimeout(() => window.print(), 60);
}
function paHead(title, sub) {
  const d = new Date(), ymd = `${d.getFullYear()}.${String(d.getMonth() + 1).padStart(2, '0')}.${String(d.getDate()).padStart(2, '0')}`;
  return `<div class="pa-h"><h1>${esc(title)}</h1><div class="pa-s">${esc(S.year)}년 · ${esc(S.asOf)} 기준${sub ? ' · ' + esc(sub) : ''}<span>출력 ${ymd}</span></div></div>`;
}
const paName = it => esc(String(it.name || '').replace(/\n+/g, ' / '));
function paWho(it) { return it.inactive ? '사용자 직접 납부(미관리)' : it.forward ? `전달 → ${esc(it.forward)}` : '직접 지급'; }
function paNums(sec, it) {
  return [it.carrier ? `<b>${esc(it.carrier)}</b>` : '', it.no2 ? `${esc(sec.no2Label)} ${esc(it.no2)}` : '', it.no1 ? `${esc(sec.no1Label)} ${esc(it.no1)}` : ''].filter(Boolean).join('<br>');
}
function paMark(it, m, L) {
  const st = stateOf(it, m), a = it.amt[m];
  if (st === 2) return '<span class="pa-g">–</span>';
  if (st === 0) return m <= L ? '<span class="pa-g">○ 미수령</span>' : '';
  return `${st === 3 ? '✓ ' : '▲ '}${a == null ? '' : won(a)}`;
}
const PA_LEGEND = '<div class="pa-f">✓ 납부 완료 · ▲ 고지서 수령·납부 전 · ○ 미수령 · – 청구 없음 · 금액 단위: 원</div>';

/* 공공요금 · 연간 표: 항목(장소) · 번호 · 지급 주체 · 12개월 금액 · 합계 */
function printUtilYear(sec) {
  const rows = visibleItems(sec), L = lastFilled(sec);
  const h = `${paHead(`${sec.title} 연간 납부 현황`, `${rows.length}곳`)}<table class="pa-t pa-y"><thead><tr><th>연번</th><th class="l">관리 항목(장소)</th><th class="l">번호</th><th class="l">지급 주체</th>${MON.map(x => `<th>${x}</th>`).join('')}<th>합계</th></tr></thead><tbody>
    ${rows.map((it, i) => `<tr><td>${i + 1}</td><td class="l"><b>${paName(it)}</b>${it.memo ? `<div class="pa-m">${esc(it.memo)}</div>` : ''}</td><td class="l pa-n">${paNums(sec, it)}</td><td class="l">${paWho(it)}</td>${MON.map((_, m) => `<td class="r">${paMark(it, m, L)}</td>`).join('')}<td class="r"><b>${won(itemTotal(it))}</b></td></tr>`).join('')}
    <tr class="pa-tot"><td></td><td class="l" colspan="3">합계 (표시 항목)</td>${MON.map((_, m) => `<td class="r">${won(sum(rows, i => i.amt[m]))}</td>`).join('')}<td class="r">${won(sum(rows, itemTotal))}</td></tr></tbody></table>${PA_LEGEND}`;
  printHTML(h, true);
}
/* 공공요금 · 납부 확인(월): 손으로 체크할 수 있게 확인 칸을 둔다 */
function printUtilMonth(sec, m) {
  const rows = visibleItems(sec).filter(i => !i.inactive), n = rows.length, cnt = s => rows.filter(i => stateOf(i, m) === s).length;
  const h = `${paHead(`${sec.title} ${MON[m]}분 납부 확인`, `수령 ${cnt(1) + cnt(3)}/${n} · 납부 ${cnt(3)}/${n}`)}<table class="pa-t"><thead><tr><th>연번</th><th class="l">관리 항목(장소)</th><th class="l">번호</th><th class="l">지급 주체</th><th>${MON[m]}분 금액(원)</th><th>상태</th><th>확인</th><th class="l">비고</th></tr></thead><tbody>
    ${rows.map((it, i) => { const st = stateOf(it, m); return `<tr><td>${i + 1}</td><td class="l"><b>${paName(it)}</b></td><td class="l pa-n">${paNums(sec, it)}</td><td class="l">${paWho(it)}</td><td class="r"><b>${it.amt[m] == null ? '' : won(it.amt[m])}</b></td><td>${{ 0: '미수령', 1: '수령·미납', 3: '납부 완료', 2: '청구 없음' }[st]}</td><td class="pa-chk">□</td><td class="l pa-m">${esc(it.memo || '')}</td></tr>`; }).join('')}
    <tr class="pa-tot"><td></td><td class="l" colspan="3">합계</td><td class="r">${won(sum(rows, i => i.amt[m]))}</td><td colspan="3"></td></tr></tbody></table>`;
  printHTML(h, true);
}
/* 공공요금 · 전달처 안내 (다른 계에 넘길 고지서) */
function printUtilFwd() {
  const q = UI.util.fq || '', rows = [];
  CATS.forEach(([k, nm]) => { const sec = S.util[k]; if (sec) (sec.forwards || []).forEach(f => { if (matchFwd(f, q, nm)) rows.push({ nm, f }); }); });
  const h = `${paHead('다른 계에 전달할 고지서', `${rows.length}건`)}<table class="pa-t"><thead><tr><th>구분</th><th class="l">관리 항목</th><th class="l">번호 (계약·수전·계좌)</th><th class="l">전달처</th><th class="l">비고</th></tr></thead><tbody>
    ${rows.map(({ nm, f }) => `<tr><td>${esc(nm)}</td><td class="l"><b>${esc(f.name)}</b></td><td class="l pa-n">${esc(f.numbers || '').replace(/\n/g, '<br>')}</td><td class="l"><b>${esc(f.to || '')}</b></td><td class="l pa-m">${esc(f.memo || '')}</td></tr>`).join('') || '<tr><td colspan="5">전달할 고지서가 없습니다</td></tr>'}</tbody></table>`;
  printHTML(h, true);
}
/* 일상경비: 사업별 전체 표 (예산 · 교부(결의) · 실집행 · 지급예정 · 잔액 · 집행률 · 비고) */
function printDaily() {
  const all = visLines(), T = groupTotals(all), TG = groupGrant(all), hasG = !!TG;
  const tr = (cls, nm, g, gg, note) => `<tr class="${cls}"><td class="l">${nm}</td><td class="r">${won(g.budget)}</td>${hasG ? `<td class="r">${gg ? won(gg.res) : ''}</td>` : ''}<td class="r">${won(g.spent)}</td><td class="r">${g.sch ? won(g.sch) : ''}</td>${hasG ? `<td class="r">${gg ? won(gg.remain) : ''}</td>` : ''}<td class="r">${won(g.remain)}</td><td class="r">${pct1(g.rate)}</td><td class="l pa-m">${note || ''}</td></tr>`;
  const bizs = linesByBiz(all), nm = (l, n) => `${l.group}${lineSub(l, n) ? ' · ' + esc(l.label) : ''}`;
  const body = bizs.map(({ n, Ls }) => Ls.length === 1 ? tr('pa-grp', `<b>${esc(n)}</b> <span class="pa-m">${nm(Ls[0], n)}</span>`, groupTotals(Ls), groupGrant(Ls), esc(Ls[0].note || '')) : tr('pa-grp', `<b>${esc(n)}</b>`, groupTotals(Ls), groupGrant(Ls)) + Ls.map(l => tr('', `&nbsp;&nbsp;&nbsp;${nm(l, n)}`, groupTotals([l]), groupGrant([l]), esc(l.note || ''))).join('')).join('');
  const h = `${paHead('일상경비 집행현황', `${bizs.length}개 사업`)}<table class="pa-t"><thead><tr><th class="l">사업명</th><th>예산</th>${hasG ? '<th>교부(결의)</th>' : ''}<th>실집행액</th><th>지급예정</th>${hasG ? '<th>교부잔액</th>' : ''}<th>예산잔액</th><th>집행률</th><th class="l">비고</th></tr></thead><tbody>${tr('pa-tot', '합계', T, TG)}${body}</tbody></table><div class="pa-f">금액 단위: 원${hasG ? ' · 교부(결의): 원래 예산에서 교부(결의)받은 금액 · 교부잔액 = 교부(결의) − 실집행액' : ''} · 예산잔액 = 예산 − 실집행액</div>`;
  printHTML(h, true);
}
