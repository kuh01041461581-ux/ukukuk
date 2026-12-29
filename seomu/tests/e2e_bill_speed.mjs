// node seomu/tests/e2e_bill_speed.mjs — 고지서 인식: 요청을 겹쳐 처리하는지, Gemini 생각 끄기·폴백이 되는지 가짜 API로 시험
import { createRequire } from 'module';
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PW_PATH || 'playwright');
import path from 'path'; import { fileURLToPath } from 'url';
const here = path.dirname(fileURLToPath(import.meta.url));
const dist = process.env.DIST || path.resolve(here, '../dist/서무종합프로그램.html');
const b = await chromium.launch(); const pg = await b.newPage();
pg.on('pageerror', e => console.log('PAGEERR', e.message));

const LATENCY = 2500, N = 6;
let calls = 0, inflight = 0, maxInflight = 0, thinkingSeen = 0, rejectedThinking = 0;
await pg.route('https://generativelanguage.googleapis.com/**', async route => {
  const body = JSON.parse(route.request().postData() || '{}');
  const tc = body.generationConfig && body.generationConfig.thinkingConfig;
  // 첫 요청은 "이 모델은 thinking 설정을 모른다"고 거절 → 설정 없이 다시 보내는지 확인
  if (tc && rejectedThinking === 0){
    rejectedThinking++;
    return route.fulfill({ status: 400, contentType: 'application/json', body: JSON.stringify({ error: { message: 'thinking_level is not supported' } }) });
  }
  if (tc) thinkingSeen++;
  const no = ++calls; inflight++; maxInflight = Math.max(maxInflight, inflight);
  await new Promise(r => setTimeout(r, LATENCY));
  inflight--;
  const text = JSON.stringify({ 수용가명: '왕궁도서관', 은행별계좌: [], 농협계좌번호: '790-1111-2222-3' + no, 총납부금액: '12340' });
  route.fulfill({ status: 200, contentType: 'application/json',
    body: JSON.stringify({ candidates: [{ finishReason: 'STOP', content: { parts: [{ text }] } }] }) });
});

await pg.goto('file://' + dist + '#bill');
const frame = await (await pg.locator('#frame-bill').elementHandle()).contentFrame();
await frame.waitForSelector('#fileInput', { state: 'attached', timeout: 60000 });
await frame.evaluate(() => { document.querySelector('#advancedDetails').open = true; });
await frame.selectOption('#provider', 'gemini');
await frame.fill('#apikey', 'dummy-key');
await frame.fill('#pacing', '0.5'); await frame.locator('#pacing').blur();
// 작은 흰 PNG 여러 장
const png = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8/5+hHgAHggJ/PchI7wAAAABJRU5ErkJggg==', 'base64');
await frame.setInputFiles('#fileInput', Array.from({ length: N }, (_, i) => ({ name: `bill${i}.png`, mimeType: 'image/png', buffer: png })));
await pg.waitForTimeout(500);
const t0 = Date.now();
await frame.click('#processBtn');
await frame.waitForFunction(() => !run && rows.every(r => !r.busy), null, { timeout: 60000 });
const elapsed = Date.now() - t0;
const statuses = await frame.evaluate(() => rows.map(stateOf));
await b.close();
console.log({ elapsed, calls, maxInflight, thinkingSeen, statuses });
// 순서대로였다면 N×(2.5+0.5)=18초 이상. 겹쳐서 처리하면 ≈ 2.5 + 0.5×N ≈ 6초.
const ok = elapsed < 10000 && maxInflight >= 3 && calls === N && thinkingSeen === 0 && statuses.every(s => s === 'ok');
console.log(ok ? 'BILL SPEED OK' : 'BILL SPEED FAIL');
process.exit(ok ? 0 : 1);
