// 국가무형유산 출석체크 — 플랫폼 공통 로직 (Node 로컬 서버 / Cloudflare Worker 공용)
// Web 표준 Request/Response만 사용합니다.
//
// 저장 데이터(db)
//   groups·members·lectures    지금 쓰는 단체·구성원·강의
//   gone                       명단에서 뺀 것. 지난 통계에 이름이 나오도록 보관합니다 (left: 뺀 시각)
//   sessions[토큰]             날짜별로 연 출석. s = 그날의 시간·대상 단체 (나중에 강의를 고쳐도 지난 기록은 그대로)
//   records[날짜][강의][단체]  { marks: { 구성원: 'P'|'L'|'A' }, meta: { 구성원: 시각·방식·사유 } }
//   closed                     전체 휴강일 { 날짜: 이름 }
//   early                      출석이 열리기 전에 교육장에서 미리 접수한 분. 시간이 되면 저절로 출석으로 바뀝니다
//   helps                      출석자가 보낸 확인 요청 (위치가 안 잡힘 등)
//   bindings                   구성원 → 등록된 휴대폰 (한 휴대폰 = 한 사람)
//   sigs                       오늘 출석한 휴대폰들의 흔적. 날마다 바뀌는 값으로 섞은 요약값만 두고 다음 날 버립니다
import { applyEdits, dateOk, EditError } from './edit.js';
import { holidaysOf, holidayName } from './holidays.js';

const DEFAULT_SETTINGS = {
  openBefore: 30, lateAfter: 10, closeAfter: 30, // 시작 몇 분 전부터 / 시작 몇 분 뒤부터 지각 / 시작 몇 분 뒤 마감
  useCode: false,                                // 현장 코드도 함께 입력받기
  holidayOff: true,                              // 공휴일에는 저절로 휴강
  kakaoKey: '98e9337e1fcfe2a748b760581782a406',  // 카카오(다음) 지도 JavaScript 키 (관리자 화면에서만 사용)
};

export function emptyDb() {
  return {
    groups: [], members: [], lectures: [], gone: { groups: [], members: [], lectures: [] }, closed: {},
    records: {}, sessions: {}, bindings: {}, deviceRequests: [], early: [], helps: [], sigs: { date: '', salt: '', list: [] },
    settings: { ...DEFAULT_SETTINGS }, venue: { name: '', lat: null, lng: null, radius: 150 },
  };
}

const MIN = 60e3, DAY = 86400e3;
const EARLY = 60 * MIN; // 출석이 열리기 1시간 전부터는 미리 접수를 받음
const uid = (p) => p + Math.random().toString(36).slice(2, 8);
function newToken() {
  const a = new Uint8Array(9); crypto.getRandomValues(a);
  return btoa(String.fromCharCode(...a)).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}
const newCode = () => String(Math.floor(1000 + Math.random() * 9000));
const copy = (x) => JSON.parse(JSON.stringify(x));
const snapOf = (l) => ({ start: l.start, end: l.end, targets: [...(l.targets || [])] });
const hasMarks = (byGroup) => Object.values(byGroup || {}).some((g) => Object.keys((g && g.marks) || {}).length > 0);

// 로컬 개발·시험용 샘플 데이터
export function seedDb(db) {
  ['A단체', 'B단체', 'C단체', 'D단체', 'E단체', 'F단체'].forEach((n, i) => {
    const g = { id: 'g' + (i + 1), name: n };
    db.groups.push(g);
    for (let k = 1; k <= 3; k++) db.members.push({ id: uid('m'), groupId: g.id, name: `${n} 구성원${k}`, phone4: '' });
  });
  let n = 1;
  for (const d of [1, 2, 3, 4, 5]) for (const [s, e] of [['09:00', '10:30'], ['10:40', '12:10'], ['13:30', '15:00'], ['15:10', '16:40']])
    db.lectures.push({ id: 'l' + n, name: `강의 ${n++}`, weekday: d, start: s, end: e, startDate: '', endDate: '', off: [], targets: [] });
}

// 저장된 데이터를 현재 형식으로 보정. 바뀐 게 있으면 true
export function normalizeDb(db) {
  let changed = false;
  const base = emptyDb();
  for (const k of Object.keys(base)) if (db[k] === undefined || db[k] === null) { db[k] = base[k]; changed = true; }
  for (const k of Object.keys(base.gone)) if (!Array.isArray(db.gone[k])) { db.gone[k] = []; changed = true; }
  db.settings = { ...DEFAULT_SETTINGS, ...db.settings };
  // 비어 있거나, 예전에 잘못 넣었던 키(지도용이 아닌 키)면 기본 카카오 JavaScript 키로 바꿉니다
  if (!db.settings.kakaoKey || /^a1e32e80[0-9a-f]{24}$/.test(db.settings.kakaoKey)) db.settings.kakaoKey = DEFAULT_SETTINGS.kakaoKey;
  for (const g of [...db.groups, ...db.gone.groups]) if ('pin' in g) { delete g.pin; changed = true; } // 단체 대표 PIN 화면은 없앴으므로 남은 PIN도 지움
  for (const m of db.members) if (!m.qr) { m.qr = newToken(); changed = true; }
  for (const l of db.lectures) if (!l.token) { l.token = newToken(); changed = true; }
  // 이전 버전의 기록에는 그날의 시간·대상 단체가 따로 없으므로 지금 강의 내용으로 채워 둡니다
  const lec = new Map([...db.gone.lectures, ...db.lectures].map((l) => [l.id, l])), have = new Set();
  for (const v of Object.values(db.sessions)) {
    have.add(v.date + '|' + v.lectureId);
    if (!v.s && lec.has(v.lectureId)) { v.s = snapOf(lec.get(v.lectureId)); changed = true; }
  }
  for (const [date, byL] of Object.entries(db.records)) for (const id of Object.keys(byL)) if (lec.has(id) && !have.has(date + '|' + id)) {
    db.sessions[newToken()] = { date, lectureId: id, code: newCode(), open: true, auto: true, s: snapOf(lec.get(id)) }; changed = true;
  }
  return changed;
}

/**
 * @param {{db: object, persist: (db: object, dates: string[]) => void, adminPassword?: string, backups?: object}} opts
 * @returns {{ handle: (req: Request) => Promise<Response|null> }}  /api/* 가 아니면 null
 */
