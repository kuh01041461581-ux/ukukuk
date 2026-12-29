// 관리자 편집: 여러 화면에서 동시에 쓰기, 명단·강의 입력 확인
import test from 'node:test';
import assert from 'node:assert/strict';
import { kst, world, HERE, phone } from './helper.mjs';

const names = (c) => c.groups.map((g) => g.members.map((m) => m.name));

test('두 화면에서 각각 강의를 고쳐도 서로 지우지 않고, 보낸 링크도 살아 있다', async () => {
  const w = world(); kst('2026-12-07T08:00');                         // PC와 휴대폰이 같은 상태(강의 1개)를 보고 있음
  const made = (await w.save({ lectures: { set: [{ key: 'k', name: '민요', weekday: 1, start: '14:00', end: '15:00' }] } })).j;   // 휴대폰에서 새 강의
  await w.save({ lectures: { set: [{ id: 'L1', start: '11:00', end: '12:00' }] } });                                              // PC에서 기존 강의 시간 변경
  const c = await w.config(); assert.deepEqual(c.lectures.map((l) => [l.name, l.start]), [['판소리', '11:00'], ['민요', '14:00']]);
  const token = c.lectures.find((l) => l.id === made.ids.k).token;
  assert.equal((await w.call('GET', '/api/s/' + token, undefined, { dev: phone(1) })).j.lecture.name, '민요');
});

test('두 화면에서 명단과 단체 설정을 각각 저장해도 둘 다 남는다', async () => {
  const w = world(); kst('2026-12-07T08:00');
  await w.save({ members: { set: [{ groupId: 'gA', name: '이순희', phone4: '5555' }] } });
  await w.save({ groups: { set: [{ id: 'gA', name: '가보존회' }] } });
  const g = (await w.config()).groups[0];
  assert.equal(g.name, '가보존회'); assert.deepEqual(g.members.map((m) => m.name), ['김영자', '박철수', '이순희']);
});

test('같은 강의라도 한쪽은 시간, 한쪽은 휴강일과 대상을 바꾸면 모두 남는다', async () => {
  const w = world({ groups: { A: ['김영자 1234'], B: ['최말순 7777'] } }); kst('2026-12-07T08:00');
  await w.save({ lectures: { set: [{ id: 'L1', start: '13:00', end: '14:00' }] } });
  await w.save({ lectures: { set: [{ id: 'L1', offAdd: '2026-12-21' }] } });
  await w.save({ lectures: { set: [{ id: 'L1', targetAdd: 'gB' }] } });
  await w.save({ lectures: { set: [{ id: 'L1', offAdd: '2026-12-28' }] } });
  const l = (await w.config()).lectures[0];
  assert.deepEqual([l.start, l.off, l.targets], ['13:00', ['2026-12-21', '2026-12-28'], ['gB']]);
});

test('장소를 저장해도 다른 화면에서 바꾼 출석 시간은 그대로다', async () => {
  const w = world(); kst('2026-12-07T08:00');
  await w.save({ settings: { openBefore: 60 } }); await w.save({ venue: { radius: 200 } });
  const c = await w.config();
  assert.deepEqual([c.settings.openBefore, c.settings.lateAfter, c.venue.radius, c.venue.name], [60, 10, 200, '전수교육관']);
});

test('업데이트 전에 열어 둔 화면이 전체를 통째로 저장하려 하면 거절하고 아무것도 바꾸지 않는다', async () => {
  const w = world(); kst('2026-12-07T08:00'); const before = JSON.stringify([w.db.groups, w.db.members, w.db.lectures]);
  const r = await w.admin('PUT', 'config', { groups: [], lectures: [] });
  assert.equal(r.status, 409); assert.match(r.j.error, /새로 고/);
  assert.equal(JSON.stringify([w.db.groups, w.db.members, w.db.lectures]), before);
});

test('이름이 같은 두 분도 전화번호가 다르면 모두 저장된다', async () => {
  const w = world(); await w.save({ members: { set: [{ groupId: 'gA', name: '김영자', phone4: '5678' }] } });
  assert.deepEqual((await w.config()).groups[0].members.filter((m) => m.name === '김영자').map((m) => m.phone4), ['1234', '5678']);
});

