// 출석자: 링크로 들어와 출석하기 (강의는 월요일 10:00, 09:30~10:10 출석, ~10:30 지각)
import test from 'node:test';
import assert from 'node:assert/strict';
import { kst, world, HERE, FAR, VENUE, phone, KAKAO, CHROME } from './helper.mjs';

const MON = '2026-12-07';
const help = (w, n, who, body = {}) => { const m = w.db.members.find((x) => x.id === who); return w.call('POST', '/api/s/link-1/help', { ...(m ? { memberId: who, phone4: m.phone4 } : {}), ...body }, { dev: phone(n) }); };
const asked = async (w) => (await w.day(MON)).requests.help;

test('링크에는 그 강의의 대상 단체와 이름만 나온다', async () => {
  const w = world({ groups: { A: ['김영자 1234'], B: ['최말순 7777'] }, lectures: [{ targets: ['gB'] }] }); kst(MON + 'T09:50');
  const s = (await w.open(1)).j; assert.deepEqual(s.groups.map((g) => g.name), ['B보존회']);
  assert.equal(JSON.stringify(s).includes('김영자'), false);
});

test('출석 인정 시간 경계: 1시간 전부터 접수, 10분까지 출석, 30분까지 지각, 그 뒤는 마감', async () => {
  const want = { '08:29': 'soon', '08:30': 'early', '09:29': 'early', '09:30': 'P', '10:10': 'P', '10:11': 'L', '10:30': 'L', '10:31': 'closed' };
  for (const [hm, expected] of Object.entries(want)) {
    const w = world(); kst(`${MON}T${hm}`); const r = await w.checkin(1, 'mA1');
    assert.equal(r.j.early ? 'early' : r.j.status || r.j.code, expected, hm);
  }
});

test('일찍 온 분은 접수만 해 두면 화면을 닫아도 시간이 되었을 때 저절로 출석된다', async () => {
  const w = world(); kst(MON + 'T09:10');
  const r = await w.checkin(1, 'mA1'); assert.deepEqual([r.status, r.j.early, r.j.registered], [200, true, true]);
  assert.equal(new Date(r.j.opensAt).toISOString(), '2026-12-07T00:30:00.000Z'); // 한국 시간 09:30
  let g = (await w.day(MON)).lectures[0].groups[0]; assert.deepEqual([g.P, g.early], [0, ['김영자']]); // 아직 출석은 아님
  kst(MON + 'T09:31'); g = (await w.day(MON)).lectures[0].groups[0]; assert.deepEqual([g.P, g.early], [1, []]);
  kst('2026-12-08T09:00'); const row = (await w.csv())[0]; assert.deepEqual([row.이름, row.상태, row['출석 시각'], row['입력 방식']], ['김영자', '출석', '09:10', '본인']);
});

test('접수한 뒤 다음 날까지 아무도 접속하지 않아도 출석으로 남는다', async () => {
  const w = world(); kst(MON + 'T09:10'); await w.checkin(1, 'mA1'); kst('2026-12-09T09:00'); assert.equal((await w.member('mA1')).P, 1);
});

test('접수한 분이 링크를 다시 열면 접수된 상태로 나오고, 시간이 지나면 출석으로 나온다', async () => {
  const w = world(); kst(MON + 'T09:10'); await w.checkin(1, 'mA1');
  assert.equal((await w.open(1)).j.me.early, true); assert.equal((await w.call('POST', '/api/s/link-1/checkin', {}, { dev: phone(1) })).j.early, true); // 위치를 다시 묻지 않음
  kst(MON + 'T10:25'); const me = (await w.open(1)).j.me; assert.deepEqual([me.early, me.status, me.time], [false, 'P', '09:10']);
});

test('너무 일찍 누르면 언제부터 되는지 알려 주고 휴대폰을 등록하지 않는다', async () => {
  const w = world(); kst(MON + 'T08:10'); const r = await w.checkin(1, 'mA1');
  assert.deepEqual([r.status, r.j.code], [403, 'soon']); assert.match(r.j.error, /오전 8시 30분/); assert.deepEqual(w.db.bindings, {});
  assert.equal((await w.open(1)).j.phase, 'before');
});

test('접수한 뒤 휴강이 되면 출석도 결석도 생기지 않는다', async () => {
  const w = world(); kst(MON + 'T09:10'); await w.checkin(1, 'mA1'); await w.run('L1', MON, false); kst('2026-12-08T09:00'); assert.equal((await w.stats()).heldCount, 0);
});

test('접수한 뒤 강의가 오후로 미뤄지면 오후에 다시 눌러야 한다', async () => {
  const w = world(); kst(MON + 'T09:10'); await w.checkin(1, 'mA1'); await w.save({ lectures: { set: [{ id: 'L1', start: '14:00', end: '15:00' }] } });
  kst(MON + 'T13:40'); assert.equal((await w.day(MON)).lectures[0].groups[0].P, 0); assert.equal((await w.checkin(1)).j.status, 'P');
});

