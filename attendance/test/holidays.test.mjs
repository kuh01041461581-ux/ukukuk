// 공휴일 계산: 「관공서의 공휴일에 관한 규정」(2026.5.11 시행) 제2조·제3조
import test from 'node:test';
import assert from 'node:assert/strict';
import { holidaysOf, holidayName } from '../src/holidays.js';

// 한국천문연구원 2027년 달력 자료(국경일과 공휴일 표)에서 옮긴 날짜
const Y2027 = ['01-01', '02-06', '02-07', '02-08', '02-09', '03-01', '05-01', '05-03', '05-05', '05-13', '06-06',
  '07-17', '07-19', '08-15', '08-16', '09-14', '09-15', '09-16', '10-03', '10-04', '10-09', '10-11', '12-25', '12-27'];

test('2027년 공휴일이 정부 달력과 하루도 다르지 않다', () => {
  assert.deepEqual(Object.keys(holidaysOf(2027)).sort(), Y2027.map((d) => '2027-' + d));
});

test('대체공휴일은 어느 공휴일 때문인지 이름에 나온다', () => {
  assert.equal(holidayName('2027-05-03'), '대체공휴일(노동절)');
  assert.equal(holidayName('2027-02-09'), '대체공휴일(설날)');
});

test('평일은 공휴일이 아니다', () => {
  assert.equal(holidayName('2027-01-04'), null);
  assert.equal(holidayName('2026-12-29'), null);
});

test('추석과 개천절이 평일에 겹치면(2028년) 연휴 다음 평일이 대체공휴일이다', () => {
  assert.equal(holidayName('2028-10-05'), '대체공휴일(추석)');
  assert.equal(holidayName('2028-10-06'), null);
});

test('어린이날과 부처님오신날이 같은 월요일이면(2025년) 다음 날 하루만 대체공휴일이다', () => {
  assert.equal(holidayName('2025-05-06').startsWith('대체공휴일'), true);
  assert.equal(holidayName('2025-05-07'), null);
});

test('1월 1일과 현충일은 주말과 겹쳐도 대체공휴일이 없다', () => {
  assert.equal(holidayName('2028-01-03'), null); // 2028-01-01 토요일
  assert.equal(holidayName('2027-06-07'), null); // 2027-06-06 일요일
});

test('추석 연휴가 토요일하고만 겹치면 대체공휴일이 없다(2026년)', () => {
  assert.equal(holidayName('2026-09-26'), '추석 연휴');
  assert.equal(holidayName('2026-09-28'), null);
});

test('제헌절·노동절은 공휴일로 바뀐 2026년 5월 11일부터만 공휴일이다', () => {
  assert.equal(holidayName('2025-07-17'), null);
  assert.equal(holidayName('2026-07-17'), '제헌절');
});
