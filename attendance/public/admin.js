// 관리자 화면 — 현황 · 강의 · 명단 · 출석 수정 · 통계 · 설정
// · 저장은 언제나 "바꾼 항목만" 보냅니다(POST /api/admin/save). PC와 휴대폰에서 함께 고쳐도 서로의 내용이 지워지지 않습니다.
// · 버튼의 data-do="이름" 은 아래 DO 표의 함수를 부르고, data-f="종류:id:항목" 입력 칸은 고치면 바로 저장됩니다.
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const WORD = { P: '출석', L: '지각', A: '결석' }, COLOR = { P: 'ok', L: 'late', A: 'ab' }, CHECK = '<svg class="i" viewBox="0 0 24 24"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>';
let pw = sessionStorage.getItem('pw') || '', C = null, TAB = 'ov'; // C: 서버의 명단·강의·설정

// ── 서버 요청 ──
const head = () => ({ 'x-admin': pw, 'content-type': 'application/json' }), OFFLINE = '인터넷에 연결되지 않았습니다. 잠시 뒤 다시 눌러 주세요';
async function api(path, body, method = body ? 'POST' : 'GET') {
  let r; try { r = await fetch('/api/admin/' + path, { method, headers: head(), body: body && JSON.stringify(body) }); } catch { throw new Error(OFFLINE); }
  const j = await r.json().catch(() => ({}));
  if (r.ok) return j;
  if (r.status === 401 && C) logout();
  throw new Error(j.error || '처리하지 못했습니다. 잠시 뒤 다시 눌러 주세요');
}
async function download(path, name) {
  let r; try { r = await fetch('/api/admin/' + path, { headers: head() }); } catch { throw new Error(OFFLINE); }
  if (!r.ok) throw new Error('내려받지 못했습니다. 잠시 뒤 다시 눌러 주세요');
  const a = document.createElement('a'), url = URL.createObjectURL(await r.blob()); a.href = url; a.download = name; document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(url), 60000);
}
const once = {}; // 큰 도구는 처음 쓸 때 한 번만 불러옴
const loadScript = (src) => (once[src] ||= new Promise((ok, no) => { const s = document.createElement('script'); s.src = src; s.onload = ok; s.onerror = () => { delete once[src]; no(new Error(OFFLINE)); }; document.head.appendChild(s); }));
const loadCss = (href) => (once[href] ||= new Promise((ok) => { const l = document.createElement('link'); l.rel = 'stylesheet'; l.href = href; l.onload = l.onerror = ok; document.head.appendChild(l); }));

// ── 화면 공통 ──
let toastT = 0;
function toast(text, bad) { const e = $('toast'); e.textContent = text; e.className = bad ? 'bad' : ''; e.hidden = false; clearTimeout(toastT); toastT = setTimeout(() => { e.hidden = true; }, bad ? 7000 : 2600); }
const run = (fn) => Promise.resolve().then(fn).catch((e) => toast(e.message, true));
async function copy(text, msg) { try { await navigator.clipboard.writeText(text); toast(msg); } catch { prompt('아래 내용을 복사하세요', text); } }
const OPEN = new Map(); // 펼쳐 둔 곳 (같은 내용이 PC용·휴대폰용으로 두 번 있어 이름으로 기억)
document.addEventListener('toggle', (e) => { const k = e.target.dataset && e.target.dataset.k; if (k) OPEN.set(k, e.target.open); }, true);
/** 다시 그리되, 펼쳐 둔 곳 · 쓰고 있던 칸 · 저장 전 입력(data-keep)은 그대로 둠 */
function paint(el, html) {
  const at = document.activeElement, on = at && el.contains(at) ? at.dataset.f : null, kept = [...el.querySelectorAll('[data-f]')].filter((x) => x.defaultValue !== undefined && x.value !== x.defaultValue && ('keep' in x.dataset || x === at)).map((x) => [x.dataset.f, x.value]);
  const sel = on && at.type !== 'select-one' ? [at.selectionStart, at.selectionEnd] : null, find = (f) => el.querySelector(`[data-f="${CSS.escape(f)}"]`);
  el.innerHTML = html; enhance(el);
  for (const d of el.querySelectorAll('details[data-k]')) if (OPEN.has(d.dataset.k)) d.open = OPEN.get(d.dataset.k);
  for (const [f, v] of kept) if (find(f)) find(f).value = v;
  const n = on && find(on); if (n) { n.focus({ preventScroll: true }); try { if (sel) n.setSelectionRange(...sel); } catch { /* 커서 위치가 없는 칸 */ } }
}
const flash = (el) => { el.classList.add('bad'); setTimeout(() => el.classList.remove('bad'), 1500); };
const DO = {}, busy = new Set();
document.addEventListener('click', async (e) => {
  const t = e.target.closest('[data-tab]'); if (t) return show(t.dataset.tab);
  const b = e.target.closest('[data-do]'); if (!b) return;
  if (b.closest('summary')) e.preventDefault();       // 접는 줄에 있는 버튼을 눌러도 접히지 않게
  const key = JSON.stringify(b.dataset); if (busy.has(key)) return; // 두 번 눌러도 한 번만
  busy.add(key); try { await DO[b.dataset.do](b.dataset, b); } catch (er) { toast(er.message, true); } finally { busy.delete(key); }
});

// ── 로그인·탭 ──
$('login').onsubmit = async (e) => {
  e.preventDefault(); pw = $('pw').value; $('msg').textContent = '';
  if (/[^\x20-\x7e]/.test(pw)) { $('msg').textContent = '한글이 들어 있습니다. 한/영 키를 눌러 영문으로 바꾼 뒤 다시 넣어 주세요'; return; }
  try { const c = await api('config'); sessionStorage.setItem('pw', pw); start(c); } catch (er) { $('msg').textContent = er.message; }
};
function logout() { pw = ''; C = null; sessionStorage.removeItem('pw'); clearTimeout(pollT); $('shell').hidden = true; $('login').hidden = false; $('msg').textContent = '다시 로그인해 주세요'; }
function start(c) {
  C = c; $('login').hidden = true; $('shell').hidden = false; $('pw').value = '';
  $('date').value = $('md').value = $('st').value = c.today; $('sf').value = c.today.slice(0, 8) + '01'; if (!c.lectures.length) $('newLec').open = true;
  enhance(); show(sessionStorage.getItem('tab') || 'ov'); poll();
}
const DRAW = { ov: () => drawOv(), lec: () => drawLec(), mem: () => drawMem(), set: () => drawSet() };                      // 가진 내용으로 바로 그리기
const LOAD = { ov: () => loadOv(), lec: () => refresh(), mem: () => Promise.all([refresh(), loadLinks()]), man: () => openMan(), stat: () => loadStats(), set: () => { syncMap(); return Promise.all([refresh(), loadBackups()]); } }; // 서버에서 새로 받기
function show(tab) {
  if (!LOAD[tab]) tab = 'ov';
  if (TAB === 'man' && tab !== 'man' && manChanges().length) toast(`출석 수정에 저장하지 않은 변경이 ${manChanges().length}건 있습니다`, true);
  if (TAB === 'set' && tab !== 'set' && BASE && setChanges().length) toast('설정에 저장하지 않은 변경이 있습니다', true);
  TAB = tab; sessionStorage.setItem('tab', tab);
  for (const t of Object.keys(LOAD)) { $('v-' + t).hidden = t !== tab; document.querySelector(`nav [data-tab=${t}]`).classList.toggle('on', t === tab); }
  window.scrollTo(0, 0); if (DRAW[tab]) DRAW[tab](); run(LOAD[tab]);
}
let woke = 0; // 다른 창이나 기기에 다녀오면 그 사이 바뀐 내용을 다시 받음
function wake() { if (document.hidden || !C || TAB === 'stat' || Date.now() - woke < 3000) return; woke = Date.now(); run(LOAD[TAB]); }
document.addEventListener('visibilitychange', wake); window.addEventListener('focus', wake);
window.addEventListener('beforeunload', (e) => { if (C && (manChanges().length || (BASE && setChanges().length))) e.preventDefault(); });

// ── 저장: 바꾼 항목만 차례로 ──
let queue = Promise.resolve();
function setConfig(c) { C = c; if (DRAW[TAB]) DRAW[TAB](); }
/** @param {HTMLInputElement[]} clear 저장되면 비울 입력 칸 (저장하는 사이에 다른 내용을 썼으면 그대로 둠) */
function save(edits, clear = []) {
  const sent = clear.map((el) => [el, el.value]);
  const job = queue.then(async () => { const r = await api('save', edits); for (const [el, v] of sent) if (el.value === v) el.value = ''; setConfig(r.config); return r.ids; });
  queue = job.catch(() => {}); return job;
}
const refresh = () => queue.then(async () => setConfig(await api('config')));
const lecOf = (id) => C.lectures.find((l) => l.id === id), groupOf = (id) => C.groups.find((g) => g.id === id), nameOfGroup = (id) => (groupOf(id) || C.gone.groups.find((g) => g.id === id) || {}).name;
const memOf = (id) => C.groups.flatMap((g) => g.members).find((m) => m.id === id);
document.addEventListener('change', (e) => { // 고치면 바로 저장되는 칸
  const el = e.target, [kind, id, field] = (el.dataset.f || '').split(':'); if (!field || 'keep' in el.dataset) return;
  const v = el.value.trim(), back = () => { flash(el); el.value = el.defaultValue; };
  run(async () => {
    try {
      if (kind === 'g') await save({ groups: { set: [{ id, [field]: v }] } });
      else if (kind === 'm') await save({ members: { set: [{ id, [field]: v }] } });
      else if (kind === 'l') { const x = lecEdit(lecOf(id), field, v); if (!x) return back(); await save({ lectures: { set: [{ id, ...x }] } }); }
      else return;
      toast('저장했습니다');
    } catch (er) { const now = document.querySelector(`[data-f="${CSS.escape(el.dataset.f)}"]`); if (now) { now.value = now.defaultValue; flash(now); } throw er; }
  });
});

