// node seomu/tests/e2e_image.mjs — 이미지 압축(HWPX)·도장 추출: 휴대폰 사진 방향, 처리 중 파일 바꾸기, 깨진 파일, 목록 지우기, 장별 설정
import { createRequire } from 'module';
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PW_PATH || 'playwright'); const JSZip = require('jszip');
import path from 'path'; import fs from 'fs'; import { fileURLToPath } from 'url';
const here = path.dirname(fileURLToPath(import.meta.url)), dist = process.env.DIST || path.resolve(here, '../dist/서무종합프로그램.html');
let bad = 0; const eq = (n, a, e) => { const ok = JSON.stringify(a) === JSON.stringify(e); if (!ok) bad++; console.log(ok ? 'ok ' : 'NG ', n, ok ? '' : JSON.stringify(a) + ' ≠ ' + JSON.stringify(e)); };
const b = await chromium.launch({ env: { ...process.env, LC_ALL: 'C.UTF-8' } }), ctx = await b.newContext({ viewport: { width: 1440, height: 900 }, timezoneId: 'Asia/Seoul', acceptDownloads: true });
async function open(tab) {
  const p = await ctx.newPage(); p.on('pageerror', e => { bad++; console.log('PAGEERR', e.message); }); p.on('dialog', d => d.accept());
  await p.goto('file://' + dist + '#' + tab); const f = await (await p.locator('#frame-' + tab).elementHandle()).contentFrame(); await f.waitForFunction(() => window.seomuLoad, null, { timeout: 30000 }); await f.evaluate(() => seomuLoad('jszip'));
  return { p, f, msg: async () => { await p.waitForTimeout(300); const s = await p.locator('.msg-bg.open').count() ? await p.locator('#msgB').innerText() : ''; if (s) { await p.click('#msgOk'); await p.waitForTimeout(100); } return s; },
    save: async sel => { const [d] = await Promise.all([p.waitForEvent('download', { timeout: 20000 }), f.locator(sel).click()]); return { name: d.suggestedFilename(), buf: fs.readFileSync(await d.path()) }; } };
}
/* 그림 만들기: 왼쪽 위 네모만 색이 다른 사진(돌아갔는지 알 수 있게) */
const draw = (p, w, h, o = {}) => p.evaluate(([w, h, o]) => { const c = document.createElement('canvas'); c.width = w; c.height = h; const x = c.getContext('2d'); x.fillStyle = o.bg || '#7a8f6a'; x.fillRect(0, 0, w, h); if (o.noise) for (let i = 0; i < 6000; i++) { x.fillStyle = `hsl(${i * 7 % 360},50%,50%)`; x.fillRect((i * 977) % w, (i * 653) % h, 9, 9); } x.fillStyle = o.mark || '#ff0000'; if (o.ring) { x.lineWidth = 10; x.strokeStyle = o.mark; x.beginPath(); x.arc(w / 2, h / 2, Math.min(w, h) / 4, 0, 7); x.stroke(); } else x.fillRect(0, 0, w / 4, h / 4); return c.toDataURL(o.type || 'image/jpeg', .95).split(',')[1]; }, [w, h, o]).then(s => Buffer.from(s, 'base64'));
/* JPEG 앞에 '오른쪽으로 90도 돌려 보라'(방향 6) 표시를 끼운다: 휴대폰 세로 사진이 이렇다 */
const turned = j => { const t = Buffer.from([0x4d, 0x4d, 0, 0x2a, 0, 0, 0, 8, 0, 1, 1, 0x12, 0, 3, 0, 0, 0, 1, 0, 6, 0, 0, 0, 0, 0, 0]), body = Buffer.concat([Buffer.from('Exif\0\0', 'latin1'), t]), len = Buffer.alloc(2); len.writeUInt16BE(body.length + 2); return Buffer.concat([j.subarray(0, 2), Buffer.from([0xff, 0xe1]), len, body, j.subarray(2)]); };
async function hwpx(imgs) {
  const z = new JSZip(); z.file('mimetype', 'application/hwp+zip', { compression: 'STORE', createFolders: false });
  z.file('Contents/content.hpf', `<?xml version="1.0"?><opf:package xmlns:opf="http://www.idpf.org/2007/opf/"><opf:manifest>${Object.keys(imgs).map((n, i) => `<opf:item id="image${i + 1}" href="BinData/${n}" media-type="image/${n.split('.')[1]}" isEmbeded="1"/>`).join('')}</opf:manifest></opf:package>`, { createFolders: false });
  z.file('Contents/section0.xml', '<?xml version="1.0"?><hs:sec xmlns:hs="s"/>', { createFolders: false });
  for (const n in imgs) z.file('BinData/' + n, imgs[n], { createFolders: false }); return z.generateAsync({ type: 'nodebuffer' });
}
const exifTurn = j => { for (let i = 2; i < j.length - 4 && j[i] === 0xff && j[i + 1] !== 0xda;) { const n = j.readUInt16BE(i + 2); if (j[i + 1] === 0xe1 && j.toString('latin1', i + 4, i + 8) === 'Exif') { const t = j.subarray(i + 10), le = t[0] === 0x49, u16 = o => le ? t.readUInt16LE(o) : t.readUInt16BE(o), at = le ? t.readUInt32LE(4) : t.readUInt32BE(4); for (let k = 0; k < u16(at); k++) if (u16(at + 2 + k * 12) === 0x112) return u16(at + 2 + k * 12 + 8); } i += 2 + n; } return 1; };
/* 방향 표시를 무시한 실제 픽셀 크기 */
const jpgSize = j => { for (let i = 2; i < j.length;) { const m = j[i + 1], n = j.readUInt16BE(i + 2); if (m >= 0xc0 && m <= 0xc2) return [j.readUInt16BE(i + 7), j.readUInt16BE(i + 5)]; i += 2 + n; } return null; };
const file = (name, buffer) => ({ name, mimeType: 'application/octet-stream', buffer });
const run = (n, fn) => fn().catch(e => { bad++; console.log('NG ', n, e.message.slice(0, 260)); });

