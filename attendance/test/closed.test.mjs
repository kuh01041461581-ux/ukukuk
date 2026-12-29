// 휴강·공휴일
import test from 'node:test';
import assert from 'node:assert/strict';
import { kst, world } from './helper.mjs';

const fri = { lectures: [{ weekday: 5 }] }; // 금요일 강의. 2027-01-01(금)은 신정

test('공휴일에는 강의가 저절로 쉬고 결석도 생기지 않는다', async () => {
  const w = world(fri); kst('2027-01-01T08:00'); w.core.tick();
  const d = await w.day('2027-01-01'); assert.equal(d.lectures.length, 0);
  assert.deepEqual(d.off.map((x) => [x.name, x.why]), [['판소리', '신정']]);
  kst('2027-01-02T09:00'); assert.equal((await w.stats()).heldCount, 0);
});

test('공휴일에 링크를 열면 쉬는 까닭과 다음 강의 날을 알려 준다', async () => {
  const w = world(fri); kst('2027-01-01T09:50');
  const s = (await w.open(1)).j; assert.equal(s.notToday, true); assert.match(s.why, /신정/); assert.equal(s.next, '2027-01-08');
  assert.equal((await w.checkin(1, 'mA1')).status, 403);
});

test('공휴일이어도 [진행하기]를 누른 강의는 열린다', async () => {
  const w = world({ lectures: [{ weekday: 5 }, { weekday: 5, name: '민요' }] }); kst('2027-01-01T08:00');
  await w.run('L1', '2027-01-01', true);
  const d = await w.day('2027-01-01'); assert.deepEqual([d.lectures.map((l) => l.name), d.off.map((l) => l.name)], [['판소리'], ['민요']]);
  kst('2027-01-01T09:50'); assert.equal((await w.checkin(1, 'mA1')).j.status, 'P');
});

test('날짜를 정해 만든 하루짜리 강의는 공휴일이어도 열린다', async () => {
  const w = world({ lectures: [{ weekday: 5, startDate: '2027-01-01', endDate: '2027-01-01' }] }); kst('2027-01-01T09:50');
  assert.equal((await w.checkin(1, 'mA1')).j.status, 'P');
});

test('공휴일 자동 휴강을 끄면 공휴일에도 열린다', async () => {
  const w = world(fri); kst('2027-01-01T09:50'); await w.save({ settings: { holidayOff: false } });
  assert.equal((await w.checkin(1, 'mA1')).j.status, 'P');
});

test('전체 휴강일을 정하면 그날 모든 강의가 쉬고, 지우면 다시 열린다', async () => {
  const w = world({ lectures: [{}, { name: '민요', start: '14:00', end: '15:00' }] }); kst('2026-12-07T08:00');
  await w.save({ closed: { set: [{ date: '2026-12-14', name: '임시공휴일' }] } });
  assert.deepEqual((await w.day('2026-12-14')).off.map((x) => x.why), ['임시공휴일', '임시공휴일']);
  await w.save({ closed: { del: ['2026-12-14'] } });
  assert.equal((await w.day('2026-12-14')).lectures.length, 2);
});

test('공휴일이었어도 실제로 출석한 기록이 있는 날은 한 것으로 센다', async () => {
  // 공휴일 자동 휴강이 생기기 전, 2026-12-25(금)에 이미 진행하고 출석한 강의
  const w = world({ ...fri, records: { '2026-12-25': { L1: { gA: { marks: { mA1: 'P' }, meta: { mA1: { at: '2026-12-25T00:55:00.000Z', self: true } } } } } },
    sessions: { s1: { date: '2026-12-25', lectureId: 'L1', code: '1111', open: true, auto: true } } });
  kst('2026-12-29T09:00'); const st = await w.stats();
  assert.deepEqual([st.heldCount, st.groups[0].P, st.groups[0].A], [1, 1, 1]);
});

test('공휴일에 저절로 열렸지만 아무도 출석하지 않은 날은 세지 않는다', async () => {
  const w = world({ ...fri, sessions: { s1: { date: '2026-12-25', lectureId: 'L1', code: '1111', open: true, auto: true } } });
  kst('2026-12-29T09:00'); assert.equal((await w.stats()).heldCount, 0);
});

test('관리자 화면에 다가오는 공휴일이 나온다', async () => {
  const w = world(fri); kst('2026-12-29T09:00');
  assert.deepEqual((await w.config()).holidays.slice(0, 2), [{ date: '2027-01-01', name: '신정' }, { date: '2027-02-06', name: '설 연휴' }]);
});
