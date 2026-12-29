// 관리자 편집 — "바꾼 항목만" 받아 반영합니다.
// 전체 목록을 통째로 덮어쓰지 않으므로 PC와 휴대폰에서 동시에 고쳐도 서로의 변경이 지워지지 않습니다.
// 지우기(del)는 보관(gone)으로 옮기는 것이고, 되살리기(back)와 완전히 지우기(purge)가 따로 있습니다.

export class EditError extends Error {}
const bad = (msg) => { throw new EditError(msg); };
const list = (x) => (Array.isArray(x) ? x : []);
const text = (v, max) => String(v ?? '').replace(/\s+/g, ' ').trim().slice(0, max);
/** 실제로 있는 날짜인지 (2026-02-30 같은 값은 거절) */
export function dateOk(d) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(d || '')) return false;
  const t = Date.parse(d + 'T00:00:00Z');
  return !isNaN(t) && new Date(t).toISOString().slice(0, 10) === d;
}
const timeOk = (t) => /^([01]\d|2[0-3]):[0-5]\d$/.test(t || '');
const uniq = (a) => [...new Set(a)];
const take = (arr, fn) => { const i = arr.findIndex(fn); return i < 0 ? null : arr.splice(i, 1)[0]; };
const back = (x, now) => { if (x.left) { x.gaps = [...(x.gaps || []), [x.left, now]]; delete x.left; } return x; }; // 빠져 있던 기간을 남겨 그동안의 강의를 결석으로 세지 않음

/**
 * db(명단·강의·설정 부분)를 직접 고칩니다. 잘못된 입력이면 EditError 를 던지므로, 부르는 쪽에서 복사본을 넘겨야 합니다.
 * @returns {{ ids: Record<string,string>, purged: { members: string[], lectures: string[] } }}  ids: 새로 만든 항목의 key → id
 */