await Promise.all([
  run('휴대폰 사진', async () => { const t = await open('imgzip'); const j = turned(await draw(t.p, 2400, 1600, { noise: 1 }));
    await t.f.locator('#fileInput').setInputFiles(file('사진.hwpx', await hwpx({ 'image1.jpg': j }))); await t.f.locator('#runBtn').click(); await t.f.locator('#downloadBtn').waitFor({ timeout: 20000 });
    const s = await t.save('#downloadBtn'), z = await JSZip.loadAsync(s.buf), out = await z.file('BinData/image1.jpg').async('nodebuffer');
    eq('문서 안에 저장된 방향(가로로 긴 픽셀 + 돌림 표시)이 그대로', [jpgSize(out)[0] > jpgSize(out)[1], exifTurn(out)], [true, 6]); eq('이름', s.name, '사진_압축.hwpx');
    eq('빈 폴더 항목이 생기지 않는다', Object.values(z.files).filter(x => x.dir).length, 0); eq('mimetype 이 맨 앞에 압축 없이', [Object.keys(z.files)[0], s.buf.readUInt16LE(8)], ['mimetype', 0]); }),
  run('깨진 파일', async () => { const t = await open('imgzip'); await t.f.locator('#fileInput').setInputFiles(file('옛한글.hwpx', Buffer.from([0xd0, 0xcf, 0x11, 0xe0, 1, 2, 3, 4]))); if (await t.f.locator('#runBtn').isEnabled()) await t.f.locator('#runBtn').click(); const m = await t.msg() + ' ' + await t.f.locator('body').innerText(); eq('깨진 파일은 우리말로 알린다', [/central directory|Can't find/i.test(m), /열지 못했|HWPX/.test(m)], [false, true]); }),
  run('처리 중 바꾸기', async () => { const t = await open('imgzip'); const big = await draw(t.p, 2600, 1800, { noise: 1 }), one = await hwpx(Object.fromEntries([1, 2, 3, 4, 5, 6].map(i => [`image${i}.jpg`, big]))), two = await hwpx({ 'image1.jpg': await draw(t.p, 900, 600, { noise: 1 }) });
    await t.f.locator('#fileInput').setInputFiles(file('첫째.hwpx', one)); await t.f.locator('#runBtn').click(); await t.f.locator('#fileInput').setInputFiles(file('둘째.hwpx', two)); await t.p.waitForTimeout(4500);
    const shown = await t.f.locator('#downloadBtn').isVisible(); if (!shown) { await t.f.locator('#runBtn').click(); await t.f.locator('#downloadBtn').waitFor({ timeout: 20000 }); }
    const s = await t.save('#downloadBtn'), n = Object.keys((await JSZip.loadAsync(s.buf)).files).filter(x => /^BinData\/./.test(x)).length; eq('이름과 내용이 같은 파일이다', [s.name, n], [s.name, /둘째/.test(s.name) ? 1 : 6]); }),
  run('도장 목록', async () => { const t = await open('stamp'); const mk = async (n, c) => ({ name: n, mimeType: 'image/png', buffer: await draw(t.p, 400, 300, { bg: '#fdfcf8', mark: c, ring: 1, type: 'image/png' }) });
    await t.f.locator('#file').setInputFiles([await mk('가.png', '#c4231f'), await mk('나.png', '#c4231f'), await mk('다.png', '#1f3fc4'), await mk('라.png', '#c4231f')]); await t.p.waitForTimeout(900);
    await t.f.evaluate(() => select(1)); await t.p.waitForTimeout(150); await t.f.locator('#list .it').nth(0).locator('b, button').first().click(); await t.p.waitForTimeout(200);
    eq('앞의 것을 지워도 보던 그림 그대로', await t.f.evaluate(() => items[cur].name), '나.png');
    const s = await t.save('#zip'), z = await JSZip.loadAsync(s.buf); eq('색이 다른 도장도 빠지지 않는다', Object.keys(z.files).sort(), ['나_도장.png', '다_도장.png', '라_도장.png'].sort()); }),
  run('도장 바탕', async () => { const t = await open('stamp'); eq('체크무늬 바탕이 보인다', await t.f.evaluate(() => /gradient/.test(getComputedStyle(document.querySelector('#obox')).backgroundImage)), true);
    await t.f.locator('#file').setInputFiles({ name: '글.txt', mimeType: 'text/plain', buffer: Buffer.from('a') }); eq('그림이 아니면 알린다', (await t.msg()).length > 0, true); }),
]);
await b.close(); console.log(bad ? 'IMAGE FAIL ' + bad : 'IMAGE OK'); process.exit(bad ? 1 : 0);
