// 사용 안내서에 넣을 화면 사진: 가상의 명단으로 실제 프로그램을 돌려 찍고, 빨간 상자와 번호를 그려 넣습니다.
// 날짜를 고정해 두어 언제 돌려도 같은 화면이 나옵니다. (tools/guides.mjs 가 불러 씁니다. Playwright 필요)
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { fork } from 'node:child_process';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { kst, world, HERE, phone } from '../test/helper.mjs';

export const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
const { chromium } = createRequire(import.meta.url)('playwright');
const TODAY = '2027-02-22';                                              // 월요일. 다음 주 월요일이 삼일절
const TEAMS = {                                                          // 모두 지어낸 이름
  A: ['판소리보존회', '김영자 1000', '이순희 2040', '박정남 3185', '최말순 4417'], B: ['탈춤보존회', '정복동 1111', '한옥분 2236', '오금순 5521', '윤두식 6608'],
  C: ['전통목공회', '강봉수 7012', '조말례 3347', '서판석 9054', '임정자 1826'], D: ['한지공예회', '문옥례 4470', '배갑순 5563', '신만복 8821', '유정애 2095'],
  E: ['자수공방', '권순이 6134', '황금자 7741', '안병철 3308', '송미자 9912'], F: ['옹기공방', '홍길순 1205', '노연옥 8437', '장팔복 5096', '고순덕'],
};
const LECTURES = [
  { name: '판소리 기초', weekday: 1, start: '10:00', end: '11:30', targets: ['gA', 'gB'] }, { name: '전통 목공 실습', weekday: 1, start: '14:00', end: '16:00', targets: ['gC', 'gD'] },
  { name: '자수 입문', weekday: 3, start: '10:00', end: '11:30', targets: ['gE'] }, { name: '옹기 빚기', weekday: 5, start: '14:00', end: '16:00', targets: ['gF'] },
  { name: '장구 장단', weekday: 1, start: '08:30', end: '09:40', targets: ['gE', 'gF'] },
];
const addDays = (d, n) => new Date(Date.parse(d) + n * 864e5).toISOString().slice(0, 10);

/** 지난 7주 기록: 대부분 출석, 몇 분은 자주 빠짐 */
function pastRecords() {
  const out = {}, often = new Set(['mB3', 'mD4', 'mF2']); let k = 7;
  for (let d = '2027-01-04'; d < TODAY; d = addDays(d, 1)) LECTURES.forEach((l, i) => {
    if (new Date(d).getUTCDay() !== l.weekday || d === '2027-02-08') return; // 2/8 은 설 연휴
    for (const g of l.targets) for (let n = 1; n <= 4; n++) {
      const id = `m${g[1]}${n}`; k = (k * 73 + 41) % 997; const x = k % 100, s = x < (often.has(id) ? 45 : 86) ? 'P' : x < (often.has(id) ? 55 : 94) ? 'L' : 'A';
      const r = (((out[d] ||= {})['L' + (i + 1)] ||= {})[g] ||= { marks: {}, meta: {} }); r.marks[id] = s;
      r.meta[id] = s === 'A' ? { at: d + 'T08:00:00.000Z', via: 'admin' } : { at: `${d}T00:5${n}:00.000Z`, device: phone(900 + 'ABCDEF'.indexOf(g[1]) * 4 + n), dist: 20, acc: 15, self: true };
    }
  });
  const f = out['2027-02-15'].L1.gB; Object.assign(f.marks, { mB1: 'P', mB3: 'P' }); f.meta.mB3 = { at: '2027-02-15T00:55:00.000Z', device: phone(77), dist: 31, acc: 18, self: true, twin: { id: 'mB1', min: 1 } }; // 의심 기록의 보기
  return out;
}
function makeWorld(o = {}) {
  const w = world({ groups: Object.fromEntries(Object.entries(TEAMS).map(([k, v]) => [k, v.slice(1)])), lectures: LECTURES, venue: { name: '전통문화회관', lat: HERE.lat, lng: HERE.lng, radius: 150 }, ...o });
  for (const g of w.db.groups) g.name = TEAMS[g.id[1]][0]; return w;
}

