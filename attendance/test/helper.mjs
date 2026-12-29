import assert from 'node:assert/strict';
// 시험 틀: 한국 날짜·시간을 마음대로 바꾸며 실제 서버 로직(src/core.js)을 그대로 호출합니다.
const Real = Date;
let shift = 0;
globalThis.Date = class extends Real {
  constructor(...a) { if (a.length) super(...a); else super(Real.now() + shift); }
  static now() { return Real.now() + shift; }
};
export const kst = (s) => { shift = Real.parse(s + ':00+09:00') - Real.now(); };
const { createCore, emptyDb } = await import('../src/core.js');

export const VENUE = { name: '전수교육관', lat: 37.5665, lng: 126.978, radius: 150 };
export const HERE = { lat: 37.5665, lng: 126.978, accuracy: 12 };
export const FAR = { lat: 37.6, lng: 126.978, accuracy: 12 };   // 약 3.7km 북쪽
export const phone = (n) => 'device-' + String(n).padStart(6, '0');
export const KAKAO = 'Mozilla/5.0 (Linux; Android 14; SM-A155N; wv) AppleWebKit/537.36 Chrome/130.0 Mobile Safari/537.36 KAKAOTALK 2410';
export const CHROME = 'Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 Chrome/130.0.0.0 Mobile Safari/537.36';

/** 저장된 형식 그대로의 데이터를 만들고 서버를 띄웁니다. groups: { A: ['김영자 1234', ...] } */
export function world({ groups = { A: ['김영자 1234', '박철수 9999'] }, lectures = [{}], venue = VENUE, settings = {}, ...rest } = {}) {
  const db = { ...emptyDb(), ...rest, venue };
  db.settings = { ...db.settings, ...settings };
  for (const [k, names] of Object.entries(groups)) {
    db.groups.push({ id: 'g' + k, name: k + '보존회' });
    names.forEach((line, i) => { const [name, phone4 = ''] = line.split(' '); db.members.push({ id: `m${k}${i + 1}`, groupId: 'g' + k, name, phone4, qr: `qr-${k}${i + 1}` }); });
  }
  lectures.forEach((l, i) => db.lectures.push({ id: 'L' + (i + 1), token: 'link-' + (i + 1), name: '판소리', weekday: 1, start: '10:00', end: '11:30', startDate: '', endDate: '', off: [], targets: [], ...l }));
  return serve(db);
}
export function serve(db) {
  const saved = [];
  const core = createCore({ db, persist: (d, dates) => saved.push([...dates]), adminPassword: 'pw', backups: null });
  const call = async (method, path, body, o = {}) => {
    const h = { 'content-type': 'application/json', 'cf-connecting-ip': o.ip || '1.1.1.1', 'user-agent': o.ua || KAKAO };
    if (o.admin) h['x-admin'] = 'pw'; if (o.dev) h.cookie = 'dev=' + o.dev; Object.assign(h, o.headers);
    const r = await core.handle(new Request('https://x.test' + path, { method, headers: h, body: body === undefined ? undefined : JSON.stringify(body) }));
    const text = r ? await r.text() : ''; let j; try { j = JSON.parse(text); } catch { j = text; }
    return { status: r ? r.status : 0, j };
  };
  const admin = (method, path, body) => call(method, '/api/admin/' + path, body, { admin: true });
  return {
    db, core, call, admin, saved,
    /** 저장이 받아들여졌는지까지 확인. 거절을 시험할 때는 trySave */
    save: async (b) => { const r = await admin('POST', 'save', b); assert.equal(r.status, 200, '저장 실패: ' + JSON.stringify(r.j)); return r; },
    trySave: (b) => admin('POST', 'save', b),
    /** 그날 휴강(run:false) / 진행(run:true) */
    run: async (lectureId, date, run) => { const r = await admin('POST', 'day', { lectureId, date, run }); assert.equal(r.status, 200, '휴강 처리 실패: ' + JSON.stringify(r.j)); return r; },
    config: async () => (await admin('GET', 'config')).j,
    stats: async (q = '') => (await admin('GET', 'stats' + q)).j,
    member: async (id, q = '') => (await admin('GET', 'stats' + q)).j.members.find((m) => m.id === id),
    csv: async (q = '') => parseCsv((await admin('GET', 'export' + q)).j),
    day: async (date) => (await admin('GET', 'overview?date=' + date)).j,
    open: (n, o = {}) => call('GET', `/api/s/link-${o.lec || 1}`, undefined, { dev: phone(n), ...o }),
    /** 출석하기: 처음이면 who(구성원 id)와 번호로 등록, 등록된 휴대폰이면 who 없이 */
    checkin: (n, who, o = {}) => { const m = who && db.members.find((x) => x.id === who); return call('POST', `/api/s/link-${o.lec || 1}/checkin`, { ...(m ? { memberId: who, phone4: m.phone4 } : {}), ...HERE, ...(o.body || {}) }, { dev: phone(n), ...o }); },
  };
}
export function parseCsv(t) {
  const rows = String(t).replace(/^\ufeff/, '').split('\r\n').filter(Boolean).map((r) => [...r.matchAll(/"((?:[^"]|"")*)"/g)].map((m) => m[1].replace(/""/g, '"')));
  const [head, ...body] = rows;
  return body.map((r) => Object.fromEntries(head.map((h, i) => [h, r[i]])));
}