document.addEventListener('keydown', (e) => { // 엔터: 같은 줄에 [추가] 단추(data-enter)가 있으면 누르고, 없으면 그 칸을 저장
  if (e.key !== 'Enter' || e.isComposing || e.target.tagName !== 'INPUT') return;
  const line = e.target.closest('.row,.mem'), b = line && line.querySelector('[data-enter]'); if (b) b.click(); else if (e.target.dataset.f) e.target.blur();
});

// ── 카톡으로 보내기: 휴대폰은 공유 창(카카오톡 선택), PC는 복사해서 붙여넣기 ──
const CAN_SHARE = !!navigator.share && matchMedia('(pointer:coarse)').matches, SHARE = CAN_SHARE ? '카톡 공유' : '카톡용 복사';
async function shareText(title, text) {
  if (CAN_SHARE) { try { return void await navigator.share({ title, text }); } catch (e) { if (e && e.name === 'AbortError') return; } }
  await copy(text, '안내문을 복사했습니다. 카톡에 붙여넣어 보내세요');
}
const isOnce = (l) => !!l.startDate && l.startDate === l.endDate, lecUrl = (l) => `${location.origin}/c/${l.token}`;
function lecText(l) {
  const names = l.targets.map(nameOfGroup).filter(Boolean);
  return `[출석 안내] ${l.name}\n${isOnce(l) ? longDate(l.startDate) : `매주 ${DAY[l.weekday]}요일`} ${l.start}~${l.end}\n${names.length ? `대상: ${names.join(', ')}\n` : ''}교육 당일 교육장에서 아래 링크를 눌러 출석해 주세요.${isOnce(l) ? '' : ' (매주 같은 링크입니다)'}\n위치 권한을 허용해야 합니다${C.settings.useCode ? ' · 현장 코드는 현장에서 안내' : ''}\n${lecUrl(l)}`;
}
DO.share = (d) => shareText('출석 안내', lecText(lecOf(d.id)));
DO['share-day'] = () => shareText('출석 안내', OV.lectures.map((l) => lecOf(l.id)).filter(Boolean).map(lecText).join('\n\n──────\n\n'));
DO['lec-share'] = DO.share;
DO['lec-copy'] = (d) => copy(lecUrl(lecOf(d.id)), '출석 링크를 복사했습니다');

