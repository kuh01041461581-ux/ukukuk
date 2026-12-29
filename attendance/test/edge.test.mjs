// 자주 생기지는 않지만 틀리면 곤란한 경우들
import test from 'node:test';
import assert from 'node:assert/strict';
import { kst, world, HERE, phone, parseCsv } from './helper.mjs';

const MON = '2026-12-07';
const three = { groups: { A: ['김영자 1234', '박철수 9999', '이순희 5555'] } };
const sess = (w, open, lectureId = 'L1') => w.admin('POST', 'session', { date: MON, lectureId, open });

test('한 휴대폰에서 두 분 이름으로 동시에 눌러도 한 분만 등록·출석된다', async () => {
  const w = world(); kst(MON + 'T09:50');
  const r = await Promise.all([w.checkin(1, 'mA1', { body: { scr: '1x1' } }), w.checkin(1, 'mA2', { body: { scr: '1x1' } })]);
  assert.deepEqual(r.map((x) => x.status).sort(), [200, 403]); assert.equal((await w.day(MON)).lectures[0].groups[0].P, 1);
});

test('강의 당일 시작 전에 시간을 바꾸면 이미 보낸 링크도 바뀐 시간을 따른다', async () => {
  const w = world(); kst(MON + 'T08:00'); await w.open(1);
  await w.save({ lectures: { set: [{ id: 'L1', start: '14:00', end: '15:00' }] } });
  kst(MON + 'T09:50'); assert.equal((await w.checkin(1, 'mA1')).j.code, 'soon');
  kst(MON + 'T13:50'); assert.equal((await w.checkin(1, 'mA1')).j.status, 'P');
});

test('끝난 교육의 시간을 그날 오후에 바꿔도 오전 기록의 시간은 그대로다', async () => {
  const w = world(); kst(MON + 'T09:50'); await w.checkin(1, 'mA1'); kst(MON + 'T11:00');
  await w.save({ lectures: { set: [{ id: 'L1', start: '14:00', end: '15:00' }] } });
  const l = (await w.day(MON)).lectures[0]; assert.deepEqual([l.start, l.phase], ['10:00', 'closed']);
  kst(MON + 'T13:50'); assert.equal((await w.checkin(2, 'mA2')).status, 403);
});

test('강의 당일 요일을 옮기면 오늘 현황에서 빠지고 결석도 생기지 않는다', async () => {
  const w = world(); kst(MON + 'T08:00'); await w.open(1); await w.save({ lectures: { set: [{ id: 'L1', weekday: 3 }] } });
  assert.equal((await w.day(MON)).lectures.length, 0); kst('2026-12-08T09:00'); assert.equal((await w.stats()).heldCount, 0);
});

test('담당자가 출석을 마감하면 안 오신 분이 결석이 되고, 다시 열면 출석할 수 있다', async () => {
  const w = world(); kst(MON + 'T09:40'); await w.checkin(1, 'mA1'); await sess(w, false);
  assert.equal((await w.day(MON)).lectures[0].groups[0].A, 1); assert.equal((await w.checkin(2, 'mA2')).status, 403);
  await sess(w, true); assert.equal((await w.checkin(2, 'mA2')).j.status, 'P');
});

test('예전에 보낸 날짜별 링크도 그날에는 쓸 수 있고, 지난 날짜 링크는 끝났다고 알려 준다', async () => {
  const w = world({ sessions: { 'old-link': { date: MON, lectureId: 'L1', code: '1111', open: true } } }); kst(MON + 'T09:50');
  const get = () => w.call('GET', '/api/s/old-link', undefined, { dev: phone(1) }); assert.equal((await get()).j.phase, 'open');
  kst('2026-12-08T09:50'); assert.equal((await get()).j.phase, 'closed');
});

test('개인 링크는 대상이 아닌 강의에 저절로 출석되지 않는다', async () => {
  const w = world({ groups: { A: ['김영자 1234'], B: ['최말순 7777'] }, lectures: [{ targets: ['gB'] }] }); kst(MON + 'T09:50');
  assert.equal((await w.call('GET', '/api/m/qr-A1')).j.now, null);
  assert.equal((await w.call('POST', '/api/m/qr-A1/checkin', HERE, { dev: phone(1) })).status, 403); assert.deepEqual(w.db.records, {});
});

test('개인 링크는 연달아 있는 두 강의 중 아직 출석하지 않은 강의에 출석된다', async () => {
  const w = world({ lectures: [{ end: '10:50' }, { name: '민요', start: '10:20', end: '11:30' }] }); kst(MON + 'T10:00');
  const go = async () => (await w.call('POST', '/api/m/qr-A1/checkin', HERE, { dev: phone(1) })).j.lecture;
  assert.deepEqual([await go(), await go()], ['판소리', '민요']);
});