test('이름과 번호가 모두 같으면 알려 주고 저장하지 않는다', async () => {
  const w = world(); const r = await w.trySave({ groups: { set: [{ id: 'gA', name: '바뀐이름' }] }, members: { set: [{ groupId: 'gA', name: '김영자', phone4: '1234' }] } });
  assert.equal(r.status, 400); assert.match(r.j.error, /김영자/);
  const c = await w.config(); assert.equal(c.groups[0].name, 'A보존회'); assert.equal(c.groups[0].members.length, 2); // 함께 보낸 다른 변경도 반영하지 않음
});

test('새 단체와 그 단체의 구성원을 한 번에 저장한다', async () => {
  const w = world(); const { ids } = (await w.save({ groups: { set: [{ key: 'n', name: 'B보존회' }] }, members: { set: [{ groupKey: 'n', name: '최말순', phone4: '7777' }] } })).j;
  const g = (await w.config()).groups.find((x) => x.id === ids.n); assert.deepEqual([g.name, g.members.map((m) => m.name)], ['B보존회', ['최말순']]);
});

for (const [what, body, msg] of [
  ['단체 이름을 비우면', { groups: { set: [{ id: 'gA', name: ' ' }] } }, /단체 이름/],
  ['구성원 이름을 비우면', { members: { set: [{ id: 'mA1', name: '' }] } }, /이름/],
  ['전화번호가 4자리가 아니면', { members: { set: [{ id: 'mA1', phone4: '12' }] } }, /4자리/],
  ['끝나는 시간이 시작보다 빠르면', { lectures: { set: [{ id: 'L1', start: '15:00', end: '14:00' }] } }, /끝나는 시간/],
  ['종료일이 시작일보다 빠르면', { lectures: { set: [{ id: 'L1', startDate: '2027-02-01', endDate: '2027-01-01' }] } }, /종료일/],
  ['강의 이름이 없으면', { lectures: { set: [{ weekday: 1, start: '10:00', end: '11:00' }] } }, /강의 이름/],
  ['이미 있는 단체 이름을 또 쓰면', { groups: { set: [{ name: 'A보존회' }] } }, /이미/],
]) test(`${what} 이유를 알려 주고 저장하지 않는다`, async () => {
  const w = world(); const before = JSON.stringify([w.db.groups, w.db.members, w.db.lectures]);
  const r = await w.trySave(body); assert.equal(r.status, 400); assert.match(r.j.error, msg);
  assert.equal(JSON.stringify([w.db.groups, w.db.members, w.db.lectures]), before);
});

test('다른 화면에서 이미 지운 강의를 고치려 하면 되살리지 않고 알려 준다', async () => {
  const w = world(); await w.save({ lectures: { del: ['L1'] } });
  const r = await w.trySave({ lectures: { set: [{ id: 'L1', start: '11:00' }] } });
  assert.equal(r.status, 400); assert.equal((await w.config()).lectures.length, 0);
});

test('지운 강의를 되살리면 같은 링크로 다시 출석할 수 있다', async () => {
  const w = world(); kst('2026-12-07T08:00'); await w.save({ lectures: { del: ['L1'] } });
  assert.equal((await w.open(1)).status, 410);
  await w.save({ lectures: { back: ['L1'] } }); kst('2026-12-07T09:50');
  assert.equal((await w.checkin(1, 'mA1')).j.status, 'P');
});

test('지운 단체를 되살리면 그때의 구성원도 함께 돌아온다', async () => {
  const w = world(); kst('2026-12-07T08:00'); await w.save({ members: { del: ['mA2'] } });
  kst('2026-12-08T08:00'); await w.save({ groups: { del: ['gA'] } }); assert.equal((await w.config()).groups.length, 0);
  kst('2026-12-09T08:00'); await w.save({ groups: { back: ['gA'] } });
  assert.deepEqual(names(await w.config()), [['김영자']]); // 그 전에 따로 뺀 박철수는 돌아오지 않음
});

test('명단에서 뺀 분의 휴대폰은 다른 분이 쓸 수 있다', async () => {
  const w = world(); kst('2026-12-07T09:50'); await w.checkin(1, 'mA1'); await w.save({ members: { del: ['mA1'] } });
  assert.equal((await w.checkin(1, 'mA2')).j.name, '박철수');
});

test('전화번호가 없는 분을 관리자가 알 수 있다', async () => {
  const w = world({ groups: { A: ['김영자 1234', '박철수'] } });
  assert.deepEqual((await w.config()).groups[0].members.filter((m) => !m.phone4).map((m) => m.name), ['박철수']);
});

test('없는 주소로 요청하면 404로 알려 준다', async () => {
  const w = world(); const r = await w.call('GET', '/api/no-such'); assert.equal(r.status, 404);
});