// ── 작은 서버와 브라우저 ──
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css', '.woff2': 'font/woff2', '.png': 'image/png', '.svg': 'image/svg+xml', '.webmanifest': 'application/manifest+json' };
const PAGES = [['/c/', 'checkin.html'], ['/m/', 'member.html'], ['/admin', 'admin.html']];
async function site(w) {
  const srv = http.createServer(async (req, res) => {
    const url = new URL(req.url, 'http://localhost'), body = []; for await (const c of req) body.push(c);
    const r = await w.core.handle(new Request(url, { method: req.method, headers: new Headers(req.headers), body: ['GET', 'HEAD'].includes(req.method) ? undefined : Buffer.concat(body) }));
    if (r) { res.writeHead(r.status, Object.fromEntries(r.headers)); return res.end(Buffer.from(await r.arrayBuffer())); }
    const hit = PAGES.find(([p]) => url.pathname.startsWith(p) && !path.extname(url.pathname)), f = path.join(ROOT, 'public', hit ? hit[1] : url.pathname);
    if (!fs.existsSync(f)) { res.writeHead(404); return res.end(); }
    res.writeHead(200, { 'content-type': MIME[path.extname(f)] || 'application/octet-stream' }); fs.createReadStream(f).pipe(res);
  });
  await new Promise((r) => srv.listen(0, r)); return { url: 'http://localhost:' + srv.address().port, close: () => srv.close() };
}
// 지도 자리에는 길 모양만 있는 예시 그림을 넣음
const TILE = '<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256"><rect width="256" height="256" fill="#eceef0"/><g fill="#e0e3e6"><rect x="22" y="24" width="82" height="58" rx="3"/><rect x="22" y="100" width="44" height="50" rx="3"/><rect x="78" y="100" width="26" height="50" rx="3"/><rect x="146" y="24" width="86" height="40" rx="3"/><rect x="146" y="78" width="38" height="72" rx="3"/><rect x="196" y="78" width="36" height="72" rx="3"/><rect x="22" y="190" width="82" height="44" rx="3"/><rect x="146" y="190" width="86" height="44" rx="3"/></g><g stroke="#fff" fill="none"><path d="M125 0V256M0 170H256" stroke-width="18"/><path d="M0 12H256M12 0V256" stroke-width="7"/></g></svg>';
const PLACES = [{ display_name: '전통문화회관, 110, 세종대로, 중구, 서울특별시, 04524, 대한민국', name: '전통문화회관', lat: '37.5665', lon: '126.978', type: 'arts_centre', class: 'amenity' }, { display_name: '시민교육관, 112, 세종대로, 중구, 서울특별시, 04524, 대한민국', name: '시민교육관', lat: '37.5672', lon: '126.9786', type: 'community_centre', class: 'amenity' }];
const KAKAO = 'Mozilla/5.0 (Linux; Android 14; SM-A155N; wv) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/130.0.0.0 Mobile Safari/537.36 KAKAOTALK/25.1.0 (INAPP)';
const IPHONE = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 KAKAOTALK 25.1.0';