test('휴대폰을 바꾼 분은 담당자가 승인하면 새 휴대폰으로만 출석된다', async () => {
  const w = world(); kst(MON + 'T09:40'); await w.checkin(1, 'mA1'); kst('2026-12-14T09:40');
  assert.equal((await w.checkin(2, 'mA1')).j.canRequest, true);
  await w.call('POST', '/api/s/link-1/device-request', { memberId: 'mA1', phone4: '1234' }, { dev: phone(2) });
  assert.deepEqual((await w.open(2)).j.pending, { kind: 'device', id: null, name: '김영자' });
  const [q] = (await w.day('2026-12-14')).requests.device; assert.equal(q.name, '김영자');
  await w.admin('POST', 'device-requests', { id: q.id, approve: true });
  assert.equal((await w.checkin(2)).j.status, 'P'); assert.equal((await w.open(1)).j.me, null);
});

test('확인 요청을 보내고 화면을 닫았다가 다시 열어도 기다리는 중이라고 나온다', async () => {
  const w = world(); kst(MON + 'T09:50'); const r = await w.call('POST', '/api/s/link-1/help', { memberId: 'mA1', phone4: '1234' }, { dev: phone(1) });
  assert.deepEqual((await w.open(1)).j.pending, { kind: 'help', id: r.j.id, name: '김영자' });
});

test('전화번호를 10번 틀리면 잠시 막고, 10분이 지나면 다시 된다', async () => {
  const w = world(); kst(MON + 'T09:35'); for (let i = 0; i < 10; i++) await w.checkin(1, 'mA1', { body: { phone4: '0000' } });
  assert.equal((await w.checkin(1, 'mA1')).status, 429); kst(MON + 'T09:46'); assert.equal((await w.checkin(1, 'mA1')).status, 200);
});

test('관리자 비밀번호가 틀리면 어떤 관리 기능도 쓸 수 없다', async () => {
  const w = world(); const before = JSON.stringify(w.db.lectures);
  for (const [m, p] of [['GET', 'config'], ['GET', 'overview'], ['GET', 'export'], ['GET', 'backup'], ['POST', 'save'], ['POST', 'day'], ['POST', 'help'], ['POST', 'restore'], ['PUT', 'manual']])
    assert.equal((await w.call(m, '/api/admin/' + p, m === 'GET' ? undefined : { lectures: { del: ['L1'] }, lectureId: 'L1', date: MON }, { ip: '9.9.9.' + p.length })).status, 401, p);
  assert.equal(JSON.stringify(w.db.lectures), before);
});

test('출석을 받지 않은 지난 날짜도 담당자가 직접 넣을 수 있다', async () => {
  const w = world(three); kst('2026-12-15T09:00');
  assert.deepEqual((await w.admin('GET', 'manual?date=' + MON)).j.lectures.map((l) => l.name), ['판소리']); assert.equal((await w.stats()).heldCount, 0);
  await w.admin('PUT', 'manual', { date: MON, lectureId: 'L1', marks: { mA1: 'P', mA2: 'L' } });
  const g = (await w.stats()).groups[0]; assert.deepEqual([g.P, g.L, g.A], [1, 1, 1]);
});

test('담당자가 넣은 출석을 지우면 원래대로 결석이 된다', async () => {
  const w = world(three); kst(MON + 'T08:00'); w.core.tick(); kst('2026-12-08T09:00');
  await w.admin('PUT', 'manual', { date: MON, lectureId: 'L1', marks: { mA1: 'P' } }); await w.admin('PUT', 'manual', { date: MON, lectureId: 'L1', marks: { mA1: null } });
  const g = (await w.stats()).groups[0]; assert.deepEqual([g.P, g.A], [0, 3]);
});

test('지각을 출석으로 고쳐도 실제로 오신 시각은 남는다', async () => {
  const w = world(); kst(MON + 'T10:20'); await w.checkin(1, 'mA1'); kst('2026-12-08T09:00');
  await w.admin('PUT', 'manual', { date: MON, lectureId: 'L1', marks: { mA1: 'P' }, notes: { mA1: '사전 연락' } });
  const r = (await w.csv())[0]; assert.deepEqual([r.상태, r['출석 시각'], r['입력 방식'], r.사유], ['출석', '10:20', '담당자', '사전 연락']);
});

test('이름이나 사유가 = 로 시작해도 엑셀에서 수식으로 실행되지 않는다', async () => {
  const w = world({ groups: { A: ['=1+1 1234'] } }); kst(MON + 'T09:50'); await w.checkin(1, 'mA1');
  assert.equal(parseCsv((await w.admin('GET', 'export')).j)[0].이름, "'=1+1");
});

test('단체를 완전히 지우면 그 단체 구성원의 이름과 기록도 남지 않는다', async () => {
  const w = world({ groups: { A: ['김영자 1234'], B: ['최말순 7777'] } }); kst(MON + 'T09:50'); await w.checkin(1, 'mA1'); await w.checkin(2, 'mB1');
  await w.save({ groups: { del: ['gA'] } }); await w.save({ groups: { purge: ['gA'] } });
  const all = JSON.stringify(w.db); assert.deepEqual(['김영자', 'A보존회', 'mA1'].filter((x) => all.includes(x)), []); assert.equal((await w.member('mB1')).P, 1);
});