test('접수한 분을 담당자가 먼저 결석으로 바꾸면 담당자 기록이 남는다', async () => {
  const w = world(); kst(MON + 'T09:10'); await w.checkin(1, 'mA1'); await w.admin('PUT', 'manual', { date: MON, lectureId: 'L1', marks: { mA1: 'A' } });
  kst(MON + 'T09:40'); assert.equal((await w.day(MON)).lectures[0].groups[0].P, 0);
});

test('교육장 밖에서는 일찍 접수할 수 없다', async () => {
  const w = world(); kst(MON + 'T09:10'); const r = await w.checkin(1, 'mA1', { body: FAR });
  assert.equal(r.j.early, undefined); assert.equal(r.j.code, 'far'); assert.deepEqual(w.db.bindings, {});
});

test('이미 출석한 휴대폰은 위치 없이도 출석 상태를 보여 준다', async () => {
  const w = world(); kst(MON + 'T10:15'); await w.checkin(1, 'mA1');
  assert.equal((await w.open(1)).j.me.status, 'L');
  const again = await w.call('POST', '/api/s/link-1/checkin', {}, { dev: phone(1) }); assert.deepEqual([again.j.already, again.j.status], [true, 'L']);
});

test('위치 오차가 크면 이유를 구분해 알려 주고 등록하지 않는다', async () => {
  const w = world(); kst(MON + 'T09:50');
  assert.equal((await w.checkin(1, 'mA1', { body: { ...HERE, accuracy: 900 } })).j.code, 'acc');
  assert.equal((await w.checkin(1, 'mA1', { body: FAR })).j.code, 'far');
  assert.deepEqual(w.db.bindings, {});
});

test('담당자가 결석으로 처리한 분에게 출석되었다고 하지 않는다', async () => {
  const w = world(); kst(MON + 'T09:50'); await w.admin('PUT', 'manual', { date: MON, lectureId: 'L1', marks: { mA1: 'A' } });
  const r = await w.checkin(1, 'mA1'); assert.equal(r.status, 403); assert.match(r.j.error, /결석/);
});

test('이름이 같은 분은 전화번호로 구분해 출석된다', async () => {
  const w = world({ groups: { A: ['김영자 1234', '김영자 5678'] } }); kst(MON + 'T09:50');
  assert.equal((await w.open(1)).j.groups[0].members.length, 1);                                   // 이름은 한 번만 보임
  await w.checkin(1, 'mA1', { body: { phone4: '5678' } });
  const g = (await w.day(MON)).lectures[0].groups[0]; assert.deepEqual(g.waiting, ['김영자(1234)']); // 5678 님이 출석됨
});

test('대상 단체가 아닌 분은 저절로 출석되지 않고, 본인이 확인하면 출석된다', async () => {
  const w = world({ groups: { A: ['김영자 1234'], B: ['최말순 7777'] }, lectures: [{}, { targets: ['gB'], start: '10:00' }] });
  kst(MON + 'T09:50'); await w.checkin(1, 'mA1');
  assert.equal((await w.open(1, { lec: 2 })).j.me.target, false);
  assert.equal((await w.checkin(1, null, { lec: 2 })).j.code, 'target');
  assert.equal((await w.checkin(1, null, { lec: 2, body: { anyway: true } })).j.status, 'P');
});

test('위치가 안 잡히는 분의 확인 요청을 담당자가 승인하면 출석되고 휴대폰도 등록된다', async () => {
  const w = world(); kst(MON + 'T09:50');
  const r = await help(w, 1, 'mA1', { ...HERE, accuracy: 900 }); assert.equal(r.status, 200);
  const [q] = await asked(w); assert.deepEqual([q.name, q.lecture, q.why, q.acc, q.suggest], ['김영자', '판소리', 'acc', 900, 'P']);
  assert.equal((await w.call('GET', '/api/s/link-1/help/' + r.j.id)).j.state, 'wait');
  kst(MON + 'T10:20'); await w.admin('POST', 'help', { id: q.id, status: q.suggest });          // 승인이 늦어도 요청한 시각 기준
  assert.deepEqual((await w.call('GET', '/api/s/link-1/help/' + r.j.id)).j, { state: 'ok', status: 'P' });
  assert.equal((await w.open(1)).j.me.status, 'P'); assert.equal((await asked(w)).length, 0);
  kst('2026-12-08T09:00'); const row = (await w.csv()).find((x) => x.이름 === '김영자');
  assert.deepEqual([row.상태, row['출석 시각'], row['입력 방식']], ['출석', '09:50', '담당자']);
});

test('지각 시간에 한 확인 요청은 지각으로 제안된다', async () => {
  const w = world(); kst(MON + 'T10:20'); await help(w, 1, 'mA1', { why: 'denied' });
  const [q] = await asked(w); assert.deepEqual([q.suggest, q.why], ['L', 'denied']);
});

