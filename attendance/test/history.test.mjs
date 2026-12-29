// 지난 출석 기록이 나중의 수정·삭제·휴강 처리로 틀어지지 않는지
import test from 'node:test';
import assert from 'node:assert/strict';
import { kst, world } from './helper.mjs';

// 2026-12-07 은 월요일. 강의는 매주 월요일 10:00~11:30, 출석 인정은 09:30~10:10(지각 ~10:30)
const three = { groups: { A: ['김영자 1234', '박철수 9999', '이순희 5555'] } };
async function held(w) { // 김영자 09:55 출석, 박철수 10:20 지각, 이순희 안 옴
  kst('2026-12-07T09:55'); w.core.tick(); assert.equal((await w.checkin(1, 'mA1')).j.status, 'P');
  kst('2026-12-07T10:20'); assert.equal((await w.checkin(2, 'mA2')).j.status, 'L');
}

test('엑셀에 출석하지 않은 분도 결석으로 나온다', async () => {
  const w = world(three); await held(w); kst('2026-12-08T09:00');
  const rows = await w.csv();
  assert.deepEqual(rows.map((r) => [r.이름, r.상태]), [['김영자', '출석'], ['박철수', '지각'], ['이순희', '결석']]);
});

test('엑셀에 출석 시각과 입력 방식이 나온다', async () => {
  const w = world(three); await held(w); kst('2026-12-08T09:00');
  await w.admin('PUT', 'manual', { date: '2026-12-07', lectureId: 'L1', marks: { mA3: 'P' }, notes: { mA3: '휴대폰 없음' } });
  const by = Object.fromEntries((await w.csv()).map((r) => [r.이름, r]));
  assert.equal(by.김영자['출석 시각'], '09:55'); assert.equal(by.김영자['입력 방식'], '본인');
  assert.equal(by.이순희['입력 방식'], '담당자'); assert.equal(by.이순희.사유, '휴대폰 없음');
});

test('현황에 안 오신 분의 이름이 나온다', async () => {
  const w = world(three); await held(w); kst('2026-12-07T10:40');
  const g = (await w.day('2026-12-07')).lectures[0].groups[0];
  assert.deepEqual([g.P, g.L, g.A, g.U], [1, 1, 1, 0]);
  assert.deepEqual(g.issues.map((x) => [x.name, x.status]), [['박철수', 'L'], ['이순희', 'A']]);
});

test('출석을 받는 중에는 아직 안 오신 분을 결석으로 세지 않고 이름만 알려 준다', async () => {
  const w = world(three); kst('2026-12-07T09:55'); w.core.tick(); await w.checkin(1, 'mA1');
  const g = (await w.day('2026-12-07')).lectures[0].groups[0];
  assert.deepEqual([g.P, g.A, g.U], [1, 0, 2]); assert.deepEqual(g.waiting, ['박철수', '이순희']);
  const st = await w.stats(); assert.equal(st.groups[0].A, 0);
});

test('강의 당일에 휴강으로 바꾸면 아무도 결석이 되지 않는다', async () => {
  const w = world(three); kst('2026-12-07T09:00'); w.core.tick();
  await w.run('L1', '2026-12-07', false);
  kst('2026-12-08T09:00');
  const st = await w.stats(); assert.equal(st.heldCount, 0); assert.equal(st.groups[0].A, 0);
  assert.equal((await w.csv()).length, 0);
  assert.equal((await w.admin('GET', 'report?groupId=gA')).j.cols.length, 0);
});

test('휴강을 취소하면 그 전에 하신 출석이 그대로 돌아온다', async () => {
  const w = world(three); await held(w);
  await w.run('L1', '2026-12-07', false);
  await w.run('L1', '2026-12-07', true);
  kst('2026-12-08T09:00'); const st = await w.stats();
  assert.deepEqual([st.groups[0].P, st.groups[0].L, st.groups[0].A], [1, 1, 1]);
});

test('이름을 고쳐도 지난 출석과 휴대폰 등록이 그대로다', async () => {
  const w = world(three); await held(w); kst('2026-12-08T09:00');
  await w.save({ members: { set: [{ id: 'mA1', name: '김영자(회장)' }] } });
  const m = await w.member('mA1');
  assert.deepEqual([m.name, m.P, m.A], ['김영자(회장)', 1, 0]);
  kst('2026-12-14T09:55'); assert.equal((await w.open(1)).j.me.name, '김영자(회장)');
});

test('명단에서 뺀 분의 지난 기록은 통계와 엑셀에 남고, 그 뒤 강의는 결석으로 세지 않는다', async () => {
  const w = world(three); await held(w); kst('2026-12-08T09:00');
  await w.save({ members: { del: ['mA1'] } });
  assert.equal((await w.csv()).some((r) => r.이름 === '김영자' && r.상태 === '출석'), true);
  kst('2026-12-14T08:00'); w.core.tick(); kst('2026-12-15T09:00');
  const m = await w.member('mA1'); assert.deepEqual([m.P, m.A], [1, 0]);
  assert.equal((await w.config()).groups[0].members.some((x) => x.name === '김영자'), false);
});

test('뺀 분은 링크로 출석할 수 없다', async () => {
  const w = world(three); await held(w); await w.save({ members: { del: ['mA1'] } });
  kst('2026-12-14T09:55'); const s = (await w.open(1)).j;
  assert.equal(s.me, null); assert.equal(s.groups[0].members.some((x) => x.name === '김영자'), false);
});