test('강의를 완전히 지우면 그 강의의 출석 기록도 사라진다', async () => {
  const w = world({ lectures: [{}, { name: '민요', start: '14:00', end: '15:00' }] }); kst(MON + 'T09:50'); await w.checkin(1, 'mA1'); kst(MON + 'T13:50'); await w.checkin(1, null, { lec: 2 });
  kst('2026-12-08T09:00'); await w.save({ lectures: { del: ['L1'] } }); await w.save({ lectures: { purge: ['L1'] } });
  assert.deepEqual((await w.csv()).map((r) => r.강의), ['민요', '민요']);
});

test('쓰는 중인 강의나 구성원은 바로 완전히 지울 수 없다', async () => {
  const w = world(); await w.save({ members: { purge: ['mA1'] }, lectures: { purge: ['L1'] }, groups: { purge: ['gA'] } });
  const c = await w.config(); assert.deepEqual([c.groups[0].members.length, c.lectures.length], [2, 1]);
});

test('새 버전 백업 파일로 복원하면 휴강일과 보관한 명단까지 돌아온다', async () => {
  const w = world(); kst(MON + 'T09:50'); await w.checkin(1, 'mA1'); await w.save({ members: { del: ['mA1'] }, closed: { set: [{ date: '2026-12-14', name: '행사' }] } });
  const file = (await w.admin('GET', 'backup')).j; const w2 = world({ groups: {}, lectures: [] }); await w2.admin('POST', 'restore', { data: file });
  const c = await w2.config(); assert.deepEqual(c.closed, [{ date: '2026-12-14', name: '행사' }]); assert.deepEqual(c.gone.members.map((m) => m.name), ['김영자']);
  kst('2026-12-08T09:00'); assert.equal((await w2.member('mA1')).P, 1);
});

test('없는 날짜를 보내면 알려 주고 저장하지 않는다', async () => {
  const w = world(); assert.equal((await w.admin('PUT', 'manual', { date: '2026-13-45', lectureId: 'L1', marks: { mA1: 'P' } })).status, 400);
  assert.equal((await w.trySave({ closed: { set: [{ date: '2026-02-30', name: 'x' }] } })).status, 400); assert.equal((await w.trySave({ lectures: { set: [{ id: 'L1', startDate: '2026-99-01' }] } })).status, 400);
  assert.deepEqual([w.db.records, w.db.closed], [{}, {}]);
});

test('출석을 받는 중이고 아직 한 분도 없으면 교육 횟수에 넣지 않는다', async () => {
  const w = world(); kst(MON + 'T09:40'); w.core.tick(); assert.equal((await w.stats()).heldCount, 0);
  kst(MON + 'T10:31'); assert.equal((await w.stats()).heldCount, 1);
});

test('아무도 오지 않은 지난 교육은 강의 요일을 옮겨도 그날 결석으로 남는다', async () => {
  const w = world(); kst(MON + 'T08:00'); w.core.tick(); kst('2026-12-08T09:00'); await w.save({ lectures: { set: [{ id: 'L1', weekday: 3 }] } });
  assert.deepEqual((await w.csv()).map((r) => [r.날짜, r.상태]), [[MON, '결석'], [MON, '결석']]);
});

test('이미 등록된 휴대폰이라도 담당자가 결석으로 처리했으면 출석되었다고 하지 않는다', async () => {
  const w = world(); kst(MON + 'T09:40'); await w.checkin(1, 'mA1'); kst('2026-12-14T09:40'); await w.admin('PUT', 'manual', { date: '2026-12-14', lectureId: 'L1', marks: { mA1: 'A' } });
  assert.equal((await w.open(1)).j.me.done, false); assert.equal((await w.checkin(1)).j.code, 'absent');
});

test('담당자가 미리 출석으로 넣어 둔 분이 일찍 오면 기다리지 않고 바로 출석으로 나온다', async () => {
  const w = world(); kst(MON + 'T09:00'); await w.admin('PUT', 'manual', { date: MON, lectureId: 'L1', marks: { mA1: 'P' } });
  const r = await w.checkin(1, 'mA1'); assert.deepEqual([r.status, r.j.already, r.j.registered], [200, true, true]);
});

test('완전히 지운 분은 다른 분의 의심 기록에도 남지 않는다', async () => {
  const w = world(); kst(MON + 'T09:50'); const o = (ua) => ({ ua, body: { scr: '412x915' } }); await w.checkin(1, 'mA1', o('KAKAOTALK')); await w.checkin(2, 'mA2', o('Chrome'));
  assert.match((await w.admin('GET', 'flags')).j[0].flags[0], /김영자/);
  await w.save({ members: { del: ['mA1'] } }); await w.save({ members: { purge: ['mA1'] } }); assert.equal(JSON.stringify(w.db).includes('mA1'), false);
});