// ═══ 현황 ═══
let OV = null, follow = true, pollT = 0; // follow: 오늘을 보고 있으면 자정이 지나 저절로 다음 날로
const clock = (ms) => new Date(ms + 9 * 3600e3).toISOString().slice(11, 16), meters = (m) => (m >= 1000 ? (m / 1000).toFixed(1) + 'km' : Math.round(m) + 'm');
$('date').onchange = () => { if (!$('date').value) $('date').value = today(); follow = $('date').value === today(); run(loadOv); };
DO.day = (d) => { $('date').value = +d.n ? addDays($('date').value, +d.n) : today(); $('date').onchange(); };
async function loadOv() {
  const date = $('date').value, d = await api('overview?date=' + date); if (date !== $('date').value) return;
  if (follow && d.today !== date) { $('date').value = d.today; return loadOv(); }
  OV = d; poll(); const n = d.requests.help.length + d.requests.device.length;
  $('nav-n').textContent = n; $('nav-n').hidden = !n; document.title = (n ? `(${n}) ` : '') + '출석 관리자';
  if (TAB === 'ov') drawOv();
}
function poll() { // 저절로 새로 고침: 출석 받는 동안은 15초, 그 밖에는 1분마다
  const hot = OV && (OV.requests.help.length || OV.requests.device.length || OV.lectures.some((l) => ['early', 'open'].includes(l.phase)));
  clearTimeout(pollT); pollT = setTimeout(() => { if (C) (document.hidden ? Promise.reject() : loadOv()).catch(poll); }, hot ? 15000 : 60000);
}
/** 이름 목록. 많거나 fold 면 눌러서 펼침 (펼친 상태는 새로 고쳐도 그대로) */
function names(title, cls, list, key, fold) {
  if (!list.length) return ''; const text = list.map(esc).join(', ');
  return fold || list.length > 8 ? `<details class="ppl ${cls}" data-k="${key}"><summary>${title} ${list.length}명</summary><span>${text}</span></details>` : `<div class="ppl ${cls}"><b>${title}</b> <span>${text}</span></div>`;
}
function cell(l, g) {
  if (!g || g.na) return '<span class="un">–</span>';
  const k = `${OV.date}|${l.id}|${g.groupId}|`, who = (s) => g.issues.filter((x) => x.status === s).map((x) => x.name + (x.note ? ` (${x.note})` : ''));
  const counts = ['P', 'L', 'A'].filter((s) => g[s]).map((s) => `<b class="${COLOR[s]}">${WORD[s]} ${g[s]}</b>`).join(''), none = l.missed ? '기록 없음' : l.phase === 'open' ? '' : `대상 ${g.total}명`;
  return `${counts || none ? `<div class="cnt">${counts || `<span class="un">${none}</span>`}</div>` : ''}${names('지각', 'late', who('L'), k + 'L')}${names('결석', 'ab', who('A'), k + 'A')}${names('일찍 접수', 'ok', g.early, k + 'E', true)}${l.phase === 'open' ? names('아직', 'un', g.waiting, k + 'U', true) : ''}`;
}
function pill(l) {
  const [t, c = ''] = OV.date > OV.today ? ['예정'] : l.missed ? ['출석을 받지 않음'] : l.phase === 'open' ? [`출석 받는 중 · ${clock(l.closesAt - 60e3)}까지`, 'live'] : l.phase === 'closed' ? ['마감'] : [`${clock(l.opensAt)}부터 출석`];
  return `<span class="pill ${c}">${t}</span>`;
}
function tools(l) {
  const c = lecOf(l.id), id = `data-id="${l.id}"`, se = l.session, soon = OV.date >= OV.today, b = (act, text, cls = '', more = '') => `<button class="${cls}" data-do="${act}" ${id} ${more}>${text}</button>`;
  if (!c) return b('fix', '출석 고치기');
  const over = l.phase === 'closed'; // 끝난 강의는 [출석 고치기]를 앞세움
  return `${soon && !over ? b('share', SHARE, 'pri') : ''}${b('fix', '출석 고치기', over ? 'pri' : '')}${se && !se.open && OV.at < l.closesAt ? b('sess', '다시 열기', '', 'data-open="1"') : ''}
    <details class="more" data-k="more|${OV.date}|${l.id}"><summary>더보기</summary></details><div class="menu">${soon && over ? b('share', SHARE) : ''}${soon ? b('lec-copy', '링크 복사') : ''}${l.phase === 'open' ? b('sess', '지금 마감') : ''}${b('dayoff', '이날 휴강')}
    ${C.settings.useCode && se ? `<span class="pill">현장 코드 ${esc(se.code)}</span>${b('code', '코드 다시 만들기')}` : ''}</div>`;
}
const WHY = {
  denied: () => '위치 권한이 꺼져 있음', noloc: () => '위치를 찾지 못함', acc: (h) => `위치가 정확하지 않음${h.acc ? ` (오차 약 ${meters(h.acc)})` : ''}`,
  far: (h) => `교육장에서 약 ${meters(h.dist)} 떨어진 곳으로 나옴`, absent: () => '결석으로 처리되어 있음', ok: () => '위치는 교육장 안으로 확인됨',
};
function requestsHtml({ requests: { help, device }, noPhone }) {
  const btn = (h, s) => `<button class="${h.suggest === s ? 'pri' : ''}" data-do="help" data-id="${h.id}" data-s="${s}" data-n="${esc(h.name)}">${WORD[s]}</button>`;
  return (help.length ? `<div class="card need"><h3>확인 요청 ${help.length}건</h3><small>교육장에 오셨는지 보고 눌러 주세요. 누르면 그분 휴대폰 화면도 바뀝니다.</small>
    ${help.map((h) => `<div class="rq"><div><b>${esc(h.name)}</b> <small>${esc(h.group)}</small><br><small>${esc(h.lecture)} ${h.date === OV.today ? '' : shortDate(h.date) + ' '}${h.start} · ${clock(Date.parse(h.at))} 요청 · ${(WHY[h.why] || WHY.noloc)(h)}</small></div>${btn(h, 'P')}${btn(h, 'L')}<button data-do="help" data-id="${h.id}" data-s="" data-n="${esc(h.name)}">거절</button></div>`).join('')}</div>` : '')
    + (device.length ? `<div class="card need"><h3>휴대폰 변경 요청 ${device.length}건</h3><small>휴대폰을 바꾼 분입니다. 본인이 맞는지 확인하고 승인하세요. 승인하면 전에 쓰던 휴대폰으로는 출석할 수 없습니다.</small>
    ${device.map((r) => `<div class="rq"><div><b>${esc(r.name)}</b> <small>${esc(r.group)}</small></div><button class="pri" data-do="device" data-id="${r.id}" data-ok="1">승인</button><button data-do="device" data-id="${r.id}">거절</button></div>`).join('')}${device.length > 1 ? '<p><button data-do="device-all">모두 승인</button></p>' : ''}</div>` : '')
    + (noPhone ? `<div class="card row"><span class="grow">전화번호가 없는 분이 <b>${noPhone}명</b> 있습니다. 번호 뒤 4자리가 없으면 처음 출석할 때 막힙니다.</span><button data-do="go-nophone">명단에서 넣기</button></div>` : '');
}
function guideHtml() {
  const st = [[C.venue.lat != null, '교육 장소 정하기', '지도에서 장소를 찍으면 그 안에서만 출석됩니다', 'set', '장소 정하기'], [C.groups.some((g) => g.members.length), '명단 넣기', '엑셀을 올리거나 직접 넣습니다', 'mem', '명단 넣기'], [C.lectures.length > 0, '강의 만들기', '요일과 시간을 한 번만 정하면 매주 저절로 열립니다', 'lec', '강의 만들기']], done = st.filter((x) => x[0]).length;
  return (done < 3 ? `<div class="card start"><div class="start-h"><b>처음 한 번만 준비하세요</b><span class="pill">${done} / 3</span></div>${st.map((x, i) => `<div class="step ${x[0] ? 'is-done' : ''}"><span class="sn">${x[0] ? CHECK : i + 1}</span><div><b>${x[1]}</b><small>${x[2]}</small></div>${x[0] ? '<span class="un">완료</span>' : `<button class="pri" data-tab="${x[3]}">${x[4]}</button>`}</div>`).join('')}</div>` : '')
    + `<div class="flow"><div class="fl"><span class="sn">1</span><div><b>링크 보내기</b><small>아래 강의의 [${SHARE}]를 누릅니다</small></div></div><div class="fl"><span class="sn">2</span><div><b>현황 보기</b><small>이 화면이 저절로 새로 고쳐집니다</small></div></div><button class="fl" data-tab="man"><span class="sn">3</span><div><b>빠진 분 고치기</b><small>[출석 고치기]를 누릅니다</small></div></button></div>`;
}
function drawOv() {
  $('guide').innerHTML = guideHtml(); if (!OV) return;
  const d = OV, n = { P: 0, L: 0, A: 0, U: 0 }, cols = []; paint($('req'), requestsHtml(d));
  for (const l of d.lectures) for (const g of l.groups) if (!g.na) { for (const k in n) n[k] += g[k]; if (!cols.some((c) => c.id === g.groupId)) cols.push({ id: g.groupId, name: g.name }); }
  const at = new Map([...C.groups, ...C.gone.groups].map((g, i) => [g.id, i])); cols.sort((a, b) => at.get(a.id) - at.get(b.id));
  const cellOf = (l, id) => cell(l, l.groups.find((g) => g.groupId === id)), time = (l) => `<span class="un">${l.start}~${l.end}</span>`;
  paint($('ov'), `<div class="day-t"><b>${longDate(d.date)}${d.date === d.today ? ' 오늘' : ''}</b><small>${clock(d.at)} 기준 · 저절로 새로 고쳐집니다</small><button class="ln" data-do="reload">지금 새로 고침</button></div>
    ${d.lectures.length && d.date <= d.today ? `<div class="sum">${[['P', '출석'], ['L', '지각'], ['A', '결석'], ['U', '아직']].map(([k, t]) => `<div><small>${t}</small><b class="${COLOR[k] || 'un'}">${n[k]}</b></div>`).join('')}</div>` : ''}
    ${d.lectures.length > 1 && d.date >= d.today ? `<p><button data-do="share-day">이날 강의 ${d.lectures.length}개 안내문 한꺼번에 ${SHARE}</button></p>` : ''}
    ${d.lectures.length ? `<div class="only-pc card tbl"><table class="ovt" style="--n:${cols.length}"><thead><tr><th class="l">강의</th>${cols.map((c) => `<th>${esc(c.name)}</th>`).join('')}</tr></thead><tbody>${d.lectures.map((l) => `<tr data-lec="${l.id}"><td class="l"><b>${esc(l.name)}</b> ${time(l)}<br>${pill(l)}<div class="tools">${tools(l)}</div></td>${cols.map((c) => `<td data-g="${c.id}">${cellOf(l, c.id)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>
    <div class="only-mob">${d.lectures.map((l) => `<div class="lec" data-lec="${l.id}"><div class="hd"><b>${esc(l.name)}</b>${time(l)}${pill(l)}</div><div class="grp">${l.groups.filter((g) => !g.na).map((g) => `<div class="gc" data-g="${g.groupId}"><b>${esc(g.name)}</b>${cell(l, g)}</div>`).join('')}</div><div class="tools">${tools(l)}</div></div>`).join('')}</div>`
    : `<div class="card un">${d.off.length ? '이날 하는 강의가 없습니다.' : `이날은 강의가 없습니다.${C.lectures.length ? '' : ' [강의]에서 먼저 강의를 만들어 주세요.'}`}</div>`}
    ${d.off.length ? `<div class="card"><h3>쉬는 강의</h3>${d.off.map((l) => `<div class="offrow"><span><b>${esc(l.name)}</b> ${time(l)} <span class="pill warn">${esc(l.why)}</span>${l.marks ? '<br><small>출석 기록이 있지만 휴강이라 통계에서 빠집니다</small>' : ''}</span>${l.ended ? '' : `<button data-do="dayrun" data-id="${l.id}" data-date="${d.date}">이날은 진행하기</button>`}</div>`).join('')}</div>` : ''}`);
}
DO.reload = async () => { await loadOv(); toast('새로 고쳤습니다'); };
DO.help = async (d) => { await api('help', { id: d.id, status: d.s || null }).finally(loadOv); toast(d.s ? `${d.n} 님을 ${WORD[d.s]}으로 처리했습니다` : `${d.n} 님의 요청을 거절했습니다`); };
DO.device = async (d) => { await api('device-requests', { id: d.id, approve: !!d.ok }).finally(loadOv); toast(d.ok ? '승인했습니다. 새 휴대폰으로 출석할 수 있습니다' : '거절했습니다'); };
DO['device-all'] = async () => { const l = OV.requests.device; if (!confirm(`${l.map((r) => r.name).join(', ')} 님을 모두 승인할까요?\n본인이 맞는지 확인한 뒤에 눌러 주세요.`)) return; for (const r of l) await api('device-requests', { id: r.id, approve: true }); await loadOv(); toast('모두 승인했습니다'); };
DO.sess = async (d) => { if (!d.open && !confirm('지금 출석을 마감할까요? 아직 안 오신 분은 결석이 됩니다. [다시 열기]로 되돌릴 수 있습니다.')) return; await api('session', { date: OV.date, lectureId: d.id, open: !!d.open }); await loadOv(); };
DO.code = async (d) => { await api('session', { date: OV.date, lectureId: d.id, newCode: true }); await loadOv(); };
const setDay = async (lectureId, date, go) => { await api('day', { lectureId, date, run: go }); await Promise.all([refresh(), loadOv()]); };
DO.dayoff = async (d) => { const date = d.date || OV.date, l = lecOf(d.id); if (!confirm(`${shortDate(date)} '${l.name}' 강의를 휴강으로 할까요?\n출석이 열리지 않고 결석으로 세지 않습니다. 나중에 되돌릴 수 있습니다.`)) return; await setDay(d.id, date, false); toast('휴강으로 바꿨습니다'); };
DO.dayrun = async (d) => { await setDay(d.id, d.date, true); toast(`${shortDate(d.date)}에 진행합니다`); };
DO.fix = (d) => { MAN.want = d.id; $('md').value = OV.date; show('man'); };
DO['go-nophone'] = () => { $('mem-find').value = ''; $('mem-nophone').checked = true; show('mem'); };

// ═══ 강의 ═══
let NEW = new Set(); // 방금 만든 강의
const seg = (l, f) => `data-f="l:${l.id}:${f}"`;
function lecCard(l) {
  const one = isOnce(l), names = l.targets.map(nameOfGroup).filter(Boolean).map(esc).join(', '), id = `data-id="${l.id}"`, seen = new Set(l.skips.map((s) => s.date));
  const skips = [...l.skips, ...l.off.filter((d) => d >= C.today && !seen.has(d)).map((date) => ({ date, kind: 'off', why: '휴강' }))];
  return `<details class="lcard fold ${NEW.has(l.id) ? 'new' : ''}" data-k="l:${l.id}"><summary><span class="lt"><b>${esc(l.name)}</b>${one ? shortDate(l.startDate) + ' ' : ''}${l.start}~${l.end}
      <small>${names || '모든 단체'} · ${l.next ? `다음 ${shortDate(l.next)}` : '남은 날짜 없음'}</small>${skips.length ? `<small class="late">쉬는 날 ${skips.slice(0, 3).map((s) => `${shortDate(s.date)} ${esc(s.why)}`).join(', ')}${skips.length > 3 ? ` 외 ${skips.length - 3}일` : ''}</small>` : ''}</span><button class="pri" data-do="lec-share" ${id}>${SHARE}</button></summary>
    <div class="lbody"><label class="lab">강의 이름<input ${seg(l, 'name')} value="${esc(l.name)}" maxlength="100"><small>이름을 고치면 지난 기록에도 새 이름으로 나옵니다</small></label>
      <label class="lab">${one ? `날짜<input class="din" ${seg(l, 'day')} value="${l.startDate}">` : `요일<select ${seg(l, 'weekday')} style="font-size:16px">${[...DAY].map((d, n) => `<option value="${n}" ${l.weekday === n ? 'selected' : ''}>매주 ${d}요일</option>`).join('')}</select>`}</label>
      <div class="trow"><label>시작<input class="tin" ${seg(l, 'start')} value="${l.start}"></label><label>끝<input class="tin" ${seg(l, 'end')} value="${l.end}"></label></div>
      ${one ? '<span></span>' : `<div class="trow"><label>기간 시작일<input class="din" data-clear ${seg(l, 'startDate')} value="${l.startDate || ''}" placeholder="비우면 계속"></label><label>기간 종료일<input class="din" data-clear ${seg(l, 'endDate')} value="${l.endDate || ''}" placeholder="비우면 계속"></label></div>`}
      <div class="full">대상 단체 <small>(고르지 않으면 모든 단체)</small><div class="days" style="margin-top:6px">${C.groups.map((g) => `<label><input type="checkbox" data-target="${l.id}" value="${g.id}" ${l.targets.includes(g.id) ? 'checked' : ''}><span>${esc(g.name)}</span></label>`).join('')}</div></div>
      <div class="full">쉬는 날<div style="margin:6px 0">${skips.map((s) => `<span class="chip">${shortDate(s.date)} ${esc(s.why)}<button data-do="${s.kind === 'off' ? 'off-del' : 'dayrun'}" ${id} data-date="${s.date}">${s.kind === 'off' ? '취소' : '진행하기'}</button></span>`).join('')}${l.on.filter((d) => d >= C.today).map((d) => `<span class="chip">${shortDate(d)} 진행<button data-do="dayoff" ${id} data-date="${d}">휴강으로</button></span>`).join('')}${skips.length ? '' : '<span class="un">두 달 안에는 없음</span>'}</div>
        <div class="row"><span><input class="din s" data-keep ${seg(l, 'offAdd')} placeholder="예: 11/27" aria-label="휴강할 날짜"></span><button data-do="off-add" data-enter ${id}>이 강의만 휴강</button></div></div>
      <div class="full row"><button data-do="lec-copy" ${id}>링크 복사</button><button data-do="lec-dup" ${id}>똑같이 하나 더</button><button class="del" data-do="lec-del" ${id}>목록에서 빼기</button></div></div></details>`;
}
function drawLec() {
  const on = new Set([...document.querySelectorAll('#nl-tg input:checked')].map((x) => x.value)); // 고르던 대상 단체 유지
  $('nl-tg').innerHTML = C.groups.map((g) => `<label><input type="checkbox" value="${g.id}" ${on.has(g.id) ? 'checked' : ''}><span>${esc(g.name)}</span></label>`).join('') || '<span class="un">[명단]에 단체를 먼저 넣어 주세요</span>';
  const all = C.lectures.slice().sort((a, b) => (a.startDate || '').localeCompare(isOnce(a) && isOnce(b) ? b.startDate : a.startDate || '') || a.start.localeCompare(b.start) || a.name.localeCompare(b.name, 'ko')), over = (l) => l.endDate && l.endDate < C.today, live = all.filter((l) => !over(l)), past = all.filter(over);
  const block = (t, ls) => (ls.length ? `<h3 class="wd">${t} <small>${ls.length}개</small></h3>${ls.map(lecCard).join('')}` : '');
  paint($('ls'), ([1, 2, 3, 4, 5, 6, 0].map((w) => block(DAY[w] + '요일', live.filter((l) => !isOnce(l) && l.weekday === w))).join('') + block('날짜를 정한 강의', live.filter(isOnce))
    + (past.length ? `<details class="fold sub" data-k="past-lec"><summary>기간이 끝난 강의 ${past.length}개</summary><div class="gap">${past.map(lecCard).join('')}</div></details>` : '')) || '<div class="card un">아직 강의가 없습니다. 위에서 강의를 만들어 주세요.</div>');
  $('hol').checked = !!C.settings.holidayOff;
  $('hols').innerHTML = C.holidays.length ? `<small>다가오는 공휴일${C.settings.holidayOff ? '' : ' (지금은 공휴일에도 수업합니다)'}</small><br>${C.holidays.slice(0, 8).map((h) => `<span class="chip only">${shortDate(h.date)} ${esc(h.name)}</span>`).join('')}` : '';
  $('cls').innerHTML = C.closed.filter((x) => x.date >= C.today).map((x) => `<span class="chip">${shortDate(x.date)} ${esc(x.name)}<button data-do="closed-del" data-date="${x.date}">취소</button></span>`).join('');
  const G = C.gone.lectures; paint($('gone-lec'), G.length ? `<details class="card fold" data-k="gone-lec"><summary>목록에서 뺀 강의 ${G.length}개</summary>${G.map((l) => goneRow(l, `${DAY[l.weekday]} ${l.start}`, 'lec')).join('')}</details>` : '');
}
const goneRow = (x, sub, kind) => `<div class="rq"><div><b>${esc(x.name)}</b> <small>${esc(sub)} · ${shortDate(new Date(Date.parse(x.left) + 9 * 3600e3).toISOString().slice(0, 10))}에 뺌</small></div><button data-do="${kind}-back" data-id="${x.id}">다시 넣기</button><button class="del" data-do="${kind}-purge" data-id="${x.id}" data-n="${esc(x.name)}">기록까지 완전히 지우기</button></div>`;
const sure = (d, what) => prompt(`'${d.n}' ${what}의 출석 기록까지 완전히 지웁니다. 되돌릴 수 없고 지난 통계에서도 사라집니다.\n지우려면 아래 칸에 '삭제'라고 써 주세요.`) === '삭제';
/** 강의 칸을 고쳤을 때 보낼 내용. 알아볼 수 없으면 null */
function lecEdit(l, field, v) {
  if (field === 'name') return v ? { name: v } : null;
  if (field === 'weekday') return { weekday: +v };
  if (field === 'day') { const d = parseDate(v); return d && { startDate: d, endDate: d }; }
  if (field === 'startDate' || field === 'endDate') { const d = v ? parseDate(v) : ''; return d === null ? null : { [field]: d }; }
  const t = parseTime(v); if (!t) return null; if (field === 'end') return { end: t };
  const end = addMin(t, minsOf(l.end) - minsOf(l.start)); // 시작을 옮기면 끝도 같은 길이로 함께
  if (minsOf(end) - minsOf(t) < minsOf(l.end) - minsOf(l.start)) throw new Error('이 시간에는 같은 길이로 강의를 잡을 수 없습니다. 끝나는 시간을 먼저 줄여 주세요');
  return { start: t, end };
}
document.addEventListener('change', (e) => { const t = e.target, id = t.dataset.target; if (id) run(async () => { await save({ lectures: { set: [{ id, [t.checked ? 'targetAdd' : 'targetDel']: t.value }] } }); toast('저장했습니다'); }); });
const field = (f) => document.querySelector(`[data-f="${CSS.escape(f)}"]`);
DO['off-add'] = async (d) => { const el = field(`l:${d.id}:offAdd`), day = parseDate(el.value); if (!day) { flash(el); throw new Error('휴강할 날짜를 넣어 주세요 (예: 11/27, 내일)'); } if (wdOf(day) !== lecOf(d.id).weekday) throw new Error(`${shortDate(day)}은 이 강의가 없는 요일입니다`); await save({ lectures: { set: [{ id: d.id, offAdd: day }] } }, [el]); toast(`${shortDate(day)} 휴강으로 넣었습니다`); };
DO['off-del'] = async (d) => { await save({ lectures: { set: [{ id: d.id, offDel: d.date }] } }); toast('휴강을 취소했습니다'); };
DO['lec-dup'] = async (d) => { const { name, weekday, start, end, startDate, endDate, targets } = lecOf(d.id), ids = await save({ lectures: { set: [{ key: 'n', name: name + ' (복사)', weekday, start, end, startDate, endDate, targets }] } }); NEW = new Set([ids.n]); drawLec(); const c = document.querySelector('.lcard.new'); c.open = true; c.scrollIntoView({ block: 'center' }); toast('하나 더 만들었습니다. 이름과 요일을 고쳐 주세요'); };
DO['lec-del'] = async (d) => { if (!confirm(`'${lecOf(d.id).name}' 강의를 목록에서 뺄까요?\n앞으로 출석이 열리지 않습니다. 지난 기록과 통계는 그대로 남고, 아래 '목록에서 뺀 강의'에서 다시 넣을 수 있습니다.`)) return; await save({ lectures: { del: [d.id] } }); toast('목록에서 뺐습니다'); };
DO['lec-back'] = async (d) => { await save({ lectures: { back: [d.id] } }); toast('다시 넣었습니다. 출석 링크도 전과 같습니다'); };
DO['lec-purge'] = async (d) => { if (sure(d, '강의')) { await save({ lectures: { purge: [d.id] } }); toast('완전히 지웠습니다'); } };
$('hol').onchange = () => run(async () => { await save({ settings: { holidayOff: $('hol').checked } }); toast($('hol').checked ? '공휴일에는 저절로 휴강합니다' : '공휴일에도 출석을 받습니다'); });
DO['closed-add'] = async () => { const day = parseDate($('cl-date').value); if (!day) { flash($('cl-date')); throw new Error('쉬는 날짜를 넣어 주세요 (예: 6/3)'); } await save({ closed: { set: [{ date: day, name: $('cl-name').value }] } }, [$('cl-date'), $('cl-name')]); toast(`${shortDate(day)}은 모든 강의를 쉽니다`); };
DO['closed-del'] = async (d) => { await save({ closed: { del: [d.date] } }); toast('쉬는 날을 취소했습니다'); };

// ── 새 강의 만들기 ──
let MODE = 'weekly', DUR = 90;
const hint = (id, t, cls = '') => { $(id).textContent = t; $(id).className = 'hint ' + cls; }, val = (id) => $(id).value.trim();
$('nl-days').innerHTML = [...DAY].map((d, n) => `<label><input type="checkbox" value="${n}"><span>${d}</span></label>`).join('');
$('nl-startq').innerHTML = '<span class="un">자주 쓰는 시작 시간</span>' + ['09:00', '10:00', '11:00', '13:00', '14:00', '15:00', '16:00', '19:00'].map((t) => `<button type="button" data-qs="${t}">${t}</button>`).join('');
document.querySelectorAll('[data-mode]').forEach((b) => { b.onclick = () => { MODE = b.dataset.mode; document.querySelectorAll('[data-mode]').forEach((x) => x.classList.toggle('on', x === b)); $('nl-weekly').hidden = MODE !== 'weekly'; $('nl-once').hidden = MODE !== 'once'; }; });
function timeHint() {
  const a = val('nl-start'), b = val('nl-end'), st = parseTime(a), en = parseTime(b);
  if (!a && !b) return hint('nl-time-h', '직접 입력하거나 아래 버튼을 누르세요');
  if (a && !st) return hint('nl-time-h', '시작 시간을 알아볼 수 없어요. 예: 10시 반, 1030, 오후 2시', 'bad');
  if (b && !en) return hint('nl-time-h', '끝나는 시간을 알아볼 수 없어요. 예: 12:00, 12시', 'bad');
  if (st && en) return minsOf(en) <= minsOf(st) ? hint('nl-time-h', '끝나는 시간이 시작보다 늦어야 해요', 'bad') : hint('nl-time-h', `${st} ~ ${en} (${durText(minsOf(en) - minsOf(st))})`, 'ok');
  hint('nl-time-h', st ? `시작 ${st}. 끝나는 시간을 넣거나 강의 길이를 누르세요` : '');
}
window.endHint = () => { const st = parseTime(val('nl-start')); return st && addMin(st, DUR); }; $('nl-end').dataset.hint = 'endHint'; // 시간 고르기 창의 처음 값
for (const id of ['nl-start', 'nl-end']) { $(id).addEventListener('input', timeHint); $(id).addEventListener('change', () => { const v = parseTime($(id).value); if (v) $(id).value = v; timeHint(); }); }
document.querySelectorAll('[data-qs]').forEach((b) => { b.onclick = () => { $('nl-start').value = b.dataset.qs; const en = parseTime(val('nl-end')); if (!en || minsOf(en) <= minsOf(b.dataset.qs)) $('nl-end').value = addMin(b.dataset.qs, DUR); timeHint(); }; });
document.querySelectorAll('[data-dur]').forEach((b) => { b.onclick = () => { DUR = +b.dataset.dur; const st = parseTime(val('nl-start')); if (!st) { hint('nl-time-h', '먼저 시작 시간을 넣어 주세요', 'bad'); return $('nl-start').focus(); } $('nl-end').value = addMin(st, DUR); timeHint(); }; });
function dateHint() { const v = val('nl-date'), d = parseDate(v), h = d && (C.holidays.find((x) => x.date === d) || {}).name; hint('nl-date-h', !v ? '' : d ? longDate(d) + (h ? ` · ${h}이지만 날짜를 정한 강의는 그대로 진행합니다` : '') : '날짜를 알아볼 수 없어요. 예: 11/20, 1120, 내일', d ? 'ok' : 'bad'); }
function periodHint() { const a = val('nl-sd'), b = val('nl-ed'), x = parseDate(a), y = parseDate(b); if ((a && !x) || (b && !y)) return hint('nl-per-h', '날짜를 알아볼 수 없어요. 예: 12/1', 'bad'); hint('nl-per-h', x || y ? `${x ? shortDate(x) : '처음'} ~ ${y ? shortDate(y) : '계속'}` : '', 'ok'); }
for (const [id, fn] of [['nl-date', dateHint], ['nl-sd', periodHint], ['nl-ed', periodHint]]) { $(id).addEventListener('input', fn); $(id).addEventListener('change', () => { const d = parseDate($(id).value); if (d) $(id).value = d; fn(); }); }
document.querySelectorAll('[data-qd]').forEach((b) => { b.onclick = () => { $('nl-date').value = addDays(today(), +b.dataset.qd); dateHint(); }; });
async function addLecture() {
  const no = (t, id) => { $('nl-msg').textContent = t; if (id) $(id).focus(); }; no('');
  const name = val('nl-name'), start = parseTime(val('nl-start')), end = parseTime(val('nl-end')), targets = [...document.querySelectorAll('#nl-tg input:checked')].map((x) => x.value); let days = [], startDate = '', endDate = '';
  if (!name) return no('강의 이름을 넣어 주세요', 'nl-name');
  if (MODE === 'once') { const d = parseDate(val('nl-date')); if (!d) return no('날짜를 넣어 주세요 (예: 11/20, 1120, 내일)', 'nl-date'); days = [wdOf(d)]; startDate = endDate = d; }
  else {
    days = [...document.querySelectorAll('#nl-days input:checked')].map((x) => +x.value); if (!days.length) return no('요일을 하나 이상 골라 주세요');
    for (const [id, t] of [['nl-sd', '시작일'], ['nl-ed', '종료일']]) if (val(id) && !parseDate(val(id))) return no(`${t}을 알아볼 수 없어요`, id);
    startDate = parseDate(val('nl-sd')) || ''; endDate = parseDate(val('nl-ed')) || '';
  }
  if (!start) return no('시작 시간을 넣어 주세요 (예: 10시 반, 14:00)', 'nl-start');
  if (!end) return no('끝나는 시간을 넣어 주세요. [강의 길이] 버튼을 눌러도 됩니다', 'nl-end');
  let ids; try { ids = await save({ lectures: { set: days.map((weekday, i) => ({ key: 'n' + i, name, weekday, start, end, startDate, endDate, targets })) } }); } catch (er) { return no(er.message); }
  NEW = new Set(Object.values(ids)); $('nl-name').value = ''; document.querySelectorAll('#nl-days input,#nl-tg input').forEach((x) => { x.checked = false; }); drawLec();
  $('nl-done').innerHTML = `<div class="box2"><b>${esc(name)}</b> 강의를 만들었습니다: ${MODE === 'once' ? longDate(startDate) : `매주 ${days.map((d) => DAY[d]).join('·')}요일`} ${start}~${end}<br><small>강의 날에 저절로 출석이 열립니다. ${days.length === 1 ? '출석 링크를 한 번만 보내 두세요.' : '아래 강의마다 요일별 링크를 보내 주세요.'}</small>
    ${days.length === 1 ? `<div class="row" style="margin-top:8px"><button class="pri" data-do="lec-share" data-id="${ids.n0}">${SHARE}</button><button data-do="lec-copy" data-id="${ids.n0}">링크 복사</button></div>` : ''}</div>`;
  $('nl-done').scrollIntoView({ block: 'center' });
}
$('nl-add').onclick = async () => { $('nl-add').disabled = true; await addLecture(); $('nl-add').disabled = false; };
$('nl-name').onkeydown = (e) => { if (e.key === 'Enter' && !e.isComposing) $('nl-add').click(); };

// ═══ 명단 ═══
let LINK = new Map(); // 구성원 → 개인 링크
async function loadLinks() { LINK = new Map((await api('links')).flatMap((g) => g.members.map((m) => [m.id, `${location.origin}/m/${m.token}`]))); }
const linkText = (m) => `[출석 안내]\n${m.name}님, 본인 전용 출석 링크입니다. 교육 날 교육장에서 눌러 주세요. (위치 권한을 허용해야 합니다)\n다른 사람에게 전달하지 마세요.\n${LINK.get(m.id)}`;
function memRow(m) {
  const id = `data-id="${m.id}"`;
  return `<div class="mem" data-m="${m.id}"><input data-f="m:${m.id}:name" value="${esc(m.name)}" maxlength="50" aria-label="이름"><input class="ph ${m.phone4 ? '' : 'none'}" data-f="m:${m.id}:phone4" value="${esc(m.phone4)}" inputmode="numeric" maxlength="4" placeholder="뒤 4자리" aria-label="${esc(m.name)} 전화번호 뒤 4자리"><span class="st un">${m.bound ? '휴대폰 등록됨' : '휴대폰 등록 전'}</span>
    <details class="more" data-k="mm:${m.id}"><summary>더보기</summary></details><div class="menu"><button class="pri" data-do="mem-share" ${id}>개인 링크 ${SHARE}</button><button data-do="mem-copy" ${id}>안내문 복사</button><button data-do="mem-regen" ${id}>새 링크 발급</button>${m.bound ? `<button data-do="mem-reset" ${id}>휴대폰 등록 지우기</button>` : ''}<button class="del" data-do="mem-del" ${id}>명단에서 빼기</button></div></div>`;
}
function drawMem() {
  const q = $('mem-find').value.trim(), only = $('mem-nophone').checked, some = q || only;
  const groups = C.groups.map((g) => ({ g, ms: g.members.filter((m) => (!q || m.name.includes(q)) && (!only || !m.phone4)) })).filter(({ ms }) => !some || ms.length);
  paint($('gs'), groups.map(({ g, ms }) => { const none = g.members.filter((m) => !m.phone4).length; return `<details class="gcard fold" data-k="${some ? 'find' : 'g'}:${g.id}" ${some || C.groups.length === 1 ? 'open' : ''}><summary>${esc(g.name)} <small>${g.members.length}명${none ? ` · <span class="late">번호 없음 ${none}</span>` : ''}</small></summary><div class="gbody">
    ${some ? '' : `<div class="trow"><label>단체 이름<input data-f="g:${g.id}:name" value="${esc(g.name)}" maxlength="50"></label></div>`}
    <div class="gap">${ms.map(memRow).join('')}</div>${some ? '' : `<div class="mem"><input data-keep data-f="new:${g.id}:name" placeholder="새 구성원 이름" maxlength="50" aria-label="새 구성원 이름"><input class="ph" data-keep data-f="new:${g.id}:phone4" inputmode="numeric" maxlength="4" placeholder="뒤 4자리" aria-label="새 구성원 전화번호 뒤 4자리"><button data-do="mem-add" data-enter data-g="${g.id}">추가</button></div>
    <details class="fold sub" data-k="paste:${g.id}"><summary>여러 명 한꺼번에 넣기</summary><p><small>한 줄에 한 명씩, 이름 뒤에 전화번호를 쓰세요. 엑셀에서 두 칸을 복사해 붙여넣어도 됩니다.</small></p><textarea data-keep data-f="paste:${g.id}" placeholder="홍길동 1234&#10;김영자 010-1234-5678"></textarea><button data-do="mem-paste" data-g="${g.id}">명단에 넣기</button></details>
    <p class="row"><button data-do="links-group" data-g="${g.id}">개인 링크 목록 복사</button><button class="del" data-do="grp-del" data-id="${g.id}">단체 빼기</button></p>`}</div></details>`; }).join('')
    || `<div class="card un">${some ? '찾는 분이 없습니다.' : '아직 단체가 없습니다. 엑셀로 넣거나 아래에서 단체를 추가해 주세요.'}</div>`);
  const { groups: gg, members: gm } = C.gone, gid = new Set(gg.map((g) => g.id)), alone = gm.filter((m) => !gid.has(m.groupId));
  paint($('gone-mem'), gg.length || gm.length ? `<details class="card fold" data-k="gone-mem"><summary>명단에서 뺀 분 ${gm.length}명${gg.length ? ` · 단체 ${gg.length}곳` : ''}</summary><p><small>지난 출석 기록과 통계에는 그대로 남아 있습니다. 개인정보를 지워야 할 때는 [기록까지 완전히 지우기]를 누르세요.</small></p>
    ${gg.map((g) => goneRow(g, `단체 · 구성원 ${gm.filter((m) => m.groupId === g.id).length}명`, 'grp')).join('')}${alone.map((m) => goneRow(m, m.group, 'mem')).join('')}</details>` : '');
}
$('mem-find').oninput = $('mem-nophone').onchange = drawMem;
DO['mem-add'] = async (d) => {
  const n = field(`new:${d.g}:name`), p = field(`new:${d.g}:phone4`), name = n.value.trim(); if (!name) { flash(n); return n.focus(); }
  await save({ members: { set: [{ groupId: d.g, name, phone4: p.value.trim() }] } }, [n, p]); field(`new:${d.g}:name`).focus(); toast(`${name} 님을 넣었습니다`);
};
const last4 = (v) => { const d = String(v ?? '').replace(/\D/g, ''); return d ? d.slice(-4).padStart(4, '0') : ''; };
DO['mem-paste'] = async (d) => {
  const el = field('paste:' + d.g), rows = el.value.split('\n').map((x) => x.trim()).filter(Boolean).map((x) => { const m = x.match(/^(.*?\S)[\s,]+([\d-]{4,})$/); return m ? { name: m[1], phone4: last4(m[2]) } : { name: x, phone4: '' }; }); if (!rows.length) return el.focus();
  await save({ members: { set: rows.map((r) => ({ groupId: d.g, ...r })) } }, [el]); toast(`${rows.length}명을 넣었습니다`);
};
DO['mem-del'] = async (d) => { const m = memOf(d.id); if (!confirm(`${m.name} 님을 명단에서 뺄까요?\n지난 기록과 통계는 그대로 남고, 맨 아래 '명단에서 뺀 분'에서 다시 넣을 수 있습니다.`)) return; await save({ members: { del: [d.id] } }); toast(`${m.name} 님을 명단에서 뺐습니다`); };
DO['mem-back'] = async (d) => { await save({ members: { back: [d.id] } }); toast('다시 넣었습니다'); };
DO['mem-purge'] = async (d) => { if (sure(d, '님')) { await save({ members: { purge: [d.id] } }); toast('완전히 지웠습니다'); } };
const withLink = async (id) => { if (!LINK.has(id)) await loadLinks(); return memOf(id); };
DO['mem-share'] = async (d) => { const m = memOf(d.id); if (!LINK.has(d.id)) await loadLinks(); await shareText('출석 링크', linkText(m)); };
DO['mem-copy'] = async (d) => { const m = await withLink(d.id); await copy(linkText(m), `${m.name} 님께 보낼 안내문을 복사했습니다`); };
DO['mem-regen'] = async (d) => { const m = memOf(d.id); if (!confirm(`${m.name} 님의 새 링크를 만들까요?\n전에 보낸 링크와 등록된 휴대폰은 쓸 수 없게 됩니다.`)) return; await api('regen', { memberId: d.id }); await Promise.all([refresh(), loadLinks()]); toast('새 링크를 만들었습니다. 다시 보내 주세요'); };
DO['mem-reset'] = async (d) => { const m = memOf(d.id); if (!confirm(`${m.name} 님의 휴대폰 등록을 지울까요?\n다음 출석 때 전화번호 뒤 4자리로 다시 등록합니다.`)) return; await api('reset-device', { memberId: d.id }); await refresh(); toast('휴대폰 등록을 지웠습니다'); };
const linkRows = async (groups) => { await loadLinks(); return groups.flatMap((g) => g.members.map((m) => `${g.name}\t${m.name}\t${LINK.get(m.id)}`)).join('\n'); };
DO['links-group'] = async (d) => copy(await linkRows([groupOf(d.g)]), '링크 목록을 복사했습니다. 엑셀에 붙여넣으세요');
DO['links-all'] = async () => copy(await linkRows(C.groups), '전체 링크 목록을 복사했습니다. 엑셀에 붙여넣으세요');
DO['grp-add'] = async () => { const el = $('grp-name'), name = el.value.trim(); if (!name) { flash(el); return el.focus(); } const ids = await save({ groups: { set: [{ key: 'n', name }] } }, [el]); document.querySelector(`[data-k="g:${ids.n}"]`).open = true; toast(`${name}을(를) 추가했습니다`); };
DO['grp-del'] = async (d) => { const g = groupOf(d.id); if (!confirm(`'${g.name}'과 구성원 ${g.members.length}명을 명단에서 뺄까요?\n지난 기록과 통계는 그대로 남고, 맨 아래 '명단에서 뺀 분'에서 다시 넣을 수 있습니다.`)) return; await save({ groups: { del: [d.id] } }); toast(`${g.name}을(를) 뺐습니다`); };
DO['grp-back'] = async (d) => { await save({ groups: { back: [d.id] } }); toast('다시 넣었습니다'); };
DO['grp-purge'] = async (d) => { if (sure(d, '단체와 구성원')) { await save({ groups: { purge: [d.id] } }); toast('완전히 지웠습니다'); } };

// ── 엑셀 명단: 읽기 → 무엇이 바뀌는지 보여 주기 → 반영 ──
let IMP = null;
function parseRoster(rows) {
  const H = { g: /단체|소속|보존회|기관/, n: /이름|성명|성함/, p: /전화|휴대|연락|번호|폰/ }, top = (rows[0] || []).map((x) => String(x ?? '').replace(/\s/g, '')), g = top.findIndex((x) => H.g.test(x)), n = top.findIndex((x) => H.n.test(x));
  const [gi, ni, pi, from] = g >= 0 && n >= 0 ? [g, n, top.findIndex((x, i) => i !== g && i !== n && H.p.test(x)), 1] : [0, 1, 2, 0], out = [], notes = [], seen = new Set(), clean = (v) => String(v ?? '').replace(/\s+/g, ' ').trim();
  rows.slice(from).forEach((r, i) => {
    const grp = clean(r[gi]), name = clean(r[ni]), raw = pi >= 0 ? clean(r[pi]) : '', phone4 = last4(raw), line = i + from + 1; if (!grp && !name && !raw) return;
    if (!grp || !name) return notes.push(`${line}번째 줄: 단체나 이름이 비어 있어 건너뜁니다`);
    const key = [grp, name, phone4].join('|'); if (seen.has(key)) return notes.push(`${line}번째 줄: ${grp} ${name} 님이 두 번 있어 한 번만 넣습니다`);
    seen.add(key); out.push({ grp, name, phone4 }); if (raw && raw.replace(/\D/g, '').length < 4) notes.push(`${grp} ${name}: 전화번호가 4자리보다 짧아 ${phone4}로 넣습니다. 확인해 주세요`);
  });
  return { rows: out, notes };
}
/** 파일과 지금 명단을 맞춰 봄. 이름+번호가 같거나, 이름이 같은 분이 한 분뿐이면 같은 사람으로 봅니다 */
function planImport(rows, replace) {
  const by = new Map(); for (const r of rows) by.set(r.grp, [...(by.get(r.grp) || []), r]);
  const P = { groups: [], add: [], change: [], same: 0, out: [], outGroups: [], edits: { groups: { set: [], del: [] }, members: { set: [], del: [] } } }; let k = 0;
  for (const [name, rs] of by) {
    const g = C.groups.find((x) => x.name === name), key = 'g' + k++; if (!g) { P.groups.push(name); P.edits.groups.set.push({ key, name }); }
    let pool = g ? [...g.members] : [], left = rs; const take = (m) => { pool = pool.filter((x) => x !== m); };
    left = left.filter((r) => { const m = pool.find((x) => x.name === r.name && x.phone4 === r.phone4); if (m) { take(m); P.same++; } return !m; });
    left = left.filter((r) => { const m = pool.filter((x) => x.name === r.name), alone = m.length === 1 && left.filter((x) => x.name === r.name).length === 1; if (!alone) return true; take(m[0]); if (!r.phone4) P.same++; else { P.change.push(`${name} ${r.name} ${m[0].phone4 || '없음'} → ${r.phone4}`); P.edits.members.set.push({ id: m[0].id, phone4: r.phone4 }); } return false; });
    for (const r of left) { P.add.push(`${name} ${r.name}`); P.edits.members.set.push({ ...(g ? { groupId: g.id } : { groupKey: key }), name: r.name, phone4: r.phone4 }); }
    if (replace) for (const m of pool) { P.out.push(`${name} ${m.name}`); P.edits.members.del.push(m.id); }
  }
  if (replace) for (const g of C.groups) if (!by.has(g.name)) { P.outGroups.push(g.name); P.out.push(...g.members.map((m) => `${g.name} ${m.name}`)); P.edits.groups.del.push(g.id); }
  return P;
}
function drawImport() {
  if (!IMP) return void ($('xprev').innerHTML = '');
  const P = planImport(IMP.rows, IMP.replace), item = (t, list, cls) => (list.length ? `<div class="ppl ${cls}"><b>${t}</b> <span>${list.slice(0, 30).map(esc).join(', ')}${list.length > 30 ? ` 외 ${list.length - 30}` : ''}</span></div>` : ''); IMP.plan = P;
  $('xprev').innerHTML = `<div class="box2"><b>새로 추가 ${P.add.length}명 · 번호 변경 ${P.change.length}명 · 그대로 ${P.same}명${IMP.replace ? ` · 명단에서 뺄 분 ${P.out.length}명` : ''}</b>${item('새 단체', P.groups, 'ok')}${item('추가', P.add, 'ok')}${item('번호 변경', P.change, 'late')}${item('뺄 단체', P.outGroups, 'ab')}${item('뺄 분', P.out, 'ab')}${IMP.notes.length ? `<div class="ppl ab">${IMP.notes.slice(0, 20).map(esc).join('<br>')}</div>` : ''}
    <p><label class="ck"><input type="radio" name="xm" value="merge" ${IMP.replace ? '' : 'checked'}> 파일에 있는 분만 추가·변경 (나머지는 그대로)</label><br><label class="ck"><input type="radio" name="xm" value="replace" ${IMP.replace ? 'checked' : ''}> 파일과 똑같이 맞추기 (파일에 없는 분은 명단에서 뺌, 지난 기록은 남음)</label></p>
    <button class="pri" data-do="imp-apply">명단에 반영</button> <button data-do="imp-cancel">취소</button></div>`;
  $('xprev').querySelectorAll('[name=xm]').forEach((r) => { r.onchange = () => { IMP.replace = r.value === 'replace'; drawImport(); }; });
}
const xlsx = () => loadScript('/vendor/xlsx.full.min.js');
$('xf').onchange = (e) => run(async () => {
  const f = e.target.files[0]; e.target.value = ''; if (!f) return; $('xprev').innerHTML = '<p class="un">파일을 읽고 있습니다…</p>';
  try {
    await xlsx(); const buf = await f.arrayBuffer(); let wb;
    if (/\.(csv|txt)$/i.test(f.name)) { let t; try { t = new TextDecoder('utf-8', { fatal: true }).decode(buf); } catch { t = new TextDecoder('euc-kr').decode(buf); } wb = XLSX.read(t, { type: 'string', raw: true }); } // 한국어 엑셀의 CSV 는 두 가지 글자 형식이 있음
    else wb = XLSX.read(buf, { type: 'array' });
    IMP = { ...parseRoster(XLSX.utils.sheet_to_json(wb.Sheets[wb.SheetNames[0]], { header: 1, raw: false, defval: '' })), replace: false }; if (!IMP.rows.length) { IMP = null; throw new Error('파일에서 이름을 찾지 못했습니다. 첫 줄에 단체 · 이름 · 전화번호 제목이 있는지 확인해 주세요'); }
    await refresh(); drawImport();
  } catch (er) { IMP = null; drawImport(); throw er; }
});
DO['imp-cancel'] = () => { IMP = null; drawImport(); };
DO['imp-apply'] = async () => { const cur = IMP, P = cur.plan; if (P.out.length && !confirm(`${P.out.length}명을 명단에서 뺍니다. 지난 기록은 남습니다. 계속할까요?`)) return; await save(P.edits); if (IMP === cur) { IMP = null; drawImport(); } toast(`명단에 반영했습니다 (추가 ${P.add.length}명, 변경 ${P.change.length}명${P.out.length ? `, 뺀 분 ${P.out.length}명` : ''})`); };
async function writeXlsx(name, rows) { await xlsx(); const ws = XLSX.utils.aoa_to_sheet(rows), wb = XLSX.utils.book_new(); ws['!cols'] = [{ wch: 20 }, { wch: 14 }, { wch: 18 }]; XLSX.utils.book_append_sheet(wb, ws, '명단'); XLSX.writeFile(wb, name); }
DO['xls-form'] = () => writeXlsx('출석명단_양식.xlsx', [['단체', '이름', '전화번호'], ['판소리보존회', '홍길동', '010-1234-5678'], ['판소리보존회', '김영자', '1234'], ['전통목공회', '이순희', '010-2222-3333']]);
DO['xls-now'] = () => writeXlsx(`출석명단_${today()}.xlsx`, [['단체', '이름', '전화번호(뒤4자리)'], ...C.groups.flatMap((g) => g.members.map((m) => [g.name, m.name, m.phone4]))]);

// ═══ 출석 수정 ═══
const MAN = { date: '', day: null, data: null, s: {}, n: {}, want: '' }; // s: 바꾼 상태, n: 바꾼 사유
const manAll = () => (MAN.data ? MAN.data.groups.flatMap((g) => g.members) : []), manNow = (m) => (m.id in MAN.s ? MAN.s[m.id] : m.status);
const manChanges = () => manAll().filter((m) => manNow(m) !== m.status || (manNow(m) && m.id in MAN.n && MAN.n[m.id].trim() !== m.note));
const manLeave = () => { const n = manChanges().length; return !n || confirm(`저장하지 않은 변경이 ${n}건 있습니다. 버리고 다른 강의를 열까요?`); };
async function openMan() { // 날짜의 강의 목록 → 강의 한 개 열기. 저장 전 변경이 있으면 그대로 둠
  const want = MAN.want; MAN.want = ''; if (want ? !manLeave() : manChanges().length) { $('md').value = MAN.date; return; }
  $('mout').innerHTML = '<p class="un">불러오는 중…</p>';
  const date = $('md').value || ($('md').value = today()), day = await api('manual?date=' + date), keep = want || (date === MAN.date && $('ml').value);
  Object.assign(MAN, { date, day, data: null, s: {}, n: {} });
  $('ml').innerHTML = day.lectures.map((l) => `<option value="${l.id}" ${l.id === keep ? 'selected' : ''}>${l.start} ${esc(l.name)}</option>`).join('') || '<option value="">강의 없음</option>'; await openManLec();
}
async function openManLec() { $('mout').innerHTML = '<p class="un">불러오는 중…</p>'; const id = $('ml').value, d = id ? await api(`manual?date=${MAN.date}&lectureId=${id}`) : null; Object.assign(MAN, { data: d, s: {}, n: {} }); drawMan(); }
$('md').onchange = () => run(() => { if (!$('md').value) return; if (!manLeave()) { $('md').value = MAN.date; return; } MAN.s = {}; MAN.n = {}; return openMan(); });
$('ml').onchange = () => run(() => { if (!manLeave()) { $('ml').value = MAN.data.lecture.id; return; } return openManLec(); });
function drawMan() {
  const d = MAN.data, off = (MAN.day ? MAN.day.off : []).map((l) => `<p class="un">${esc(l.name)} ${l.start}: 쉬는 날 (${esc(l.why)})</p>`).join('');
  paint($('mout'), (d ? d.groups.map((g) => `<div class="gh"><b>${esc(g.name)}</b>${g.members.some((m) => !manNow(m)) ? `<button data-do="man-rest" data-g="${g.id}">남은 분 모두 출석</button>` : ''}</div>${g.members.map((m) => {
    const s = manNow(m), sub = s !== m.status ? '<span class="late">저장 전</span>' : s ? `${m.via}${m.at ? ' ' + m.at : ''}` : d.auto === 'A' ? '기록 없음 (결석으로 셈)' : '아직';
    return `<div class="mrow"><span class="nm">${esc(m.name)}<small>${sub}${m.left ? ' · 명단에서 뺀 분' : ''}</small></span><span class="seg">${['P', 'L', 'A'].map((x) => `<button class="${s === x ? 'on' : ''}" data-do="man-set" data-mid="${m.id}" data-s="${x}" aria-pressed="${s === x}">${WORD[x]}</button>`).join('')}</span>${s && (s !== 'P' || m.note) ? `<input data-f="n:${m.id}" data-keep data-note="${m.id}" value="${esc(MAN.n[m.id] ?? m.note)}" placeholder="사유 (선택)" maxlength="100" aria-label="${esc(m.name)} 사유">` : ''}</div>`;
  }).join('')}`).join('') + '<p><small>같은 버튼을 한 번 더 누르면 기록이 지워집니다.</small></p>' : `<p class="un">${off ? '' : '이날은 강의가 없습니다.'}</p>`) + off);
  manBar();
}
function manBar() { const n = manChanges().length; $('mbar').hidden = !n; $('mcount').textContent = `바꾼 내용 ${n}건`; }
document.addEventListener('input', (e) => { const id = e.target.dataset.note; if (id) { MAN.n[id] = e.target.value; manBar(); } });
DO['man-set'] = (d) => { const m = manAll().find((x) => x.id === d.mid); MAN.s[m.id] = manNow(m) === d.s ? null : d.s; drawMan(); };
DO['man-rest'] = (d) => { for (const m of MAN.data.groups.find((g) => g.id === d.g).members) if (!manNow(m)) MAN.s[m.id] = 'P'; drawMan(); };
DO['man-undo'] = () => { MAN.s = {}; MAN.n = {}; $('mout').innerHTML = ''; drawMan(); };
DO['man-save'] = async () => { const l = manChanges(), r = await api('manual', { date: MAN.date, lectureId: MAN.data.lecture.id, marks: Object.fromEntries(l.map((m) => [m.id, manNow(m)])), notes: MAN.n }, 'PUT'); $('mout').innerHTML = ''; await openManLec(); toast(`${r.changed}건 저장했습니다`); };

// ═══ 통계 ═══
const period = () => { const a = $('sf').value, b = $('st').value; if (a && b && a > b) throw new Error('기간의 시작일이 종료일보다 늦습니다'); return `from=${a || '0000-00-00'}&to=${b || '9999-99-99'}`; };
const rateBar = (r) => (r == null ? '<span class="un">-</span>' : `<div class="rate"><i><u class="${r >= 80 ? '' : r >= 60 ? 'm' : 'b'}" style="width:${r}%"></u></i><b>${r}%</b></div>`);
async function loadStats() {
  const q = period(), [d, f] = await Promise.all([api('stats?' + q), api('flags?' + q)]), gn = new Map(d.groups.map((g) => [g.id, g.name])), pick = $('rg').value;
  const nums = (x) => `<td class="ok">${x.P}</td><td class="late">${x.L}</td><td class="ab">${x.A}</td><td>${rateBar(x.rate)}</td>`, gone = (x, t) => (x ? ` <small>${t}</small>` : ''), table = (title, cols, rows) => `<h3 style="margin-top:20px">${title}</h3><div class="tbl"><table><thead><tr>${cols.map((c, i) => `<th class="${i ? 'pc-c' : 'l'}">${c}</th>`).join('')}<th>출석</th><th>지각</th><th>결석</th><th>출석률</th></tr></thead><tbody>${rows}</tbody></table></div>`;
  const first = (name, more) => `<td class="l">${name}<small class="mb-t">${more.map(esc).join(' · ')}</small></td>${more.map((x) => `<td class="pc-c">${esc(x)}</td>`).join('')}`; // 휴대폰에서는 딸린 내용을 이름 아래에 붙여 표가 잘리지 않게 함
  $('rg').innerHTML = d.groups.map((g) => `<option value="${g.id}" ${g.id === pick ? 'selected' : ''}>${esc(g.name)}</option>`).join('');
  $('sout').innerHTML = `<p class="gap">이 기간에 실시된 교육 <b>${d.heldCount}회</b></p>` + (d.heldCount ? table('단체별', ['단체', '인원'], d.groups.map((g) => `<tr>${first(esc(g.name) + gone(g.ended, '명단에서 뺀 단체'), [g.members + '명'])}${nums(g)}</tr>`).join(''))
    + table('강의별', ['강의', '요일·시간', '횟수'], d.lectures.map((l) => `<tr>${first(esc(l.name) + gone(l.ended, '목록에서 뺀 강의'), [`${DAY[l.weekday]} ${l.start}`, l.held + '회'])}${nums(l)}</tr>`).join(''))
    + table('구성원별 <small>(출석률 낮은 순)</small>', ['이름', '단체'], d.members.slice().sort((a, b) => (a.rate ?? 101) - (b.rate ?? 101)).map((m) => `<tr>${first(esc(m.name) + gone(m.left, '명단에서 뺀 분'), [gn.get(m.groupId) || ''])}${nums(m)}</tr>`).join('')) : '');
  $('flags').innerHTML = f.length ? f.slice(0, 200).map((x) => `<div class="rq"><div><b>${esc(x.name || x.group)}</b> <small>${x.name ? esc(x.group) : ''}</small><br><small>${shortDate(x.date)} ${esc(x.lecture)}</small></div><div class="late">${x.flags.map(esc).join('<br>')}</div></div>`).join('') + (f.length > 200 ? '<p><small>최근 200건만 표시합니다</small></p>' : '') : '<p class="ok">확인이 필요한 기록이 없습니다.</p>';
}
DO.stat = loadStats;
DO.csv = () => download('export?' + period(), `출석기록_${$('sf').value}_${$('st').value}.csv`);
DO.range = (d) => { const t = today(), y = +t.slice(0, 4), m = +t.slice(5, 7), pm = m === 1 ? `${y - 1}-12` : `${y}-${p2(m - 1)}`; [$('sf').value, $('st').value] = d.r === 'year' ? [`${y}-01-01`, t] : d.r === 'last' ? [pm + '-01', addDays(t.slice(0, 8) + '01', -1)] : [t.slice(0, 8) + '01', t]; return loadStats(); };
DO.print = async () => {
  const q = period(), w = window.open('', '_blank'); if (!w) throw new Error('새 창이 막혀 있습니다. 주소창 오른쪽의 팝업 차단 표시를 눌러 허용한 뒤 다시 눌러 주세요');
  try {
    const r = await api(`report?${q}&groupId=${$('rg').value}`), sym = { P: '○', L: '△', A: '×', U: '-' }, wide = r.cols.length > 10, day = (d) => d.replace(/-/g, '.');
    w.document.write(`<!doctype html><html lang="ko"><head><meta charset="utf-8"><title>${esc(r.group.name)} 출석부</title><link rel="stylesheet" href="${location.origin}/vendor/pretendard/pretendardvariable-dynamic-subset.css"><style>
@page{size:A4 ${wide ? 'landscape' : 'portrait'};margin:14mm}*{box-sizing:border-box}body{font:12px/1.5 "Pretendard Variable","Malgun Gothic","Noto Sans KR",sans-serif;color:#111;margin:0;padding:16px}
h1{font-size:20px;margin:0 0 4px}.meta{color:#555;margin-bottom:12px}table{border-collapse:collapse;width:100%}th,td{border:1px solid #888;padding:5px 4px;text-align:center}th{background:#f1f1f1;font-weight:600}th small{font-weight:400;color:#555;font-size:10px}
td.n{text-align:left;white-space:nowrap}td.s{font-size:14px}td.A{color:#b3261e}td.L{color:#a96100}.sign{display:flex;justify-content:flex-end;gap:40px;margin-top:24px}.sign div{border-top:1px solid #111;width:160px;text-align:center;padding-top:4px}
.bar{margin-bottom:12px}button{font:inherit;padding:8px 16px;border:1px solid #888;border-radius:6px;background:#fff;cursor:pointer}tr{break-inside:avoid}@media print{.bar{display:none}body{padding:0}}</style></head><body><div class="bar"><button onclick="print()">인쇄 / PDF로 저장</button></div>
<h1>${esc(r.group.name)} 교육 출석부</h1><div class="meta">기간 ${r.from === '0000-00-00' ? '처음' : day(r.from)} ~ ${r.to === '9999-99-99' ? '지금' : day(r.to)} · 실시 ${r.cols.length}회${r.venue ? ` · 장소 ${esc(r.venue)}` : ''} · ○ 출석 △ 지각 × 결석 · 빈칸은 대상이 아닌 날</div>
${r.cols.length ? `<table><thead><tr><th>번호</th><th>이름</th>${r.cols.map((c) => `<th>${+c.date.slice(5, 7)}/${+c.date.slice(8)}(${c.wd})<br><small>${esc(c.lecture)}<br>${c.start}</small></th>`).join('')}<th>출석</th><th>지각</th><th>결석</th><th>출석률</th></tr></thead><tbody>${r.rows.map((m, i) => `<tr><td>${i + 1}</td><td class="n">${esc(m.name)}${m.left ? ' <small>(뺀 분)</small>' : ''}</td>${m.marks.map((x) => `<td class="s ${x}">${sym[x] || ''}</td>`).join('')}<td>${m.P}</td><td>${m.L}</td><td>${m.A}</td><td>${m.rate == null ? '-' : m.rate + '%'}</td></tr>`).join('')}</tbody></table>` : '<p>이 기간에 실시된 교육이 없습니다.</p>'}
<div class="sign"><div>담당자</div><div>확인</div></div></body></html>`); w.document.close();
  } catch (e) { w.close(); throw e; }
};

// ═══ 설정 (여기만 [설정 저장]을 눌러야 저장) ═══
const FIELDS = { sob: ['settings', 'openBefore'], sla: ['settings', 'lateAfter'], scl: ['settings', 'closeAfter'], suc: ['settings', 'useCode'], kkey: ['settings', 'kakaoKey'], vn: ['venue', 'name'], vr: ['venue', 'radius'], vlat: ['venue', 'lat'], vlng: ['venue', 'lng'] };
let BASE = null; // 화면에 채웠을 때의 값
const setVal = (id) => ($(id).type === 'checkbox' ? $(id).checked : $(id).value.trim()), setChanges = () => Object.keys(FIELDS).filter((id) => setVal(id) !== BASE[id]);
const setBar = () => { $('setbar').hidden = !BASE || !setChanges().length; };
function drawSet(force) {
  if (BASE && !force && setChanges().length) return setBar();       // 고치는 중이면 건드리지 않음
  const was = BASE && BASE.vlat + BASE.vlng + BASE.vr; for (const [id, [k, f]] of Object.entries(FIELDS)) if ($(id).type === 'checkbox') $(id).checked = !!C[k][f]; else $(id).value = C[k][f] ?? '';
  BASE = Object.fromEntries(Object.keys(FIELDS).map((id) => [id, setVal(id)])); setBar(); if (was !== null && was !== BASE.vlat + BASE.vlng + BASE.vr) syncMap();
}
$('v-set').addEventListener('input', setBar); $('v-set').addEventListener('change', setBar);
DO['set-undo'] = () => { drawSet(true); syncMap(); };
DO['set-save'] = async () => {
  const edits = { settings: {}, venue: {} }, ch = setChanges(); if (ch.includes('vlat') || ch.includes('vlng')) ch.push('vlat', 'vlng');
  for (const id of ch) edits[FIELDS[id][0]][FIELDS[id][1]] = setVal(id);
  await save(edits); drawSet(true); toast('저장했습니다');
};

// ── 백업·복원 ──
async function loadBackups() { const l = await api('backups'); $('bklist').innerHTML = l.length ? l.map((d) => `<button data-do="restore-day" data-date="${esc(d)}">${longDate(d)}로 되돌리기</button>`).join('') : '<span class="un">아직 자동 백업이 없습니다. 하루에 한 번 저절로 만들어집니다.</span>'; }
const restored = async (body) => { const r = await api('restore', body); BASE = null; IMP = null; drawImport(); await refresh(); await loadOv(); toast(`되돌렸습니다 (단체 ${r.groups}, 구성원 ${r.members}, 강의 ${r.lectures})`); };
DO.backup = () => download('backup', `출석백업_${today()}.json`);
DO['restore-day'] = async (d) => { if (confirm(`${longDate(d.date)}의 명단·강의·설정으로 되돌릴까요?\n그 뒤에 바꾼 명단과 강의는 되돌아가고, 출석 기록은 그대로 남습니다.`)) await restored({ date: d.date }); };
$('bkfile').onchange = (e) => run(async () => {
  const f = e.target.files[0]; e.target.value = ''; if (!f) return; let data; try { data = JSON.parse(await f.text()); } catch { throw new Error('백업 파일을 읽을 수 없습니다'); }
  if (confirm('지금 데이터가 이 파일의 내용으로 모두 바뀝니다. 복원할까요?\n먼저 [전체 백업 내려받기]로 지금 상태를 받아 두는 것을 권합니다.')) await restored({ data });
});

if (pw) api('config').then(start).catch(() => {});