export function createCore({ db, persist, adminPassword, backups }) {
  const dirty = new Set();
  const save = () => { const d = [...dirty]; dirty.clear(); persist(db, d); };
  if (normalizeDb(db)) save();

  // ── 요청·응답 ──
  const json = (code, obj) => new Response(JSON.stringify(obj), { status: code, headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' } });
  const fail = (status, error, more) => json(status, { error, ...more });
  async function body(req, max = 2e6) {
    const t = await req.text();
    if (t.length > max) throw new Error('보낸 내용이 너무 큽니다');
    return t ? JSON.parse(t) : {};
  }
  const same = (a, b) => { // 길이가 달라도 일정한 시간으로 비교
    a = String(a ?? ''); b = String(b ?? ''); let r = a.length ^ b.length;
    for (let i = 0; i < Math.max(a.length, b.length); i++) r |= (a.charCodeAt(i) || 0) ^ (b.charCodeAt(i) || 0);
    return r === 0;
  };
  const isAdmin = (req) => !!adminPassword && same(req.headers.get('x-admin'), adminPassword);
  const ip = (req) => req.headers.get('cf-connecting-ip') || 'local';
  // 실패 횟수 제한: 10분 안에 10번 틀리면 10분간 차단 (메모리 보관)
  const fails = new Map(), TRY_LATER = '시도가 너무 많습니다. 10분 뒤에 다시 시도하세요';
  const blocked = (k) => { const f = fails.get(k); if (!f) return false; if (Date.now() - f.t > 10 * MIN) { fails.delete(k); return false; } return f.n >= 10; };
  const strike = (k) => { const f = fails.get(k); if (!f || Date.now() - f.t > 10 * MIN) fails.set(k, { n: 1, t: Date.now() }); else f.n++; if (fails.size > 5000) fails.clear(); };

  // ── 날짜·시간 (한국 시간) ──
  const kst = (ms = Date.now()) => new Date(ms + 9 * 60 * MIN);
  const dateOf = (ms) => kst(ms).toISOString().slice(0, 10);
  const today = () => dateOf();
  const addDays = (d, n) => new Date(Date.parse(d + 'T00:00:00Z') + n * DAY).toISOString().slice(0, 10);
  const weekdayOf = (d) => new Date(d + 'T00:00:00Z').getUTCDay();
  const dayName = (d) => '일월화수목금토'[weekdayOf(d)];
  const hhmm = (iso) => (iso ? kst(Date.parse(iso)).toISOString().slice(11, 16) : '');
  const clockText = (ms) => { const k = kst(ms), h = k.getUTCHours(), m = k.getUTCMinutes(); return `${h < 12 ? '오전' : '오후'} ${h % 12 || 12}시${m ? ` ${m}분` : ''}`; };
  const iso = () => new Date().toISOString();

  // ── 명단 ──
  const lectureById = (id) => db.lectures.find((l) => l.id === id) || db.gone.lectures.find((l) => l.id === id) || null;
  const groupById = (id) => db.groups.find((g) => g.id === id) || db.gone.groups.find((g) => g.id === id) || null;
  const groupName = (id) => (groupById(id) || {}).name || '';
  const memberById = (id) => db.members.find((m) => m.id === id) || null;
  const memberOfDevice = (dev) => { if (!dev) return null; const e = Object.entries(db.bindings).find(([, v]) => v === dev); return e ? memberById(e[0]) : null; };
  const targeted = (l, groupId) => !(l.targets && l.targets.length) || l.targets.includes(groupId); // 대상 단체 (비우면 전체)
  function everyone() { // 지금 명단 + 뺀 분(지난 기록용), 단체 순서대로
    const at = new Map([...db.groups, ...db.gone.groups].map((g, i) => [g.id, i]));
    return [...db.members, ...db.gone.members].sort((a, b) => (at.get(a.groupId) ?? 1e6) - (at.get(b.groupId) ?? 1e6));
  }
  function labeler(list = everyone()) { // 같은 단체에 이름이 같은 분이 있으면 전화번호 뒤 4자리를 붙여 구분 (관리자 화면 전용)
    const n = new Map(), key = (m) => m.groupId + '|' + m.name;
    for (const m of list) n.set(key(m), (n.get(key(m)) || 0) + 1);
    return (m) => (n.get(key(m)) > 1 && m.phone4 ? `${m.name}(${m.phone4})` : m.name);
  }
  const listedAt = (m, ms) => // 그 시각에 명단에 있던 분인지
    !(m.joined && Date.parse(m.joined) >= ms) && !(m.left && Date.parse(m.left) < ms) && !(m.gaps || []).some(([a, b]) => Date.parse(a) < ms && ms <= Date.parse(b));

  // ── 강의 일정·휴강 ──
  const scheduled = (date, l) => l.weekday === weekdayOf(date) && (!l.startDate || date >= l.startDate) && (!l.endDate || date <= l.endDate);
  function cancelOf(date, l) { // 휴강이면 { kind, why }, 아니면 null
    if ((l.off || []).includes(date)) return { kind: 'off', why: '휴강' };
    if ((l.on || []).includes(date)) return null;                       // [이날은 진행하기]를 누른 날
    if (db.closed[date]) return { kind: 'closed', why: db.closed[date] };
    const oneDay = l.startDate && l.startDate === l.endDate;            // 날짜를 정해 만든 하루짜리 강의는 공휴일이어도 진행
    const h = db.settings.holidayOff && !oneDay && holidayName(date);
    return h ? { kind: 'holiday', why: h } : null;
  }
  const runsOn = (date, l) => scheduled(date, l) && !cancelOf(date, l);
  function nextDateOf(l) { // 오늘 다음으로 이 강의를 하는 날
    let d = l.startDate > today() ? l.startDate : addDays(today(), 1);
    for (let i = 0; i < 400; i++, d = addDays(d, 1)) { if (l.endDate && d > l.endDate) return null; if (runsOn(d, l)) return d; }
    return null;
  }
  // 출석 인정 시간. before(아직) → early(미리 접수) → open(출석) → closed(마감). lateAt·closesAt 은 "이 시각부터 지각·마감"
  function clockOf(date, l) {
    const S = db.settings, t0 = Date.parse(`${date}T${l.start}:00+09:00`), now = Date.now();
    const opensAt = t0 - S.openBefore * MIN, lateAt = t0 + (S.lateAfter + 1) * MIN, closesAt = t0 + (S.closeAfter + 1) * MIN;
    const earlyAt = S.useCode ? opensAt : opensAt - EARLY; // 현장 코드를 쓰면 미리 접수하지 않음
    return { earlyAt, opensAt, lateAt, closesAt, phase: now < earlyAt ? 'before' : now < opensAt ? 'early' : now < closesAt ? 'open' : 'closed', status: now < lateAt ? 'P' : 'L' };
  }

  // ── 날짜별 출석 ──
  const findSession = (date, lectureId) => { const e = Object.entries(db.sessions).find(([, v]) => v.date === date && v.lectureId === lectureId); return e ? { token: e[0], ...e[1] } : null; };
  function openSession(date, l) { // 없으면 새로 엶
    const se = findSession(date, l.id); if (se) return se;
    const token = newToken(); db.sessions[token] = { date, lectureId: l.id, code: newCode(), open: true, auto: true, s: snapOf(l) };
    return { token, ...db.sessions[token] };
  }
  const asOn = (l, se) => (se && se.s ? { ...l, ...se.s } : l); // 그날의 시간·대상 단체로 본 강의
  function openToday() { // 오늘 하는 강의의 출석을 엶. 이미 마감 시각이 지난 강의(방금 만든 경우 등)는 열지 않아 결석으로 세지 않음
    const d = today(); let n = 0;
    for (const l of db.lectures) if (runsOn(d, l) && clockOf(d, l).phase !== 'closed' && !findSession(d, l.id)) { openSession(d, l); n++; }
    return n;
  }
  function syncSessions() { // 강의를 고친 뒤: 아직 끝나지 않은 출석은 새 내용으로 맞추고, 지난 출석은 그대로 둠
    const d = today();
    for (const [token, v] of Object.entries(db.sessions)) {
      if (v.date < d) continue;
      const l = db.lectures.find((x) => x.id === v.lectureId), any = hasMarks((db.records[v.date] || {})[v.lectureId]);
      if (any && clockOf(v.date, asOn(l || {}, v)).phase === 'closed') continue;
      if (l && scheduled(v.date, l)) v.s = snapOf(l); else if (!any) delete db.sessions[token];
    }
  }
  function settleEarly() { // 미리 접수한 분을 출석 시간이 되면 출석으로 바꿈. 모든 요청 앞에서 확인하므로 화면을 닫아 두어도 됩니다
    const wait = [], d = today();
    for (const e of db.early) {
      const m = memberById(e.memberId), l = db.lectures.find((x) => x.id === e.lectureId), se = findSession(e.date, e.lectureId); if (!m || !l || !(se || scheduled(e.date, l))) continue;
      const t = clockOf(e.date, asOn(l, se)); if (Date.now() < t.opensAt || (cancelOf(e.date, l) && e.date === d)) { wait.push(e); continue; } // 오늘 휴강이면 취소될 수 있으니 남겨 둠
      const at = Date.parse(e.at); if (cancelOf(e.date, l) || at < t.earlyAt || cellOf(e.date, l.id, m)) continue;                              // 시간이 크게 미뤄졌으면 다시 눌러야 함
      const { date, lectureId, memberId, ...meta } = e; mark(date, l, m, 'P', { ...meta, early: true, self: true });
    }
    if (wait.length === db.early.length) return;
    db.early = wait; save();
  }
  let lastTick = '';
  function tick() {
    if (db.early.length) settleEarly();
    const d = today(); if (lastTick === d) return; lastTick = d;      // 아래는 하루 한 번: 오늘 강의의 출석을 자동으로 열고, 지난 임시 정보를 치움
    let changed = openToday() > 0;
    const helps = db.helps.filter((h) => (h.state === 'wait' ? h.date >= addDays(d, -14) : h.date === d));
    if (helps.length !== db.helps.length) { db.helps = helps; changed = true; }
    if (db.sigs.date !== d) { db.sigs = { date: d, salt: newToken() + newToken(), list: [] }; changed = true; }
    if (changed) save();
  }
  /** 링크 → 오늘의 출석. 매주 같은 강의 링크와, 예전의 날짜별 링크를 모두 지원 */
  function resolve(token) {
    const old = Object.hasOwn(db.sessions, token) ? { token, ...db.sessions[token] } : null;
    const l = db.lectures.find((x) => (old ? x.id === old.lectureId : x.token === token));
    if (!l) return db.gone.lectures.some((x) => (old ? x.id === old.lectureId : x.token === token)) ? { ended: true } : null;
    const date = old ? old.date : today(), off = cancelOf(date, l), se = old || findSession(date, l.id);
    if (off || (!se && !scheduled(date, l))) return { l, notToday: true, why: off && (se || scheduled(date, l)) ? off.why : '', next: nextDateOf(l) };
    const L = asOn(l, se), t = clockOf(date, L);
    if (se && !se.open) t.phase = 'closed';
    return { l: L, date, se, t };
  }

  // ── 기록 ──
  const cellOf = (date, lectureId, m) => { // 한 분의 그날 기록 { s, mt } 또는 null
    const r = ((db.records[date] || {})[lectureId] || {})[m.groupId], s = r && r.marks && r.marks[m.id];
    return s ? { s, mt: (r.meta || {})[m.id] || { via: 'group', at: r.at } } : null; // 예전 단체 대표 화면(지금은 없음)에서 넣은 기록에는 상세 기록이 없음
  };
  function mark(date, l, m, status, meta) {
    openSession(date, l);
    const r = ((db.records[date] ||= {})[l.id] ||= {})[m.groupId] ||= { marks: {}, meta: {} };
    r.marks[m.id] = status; (r.meta ||= {})[m.id] = { at: iso(), ...meta }; r.at = iso();
    db.early = db.early.filter((e) => !(e.date === date && e.lectureId === l.id && e.memberId === m.id));
    for (const h of db.helps) if (h.state === 'wait' && h.date === date && h.lectureId === l.id && h.memberId === m.id) { // 기다리던 확인 요청도 함께 마무리
      h.state = status === 'A' ? 'no' : 'ok'; h.status = status; delete h.dev;
    }
    dirty.add(date);
  }
  function unmark(date, l, m) {
    const byG = (db.records[date] || {})[l.id] || {}, r = byG[m.groupId]; if (!r) return;
    delete (r.marks || {})[m.id]; delete (r.meta || {})[m.id];
    if (!Object.keys(r.marks || {}).length) delete byG[m.groupId];
    if (!Object.keys(byG).length) delete db.records[date][l.id];
    if (!Object.keys(db.records[date]).length) delete db.records[date];
    dirty.add(date);
  }
  const arrivedAt = (mt) => mt.in || (mt.via === 'admin' ? '' : mt.at) || ''; // 실제로 오신 시각을 아는 경우만
  const byWhom = (mt) => (mt.via === 'admin' ? '담당자' : mt.via === 'group' ? '단체 대표' : '본인');

  // ── 집계 ──
  // 실시된 교육 = 출석을 열었거나 기록이 있는 (날짜, 강의). 휴강한 날과, 아직 받는 중인데 한 분도 없는 강의는 뺍니다
  function heldList(from, to) {
    const out = [], d = today(), seen = new Map(), lec = new Map([...db.gone.lectures, ...db.lectures].map((l) => [l.id, l]));
    for (const v of Object.values(db.sessions)) if (v.date >= from && v.date <= to && v.date <= d) seen.set(v.date + '|' + v.lectureId, v);
    for (const date of Object.keys(db.records)) if (date >= from && date <= to && date <= d) for (const id of Object.keys(db.records[date])) if (!seen.has(date + '|' + id)) seen.set(date + '|' + id, null);
    for (const [k, se] of seen) {
      const [date, id] = k.split('|'), l = lec.get(id); if (!l) continue;
      const rec = (db.records[date] || {})[id] || {}, any = hasMarks(rec), off = cancelOf(date, l);
      if (off && !(off.kind === 'holiday' && any)) continue;            // 공휴일이어도 실제로 출석한 날은 한 것으로 셈
      const L = asOn(l, se), t = clockOf(date, L), live = t.phase !== 'closed' && !(se && !se.open);
      if (live && !any) continue;
      out.push({ date, l: L, rec, live, closesAt: t.closesAt });
    }
    return out.sort((a, b) => (a.date + a.l.start).localeCompare(b.date + b.l.start));
  }
  /** 그 교육의 대상자와 결과. 기록이 없는 분은 받는 중이면 'U'(아직), 끝났으면 'A'(결석) */
  function rollOf(h, people) {
    const out = [];
    for (const m of people) {
      const r = h.rec[m.groupId], s = r && r.marks && r.marks[m.id];
      if (s) out.push({ m, s, mt: (r.meta || {})[m.id] || { via: 'group', at: r.at } });
      else if (targeted(h.l, m.groupId) && listedAt(m, h.closesAt)) out.push({ m, s: h.live ? 'U' : 'A', mt: null });
    }
    return out;
  }
  const zero = () => ({ P: 0, L: 0, A: 0 });
  const total = (o) => o.P + o.L + o.A;
  const rate = (o) => (total(o) ? Math.round(((o.P + o.L) / total(o)) * 1000) / 10 : null);

  function stats(from, to) {
    const held = heldList(from, to), people = everyone(), name = labeler(people);
    const byM = new Map(people.map((m) => [m.id, zero()])), byG = new Map(), byL = new Map();
    for (const h of held) {
      const cur = lectureById(h.l.id);
      if (!byL.has(cur.id)) byL.set(cur.id, { id: cur.id, name: cur.name, weekday: cur.weekday, start: cur.start, ended: !!cur.left, held: 0, ...zero() });
      const L = byL.get(cur.id); L.held++;
      for (const { m, s } of rollOf(h, people)) if (s !== 'U') {
        if (!byG.has(m.groupId)) byG.set(m.groupId, zero());
        byM.get(m.id)[s]++; byG.get(m.groupId)[s]++; L[s]++;
      }
    }
    const groups = [...db.groups, ...db.gone.groups.filter((g) => byG.has(g.id))];
    return {
      from, to, heldCount: held.length,
      groups: groups.map((g) => { const c = byG.get(g.id) || zero(); return { id: g.id, name: g.name, ended: !!g.left, members: db.members.filter((m) => m.groupId === g.id).length, ...c, rate: rate(c) }; }),
      members: people.filter((m) => !m.left || total(byM.get(m.id))).map((m) => { const c = byM.get(m.id); return { id: m.id, name: name(m), groupId: m.groupId, left: !!m.left, ...c, held: total(c), rate: rate(c) }; }),
      lectures: [...byL.values()].map((x) => ({ ...x, rate: rate(x) })),
    };
  }
  function historyOf(m) { // 개인 화면: 본인의 출석률과 최근 기록
    const c = zero(), list = [];
    for (const h of heldList('0000-00-00', '9999-99-99').reverse()) for (const { s } of rollOf(h, [m])) if (s !== 'U') { c[s]++; list.push({ date: h.date, lecture: h.l.name, status: s }); }
    return { stats: { ...c, held: total(c), rate: rate(c) }, history: list.slice(0, 15) };
  }

  // 확인이 필요한 출석 기록 (대리 출석 점검용)
  function flags(from, to) {
    const out = [], R = db.venue.radius || 150, people = everyone(), name = labeler(people), byId = new Map(people.map((m) => [m.id, m]));
    for (const h of heldList(from, to).reverse()) {
      const base = { date: h.date, lecture: h.l.name }, phones = new Map(), bulk = new Map();
      for (const { m, s, mt } of rollOf(h, people)) {
        if (!mt || mt.via === 'admin') continue;
        if (mt.via === 'group') { if (s !== 'A') bulk.set(m.groupId, (bulk.get(m.groupId) || 0) + 1); continue; }
        if (mt.device) phones.set(mt.device, [...(phones.get(mt.device) || []), m]);
        const f = [], other = mt.twin && byId.get(mt.twin.id);
        if (other) f.push(`${name(other)} 님과 같은 휴대폰일 수 있음 (같은 인터넷·같은 화면 크기, ${mt.twin.min ? mt.twin.min + '분' : '1분 안'} 차이)`);
        if (mt.acc > 100) f.push(`위치 오차가 큼 (±${mt.acc}m)`);
        if (mt.dist != null && mt.dist > R * 0.85) f.push(`교육장 경계 근처 (${mt.dist}m / 허용 ${R}m)`);
        if (f.length && mt.reg) f.push('처음 등록하면서 출석');
        if (f.length) out.push({ ...base, group: groupName(m.groupId), name: name(m), status: s, at: mt.at, flags: f });
      }
      for (const [gid, n] of bulk) out.push({ ...base, group: groupName(gid), name: '', status: '', at: '', flags: [`단체 대표가 ${n}명을 대신 입력`] });
      for (const ms of phones.values()) if (ms.length > 1) for (const m of ms) out.push({ ...base, group: groupName(m.groupId), name: name(m), status: '', at: '', flags: [`같은 휴대폰에서 ${ms.length}명이 출석`] });
    }
    return out;
  }

  // 출석부 (인쇄용): 단체 한 곳의 기간 내 실시된 강의 × 구성원
  function report(from, to, groupId) {
    const g = groupById(groupId); if (!g) return null;
    const people = everyone().filter((m) => m.groupId === g.id), name = labeler(people);
    const cols = heldList(from, to).filter((h) => targeted(h.l, g.id) || hasMarks({ g: h.rec[g.id] })).map((h) => ({ h, roll: new Map(rollOf(h, people).map((x) => [x.m.id, x.s])) }));
    const rows = people.map((m) => {
      const marks = cols.map((c) => c.roll.get(m.id) || ''), c = zero();
      for (const s of marks) if (s in c) c[s]++;
      return { name: name(m), left: !!m.left, marks, ...c, rate: rate(c) };
    }).filter((r) => !r.left || total(r));
    return {
      from, to, group: { id: g.id, name: g.name }, venue: db.venue.name || '', rows,
      cols: cols.map(({ h }) => ({ date: h.date, wd: dayName(h.date), lecture: h.l.name, start: h.l.start, end: h.l.end })),
    };
  }

  function csv(from, to) {
    const people = everyone(), name = labeler(people), label = { P: '출석', L: '지각', A: '결석' };
    const rows = [['날짜', '요일', '강의', '시작', '종료', '단체', '이름', '상태', '출석 시각', '입력 방식', '사유']];
    for (const h of heldList(from, to)) for (const { m, s, mt } of rollOf(h, people)) if (s !== 'U')
      rows.push([h.date, dayName(h.date), h.l.name, h.l.start, h.l.end, groupName(m.groupId), name(m), label[s], mt && s !== 'A' ? hhmm(arrivedAt(mt)) : '', mt ? byWhom(mt) : '', (mt && mt.note) || '']);
    const q = (v) => `"${String(v).replace(/^([=+\-@\t])/, "'$1").replace(/"/g, '""')}"`; // 엑셀이 수식으로 읽지 않도록
    return '\ufeff' + rows.map((r) => r.map(q).join(',')).join('\r\n');
  }

  // 현황: 그날의 강의별·단체별 출석과 휴강한 강의
  function overview(date) {
    const people = everyone(), name = labeler(people), now = today(), seen = new Set(), lectures = [], off = [];
    for (const v of Object.values(db.sessions)) if (v.date === date) seen.add(v.lectureId);
    for (const id of Object.keys(db.records[date] || {})) seen.add(id);
    for (const l of db.lectures) if (scheduled(date, l) && (date >= now || cancelOf(date, l)) && !(l.created && dateOf(Date.parse(l.created)) > date)) seen.add(l.id);
    for (const id of seen) {
      const l = lectureById(id); if (!l) continue;
      const se = findSession(date, id), L = asOn(l, se), rec = (db.records[date] || {})[id] || {}, any = hasMarks(rec), c = cancelOf(date, l);
      const base = { id, name: l.name, start: L.start, end: L.end, targets: L.targets || [], ended: !!l.left };
      if (c && !(c.kind === 'holiday' && any)) { off.push({ ...base, kind: c.kind, why: c.why, marks: any }); continue; }
      const t = clockOf(date, L); if (se && !se.open) t.phase = 'closed';
      const missed = t.phase === 'closed' && !se && !any;               // 오늘 시간이 지난 뒤에 만든 강의
      const roll = rollOf({ l: L, rec, live: t.phase !== 'closed' || missed, closesAt: t.closesAt }, people);
      lectures.push({
        ...base, token: l.token, phase: t.phase, opensAt: t.opensAt, lateAt: t.lateAt, closesAt: t.closesAt, missed,
        session: se ? { token: se.token, code: se.code, open: se.open } : null,
        groups: [...db.groups, ...db.gone.groups.filter((g) => hasMarks({ g: rec[g.id] }))].map((g) => {
          const mine = roll.filter((x) => x.m.groupId === g.id), n = { P: 0, L: 0, A: 0, U: 0 };
          for (const x of mine) n[x.s]++;
          return {
            groupId: g.id, name: g.name, total: mine.length, na: !mine.length && !targeted(L, g.id), ...n,
            issues: mine.filter((x) => x.s === 'L' || x.s === 'A').map((x) => ({ name: name(x.m), status: x.s, note: (x.mt && x.mt.note) || '' })),
            waiting: mine.filter((x) => x.s === 'U' && !isEarly(date, l, x.m)).map((x) => name(x.m)),
            early: mine.filter((x) => x.s === 'U' && isEarly(date, l, x.m)).map((x) => name(x.m)),    // 미리 접수한 분
          };
        }),
      });
    }
    const order = (a, b) => a.start.localeCompare(b.start) || a.name.localeCompare(b.name, 'ko');
    return { date, today: now, at: Date.now(), lectures: lectures.sort(order), off: off.sort(order), requests: requests(name), noPhone: db.members.filter((m) => !m.phone4).length };
  }
  function requests(name = labeler()) { // 담당자가 처리할 요청
    const who = (m) => ({ name: name(m), group: groupName(m.groupId) });
    const help = [];
    for (const h of db.helps) {
      const m = memberById(h.memberId), l = db.lectures.find((x) => x.id === h.lectureId); if (h.state !== 'wait' || !m || !l || cancelOf(h.date, l)) continue;
      const L = asOn(l, findSession(h.date, l.id)), t = clockOf(h.date, L);
      help.push({ id: h.id, ...who(m), date: h.date, lecture: l.name, start: L.start, at: h.at, why: h.why, dist: h.dist ?? null, acc: h.acc ?? null, suggest: Date.parse(h.at) < t.lateAt ? 'P' : 'L' });
    }
    const device = db.deviceRequests.map((r) => { const m = memberById(r.memberId); return m && { id: r.id, ...who(m), at: r.at }; }).filter(Boolean);
    return { help, device };
  }

  function config() {
    const d = today(), until = addDays(d, 366);
    return {
      today: d,
      groups: db.groups.map((g) => ({ id: g.id, name: g.name, members: db.members.filter((m) => m.groupId === g.id).map((m) => ({ id: m.id, name: m.name, phone4: m.phone4 || '', bound: !!db.bindings[m.id] })) })),
      lectures: db.lectures.map((l) => ({ ...l, off: l.off || [], on: l.on || [], targets: l.targets || [], next: runsOn(d, l) && clockOf(d, l).phase !== 'closed' ? d : nextDateOf(l),
        skips: Array.from({ length: 61 }, (_, i) => addDays(d, i)).filter((x) => scheduled(x, l) && cancelOf(x, l)).map((x) => ({ date: x, ...cancelOf(x, l) })) })), // 두 달 안의 휴강
      gone: {
        groups: db.gone.groups.map((g) => ({ id: g.id, name: g.name, left: g.left })),
        members: db.gone.members.map((m) => ({ id: m.id, name: m.name, phone4: m.phone4 || '', groupId: m.groupId, group: groupName(m.groupId), left: m.left })),
        lectures: db.gone.lectures.map((l) => ({ id: l.id, name: l.name, weekday: l.weekday, start: l.start, left: l.left })),
      },
      venue: db.venue, settings: db.settings,
      closed: Object.entries(db.closed).sort().map(([date, name]) => ({ date, name })),
      holidays: [0, 1].flatMap((n) => Object.entries(holidaysOf(+d.slice(0, 4) + n))).filter(([x]) => x >= d && x <= until).sort().map(([date, name]) => ({ date, name })),
    };
  }
  function purge({ members, lectures }) { // 되돌릴 수 없이 완전히 지움 (개인정보 파기용)
    const gone = new Set(members), lec = new Set(lectures);
    for (const [date, byL] of Object.entries(db.records)) for (const [id, byG] of Object.entries(byL)) {
      if (lec.has(id)) { delete byL[id]; dirty.add(date); if (!Object.keys(byL).length) delete db.records[date]; continue; }
      for (const r of Object.values(byG)) {
        for (const mid of Object.keys(r.marks || {})) if (gone.has(mid)) { delete r.marks[mid]; if (r.meta) delete r.meta[mid]; dirty.add(date); }
        for (const mt of Object.values(r.meta || {})) if (mt.twin && gone.has(mt.twin.id)) { delete mt.twin; dirty.add(date); }
      }
    }
    for (const [token, v] of Object.entries(db.sessions)) if (lec.has(v.lectureId)) delete db.sessions[token];
    for (const k of ['helps', 'early']) db[k] = db[k].filter((h) => !gone.has(h.memberId) && !lec.has(h.lectureId));
    db.sigs.list = db.sigs.list.filter((x) => !gone.has(x.m));
  }

  // ── 본인 확인·위치 ──
  function dist(a, b, c, d) { // 미터
    const R = 6371000, r = Math.PI / 180, dLat = (c - a) * r, dLng = (d - b) * r;
    const x = Math.sin(dLat / 2) ** 2 + Math.cos(a * r) * Math.cos(c * r) * Math.sin(dLng / 2) ** 2;
    return 2 * R * Math.asin(Math.sqrt(x));
  }
  const far = (m) => (m >= 1000 ? (m / 1000).toFixed(1) + 'km' : Math.round(m) + 'm');
  /** 교육장 안인지. 맞으면 { ok, d, acc }, 아니면 { code, error, sure, d, acc }  (sure: 오차를 감안해도 확실히 밖) */
  function locate(b) {
    const v = db.venue, num = (x) => (x == null || x === '' ? NaN : +x);
    if (v.lat == null) return db.settings.useCode ? { ok: true, d: null, acc: null } : { code: 'venue', error: '교육 장소가 아직 설정되지 않아 출석할 수 없습니다. 담당자에게 문의하세요.' };
    const lat = num(b.lat), lng = num(b.lng);
    if (!isFinite(lat) || !isFinite(lng)) return { code: 'noloc', error: '위치 정보가 필요합니다. 위치 권한을 허용해 주세요' };
    const d = Math.round(dist(lat, lng, v.lat, v.lng)), acc = Math.round(Math.max(0, +b.accuracy || 0)), out = d > v.radius, sure = d - acc > v.radius;
    if (sure || (out && acc <= 300)) return { code: 'far', sure, d, acc, error: `교육장에서 약 ${far(d)} 떨어져 있습니다. 교육장에 도착한 뒤 다시 눌러 주세요.` };
    if (acc > 300) return { code: 'acc', sure: false, d, acc, error: `위치가 정확하게 잡히지 않습니다 (오차 약 ${far(acc)}). 창가나 건물 밖에서 다시 눌러 주세요.` };
    return { ok: true, d, acc };
  }
  /** 처음 쓰는 휴대폰: 이름 + 전화번호 뒤 4자리. 이름이 같은 분이 여럿이면 번호로 구분 */
  function identify(req, b, dev) {
    const picked = memberById(b.memberId); if (!picked) return { res: fail(404, '단체와 본인 이름을 선택해 주세요') };
    const twins = db.members.filter((x) => x.groupId === picked.groupId && x.name === picked.name), pk = 'ph:' + twins[0].id + ':' + ip(req);
    if (blocked(pk)) return { res: fail(429, TRY_LATER) };
    if (twins.every((x) => !x.phone4)) return { res: fail(403, '명단에 전화번호가 없어 등록할 수 없습니다. 담당자에게 문의하세요.', { code: 'nophone' }) };
    const mem = twins.find((x) => x.phone4 && same(b.phone4 || '', x.phone4));
    if (!mem) { strike(pk); return { res: fail(403, '전화번호 뒤 4자리가 맞지 않습니다', { needPhone: true, code: 'phone4' }) }; }
    if (db.bindings[mem.id] && db.bindings[mem.id] !== dev) return { mem, res: fail(403, `${mem.name}님은 이미 다른 휴대폰에 등록되어 있습니다. 휴대폰을 바꾸셨다면 아래에서 기기 변경을 요청하세요.`, { canRequest: true, memberId: mem.id }) };
    return { mem, fresh: true };
  }
  const cleanId = (v) => String(v || '').replace(/[^\w-]/g, '').slice(0, 64);
  const cookieOf = (req, name) => { const m = String(req.headers.get('cookie') || '').match(new RegExp('(?:^|;\\s*)' + name + '=([^;]*)')); return m ? cleanId(m[1]) : ''; };
  // 기기 ID: 서버가 심은 쿠키가 있으면 그것을, 없으면 브라우저 저장소 값을, 둘 다 없으면 새로 발급
  function deviceOf(req, given, ctx, create) {
    let dev = cookieOf(req, 'dev'); if (dev.length < 8) dev = cleanId(given);
    if (dev.length < 8 && create) dev = newToken() + newToken();
    if (dev.length < 8) return '';
    ctx.setDev = dev; return dev;                                       // 응답에 쿠키로 다시 심어 유효기간 연장
  }
  const NO_DEVICE = '이 브라우저에서 기기 정보를 저장할 수 없습니다. 사생활 보호(시크릿) 모드를 끄고 다시 열어 주세요.';
  // 한 휴대폰에서 브라우저만 바꿔 여러 명을 출석시키는 경우를 찾기 위한 흔적 (인터넷 주소 + 화면 크기를 섞은 요약값)
  async function traceOf(req, b) {
    const scr = String(b.scr || '').slice(0, 40); if (!scr) return null;
    const a = ip(req), net = a.includes(':') ? a.split(':').slice(0, 4).join(':') : a;
    const h = new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode([db.sigs.salt, net, scr].join('|'))));
    return { s: btoa(String.fromCharCode(...h.slice(0, 9))), k: /KAKAOTALK/i.test(req.headers.get('user-agent') || '') };
  }
  function twinOf(trace, m) {
    if (!trace) return null;
    const now = Date.now(), hit = db.sigs.list.filter((x) => x.s === trace.s && x.m !== m.id && now - x.t <= 10 * MIN && !(x.k && trace.k)).pop(); // 둘 다 카카오톡이면 서로 다른 휴대폰
    db.sigs.list.push({ ...trace, m: m.id, t: now });
    return hit ? { id: hit.m, min: Math.floor((now - hit.t) / MIN) } : null;
  }

  // ── 출석하기 (강의 링크·개인 링크 공통). await 없이 한 번에 처리해 동시 출석이 섞이지 않습니다 ──
  const CLOSED = '출석 시간이 끝났습니다. 교육에 오셨다면 담당자에게 말씀해 주세요.';
  const soonText = (t) => `아직 이른 시각입니다. ${clockText(t.earlyAt)}부터 교육장에서 출석할 수 있습니다.`;
  function attend({ b, trace, dev, date, l, se, t, mem, fresh, via }) {
    const cell = cellOf(date, l.id, mem), who = { name: mem.name, lecture: l.name };
    if (cell && cell.s !== 'A' && !fresh) return json(200, { ok: true, already: true, status: cell.s, time: hhmm(arrivedAt(cell.mt)), ...who });
    const got = db.early.find((e) => e.date === date && e.lectureId === l.id && e.memberId === mem.id);
    if (got && !fresh) return json(200, { ok: true, early: true, opensAt: t.opensAt, ...who });
    if (t.phase === 'closed') return fail(403, CLOSED, { code: 'closed' });
    if (t.phase === 'before') return fail(403, soonText(t), { code: 'soon', earlyAt: t.earlyAt });
    if (cell && cell.s === 'A' && cell.mt.via === 'admin') return fail(403, `담당자가 ${mem.name}님을 결석으로 처리해 두었습니다. 교육에 오셨다면 담당자에게 확인을 요청해 주세요.`, { code: 'absent' });
    if (!targeted(l, mem.groupId) && !b.anyway) return fail(403, `${groupName(mem.groupId)}은(는) 이 강의의 대상 단체가 아닙니다.`, { code: 'target' });
    if (db.settings.useCode && String(b.code || '') !== (se || {}).code) return fail(403, '현장 코드가 맞지 않습니다', { code: 'code' });
    const loc = locate(b); if (!loc.ok) return fail(403, loc.error, { code: loc.code, sure: !!loc.sure, dist: loc.d, acc: loc.acc });
    if (fresh) db.bindings[mem.id] = dev;                               // 위치까지 확인된 뒤에만 이 휴대폰을 본인 전용으로 등록
    if (cell && cell.mt.via !== 'group') { save(); return json(200, { ok: true, already: true, status: cell.s, time: hhmm(arrivedAt(cell.mt)), registered: !!fresh, ...who }); }
    const twin = twinOf(trace, mem), meta = { at: iso(), device: dev, dist: loc.d, acc: loc.acc, ...(fresh ? { reg: true } : {}), ...(via ? { via } : {}), ...(twin ? { twin } : {}) };
    if (t.phase === 'early') {
      db.early = [...db.early.filter((e) => e !== got), { date, lectureId: l.id, memberId: mem.id, ...meta }]; save();
      return json(200, { ok: true, early: true, opensAt: t.opensAt, registered: !!fresh, ...who });
    }
    mark(date, l, mem, t.status, { ...meta, self: true });
    save();
    return json(200, { ok: true, status: t.status, time: hhmm(meta.at), registered: !!fresh, ...who });
  }
  const isEarly = (date, l, m) => db.early.some((e) => e.date === date && e.lectureId === l.id && e.memberId === m.id);
  function addHelp({ date, l, mem, dev, why, loc }) { // 한 분이 여러 번 눌러도 한 건
    let h = db.helps.find((x) => x.state === 'wait' && x.date === date && x.lectureId === l.id && x.memberId === mem.id);
    if (!h) db.helps.push(h = { id: newToken(), date, lectureId: l.id, memberId: mem.id, at: iso(), state: 'wait' });
    return Object.assign(h, { why, dev, dist: loc.d ?? null, acc: loc.acc ?? null });
  }
  function askHelp({ b, dev, date, l, t, mem }) { // 위치가 안 잡히는 분이 담당자에게 확인을 요청
    const cell = cellOf(date, l.id, mem);
    if (cell && cell.s !== 'A') return json(200, { ok: true, state: 'ok', status: cell.s, name: mem.name });
    if (t.phase === 'before') return fail(403, soonText(t), { code: 'soon', earlyAt: t.earlyAt });
    if (t.phase === 'closed') return fail(403, CLOSED, { code: 'closed' });
    const loc = locate(b), why = cell && cell.mt.via === 'admin' ? 'absent' : loc.code === 'noloc' && b.why === 'denied' ? 'denied' : loc.code || 'ok';
    const h = addHelp({ date, l, mem, dev, why, loc }); save();
    return json(200, { ok: true, id: h.id, state: 'wait', name: mem.name });
  }
  const noEntry = (r) => (!r ? fail(404, '없는 링크입니다. 담당자가 보낸 링크를 다시 눌러 주세요.') : r.ended ? fail(410, '끝난 강의입니다. 담당자가 새로 보낸 링크를 눌러 주세요.', { ended: true })
    : r.notToday ? fail(403, (r.why ? `오늘은 쉽니다 (${r.why}).` : `오늘은 '${r.l.name}' 강의가 없습니다.`) + (r.next ? ` 다음 강의: ${r.next}` : ''), { notToday: true }) : null);

  // 개인 링크: 지금 출석할 강의 (이 분의 단체가 대상인 오늘 강의 중에서)
  function nowFor(mem) {
    const d = today(), list = db.lectures.filter((l) => !cancelOf(d, l)).map((l) => ({ l, se: findSession(d, l.id) })).filter(({ l, se }) => se || scheduled(d, l))
      .map(({ l, se }) => { const L = asOn(l, se), t = clockOf(d, L); if (se && !se.open) t.phase = 'closed'; return { date: d, l: L, se, t, cell: cellOf(d, l.id, mem) }; }).filter((x) => targeted(x.l, mem.groupId));
    const gap = (x) => Math.abs(Date.now() - (x.t.opensAt + db.settings.openBefore * MIN));
    const open = list.filter((x) => x.t.phase === 'open').sort((a, b) => !!a.cell - !!b.cell || gap(a) - gap(b))[0] || null; // 아직 출석하지 않은 강의 먼저
    const soon = list.filter((x) => x.t.phase === 'before' || x.t.phase === 'early').sort((a, b) => a.t.opensAt - b.t.opensAt)[0] || null;
    return { open, soon };
  }

  async function api(req, url, ctx) {
    const p = url.pathname, q = url.searchParams, get = req.method === 'GET', post = req.method === 'POST', put = req.method === 'PUT';
    let mm;

    // ── 강의 링크 (/c/토큰) ──
    if ((mm = p.match(/^\/api\/s\/([\w-]+)$/)) && get) {
      const r = resolve(mm[1]); if (!r || r.ended) return noEntry(r);
      if (r.notToday) return json(200, { notToday: true, why: r.why, lecture: { name: r.l.name, start: r.l.start, end: r.l.end, weekday: r.l.weekday }, next: r.next });
      const { l, date, se, t } = r, dev = deviceOf(req, q.get('deviceId'), ctx, true), me = memberOfDevice(dev), cell = me && cellOf(date, l.id, me);
      const help = db.helps.find((h) => h.dev === dev && h.date === date && h.lectureId === l.id && h.state === 'wait'), dreq = !me && db.deviceRequests.find((x) => x.deviceId === dev);
      const pend = help || dreq, pendName = pend && (memberById(pend.memberId) || {}).name;
      return json(200, {
        deviceId: dev, date, now: Date.now(), phase: t.phase, earlyAt: t.earlyAt, opensAt: t.opensAt, lateAt: t.lateAt, closesAt: t.closesAt,
        open: !(se && !se.open), useCode: !!db.settings.useCode, lecture: { name: l.name, start: l.start, end: l.end },
        venue: db.venue.lat == null ? null : { name: db.venue.name },
        me: me ? { id: me.id, name: me.name, group: groupName(me.groupId), done: !!cell && cell.s !== 'A', status: cell ? cell.s : null, time: cell ? hhmm(arrivedAt(cell.mt)) : '', early: isEarly(date, l, me), target: targeted(l, me.groupId) } : null,
        pending: pendName ? { kind: help ? 'help' : 'device', id: help ? help.id : null, name: pendName } : null,
        // 등록 전 휴대폰에만, 이 강의의 대상 단체와 이름을 보여줍니다 (이름이 같은 분은 한 번만. 전화번호로 구분)
        groups: me ? [] : db.groups.filter((g) => targeted(l, g.id)).map((g) => {
          const names = new Map(); for (const m of db.members) if (m.groupId === g.id && !names.has(m.name)) names.set(m.name, m.id);
          return { id: g.id, name: g.name, members: [...names].map(([name, id]) => ({ id, name })).sort((a, b) => a.name.localeCompare(b.name, 'ko')) };
        }).filter((g) => g.members.length),
      });
    }
    if ((mm = p.match(/^\/api\/s\/([\w-]+)\/(checkin|help|device-request)$/)) && post) {
      const b = await body(req), trace = mm[2] === 'checkin' ? await traceOf(req, b) : null; // 여기까지만 기다리고, 아래는 한 번에 처리
      const r = resolve(mm[1]), no = noEntry(r); if (no) return no;
      const dev = deviceOf(req, b.deviceId, ctx, false); if (!dev) return fail(400, NO_DEVICE, { code: 'device' });
      if (mm[2] === 'device-request') { // 휴대폰을 바꾼 분이 담당자에게 기기 변경을 요청
        const who = identify(req, b, dev); if (!who.mem) return who.res;
        db.deviceRequests = db.deviceRequests.filter((x) => x.memberId !== who.mem.id);
        db.deviceRequests.push({ id: uid('r'), memberId: who.mem.id, deviceId: dev, at: iso() }); save();
        return json(200, { ok: true, name: who.mem.name });
      }
      const mine = memberOfDevice(dev);
      if (mine && b.memberId && b.memberId !== mine.id) return fail(403, `이 휴대폰은 ${mine.name}님으로 등록되어 있어 다른 분 이름으로는 출석할 수 없습니다.`, { code: 'other' });
      if (!mine && r.t.phase === 'closed') return fail(403, CLOSED, { code: 'closed' });
      const who = mine ? { mem: mine } : identify(req, b, dev); if (who.res) return who.res;
      return (mm[2] === 'help' ? askHelp : attend)({ b, trace, dev, ...r, ...who });
    }
    if ((mm = p.match(/^\/api\/[sm]\/[\w-]+\/help\/([\w-]+)$/)) && get) { // 확인 요청이 처리되었는지
      const h = db.helps.find((x) => x.id === mm[1]); if (!h) return fail(404, '요청을 찾을 수 없습니다');
      return json(200, h.state === 'ok' ? { state: 'ok', status: h.status } : { state: h.state });
    }

    // ── 개인 링크 (/m/토큰): 구성원 본인 전용. 처음 연 휴대폰에 고정됩니다 ──
    if ((mm = p.match(/^\/api\/m\/([\w-]+)(?:\/(checkin|help))?$/))) {
      const b = post ? await body(req) : {}, trace = post ? await traceOf(req, b) : null, mem = db.members.find((x) => x.qr === mm[1]);
      if (!mem) return db.gone.members.some((x) => x.qr === mm[1]) ? fail(410, '이용이 끝난 링크입니다. 담당자에게 문의하세요.') : fail(404, '없는 링크입니다. 담당자가 보낸 링크를 다시 눌러 주세요.');
      const { open, soon } = nowFor(mem);
      if (get && !mm[2]) {
        deviceOf(req, q.get('deviceId'), ctx, true);
        const show = (x) => x && { lecture: x.l.name, start: x.l.start, end: x.l.end, date: x.date, phase: x.t.phase, earlyAt: x.t.earlyAt, opensAt: x.t.opensAt, closesAt: x.t.closesAt, status: x.cell ? x.cell.s : null, time: x.cell ? hhmm(arrivedAt(x.cell.mt)) : '', early: isEarly(x.date, x.l, mem), venue: db.venue.lat != null };
        const later = db.lectures.filter((l) => targeted(l, mem.groupId)).map((l) => ({ lecture: l.name, start: l.start, date: nextDateOf(l) })).filter((x) => x.date).sort((a, c) => (a.date + a.start).localeCompare(c.date + c.start))[0] || null;
        return json(200, { name: mem.name, group: groupName(mem.groupId), serverNow: Date.now(), now: show(open), next: show(soon), later, ...historyOf(mem) });
      }
      if (post && mm[2]) {
        const cur = open || soon; if (!cur) return fail(403, `지금은 출석할 수 있는 강의가 없습니다 (시작 ${db.settings.openBefore}분 전 ~ ${db.settings.closeAfter}분 후)`, { code: 'none' });
        const dev = deviceOf(req, b.deviceId, ctx, true), other = memberOfDevice(dev);
        if (other && other.id !== mem.id) return fail(403, `이 휴대폰은 ${other.name}님으로 등록되어 있어 다른 분의 링크로는 출석할 수 없습니다.`, { code: 'other' });
        if (db.bindings[mem.id] && db.bindings[mem.id] !== dev) return fail(403, '이 휴대폰은 등록된 기기가 아닙니다. 휴대폰을 바꾸셨다면 담당자에게 기기 초기화를 요청하세요', { code: 'other' });
        return (mm[2] === 'help' ? askHelp : attend)({ b, trace, dev, ...cur, mem, fresh: !db.bindings[mem.id], via: 'phone' });
      }
    }

    if (p.startsWith('/api/admin/')) {
      if (!adminPassword) return fail(503, '서버에 ADMIN_PASSWORD가 설정되지 않았습니다');
      const k = 'admin:' + ip(req);
      if (blocked(k)) return fail(429, TRY_LATER);
      if (!isAdmin(req)) { strike(k); return fail(401, '관리자 비밀번호가 맞지 않습니다'); }
      return admin(p.slice('/api/admin/'.length), req, q, { get, post, put });
    }
    return fail(404, '없는 주소입니다');
  }

  // ── 관리자 ──
  const EDITABLE = ['groups', 'members', 'lectures', 'gone', 'closed', 'settings', 'venue', 'bindings', 'deviceRequests'];
  const afterEdit = () => { syncSessions(); openToday(); save(); };
  async function admin(p, req, q, { get, post, put }) {
    const from = dateOk(q.get('from')) ? q.get('from') : '0000-00-00', to = dateOk(q.get('to')) ? q.get('to') : '9999-99-99', RELOAD = ' 화면을 새로 고쳐 주세요.';
    const download = (type, name, text) => new Response(text, { status: 200, headers: { 'Content-Type': type + '; charset=utf-8', 'Content-Disposition': `attachment; filename="${name}"`, 'Cache-Control': 'no-store' } });

    if (p === 'config' && get) return json(200, config());
    if (p === 'config' && put) return fail(409, '관리자 화면이 새 버전으로 바뀌었습니다. 화면을 새로 고친(F5) 뒤 다시 저장해 주세요. 방금 누른 저장은 반영되지 않았습니다.');
    if (p === 'save' && post) { // 바꾼 항목만 반영. 하나라도 잘못되면 아무것도 바꾸지 않음
      const b = await body(req), draft = copy(Object.fromEntries(EDITABLE.map((k) => [k, db[k]])));
      let r; try { r = applyEdits(draft, b, { now: iso(), uid, newToken }); } catch (e) { if (e instanceof EditError) return fail(400, e.message); throw e; }
      Object.assign(db, draft); purge(r.purged); afterEdit();
      return json(200, { ok: true, ids: r.ids, config: config() });
    }
    if (p === 'day' && post) { // 그날만 휴강(run:false) / 그날은 진행(run:true)
      const b = await body(req), l = db.lectures.find((x) => x.id === b.lectureId); if (!l || !dateOk(b.date)) return fail(400, '강의를 찾을 수 없습니다.' + RELOAD);
      l.off = (l.off || []).filter((d) => d !== b.date); l.on = (l.on || []).filter((d) => d !== b.date);
      if (!b.run) l.off = [...l.off, b.date].sort(); else if (cancelOf(b.date, l)) l.on = [...l.on, b.date].sort();
      afterEdit(); return json(200, { ok: true });
    }
    if (p === 'overview' && get) { const d = q.get('date') || today(); return dateOk(d) ? json(200, overview(d)) : fail(400, '날짜를 확인해 주세요'); }
    if (p === 'flags' && get) return json(200, flags(from, to));
    if (p === 'stats' && get) return json(200, stats(from, to));
    if (p === 'report' && get) { const r = report(from, to, q.get('groupId')); return r ? json(200, r) : fail(404, '단체를 찾을 수 없습니다'); }
    if (p === 'export' && get) return download('text/csv', 'attendance.csv', csv(from, to));

    // 백업·복원
    if (p === 'backup' && get) { const { sigs, ...data } = db; return download('application/json', `attendance-backup-${today()}.json`, JSON.stringify({ version: 2, at: iso(), data })); }
    if (p === 'backups' && get) return json(200, backups ? await backups.list() : []);
    if (p === 'restore' && post) {
      const b = await body(req, 40e6);
      let src = b.data && b.data.data ? b.data.data : b.data;
      if (b.date) { if (!backups) return fail(400, '자동 백업을 쓸 수 없습니다'); src = await backups.get(String(b.date)); if (!src) return fail(404, '해당 날짜 백업이 없습니다'); }
      if (!src || !['groups', 'members', 'lectures'].every((k) => Array.isArray(src[k]))) return fail(400, '백업 파일 형식이 올바르지 않습니다');
      src = copy(src);
      const kinds = ['groups', 'members', 'lectures'], was = Object.fromEntries(kinds.map((k) => [k, [...db[k], ...db.gone[k]]]));
      db.gone = emptyDb().gone; db.closed = {};
      for (const k of EDITABLE) if (src[k] !== undefined) db[k] = src[k];
      if (!b.date) { // 파일 복원: 출석 기록까지 파일 내용으로 바꿈
        for (const d of [...Object.keys(db.records), ...Object.keys(src.records || {})]) dirty.add(d);
        db.records = src.records || {}; db.sessions = src.sessions || {}; db.helps = []; db.early = src.early || [];
      }
      normalizeDb(db);
      if (b.date) for (const k of kinds) { // 자동 백업으로 되돌리기: 그 뒤에 생긴 단체·구성원·강의는 보관함으로 (지난 기록에 이름이 남도록)
        const have = new Set([...db[k], ...db.gone[k]].map((x) => x.id));
        for (const x of was[k]) if (!have.has(x.id)) db.gone[k].push(x.left ? x : { ...x, left: iso() });
      }
      afterEdit();
      return json(200, { ok: true, groups: db.groups.length, members: db.members.length, lectures: db.lectures.length });
    }

    // 개인 링크·휴대폰 등록
    if (p === 'links' && get) { const name = labeler(db.members); return json(200, db.groups.map((g) => ({ id: g.id, name: g.name, members: db.members.filter((x) => x.groupId === g.id).map((x) => ({ id: x.id, name: name(x), token: x.qr, bound: !!db.bindings[x.id] })) }))); }
    if (p === 'regen' && post) { // 링크 유출·분실 시 새 링크 발급 (이전 링크·등록 휴대폰 무효)
      const m = memberById((await body(req)).memberId); if (!m) return fail(404, '구성원을 찾을 수 없습니다.' + RELOAD);
      m.qr = newToken(); delete db.bindings[m.id]; save();
      return json(200, { ok: true, token: m.qr });
    }
    if (p === 'reset-device' && post) { delete db.bindings[(await body(req)).memberId]; save(); return json(200, { ok: true }); }
    if (p === 'device-requests' && get) return json(200, requests().device);
    if (p === 'device-requests' && post) {
      const b = await body(req), r = db.deviceRequests.find((x) => x.id === b.id); if (!r) return fail(404, '이미 처리했거나 없는 요청입니다.' + RELOAD);
      if (b.approve && memberById(r.memberId)) { // 새 휴대폰으로 교체: 그 휴대폰의 기존 등록·이전 휴대폰 등록 모두 정리
        for (const [id, v] of Object.entries(db.bindings)) if (v === r.deviceId) delete db.bindings[id];
        db.bindings[r.memberId] = r.deviceId;
      }
      db.deviceRequests = db.deviceRequests.filter((x) => x.id !== r.id); save();
      return json(200, { ok: true });
    }
    if (p === 'help' && post) { // 확인 요청 처리: status 'P' | 'L' | null(거절)
      const b = await body(req), h = db.helps.find((x) => x.id === b.id && x.state === 'wait'), m = h && memberById(h.memberId), l = h && lectureById(h.lectureId);
      if (!m || !l) return fail(404, '이미 처리했거나 없는 요청입니다.' + RELOAD);
      const dev = h.dev;
      if (b.status === 'P' || b.status === 'L') {
        mark(h.date, l, m, b.status, { via: 'admin', in: h.at, note: '본인 요청을 담당자가 확인' });
        if (dev && !db.bindings[m.id] && !memberOfDevice(dev)) db.bindings[m.id] = dev; // 확인된 분의 휴대폰이므로 함께 등록
      } else { h.state = 'no'; delete h.dev; }
      save(); return json(200, { ok: true });
    }

    // 수동 입력·정정 (날짜·시간 제한 없음)
    if (p === 'manual' && get) {
      const date = q.get('date'); if (!dateOk(date)) return fail(400, '날짜를 선택하세요');
      const day = overview(date), ids = new Set(day.lectures.map((x) => x.id)), off = new Set(day.off.map((x) => x.id));
      if (!q.get('lectureId')) { // 그날 넣을 수 있는 강의 목록 (출석을 받지 않은 지난 날도 요일이 맞으면 포함)
        const more = db.lectures.filter((l) => !ids.has(l.id) && !off.has(l.id) && scheduled(date, l)).map((l) => ({ id: l.id, name: l.name, start: l.start, end: l.end }));
        return json(200, { lectures: [...day.lectures.map(({ id, name, start, end }) => ({ id, name, start, end })), ...more].sort((a, b) => a.start.localeCompare(b.start)), off: day.off });
      }
      const l0 = lectureById(q.get('lectureId')); if (!l0) return fail(404, '강의를 찾을 수 없습니다.' + RELOAD);
      const se = findSession(date, l0.id), l = asOn(l0, se), t = clockOf(date, l), people = everyone(), name = labeler(people), auto = date > today() || (t.phase !== 'closed' && !(se && !se.open)) ? 'U' : 'A';
      const rows = people.map((m) => ({ m, c: cellOf(date, l.id, m) })).filter(({ m, c }) => c || (targeted(l, m.groupId) && (!m.left || listedAt(m, t.closesAt))));
      return json(200, {
        lecture: { id: l.id, name: l.name, start: l.start, end: l.end }, auto,
        groups: [...db.groups, ...db.gone.groups].map((g) => ({ id: g.id, name: g.name, members: rows.filter(({ m }) => m.groupId === g.id).map(({ m, c }) => ({
          id: m.id, name: name(m), left: !!m.left, status: c ? c.s : null, via: c ? byWhom(c.mt) : '', at: c ? hhmm(arrivedAt(c.mt)) : '', note: (c && c.mt.note) || '', bound: !!db.bindings[m.id],
        })) })).filter((g) => g.members.length),
      });
    }
    if (p === 'manual' && put) {
      const b = await body(req), l = lectureById(b.lectureId); if (!dateOk(b.date) || !l) return fail(400, '날짜와 강의를 선택하세요');
      const people = new Map(everyone().map((m) => [m.id, m])); let n = 0;
      for (const [mid, s] of Object.entries(b.marks || {})) {
        const m = people.get(mid); if (!m) continue;
        const c = cellOf(b.date, l.id, m), note = String((b.notes || {})[mid] ?? (c && c.mt.note) ?? '').trim().slice(0, 100);
        if (s === null || s === '') { if (c) { unmark(b.date, l, m); n++; } continue; }
        if (!['P', 'L', 'A'].includes(s)) continue;
        if (c && c.s === s) { // 사유만 바꾼 경우: 언제 누가 출석했는지는 그대로
          if ((c.mt.note || '') !== note) { const r = db.records[b.date][l.id][m.groupId]; (r.meta ||= {})[mid] = { ...c.mt, note }; dirty.add(b.date); n++; }
          continue;
        }
        const seen = c && s !== 'A' ? arrivedAt(c.mt) : '';
        mark(b.date, l, m, s, { via: 'admin', ...(seen ? { in: seen } : {}), note }); n++;
      }
      save(); return json(200, { ok: true, changed: n });
    }
    if (p === 'session' && post) { // 출석 마감·다시 열기, 현장 코드
      const b = await body(req), l = db.lectures.find((x) => x.id === b.lectureId); if (!dateOk(b.date) || !l) return fail(400, '강의를 찾을 수 없습니다.' + RELOAD);
      const { token } = openSession(b.date, l), v = db.sessions[token];
      if (typeof b.open === 'boolean') v.open = b.open;
      if (b.newCode) v.code = newCode();
      save(); return json(200, { token, code: v.code, open: v.open });
    }
    return fail(404, '없는 주소입니다');
  }

  async function handle(request) {
    const url = new URL(request.url);
    if (!url.pathname.startsWith('/api/')) return null;
    const ctx = { setDev: '' };
    try {
      tick();
      const res = await api(request, url, ctx);
      if (ctx.setDev) res.headers.append('Set-Cookie', `dev=${ctx.setDev}; Path=/; Max-Age=31536000; HttpOnly; SameSite=Lax${url.protocol === 'https:' ? '; Secure' : ''}`);
      return res;
    } catch (e) { return fail(e instanceof SyntaxError ? 400 : 500, e instanceof SyntaxError ? '요청 형식이 올바르지 않습니다' : String((e && e.message) || e)); }
  }
  const snapshot = () => copy(Object.fromEntries(EDITABLE.map((k) => [k, db[k]])));
  return { handle, tick, snapshot };
}