async function part(out, which) {
  const br = await chromium.launch({ args: ['--lang=ko-KR'], env: { ...process.env, LANGUAGE: 'ko', LANG: 'ko_KR.UTF-8' } });
  /** 새 창 열기. 화면의 시계도 서버와 같은 시각으로 맞춤. from: 이 화면을 쓰던 휴대폰(등록 정보)을 이어받고 그 창은 닫음 */
  async function open(url, when, { w = 1000, h = 760, mobile = false, from, share, raw, ...o } = {}) {
    const storageState = from && await from.context().storageState(); if (from) await from.context().close();
    const c = await br.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: 2, isMobile: mobile, hasTouch: mobile, locale: 'ko-KR', timezoneId: 'Asia/Seoul', geolocation: { latitude: HERE.lat, longitude: HERE.lng, accuracy: 15 }, permissions: ['geolocation'], ...(storageState ? { storageState } : {}), ...o });
    c.setDefaultTimeout(15000);
    if (!raw) { // raw: 요청을 가로채지 않음. 가로채면 새 창(출석부)의 글꼴이 불려 오지 않음
      await c.route(/dapi\.kakao|daumcdn/, (r) => r.abort());
      await c.route(/tile\.openstreetmap/, (r) => r.fulfill({ contentType: 'image/svg+xml', body: TILE }));
      await c.route(/nominatim/, (r) => r.fulfill({ contentType: 'application/json', headers: { 'access-control-allow-origin': '*' }, body: JSON.stringify(PLACES) }));
      await c.route(/api\/admin\/backups/, (r) => r.fulfill({ contentType: 'application/json', body: JSON.stringify([1, 2, 3, 4, 5].map((n) => addDays(TODAY, 1 - n))) }));
    }
    await c.addInitScript(() => Object.defineProperty(navigator, 'clipboard', { value: { writeText: async (t) => { window.copied = t; } } })); // 복사한 글을 읽어 보기 위함
    if (share) await c.addInitScript(() => { navigator.share = async () => {}; }); // 휴대폰의 공유 창이 있는 것처럼
    kst(when); const p = await c.newPage(); p.on('dialog', (d) => d.accept()); await p.clock.install({ time: Date.parse(when + ':00+09:00') }); await p.goto(url); return p;
  }
  /**
   * 한 장 찍기. marks: 번호 붙일 곳을 순서대로 1, 2, 3 (여러 곳을 묶으려면 배열). 번호 자리를 바꾸려면 put(곳, 자리)
   *   자리: l 왼쪽 바깥 · t 위쪽 가운데 · r 오른쪽 바깥 · c 왼쪽 위 모서리
   * area: 이 부분만 잘라 냄(여러 개면 모두 들어가게). 없으면 보이는 화면 그대로
   */
  async function shot(p, name, marks = [], { area, pad = 9, gap = 5, pos = area ? 'l' : 'c' } = {}) {
    await p.evaluate(() => document.activeElement && document.activeElement.blur()); await p.waitForTimeout(350);
    const many = (x) => (Array.isArray(x) ? x : [x]), boxes = [];
    const rect = async (locs) => { // 문서 기준 위치
      const rs = []; for (const l of many(locs)) { const h = await l.first().elementHandle({ timeout: 4000 }).catch(() => null); if (!h) throw new Error(`${name}: 찍을 곳을 찾지 못함 ${l}`); rs.push(await h.evaluate((e) => { const r = e.getBoundingClientRect(); return [r.left + scrollX, r.top + scrollY, r.right + scrollX, r.bottom + scrollY]; })); }
      return [Math.min(...rs.map((r) => r[0])), Math.min(...rs.map((r) => r[1])), Math.max(...rs.map((r) => r[2])), Math.max(...rs.map((r) => r[3]))];
    };
    for (const m of marks) boxes.push([await rect(m.put ? m.at : m), m.put || pos]);
    const a = area && await rect(area), left = boxes.some(([, k]) => k === 'l') ? 46 : pad; if (a) await p.addStyleTag({ content: '#nav{visibility:hidden}' }).then((t) => t.evaluate((e) => { e.className = '__mark'; })); // 잘라 낼 때는 왼쪽 메뉴를 감춤
    await p.evaluate(([bs, gap, inView]) => bs.forEach(([[x0, y0, x1, y1], k], i) => { // 화면 밖으로 나가는 상자는 화면 안으로
      const s = inView ? 34 : 30, d = document.createElement('div'), b = document.createElement('div'), max = inView ? [scrollX + 3, scrollY + 3, scrollX + innerWidth - 3, scrollY + innerHeight - 3] : [0, 0, 1e5, 1e5];
      const L = Math.max(max[0], x0 - gap), T = Math.max(max[1], y0 - gap), R = Math.min(max[2], x1 + gap), B = Math.min(max[3], y1 + gap);
      const at = { l: [L - s - 4, Math.min(T, (T + B - s) / 2 > T + 12 ? T : (T + B - s) / 2)], t: [(L + R - s) / 2, T - s * 0.8], r: [R + 4, (T + B - s) / 2], c: [Math.max(1, L - s * 0.4), Math.max(1, T - s * 0.45)] }[k];
      d.className = b.className = '__mark'; b.textContent = i + 1;
      d.style.cssText = `position:absolute;left:${L}px;top:${T}px;width:${R - L}px;height:${B - T}px;border:3.5px solid #e01b1b;border-radius:11px;box-sizing:border-box;z-index:99998;pointer-events:none`;
      b.style.cssText = `position:absolute;left:${at[0]}px;top:${at[1]}px;width:${s}px;height:${s}px;border-radius:50%;background:#e01b1b;color:#fff;font:700 ${Math.round(s * 0.56)}px/${s}px "Pretendard Variable",sans-serif;text-align:center;z-index:99999;box-shadow:0 0 0 2px #fff`;
      document.documentElement.append(d, b);
    }), [boxes, gap, !a]);
    const file = path.join(out, name + '.png');
    if (a) { const [x0, y0, x1, y1] = a, x = Math.max(0, x0 - left), y = Math.max(0, y0 - pad); await p.screenshot({ path: file, fullPage: true, clip: { x, y, width: x1 + pad - x, height: y1 + pad - y } }); } else await p.screenshot({ path: file });
    await p.evaluate(() => document.querySelectorAll('.__mark').forEach((e) => e.remove()));
  }
  const put = (at, put) => ({ at, put });
  /** 아래에 붙어 다니는 저장 막대가 찍을 부분을 가리지 않도록 화면 높이를 맞춤 */
  async function fit(p, top, bottom, room) {
    const a = await top.boundingBox(), b = await bottom.boundingBox(); await p.setViewportSize({ width: 1000, height: Math.ceil(b.y + b.height - a.y + room) });
    await top.evaluate((e) => scrollTo(0, e.getBoundingClientRect().top + scrollY - 20)); await p.waitForTimeout(400);
  }

  const login = async (s, when, tab, o) => { const p = await open(s.url + '/admin', when, o); await p.locator('#pw').fill('pw'); await p.locator('#go').click(); await p.locator('nav').waitFor(); if (tab) await p.locator(`nav [data-tab=${tab}]`).click(); await p.waitForTimeout(400); return p; };
  // ═══ 출석자 화면 ═══
  const member = async () => {
    const w = makeWorld(), s = await site(w), at = (when, h, from, o) => open(s.url + '/c/link-1', when, { w: 390, h, mobile: true, userAgent: KAKAO, from, ...o });
    const names = async (p) => { await p.getByText('판소리보존회').tap(); await p.getByText('김영자', { exact: true }).tap(); await p.locator('#ph').fill('1000'); }, go = async (p) => { await p.locator('#go').tap(); await p.locator('.done-card').waitFor(); };
    return { s, at, names, go };
  };
  /** 관리자 화면의 보기 상황: 지난 7주 기록이 있고, 오늘 10:20 현재 두 강의의 출석이 들어온 상태 */
  const busy = async () => {
    const w = makeWorld({ records: pastRecords() }), s = await site(w), at = TODAY + 'T10:20', yes = (n, who, lec, o) => w.checkin(n, who, { lec, ip: '10.0.0.' + n, ...o });
    kst(TODAY + 'T08:22'); for (const [n, m] of [[21, 'mE1'], [22, 'mE2'], [23, 'mE4'], [24, 'mF1']]) await yes(n, m, 5); kst(TODAY + 'T08:44'); await yes(25, 'mF3', 5);
    kst(TODAY + 'T09:52'); for (const [n, m] of [[1, 'mA1'], [2, 'mA2'], [4, 'mA4'], [5, 'mB1'], [6, 'mB2']]) await yes(n, m, 1); kst(TODAY + 'T10:14'); await yes(3, 'mA3', 1);
    kst(TODAY + 'T10:16'); await w.call('POST', '/api/s/link-1/help', { memberId: 'mB4', phone4: '6608', why: 'acc', ...HERE, accuracy: 900 }, { dev: phone(8) });
    w.db.bindings.mB3 = phone(7); await w.call('POST', '/api/s/link-1/device-request', { memberId: 'mB3', phone4: '5521' }, { dev: phone(70) });
    return { s, at };
  };
  const PARTS = {
    async attendee() {
      const { s, at, names, go } = await member();
      let p = await at(TODAY + 'T09:52', 640); await p.locator('[data-gid]').first().waitFor(); await shot(p, 'a-group', [p.locator('#s1')]);
      await p.setViewportSize({ width: 390, height: 1000 }); await names(p); await p.evaluate(() => scrollTo(0, 0)); await shot(p, 'a-phone', [p.locator('#s2'), p.locator('#s3'), p.locator('#go')]); await p.setViewportSize({ width: 390, height: 860 });
      await go(p); await shot(p, 'a-done', [p.locator('.done-card')]);
      p = await at('2027-03-01T09:50', 460, p); await p.locator('.say').waitFor(); await shot(p, 'a-off', [p.locator('.say')]);
      p = await at('2027-03-08T09:50', 700, p); await p.locator('.done-card').waitFor(); await shot(p, 'a-auto', [p.locator('.done-card')]);
      p = await at('2027-03-15T09:05', 740, p); await p.locator('.done-card').waitFor(); await shot(p, 'a-early', [p.locator('.done-card .st')]); await p.context().close();
      p = await at('2027-04-05T09:50', 860); await names(p); await p.locator('#go').tap(); await p.locator('[data-act="0"]').waitFor(); await p.setViewportSize({ width: 390, height: 770 }); await shot(p, 'a-other', [p.locator('[data-act="0"]')]); s.close();
    },
    async trouble() {
      const { s, at, names, go } = await member(); let p = await at(TODAY + 'T09:52', 860); await names(p); await go(p); // 먼저 등록
      p = await at('2027-03-22T09:50', 770, p, { geolocation: { latitude: HERE.lat, longitude: HERE.lng, accuracy: 900 } }); await p.locator('[data-act="1"]').waitFor({ timeout: 30000 }); await shot(p, 'a-acc', [p.locator('[data-act="0"]'), p.locator('[data-act="1"]')]);
      await p.locator('[data-act="1"]').tap(); await p.getByText('담당자가 확인하고 있습니다').waitFor(); await p.setViewportSize({ width: 390, height: 580 }); await shot(p, 'a-wait', [p.locator('.status')]);
      p = await at('2027-03-29T09:50', 960, p, { permissions: [] }); await p.locator('.steps').waitFor({ timeout: 30000 }); await shot(p, 'a-denied', [p.locator('.steps'), p.locator('[data-act="0"]')]);
      p = await at('2027-03-29T09:51', 960, p, { permissions: [], userAgent: IPHONE }); await p.locator('.steps').waitFor({ timeout: 30000 }); await shot(p, 'a-denied-ios', [p.locator('.steps'), p.locator('[data-act="0"]')]); s.close();
    },
    // ═══ 관리자 화면 ═══
    async admin() {
      // 처음 상태 (아무것도 없음)
      const e = world({ groups: {}, lectures: [], venue: { name: '', lat: null, lng: null, radius: 150 } }), s0 = await site(e); let p = await open(s0.url + '/admin', TODAY + 'T10:20'); await p.locator('#pw').fill('비밀번호'); await shot(p, 'p-login', [p.locator('#pw'), p.locator('#go')], { area: p.locator('#login'), pad: 20 }); await p.context().close();
      p = await login(s0, TODAY + 'T10:20');
      const nav = await p.evaluate(() => { const r = document.getElementById('nav').getBoundingClientRect(), l = [...document.querySelectorAll('#nav button')].pop().getBoundingClientRect(); return { x: 0, y: 0, width: r.width, height: l.bottom + 16 }; }); await p.screenshot({ path: path.join(out, 'p-nav.png'), clip: nav });
      await shot(p, 'p-start', [], { area: p.locator('#guide .start') }); await p.context().close(); s0.close();
      const { s, at } = await busy();
      p = await login(s, at, 'ov', { w: 1290, h: 860 }); await p.locator('.only-pc table').waitFor(); const row = p.locator('.only-pc [data-lec=L1]');
      await row.locator('[data-k$="|U"] summary').first().click(); await shot(p, 'p-ov', [p.locator('.day-t'), p.locator('#ov .sum'), put(row.locator('.pill'), 'r'), put(row.locator('[data-g=gA]'), 'c'), row.locator('.tools'), put(p.locator('.only-pc [data-lec=L5] [data-g=gE]'), 'c')], { area: p.locator('#ov') });
      await p.context().close();

      p = await login(s, at, 'ov'); await p.locator('#req .need').nth(1).waitFor(); await shot(p, 'p-req', [p.locator('#req .need').first(), p.locator('#req .need').nth(1)], { area: p.locator('#req') });
      await p.locator('nav [data-tab=set]').click(); await p.locator('#vmap.leaflet-container').waitFor(); await p.addStyleTag({ content: '#vprov{display:none}' }); await p.locator('#vsearch').fill('세종대로 110'); await p.locator('#vfind').click(); await p.locator('#vres .vr').first().waitFor(); await p.locator('#vres .vr').first().click(); await p.locator('#vn').fill('전통문화회관 2층'); await p.locator('#setbar').waitFor(); await p.waitForTimeout(500);
      await shot(p, 'p-time', [p.locator('.rule').nth(0), p.locator('.rule').nth(1), p.locator('.rule').nth(2)], { area: p.locator('#v-set .card').first(), gap: 1 });
      { const box = p.locator('#vsearch').locator('xpath=ancestor::div[contains(@class,"card")]'), find = p.locator('#vsearch').locator('xpath=..'), kind = p.locator('#vr').locator('xpath=ancestor::div[1]'); await fit(p, box.locator('h3').first(), kind, 128);
        await shot(p, 'p-place', [find, p.locator('#vmap'), kind, put(p.locator('#saveCfg'), 'c')], { area: [box.locator('h3').first(), find, kind, p.locator('#setbar')], pad: 0 }); }
      await p.setViewportSize({ width: 1000, height: 760 }); await p.locator('[data-do=set-undo]').click(); await p.locator('#setbar').waitFor({ state: 'hidden' });
      await shot(p, 'p-backup', [p.locator('#bkdl'), p.locator('#bklist')], { area: p.locator('#bkdl').locator('xpath=ancestor::div[contains(@class,"card")]') });

      await p.locator('nav [data-tab=mem]').click(); await p.locator('#xf').setInputFiles({ name: '명단.csv', mimeType: 'text/csv', buffer: Buffer.from('단체,이름,전화번호\n판소리보존회,김영자,010-0000-1000\n판소리보존회,이순희,010-0000-7788\n전통목공회,홍길동,010-0000-1234\n소목공방,성춘향,010-0000-0123\n') }); await p.locator('[data-do=imp-apply]').waitFor();
      await shot(p, 'p-xls', [p.locator('label.file').first(), put(p.locator('[data-do=xls-form]'), 't'), p.locator('#xprev .box2 > b'), p.locator('[data-do=imp-apply]')], { area: p.locator('#v-mem .card').first() }); await p.locator('[data-do=imp-cancel]').click();
      const g = p.locator('[data-k="g:gF"]'); await g.locator('> summary').click(); await g.locator('[data-m=mF1] .more summary').click();
      await shot(p, 'p-mem', [p.locator('#mem-find').locator('xpath=..'), g.locator('[data-m=mF2] input').first(), put(g.locator('[data-m=mF4] .ph'), 'c'), g.locator('[data-m=mF1] .menu'), g.locator('[data-f="new:gF:name"]').locator('xpath=..')], { area: [p.locator('#mem-find').locator('xpath=..'), g] });

      await p.locator('nav [data-tab=lec]').click(); await p.locator('#newLec > summary').click(); await p.locator('#nl-name').fill('한지 공예'); await p.locator('#nl-days label').nth(4).click(); await p.locator('#nl-tg label').nth(3).click(); await p.locator('#nl-start').fill('10시 반'); await p.locator('#nl-start').blur(); await p.locator('[data-dur="90"]').click();
      await shot(p, 'p-new', [p.locator('#nl-name'), p.locator('#newLec .seg2'), p.locator('#nl-days'), p.locator('#nl-tg'), p.locator('#nl-start').locator('xpath=ancestor::div[contains(@class,"trow")]'), [p.locator('#nl-startq'), p.locator('[data-dur="60"]').locator('xpath=..')], p.locator('#nl-add')], { area: p.locator('#newLec') });
      await p.locator('#nl-add').click(); await p.locator('#nl-done .box2').waitFor(); await shot(p, 'p-made', [p.locator('#nl-done button').first()], { area: p.locator('#nl-done .box2') });
      const one = p.locator('[data-k="l:L1"]'); await one.locator('> summary').click(); await p.waitForTimeout(3200); // 저장 알림이 사라진 뒤
      await shot(p, 'p-lec', [one.locator('summary [data-do=lec-share]'), put(one.locator('[data-f="l:L1:weekday"]'), 't'), [one.locator('[data-f="l:L1:start"]'), one.locator('[data-f="l:L1:end"]').locator('xpath=..')], one.locator('.full').nth(0).locator('.days'), one.locator('.chip').first(), one.locator('[data-f="l:L1:offAdd"]').locator('xpath=ancestor::div[contains(@class,"row")]')], { area: one });
      await shot(p, 'p-off', [p.locator('#hol').locator('xpath=..'), p.locator('#hols'), p.locator('#cl-date').locator('xpath=ancestor::div[contains(@class,"row")]')], { area: p.locator('#hol').locator('xpath=ancestor::div[contains(@class,"card")]') });

      await p.locator('nav [data-tab=man]').click(); await p.locator('#ml').selectOption('L1'); await p.locator('.mrow').first().waitFor(); const mr = (id) => p.locator('.mrow', { has: p.locator(`[data-mid=${id}]`) });
      await mr('mB3').locator('[data-s=P]').click(); await mr('mA3').locator('input').fill('버스 지연'); await p.locator('#mbar').waitFor(); await fit(p, p.locator('#v-man .card').first(), p.locator('#v-man .card').first(), 140);
      await shot(p, 'p-man', [p.locator('#md').locator('xpath=..'), mr('mB3').locator('.seg'), mr('mA3').locator('input'), p.locator('[data-do=man-rest]').first(), put(p.locator('#msave'), 'c')], { area: [p.locator('#v-man .card').first(), p.locator('#mbar')] });
      await p.locator('[data-do=man-undo]').click(); await p.setViewportSize({ width: 1000, height: 760 });

      await p.locator('nav [data-tab=stat]').click(); await p.locator('#sout table').first().waitFor(); await p.locator('[data-do=range][data-r=year]').click(); await p.waitForTimeout(500);
      await shot(p, 'p-stat', [[p.locator('#sf'), p.locator('#sgo')], put(p.locator('#csv'), 'r'), p.locator('#sout .tbl').nth(0)], { area: [p.locator('#sf').locator('xpath=..'), p.locator('#sout .tbl').nth(0)] });
      await shot(p, 'p-stat2', [], { area: [p.locator('#sout h3').nth(2), p.locator('#sout .tbl').nth(2).locator('tbody tr').nth(4)] });
      await shot(p, 'p-flags', [], { area: p.locator('#flags').locator('xpath=..') });
      // 카톡으로 보내는 안내문: 실제 버튼이 복사해 주는 글을 그대로 씀
      await p.locator('nav [data-tab=lec]').click(); await p.locator('[data-k="l:L1"] summary [data-do=lec-share]').click(); await p.waitForFunction(() => window.copied); fs.writeFileSync(path.join(out, 'message.txt'), await p.evaluate(() => window.copied));
      p = await login(s, at, 'stat', { raw: true }); await p.locator('[data-do=range][data-r=year]').click(); await p.waitForTimeout(400);
      const [pop] = await Promise.all([p.waitForEvent('popup'), p.locator('#rprint').click()]); await pop.locator('.sign').waitFor(); await pop.setViewportSize({ width: 1000, height: 620 }); await pop.evaluate(() => document.fonts.ready.then(() => 0)); await pop.waitForTimeout(300); await pop.screenshot({ path: path.join(out, 'p-print.png'), clip: { x: 0, y: 0, width: 1000, height: await pop.evaluate(() => Math.ceil(document.querySelector('.sign').getBoundingClientRect().bottom + 14)) } });
      s.close();
    },
    async phone() {
      const { s, at } = await busy(); let p = await login(s, at, 'ov', { w: 390, h: 844, mobile: true, userAgent: KAKAO.replace(/ KAKAOTALK.*/, ''), share: true }); await p.locator('.only-mob .lec').first().waitFor(); await shot(p, 'm-req', [p.locator('#req .need').first(), p.locator('#nav')]);
      const card = p.locator('.only-mob [data-lec=L1]'); await card.scrollIntoViewIfNeeded(); await card.evaluate((e) => window.scrollTo(0, e.getBoundingClientRect().top + scrollY - 70)); await shot(p, 'm-ov', [card.locator('.grp'), card.locator('[data-do=share]'), card.locator('[data-do=fix]')]);
      await card.locator('[data-do=fix]').tap(); await p.locator('.mrow').first().waitFor(); await p.waitForTimeout(300); await p.evaluate(() => scrollTo(0, 0)); await shot(p, 'm-man', [p.locator('#ml'), p.locator('.mrow').first().locator('.seg')]);
      await p.locator('nav [data-tab=lec]').tap(); await p.locator('#newLec > summary').tap(); await p.locator('#nl-start').locator('xpath=following-sibling::button').tap(); await p.locator('.sheet .pk-grid').first().waitFor(); await p.locator('.sheet [data-ap="1"]').tap(); await p.locator('.sheet [data-h="2"]').tap(); await p.locator('.sheet [data-m="30"]').tap();
      await shot(p, 'm-time', [p.locator('.sheet .pk-seg'), p.locator('.sheet .pk-grid').first(), p.locator('.sheet .pk-grid').nth(1), p.locator('.sheet-ft .pri')]); await p.locator('.sheet-ft .pri').tap();
      await p.locator('[data-mode=once]').tap(); await p.locator('#nl-date').locator('xpath=following-sibling::button').tap(); await p.locator('.sheet .cal').waitFor(); await shot(p, 'm-date', [p.locator('.sheet .cal-hd'), p.locator('.sheet .cal')]);
      s.close();
    },
  };
  await PARTS[which](); await br.close();
}

/** 모든 화면을 찍음. 시각을 서로 다르게 쓰므로 부분마다 따로 실행하고, 서로 상관이 없어 한꺼번에 돌림 */
export async function capture(out) {
  fs.mkdirSync(out, { recursive: true });
  await Promise.all(['attendee', 'trouble', 'admin', 'phone'].map((which) => new Promise((ok, no) => fork(fileURLToPath(import.meta.url), [out, which]).on('exit', (code) => (code ? no(new Error('화면 찍기 실패: ' + which)) : ok())))));
}
if (process.argv[1] === fileURLToPath(import.meta.url)) { await part(process.argv[2], process.argv[3]); process.exit(0); }