export function applyEdits(db, b, { now, uid, newToken }) {
  const ids = {}, purged = { members: [], lectures: [] }, gone = db.gone;
  const retire = (m) => { gone.members.push({ ...m, left: now }); delete db.bindings[m.id]; db.deviceRequests = db.deviceRequests.filter((r) => r.memberId !== m.id); };

  // ── 단체 ──
  const G = b.groups || {};
  for (const id of list(G.del)) {
    const g = take(db.groups, (x) => x.id === id); if (!g) continue;
    gone.groups.push({ ...g, left: now });
    for (const m of db.members.filter((x) => x.groupId === id)) retire(m);
    db.members = db.members.filter((x) => x.groupId !== id);
  }
  for (const id of list(G.back)) {
    const g = take(gone.groups, (x) => x.id === id); if (!g) continue;
    if (db.groups.some((x) => x.name === g.name)) bad(`'${g.name}' 단체가 이미 있어 되살릴 수 없습니다`);
    const when = g.left; delete g.left; db.groups.push(g);
    for (const m of gone.members.filter((x) => x.groupId === id && x.left === when)) db.members.push(back(m, now)); // 단체와 함께 지워진 분만
    gone.members = gone.members.filter((x) => x.left);
  }
  for (const x of list(G.set)) {
    let g = x.id ? db.groups.find((o) => o.id === x.id) : null;
    if (x.id && !g) bad('다른 화면에서 지운 단체입니다. 화면을 새로 고쳐 주세요');
    const name = x.name === undefined && g ? g.name : text(x.name, 50);
    if (!name) bad('단체 이름을 입력해 주세요');
    if (db.groups.some((o) => o !== g && o.name === name)) bad(`'${name}' 단체가 이미 있습니다`);
    if (!g) {
      g = take(gone.groups, (o) => o.name === name) || { id: uid('g'), name }; // 전에 지운 같은 이름의 단체면 이어서 씀
      delete g.left; db.groups.push(g);
    }
    g.name = name;
    if (x.key) ids[x.key] = g.id;
  }

  // ── 구성원 ──
  const M = b.members || {};
  for (const id of list(M.del)) { const m = take(db.members, (x) => x.id === id); if (m) retire(m); }
  for (const id of list(M.back)) {
    const m = gone.members.find((x) => x.id === id); if (!m) continue;
    if (!db.groups.some((g) => g.id === m.groupId)) bad('그 단체가 지워진 상태입니다. 단체를 먼저 되살려 주세요');
    db.members.push(back(take(gone.members, (x) => x === m), now));
  }
  for (const x of list(M.set)) {
    let m = x.id ? db.members.find((o) => o.id === x.id) : null;
    if (x.id && !m) bad('다른 화면에서 뺀 구성원입니다. 화면을 새로 고쳐 주세요');
    const groupId = m ? m.groupId : x.groupId || ids[x.groupKey];
    if (!db.groups.some((g) => g.id === groupId)) bad('구성원의 단체를 찾을 수 없습니다. 화면을 새로 고쳐 주세요');
    const name = x.name === undefined && m ? m.name : text(x.name, 50);
    if (!name) bad('구성원 이름을 입력해 주세요');
    const phone4 = x.phone4 === undefined ? (m && m.phone4) || '' : text(x.phone4, 20);
    if (phone4 && !/^\d{4}$/.test(phone4)) bad(`${name} 님의 전화번호는 뒤 4자리를 숫자로 넣어 주세요`);
    if (!m) { // 전에 뺐던 같은 분이면 지난 기록을 이어 줌
      const old = gone.members.find((o) => o.groupId === groupId && o.name === name && (!phone4 || !o.phone4 || o.phone4 === phone4));
      m = old ? back(take(gone.members, (o) => o === old), now) : { id: uid('m'), groupId, name, phone4, qr: newToken(), joined: now };
      db.members.push(m);
    }
    m.name = name; if (phone4 || x.id) m.phone4 = phone4;
    if (x.key) ids[x.key] = m.id;
  }
  const seen = new Set();
  for (const m of db.members) {
    const k = [m.groupId, m.name, m.phone4 || ''].join('|');
    if (seen.has(k)) bad(`${(db.groups.find((g) => g.id === m.groupId) || {}).name || ''} 명단에 '${m.name}' 님이 두 번 들어 있습니다. 서로 다른 분이면 전화번호 뒤 4자리를 다르게 넣어 주세요`);
    seen.add(k);
  }
  for (const id of list(M.purge)) if (take(gone.members, (x) => x.id === id)) purged.members.push(id);
  for (const id of list(G.purge)) if (take(gone.groups, (x) => x.id === id)) { // 지운 단체를 완전히 지우면 그 단체의 구성원 기록도 함께
    purged.members.push(...gone.members.filter((x) => x.groupId === id).map((x) => x.id)); gone.members = gone.members.filter((x) => x.groupId !== id);
  }

  // ── 강의 ──
  const L = b.lectures || {};
  for (const id of list(L.del)) { const l = take(db.lectures, (x) => x.id === id); if (l) gone.lectures.push({ ...l, left: now }); }
  for (const id of list(L.back)) { const l = take(gone.lectures, (x) => x.id === id); if (l) { delete l.left; db.lectures.push(l); } }
  for (const x of list(L.set)) {
    const cur = x.id ? db.lectures.find((o) => o.id === x.id) : null;
    if (x.id && !cur) bad('다른 화면에서 지운 강의입니다. 화면을 새로 고쳐 주세요');
    const l = cur ? { off: [], on: [], targets: [], ...cur } : { id: uid('l'), token: newToken(), name: '', weekday: null, start: '', end: '', startDate: '', endDate: '', off: [], on: [], targets: [], created: now };
    for (const k of ['start', 'end']) if (x[k] !== undefined) l[k] = String(x[k]);
    for (const k of ['startDate', 'endDate']) if (x[k] !== undefined) { if (x[k] && !dateOk(x[k])) bad('날짜를 확인해 주세요'); l[k] = x[k] || ''; }
    if (x.name !== undefined) l.name = text(x.name, 100);
    if (x.weekday !== undefined && x.weekday !== null && x.weekday !== '') l.weekday = +x.weekday;
    if (Array.isArray(x.targets)) l.targets = x.targets;
    if (x.targetAdd) l.targets = [...l.targets, x.targetAdd];
    if (x.targetDel) l.targets = l.targets.filter((id) => id !== x.targetDel);
    if (Array.isArray(x.off)) l.off = x.off;
    if (x.offAdd) { l.off = [...l.off, x.offAdd]; l.on = l.on.filter((d) => d !== x.offAdd); }
    if (x.offDel) l.off = l.off.filter((d) => d !== x.offDel);
    l.off = uniq(l.off.filter(dateOk)).sort(); l.on = uniq(l.on.filter(dateOk)).sort();
    l.targets = uniq(l.targets.filter((id) => db.groups.some((g) => g.id === id) || gone.groups.some((g) => g.id === id)));
    if (!l.name) bad('강의 이름을 입력해 주세요');
    if (!timeOk(l.start) || !timeOk(l.end)) bad(`'${l.name}' 강의의 시간을 확인해 주세요`);
    if (l.end <= l.start) bad(`'${l.name}' 강의의 끝나는 시간이 시작 시간보다 늦어야 합니다`);
    if (l.startDate && l.endDate && l.startDate > l.endDate) bad('종료일이 시작일보다 빠릅니다');
    if (l.startDate && l.startDate === l.endDate) l.weekday = new Date(l.startDate + 'T00:00:00Z').getUTCDay(); // 하루짜리 강의는 날짜의 요일로 자동 지정
    if (!Number.isInteger(l.weekday) || l.weekday < 0 || l.weekday > 6) bad(`'${l.name}' 강의의 요일을 골라 주세요`);
    if (cur) Object.assign(cur, l); else db.lectures.push(l);
    if (x.key) ids[x.key] = l.id;
  }
  for (const id of list(L.purge)) if (take(gone.lectures, (x) => x.id === id)) purged.lectures.push(id);

  // ── 전체 휴강일 (임시공휴일·선거일·행사 등) ──
  const D = b.closed || {};
  for (const x of list(D.set)) { if (!dateOk(x.date)) bad('휴강할 날짜를 확인해 주세요'); db.closed[x.date] = text(x.name, 30) || '휴강'; }
  for (const d of list(D.del)) delete db.closed[d];

  // ── 설정·장소: 보낸 값만 바꿈 ──
  const S = b.settings || {};
  for (const k of ['openBefore', 'lateAfter', 'closeAfter']) if (S[k] !== undefined && S[k] !== '' && S[k] !== null) {
    if (!isFinite(+S[k]) || +S[k] < 0 || +S[k] > 600) bad('출석 인정 시간은 0~600분 사이의 숫자로 넣어 주세요');
    db.settings[k] = Math.round(+S[k]);
  }
  for (const k of ['useCode', 'holidayOff']) if (S[k] !== undefined) db.settings[k] = S[k] === true || S[k] === 'true';
  if (S.kakaoKey !== undefined) db.settings.kakaoKey = String(S.kakaoKey || '').trim().replace(/[^\w-]/g, '').slice(0, 64);
  const V = b.venue || {};
  if (V.name !== undefined) db.venue.name = text(V.name, 100);
  if (V.radius !== undefined && V.radius !== '') { if (!(+V.radius >= 10 && +V.radius <= 5000)) bad('출석 인정 반경은 10~5000m 사이로 넣어 주세요'); db.venue.radius = Math.round(+V.radius); }
  if (V.lat !== undefined || V.lng !== undefined) {
    const blank = (v) => v === '' || v == null, lat = +V.lat, lng = +V.lng;
    if (blank(V.lat) && blank(V.lng)) Object.assign(db.venue, { lat: null, lng: null });
    else if (blank(V.lat) || blank(V.lng) || !(Math.abs(lat) <= 90) || !(Math.abs(lng) <= 180)) bad('교육 장소의 위도·경도를 확인해 주세요');
    else Object.assign(db.venue, { lat, lng });
  }
  return { ids, purged };
}
