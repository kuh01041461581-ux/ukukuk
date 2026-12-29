// 공휴일 계산 — 「관공서의 공휴일에 관한 규정」(2026.5.11 시행) 제2조·제3조
// 일요일·선거일·정부가 수시로 정하는 임시공휴일은 넣지 않습니다. 그런 날은 관리자 화면의 [전체 휴강일]에 직접 추가합니다.

// 음력 명절의 양력 날짜 [설날, 부처님오신날, 추석]. 표에 없는 해는 양력 공휴일만 계산됩니다.
const LUNAR = {
  2024: ['02-10', '05-15', '09-17'], 2025: ['01-29', '05-05', '10-06'], 2026: ['02-17', '05-24', '09-25'], 2027: ['02-07', '05-13', '09-15'],
  2028: ['01-27', '05-02', '10-03'], 2029: ['02-13', '05-20', '09-22'], 2030: ['02-03', '05-09', '09-12'], 2031: ['01-23', '05-28', '10-01'],
  2032: ['02-11', '05-16', '09-19'], 2033: ['01-31', '05-06', '09-08'], 2034: ['02-19', '05-25', '09-27'], 2035: ['02-08', '05-15', '09-16'],
  2036: ['01-28', '05-03', '10-04'], 2037: ['02-15', '05-22', '09-24'], 2038: ['02-04', '05-11', '09-13'], 2039: ['01-24', '04-30', '10-02'],
  2040: ['02-12', '05-18', '09-21'],
};
// 대체공휴일이 생기는 조건: 'both' 토·일과 겹칠 때 / 'sun' 일요일과 겹칠 때 / '' 없음 (제3조제1항)
const FIXED = [
  ['01-01', '신정', ''], ['03-01', '삼일절', 'both'], ['05-01', '노동절', 'both', '2026-05-11'], ['05-05', '어린이날', 'both'], ['06-06', '현충일', ''],
  ['07-17', '제헌절', 'both', '2026-05-11'], ['08-15', '광복절', 'both'], ['10-03', '개천절', 'both'], ['10-09', '한글날', 'both'], ['12-25', '성탄절', 'both'],
];

const DAY = 86400e3;
const ms = (d) => Date.parse(d + 'T00:00:00Z');
const plus = (d, n) => new Date(ms(d) + n * DAY).toISOString().slice(0, 10);
const weekday = (d) => new Date(ms(d)).getUTCDay();

const cache = new Map();
/** 그 해의 공휴일 { 'YYYY-MM-DD': '이름' } */
export function holidaysOf(year) {
  if (cache.has(year)) return cache.get(year);
  const days = []; // { d, name, sub, by }  by: 대체공휴일 이름에 쓸 명칭
  for (const [md, name, sub, since] of FIXED) if (!since || `${year}-${md}` >= since) days.push({ d: `${year}-${md}`, name, sub, by: name });
  const lunar = LUNAR[year];
  if (lunar) {
    const [seol, buddha, chuseok] = lunar.map((md) => `${year}-${md}`);
    for (const [c, name, rest] of [[seol, '설날', '설 연휴'], [chuseok, '추석', '추석 연휴']])
      for (const n of [-1, 0, 1]) days.push({ d: plus(c, n), name: n ? rest : name, sub: 'sun', by: name });
    days.push({ d: buddha, name: '부처님오신날', sub: 'both', by: '부처님오신날' });
  }
  const out = {}, need = [];
  for (const x of days) {
    const w = weekday(x.d), other = out[x.d];
    if ((x.sub === 'both' && (w === 0 || w === 6)) || (x.sub === 'sun' && w === 0)) need.push(x);
    else if (other && w !== 0 && w !== 6) need.push(x); // 평일에 다른 공휴일과 겹침
    out[x.d] = other ? `${other}·${x.name}` : x.name;
  }
  for (const x of need.sort((a, b) => a.d.localeCompare(b.d))) { // 그 뒤 첫 번째 평일(이미 공휴일·대체공휴일이면 그 다음)
    let d = plus(x.d, 1);
    while (out[d] || weekday(d) === 0 || weekday(d) === 6) d = plus(d, 1);
    out[d] = `대체공휴일(${x.by})`;
  }
  cache.set(year, out);
  return out;
}
/** 공휴일이면 이름, 아니면 null */
export function holidayName(date) { return holidaysOf(+String(date).slice(0, 4))[date] || null; }
