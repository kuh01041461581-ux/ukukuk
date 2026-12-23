// node seomu/tests/e2e_ui.mjs — 홈·사용 방법·알림 창, 다른 시험이 없는 도구(이미지 압축·도장·블러·관내여비·급식비 내려받기) 동작
import { createRequire } from 'module';
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PW_PATH || 'playwright'); const X = require('xlsx');
import path from 'path'; import fs from 'fs'; import { fileURLToPath } from 'url';
const here = path.dirname(fileURLToPath(import.meta.url)), dist = process.env.DIST || path.resolve(here, '../dist/서무종합프로그램.html');
const xl = (rows, n) => { const w = X.utils.book_new(); X.utils.book_append_sheet(w, X.utils.aoa_to_sheet(rows), '시트1'); return { name: n, mimeType: 'application/octet-stream', buffer: X.write(w, { type: 'buffer', bookType: 'xlsx' }) }; };
const raw = (f, n) => ({ name: n, mimeType: 'application/octet-stream', buffer: fs.readFileSync(path.join(here, f)) });
let bad = 0; const ok = (n, v) => { if (!v) bad++; console.log(v ? 'ok ' : 'NG ', n); };
const b = await chromium.launch(), ctx = await b.newContext({ viewport: { width: 1440, height: 900 }, acceptDownloads: true });
async function open(tab) { const p = await ctx.newPage(); p.on('dialog', d => d.accept()); p.on('pageerror', e => { bad++; console.log(tab, 'PAGEERR', e.message); }); await p.goto('file://' + dist + '#' + tab); await p.waitForTimeout(3000); return { p, f: tab === 'home' ? null : await (await p.locator('#frame-' + tab).elementHandle()).contentFrame() }; }
const dl = async (p, act) => { const [d] = await Promise.all([p.waitForEvent('download', { timeout: 20000 }), act()]); return fs.statSync(await d.path()).size; };
const run = (n, fn) => fn().catch(e => { bad++; console.log('NG ', n, e.message.slice(0, 300)); });
await Promise.all([
  run('홈', async () => { const { p } = await open('home');
    ok('홈: 도구 카드 9개', await p.locator('.home-card').count() === 9);
    await p.click('[data-go=meal]'); ok('카드 → 도구', await p.locator('#panel-meal').isVisible());
    await p.click('#howBtn'); ok('사용 방법 3단계', await p.locator('#how li:visible').count() === 3);
    await p.waitForTimeout(1500); await p.evaluate(() => { const w = document.getElementById('frame-meal').contentWindow; w.alert('가'); w.alert('나'); w.seomuToast('다'); });
    await p.waitForSelector('.msg-bg.open'); ok('짧은 안내', await p.locator('.toast').innerText() === '다');
    await p.click('#msgOk'); ok('알림 차례대로', await p.locator('#msgB').innerText() === '나'); await p.keyboard.press('Escape'); ok('Esc로 닫기', !await p.locator('.msg-bg.open').count());
    await p.keyboard.press('Alt+0'); ok('Alt+0 홈', await p.locator('#panel-home').isVisible()); }),
  run('관내여비', async () => { const { p, f } = await open('travel');
    await f.locator('#fileInput').setInputFiles(xl([['연번', '소속/직급', '성명', '출장기간', '출장목적'], [1, '문화과 행정7급', '홍길동(h1)', '2026-09-01 09:00 ~ 2026-09-01 14:00', '점검']], 'a.xlsx')); await p.waitForTimeout(800);
    ok('관내여비 엑셀', await dl(p, () => f.locator('#btnDownload').click()) > 3000); ok('e호조 엑셀', await dl(p, () => f.locator('#btnDownloadEhojo').click()) > 3000); }),
  run('급식비', async () => { const { p, f } = await open('meal');
    await f.locator('#fileInput').setInputFiles(xl([['No.', '근무일자', '부서', '직급', '성명', '휴일구분', '출근(실제)', '퇴근(실제)', '총초과(분)', '근무내역'], [1, '2026-09-01', '문화과', '7급', '홍길동', '평일', '09:00', '20:30', 90, 'a']], 'a.xlsx')); await p.waitForTimeout(800);
    await f.locator('#vendorBody input[type=text]').first().fill('식당'); await f.locator('#vendorBody input[type=number]').first().fill('1');
    ok('급식비 엑셀', await dl(p, () => f.locator('#generateBtn').click()) > 5000); }),
  run('이미지 압축', async () => { const { p, f } = await open('imgzip');
    await f.locator('#fileInput').setInputFiles(raw('out/wage_daily.hwpx', 'a.hwpx')); await f.locator('#runBtn').click(); await p.waitForTimeout(4000);
    ok('이미지 압축 결과', await f.locator('#resultBox').isVisible() || /이미지/.test(await f.locator('#status').innerText())); }),
  run('도장', async () => { const { p, f } = await open('stamp');
    const png = await p.evaluate(() => { const c = document.createElement('canvas'); c.width = c.height = 300; const x = c.getContext('2d'); x.fillStyle = '#fff'; x.fillRect(0, 0, 300, 300); x.strokeStyle = '#c81212'; x.lineWidth = 12; x.strokeRect(80, 80, 140, 140); return c.toDataURL().split(',')[1]; });
    await f.locator('#file').setInputFiles({ name: 's.png', mimeType: 'image/png', buffer: Buffer.from(png, 'base64') }); await p.waitForTimeout(1500);
    ok('도장 PNG', await dl(p, () => f.locator('#dl').click()) > 300); if (process.env.SHOTS) await p.screenshot({ path: process.env.SHOTS + '/u_stamp.png' }); }),
  run('블러', async () => { const { p, f } = await open('blur');
    await f.locator('#fileInput').setInputFiles(raw('fixtures/scan_signed.pdf', 'a.pdf')); await p.waitForTimeout(800); await f.locator('#optFace').uncheck();
    ok('블러 시작 단추 켜짐', await f.locator('#runBtn').isEnabled()); await f.locator('#runBtn').click(); await f.locator('#hwpxDownloadBtn').waitFor({ timeout: 45000 });
    ok('블러 결과', true); if (process.env.SHOTS) await p.screenshot({ path: process.env.SHOTS + '/u_blur.png' }); }),
  run('수료증', async () => { const { p, f } = await open('cert'); const [fc] = await Promise.all([p.waitForEvent('filechooser', { timeout: 5000 }), f.locator('#dropZone strong').click()]); ok('수료증 상자 눌러 고르기', !!fc); }),
]);
await b.close(); console.log(bad ? 'UI FAIL ' + bad : 'UI OK'); process.exit(bad ? 1 : 0);
