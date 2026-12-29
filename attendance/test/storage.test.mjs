// 저장·백업·이전 버전 데이터
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { kst, world, serve } from './helper.mjs';

test('기록이 많이 쌓인 백업 파일(3MB)로도 복원된다', async () => {
  const w = world(); const marks = {}, meta = {};
  for (let i = 0; i < 120; i++) { marks['m' + i] = 'P'; meta['m' + i] = { at: '2026-12-07T00:55:00.000Z', device: 'd'.repeat(24), dist: 10, acc: 12, self: true }; }
  const records = {}; for (let d = 0; d < 260; d++) records[new Date(Date.UTC(2026, 0, 1 + d)).toISOString().slice(0, 10)] = { L1: { gA: { marks, meta } } };
  const data = { ...JSON.parse(JSON.stringify(w.db)), records }; assert.ok(JSON.stringify(data).length > 3e6);
  const r = await w.admin('POST', 'restore', { data: { version: 1, data } }); assert.equal(r.status, 200);
  assert.equal(Object.keys(w.db.records).length, 260);
});

test('자동 백업으로 되돌려도 그 뒤에 들어온 분의 출석 기록이 통계에서 사라지지 않는다', async () => {
  const w = world(); const old = w.core.snapshot();
  const { ids } = (await w.save({ members: { set: [{ key: 'n', groupId: 'gA', name: '이순희', phone4: '5555' }] } })).j;
  kst('2026-12-07T09:55'); await w.checkin(3, ids.n); kst('2026-12-08T09:00');
  const w2 = serve2(w.db, { '2026-12-06': old }); await w2.admin('POST', 'restore', { date: '2026-12-06' });
  assert.deepEqual((await w2.config()).groups[0].members.map((m) => m.name), ['김영자', '박철수']); // 명단은 그때로
  assert.equal((await w2.member(ids.n)).P, 1);                                                    // 기록은 그대로
});
import { createCore } from '../src/core.js';
function serve2(db, files) {
  const w = serve(db); const core = createCore({ db, persist() {}, adminPassword: 'pw', backups: { list: async () => Object.keys(files), get: async (d) => files[d] } });
  const admin = async (m, p, b) => { const r = await core.handle(new Request('https://x.test/api/admin/' + p, { method: m, headers: { 'x-admin': 'pw' }, body: b && JSON.stringify(b) })); return { status: r.status, j: await r.json() }; };
  return { ...w, core, admin, config: async () => (await admin('GET', 'config')).j, member: async (id) => (await admin('GET', 'stats')).j.members.find((m) => m.id === id) };
}

test('이전 버전에서 저장한 데이터를 열어도 통계·명단·링크가 그대로다', async () => {
  // fixtures/old-data.json: 업데이트 전 프로그램(d9716d7)을 실제로 돌려 만든 데이터 (이름은 모두 가상)
  const { db, expected } = JSON.parse(readFileSync(new URL('./fixtures/old-data.json', import.meta.url), 'utf8'));
  kst(expected.now); const w = serve(db);
  const st = await w.stats(); assert.equal(st.heldCount, expected.heldCount);
  assert.deepEqual(Object.fromEntries(st.members.map((m) => [m.name, [m.P, m.L, m.A]])), expected.members);
  const c = await w.config(); assert.deepEqual(c.lectures.map((l) => l.token), expected.tokens);
  assert.deepEqual(c.groups.flatMap((g) => g.members.map((m) => [m.name, m.bound])), expected.bound);
});

test('저장 공간의 한 번에 128개 제한을 넘지 않게 나눠 저장한다', async () => {
  const { AttendanceDO } = await import('../src/worker.js');
  const store = new Map(), max = (n) => { if (n > 128) throw new Error(`한 번에 ${n}개를 저장하려 함 (한도 128)`); };
  const storage = { // Cloudflare Durable Object 저장소의 문서상 동작: put/delete 한 번에 최대 128개
    get: async (k) => store.get(k), getAlarm: async () => null, setAlarm: async () => {},
    list: async ({ prefix }) => new Map([...store].filter(([k]) => k.startsWith(prefix)).sort()),
    put: async (a, b) => { if (typeof a === 'string') store.set(a, structuredClone(b)); else { max(Object.keys(a).length); for (const [k, v] of Object.entries(a)) store.set(k, structuredClone(v)); } },
    delete: async (a) => { const ks = [a].flat(); max(ks.length); ks.forEach((k) => store.delete(k)); },
  };
  const start = () => new AttendanceDO({ storage, blockConcurrencyWhile: (f) => f() }, { ADMIN_PASSWORD: 'pw' });
  const send = (o, b) => o.fetch(new Request('https://x.test/api/admin/restore', { method: 'POST', headers: { 'x-admin': 'pw' }, body: JSON.stringify(b) }));
  const w = world(), days = (n) => Object.fromEntries(Array.from({ length: n }, (_, i) => [new Date(Date.UTC(2025, 0, 1 + i)).toISOString().slice(0, 10), { L1: { gA: { marks: { mA1: 'P' }, meta: {} } } }]));
  assert.equal((await send(start(), { data: { ...w.db, records: days(300) } })).status, 200); await new Promise((r) => setTimeout(r, 10));
  assert.equal([...store.keys()].filter((k) => k.startsWith('rec:')).length, 300);
  assert.equal((await send(start(), { data: { ...w.db, records: days(3) } })).status, 200); await new Promise((r) => setTimeout(r, 10));
  assert.equal([...store.keys()].filter((k) => k.startsWith('rec:')).length, 3); // 새 파일에 없는 날짜는 저장소에서도 지워짐
});