test('확인 요청을 거절하면 출석되지 않고 휴대폰도 등록되지 않는다', async () => {
  const w = world(); kst(MON + 'T09:50'); const r = await help(w, 1, 'mA1', {});
  await w.admin('POST', 'help', { id: (await asked(w))[0].id, status: null });
  assert.equal((await w.call('GET', '/api/s/link-1/help/' + r.j.id)).j.state, 'no');
  assert.equal((await w.day(MON)).lectures[0].groups[0].P, 0); assert.deepEqual(w.db.bindings, {});
});

test('확인 요청도 전화번호가 맞아야 하고 출석 시간에만 된다', async () => {
  const w = world(); kst(MON + 'T09:50');
  assert.equal((await help(w, 1, 'mA1', { phone4: '0000' })).status, 403);
  kst(MON + 'T10:40'); assert.equal((await help(w, 1, 'mA1', {})).status, 403); kst(MON + 'T08:00'); assert.equal((await help(w, 1, 'mA1', {})).status, 403);
  assert.equal((await asked(w)).length, 0);
});

test('같은 분이 확인 요청을 여러 번 눌러도 한 건이다', async () => {
  const w = world(); kst(MON + 'T09:50'); await help(w, 1, 'mA1', {}); await help(w, 1, 'mA1', {});
  assert.equal((await asked(w)).length, 1);
});

test('처리하지 못한 확인 요청은 다음 날에도 남아 있다', async () => {
  const w = world(); kst(MON + 'T09:50'); await help(w, 1, 'mA1', {});
  kst('2026-12-08T09:00'); w.core.tick(); const q = (await w.day('2026-12-08')).requests.help;
  assert.deepEqual(q.map((x) => [x.name, x.date]), [['김영자', MON]]);
});

// ── 한 휴대폰으로 여러 명 (브라우저를 바꿔 가며) ──
const scr = '412x915x2.63';
const suspects = async (w) => (await w.admin('GET', 'flags')).j.filter((f) => f.flags.some((t) => /같은 휴대폰/.test(t))).map((f) => f.name);
test('같은 인터넷·같은 화면의 휴대폰이 브라우저만 바꿔 다른 분으로 출석하면 의심 기록에 나온다', async () => {
  const w = world(); kst(MON + 'T09:50'); await w.checkin(1, 'mA1', { ua: KAKAO, ip: '1.2.3.4', body: { scr } });
  kst(MON + 'T09:52'); await w.checkin(2, 'mA2', { ua: CHROME, ip: '1.2.3.4', body: { scr } });
  assert.deepEqual(await suspects(w), ['박철수']);
});
test('교육장 와이파이에서 같은 기종을 쓰는 두 분이 카카오톡으로 출석하면 의심하지 않는다', async () => {
  const w = world(); kst(MON + 'T09:50'); await w.checkin(1, 'mA1', { ua: KAKAO, ip: '1.2.3.4', body: { scr } });
  await w.checkin(2, 'mA2', { ua: KAKAO, ip: '1.2.3.4', body: { scr } }); assert.deepEqual(await suspects(w), []);
});
test('인터넷이 다르거나 시간이 많이 떨어지면 의심하지 않는다', async () => {
  const w = world({ groups: { A: ['김영자 1234', '박철수 9999', '이순희 5555'] } }); kst(MON + 'T09:35'); await w.checkin(1, 'mA1', { ip: '1.2.3.4', body: { scr } });
  await w.checkin(2, 'mA2', { ua: CHROME, ip: '9.9.9.9', body: { scr } });
  kst(MON + 'T09:55'); await w.checkin(3, 'mA3', { ua: CHROME, ip: '1.2.3.4', body: { scr } }); assert.deepEqual(await suspects(w), []);
});
test('접속 주소나 화면 크기를 그대로 저장하지 않는다', async () => {
  const w = world(); kst(MON + 'T09:50'); await w.checkin(1, 'mA1', { ip: '203.0.113.77', body: { scr } });
  assert.equal(JSON.stringify(w.db).includes('203.0.113.77'), false); assert.equal(JSON.stringify(w.db).includes(scr), false);
});

// ── 개인 링크 ──
test('개인 링크도 일찍 열면 오늘 열리는 시각을 알려 준다', async () => {
  const w = world(); kst(MON + 'T09:10'); const p = (await w.call('GET', '/api/m/qr-A1')).j;
  assert.equal(p.now, null); assert.equal(p.next.lecture, '판소리'); assert.equal(Math.round((p.next.opensAt - p.serverNow) / 60000), 20);
});
test('개인 링크로 출석하고, 명단에서 빠지면 그 링크를 쓸 수 없다', async () => {
  const w = world(); kst(MON + 'T09:50'); assert.equal((await w.call('POST', '/api/m/qr-A1/checkin', HERE, { dev: phone(1) })).j.status, 'P');
  await w.save({ members: { del: ['mA1'] } }); assert.equal((await w.call('GET', '/api/m/qr-A1')).status, 410);
});
test('교육 장소를 정하지 않았으면 출석할 수 없다', async () => {
  const w = world({ venue: { ...VENUE, lat: null, lng: null } }); kst(MON + 'T09:50'); assert.equal((await w.checkin(1, 'mA1')).status, 403);
});