test('뺐다가 다시 넣으면 지난 기록이 이어지고, 빠져 있던 동안은 결석이 아니다', async () => {
  const w = world(three); await held(w); kst('2026-12-08T09:00'); await w.save({ members: { del: ['mA1'] } });
  kst('2026-12-14T08:00'); w.core.tick(); kst('2026-12-16T09:00');
  await w.save({ members: { set: [{ groupId: 'gA', name: '김영자', phone4: '1234' }] } });
  kst('2026-12-21T08:00'); w.core.tick(); kst('2026-12-22T09:00');
  const m = await w.member('mA1'); assert.deepEqual([m.P, m.A], [1, 1]); // 7일 출석, 14일 제외, 21일 결석
});

test('새로 들어온 분은 들어오기 전 강의가 결석이 되지 않는다', async () => {
  const w = world(three); await held(w); kst('2026-12-08T09:00');
  const r = await w.save({ members: { set: [{ key: 'n', groupId: 'gA', name: '신입', phone4: '2222' }] } });
  const id = r.j.ids.n; assert.equal((await w.member(id)).rate, null);
  kst('2026-12-14T09:55'); w.core.tick(); await w.checkin(9, id); kst('2026-12-15T09:00');
  assert.equal((await w.member(id)).rate, 100);
});

test('강의를 지워도 지난 통계와 엑셀에 남는다', async () => {
  const w = world(three); await held(w); kst('2026-12-08T09:00');
  await w.save({ lectures: { del: ['L1'] } });
  const st = await w.stats(); assert.equal(st.heldCount, 1); assert.equal(st.lectures[0].name, '판소리');
  assert.equal((await w.csv()).length, 3);
  assert.equal((await w.config()).lectures.length, 0);
});

test('단체를 지워도 지난 통계에 단체 이름과 기록이 남는다', async () => {
  const w = world(three); await held(w); kst('2026-12-08T09:00');
  await w.save({ groups: { del: ['gA'] } });
  const g = (await w.stats()).groups.find((x) => x.id === 'gA');
  assert.deepEqual([g.name, g.P, g.L, g.A], ['A보존회', 1, 1, 1]);
});

test('강의 요일과 시간을 옮겨도 지난 날짜의 현황과 엑셀은 그때 그대로다', async () => {
  const w = world(three); await held(w); kst('2026-12-08T09:00');
  await w.save({ lectures: { set: [{ id: 'L1', weekday: 3, start: '14:00', end: '15:30' }] } });
  const d = await w.day('2026-12-07'); assert.equal(d.lectures.length, 1); assert.equal(d.lectures[0].start, '10:00');
  assert.deepEqual([...new Set((await w.csv()).map((r) => r.시작))], ['10:00']);
});

test('대상 단체를 나중에 추가해도 그 단체의 지난 결석이 생기지 않는다', async () => {
  const w = world({ groups: { A: ['김영자 1234'], B: ['최말순 7777'] }, lectures: [{ targets: ['gA'] }] });
  kst('2026-12-07T09:55'); w.core.tick(); await w.checkin(1, 'mA1'); kst('2026-12-08T09:00');
  await w.save({ lectures: { set: [{ id: 'L1', targetAdd: 'gB' }] } });
  assert.equal((await w.member('mB1')).A, 0);
});

test('오늘 이미 지난 시각으로 강의를 만들어도 오늘 결석이 생기지 않는다', async () => {
  const w = world({ ...three, lectures: [] }); kst('2026-12-07T15:00');
  await w.save({ lectures: { set: [{ name: '민요', weekday: 1, start: '10:00', end: '11:30' }] } });
  kst('2026-12-08T09:00'); assert.equal((await w.stats()).heldCount, 0);
});

test('개인 화면의 최근 기록에 아무도 안 온 날의 결석도 나온다', async () => {
  const w = world(three); kst('2026-12-07T08:00'); w.core.tick(); kst('2026-12-08T09:00');
  const p = (await w.call('GET', '/api/m/qr-A1', undefined, { dev: 'device-x1' })).j;
  assert.equal(p.stats.A, 1); assert.deepEqual(p.history.map((h) => [h.date, h.status]), [['2026-12-07', 'A']]);
});

test('완전히 지우기를 하면 그분의 이름과 기록이 어디에도 남지 않는다', async () => {
  const w = world(three); await held(w); kst('2026-12-08T09:00');
  await w.save({ members: { del: ['mA1'] } }); await w.save({ members: { purge: ['mA1'] } });
  assert.equal(JSON.stringify(w.db).includes('mA1'), false); assert.equal(JSON.stringify(w.db).includes('김영자'), false);
});

test('담당자가 사유만 적어도 본인이 출석한 시각은 남는다', async () => {
  const w = world(three); await held(w); kst('2026-12-08T09:00');
  await w.admin('PUT', 'manual', { date: '2026-12-07', lectureId: 'L1', marks: { mA2: 'L' }, notes: { mA2: '버스 지연' } });
  const r = (await w.csv()).find((x) => x.이름 === '박철수');
  assert.deepEqual([r['출석 시각'], r['입력 방식'], r.사유], ['10:20', '본인', '버스 지연']);
});
