// 단체 대표 PIN 화면은 없앴습니다. 대표가 예전에 넣어 둔 기록만 남습니다.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { kst, world, serve, HERE } from './helper.mjs';

const MON = '2026-12-07', AT = MON + 'T00:55:00.000Z';
const three = { groups: { A: ['김영자 1234', '박철수 9999', '이순희 5555'] } };
const byRep = (marks, meta) => ({ records: { [MON]: { L1: { gA: { marks, at: AT, ...(meta ? { meta } : {}) } } } } }); // 예전 단체 대표 화면이 저장하던 모양
const withPin = (db) => { db.groups.forEach((g) => { g.pin = '1111'; }); return db; };

for (const [method, path, body] of [
  ['GET', '/api/groups'], ['GET', `/api/day?groupId=gA&date=${MON}`],
  ['PUT', '/api/attendance', { groupId: 'gA', date: MON, lectureId: 'L1', marks: { mA1: 'P' }, ...HERE }],
]) test(`예전 단체 대표 주소(${method} ${path.split('?')[0]})는 맞는 PIN을 보내도 열리지 않는다`, async () => {
  kst(MON + 'T09:50'); const w = serve(withPin(world(three).db)), r = await w.call(method, path, body, { headers: { 'x-pin': '1111' } });
  assert.equal(r.status, 404); assert.doesNotMatch(JSON.stringify(r.j), /보존회|김영자/); assert.deepEqual(w.db.records, {});
});

test('예전 데이터에 남아 있던 PIN은 지워지고 관리자 화면에도 나오지 않는다', async () => {
  const { db, expected } = JSON.parse(readFileSync(new URL('./fixtures/old-data.json', import.meta.url), 'utf8')); assert.ok(db.groups.every((g) => g.pin));
  kst(expected.now); const w = serve(db); assert.doesNotMatch(JSON.stringify([w.db.groups, await w.config()]), /"pin"/);
  assert.equal(serve(withPin(world(three).db)).saved.length, 1); // 지운 내용은 바로 저장
});

test('PIN이 들어 있는 예전 백업을 복원해도 PIN은 되살아나지 않는다', async () => {
  const w = world(three), data = withPin(JSON.parse(JSON.stringify(w.db))); data.gone.groups.push({ id: 'gZ', name: '옛단체', pin: '9', left: AT });
  assert.equal((await w.admin('POST', 'restore', { data: { version: 1, data } })).status, 200); assert.doesNotMatch(JSON.stringify([w.db.groups, w.db.gone]), /"pin"/);
});

for (const [what, meta] of [['상세 기록이 없는 아주 예전 것도', undefined], ['상세 기록이 있는 것도', { mA1: { at: AT, via: 'group' }, mA2: { at: AT, via: 'group' } }]])
  test(`대표가 예전에 넣은 출석은 '단체 대표'로 엑셀과 통계에 남는다 (${what})`, async () => {
    const w = world({ ...three, ...byRep({ mA1: 'P', mA2: 'L' }, meta) }); kst('2026-12-08T09:00');
    const by = Object.fromEntries((await w.csv()).map((x) => [x.이름, [x.상태, x['입력 방식']]])); assert.deepEqual([by.김영자, by.박철수], [['출석', '단체 대표'], ['지각', '단체 대표']]);
    assert.deepEqual([(await w.member('mA1')).P, (await w.member('mA2')).L], [1, 1]);
    const f = (await w.admin('GET', 'flags')).j; assert.equal(f.length, 1); assert.match(f[0].flags[0], /단체 대표.*2명/); // 확인이 필요한 기록에는 한 줄로
  });
