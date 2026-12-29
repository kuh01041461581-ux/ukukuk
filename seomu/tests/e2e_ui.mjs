// node seomu/tests/e2e_ui.mjs — 화면 틀: 홈, 사용 방법, 알림과 물음, 빠른 이동, 어두운 화면, 도구마다 오류 없이 열리는지
import { chromium, open, load } from './load.mjs';
const T = ['travel', 'outtrip', 'meal', 'imgzip', 'blur', 'stamp', 'cert', 'bill', 'wage'], KEY = { travel: 1, outtrip: 2, meal: 3, imgzip: 4, blur: 5, stamp: 6, cert: 7, bill: 8, wage: 9 };
let bad = 0; const ok = (n, c, x = '') => { console.log((c ? 'ok  ' : 'NG  ') + n + (c ? '' : '  ' + (typeof x === 'string' ? x : JSON.stringify(x)))); if (!c) bad++; };
const only = (process.env.ONLY || '').split(',').filter(Boolean), b = await chromium.launch(), sleep = (p, n) => p.waitForTimeout(n);
const group = (n, name, fn) => !only.length || only.includes(String(n)) ? fn().catch(e => ok(name, false, String(e).slice(0, 300))) : null;
await Promise.all([
  group(1, '홈', async () => {
    const { p, close } = await open(b, 'home'), row = t => p.locator(`.home-row[data-go=${t}]`); ok('홈에 도구가 모두 나온다', await p.locator('.home-row').count() === T.length && (await p.locator('.home-row').evaluateAll(l => l.every(x => [...x.querySelectorAll('span')].every(s => s.textContent.trim())))));
    await row('meal').click(); ok('줄을 누르면 그 도구가 열린다', await p.locator('#panel-meal').isVisible() && /급식비/.test(await p.locator('#pageTitle').innerText())); await p.keyboard.press('Alt+0'); await sleep(p, 150); ok('Alt+0 으로 홈', await p.locator('#panel-home').isVisible()); ok('최근 사용이 적힌다', await row('meal').locator('time').innerText() === '오늘' && await row('wage').locator('time').innerText() === '', await row('meal').locator('time').innerText());
    await p.keyboard.press('Tab'); await row('stamp').focus(); await p.keyboard.press('Enter'); ok('글쇠로도 고른다', await p.locator('#panel-stamp').isVisible()); await close();
  }),
  group(2, '사용 방법', async () => {
    const { p, close } = await open(b, 'home'), msg = [];
    for (const [w, h] of [[1440, 900], [820, 700]]) { await p.setViewportSize({ width: w, height: h }); for (const t of T) { await p.keyboard.press('Alt+' + KEY[t]); await sleep(p, 80); await p.click('#howBtn'); await sleep(p, 220); const r = await p.locator('#how').evaluate(e => { const b = e.getBoundingClientRect(); return { n: e.querySelectorAll('li').length, out: b.left < 0 || b.right > innerWidth || b.bottom > innerHeight, cut: e.scrollHeight - e.clientHeight, dup: /undefined|null/.test(e.textContent) }; }); if (r.n < 3 || r.out || r.dup) msg.push([t, w, r]); await p.keyboard.press('Escape'); await sleep(p, 60); if (await p.locator('#how.open').count()) msg.push(t + ' Esc 로 닫히지 않음'); } }
    ok('도구마다 안내가 있고 화면 안에 들어온다', !msg.length, msg); await p.click('#howBtn'); await p.locator('#pageTitle').click(); ok('바깥을 누르면 닫힌다', !await p.locator('#how.open').count()); await close();
  }),
  group(3, '알림과 물음', async () => {
    const { p, f, close } = await open(b, 'meal'); await f.evaluate(() => { alert('가'); alert('나'); seomuToast('다'); }); await p.waitForSelector('.msg-bg.open'); ok('짧은 안내', await p.locator('.toast').innerText() === '다');
    await p.click('#msgOk'); ok('알림은 차례대로', await p.locator('#msgB').innerText() === '나'); await p.keyboard.press('Escape'); ok('Esc 로 닫힌다', !await p.locator('.msg-bg.open').count());
    const ask = async (o, how) => { const r = f.evaluate(o => seomuConfirm('지웁니다.', o), o); await p.waitForSelector('.msg-bg.open'); await how(); return r; }, O = { title: '지울까요?', ok: '지우기', danger: true };
    ok('물음: 예', await ask(O, () => p.click('#msgOk')) === true); ok('물음: 아니오', await ask(O, () => p.click('#msgNo')) === false); ok('물음: Esc 는 아니오', await ask(O, () => p.keyboard.press('Escape')) === false); ok('물음: 다른 길', await ask({ ...O, alt: '따로' }, () => p.click('#msgAlt')) === 'alt');
    const at = await (async () => { const r = f.evaluate(o => seomuConfirm('지웁니다.', o), O); await p.waitForSelector('.msg-bg.open'); const a = await p.evaluate(() => document.activeElement.id); await p.keyboard.press('Tab'); await p.keyboard.press('Tab'); await p.keyboard.press('Tab'); const z = await p.evaluate(() => !!document.activeElement.closest('.msg-bg')); await p.keyboard.press('Escape'); await r; return [a, z]; })(); ok('지우는 물음은 아니오에 먼저 서 있고, Tab 이 창 밖으로 나가지 않는다', at[0] === 'msgNo' && at[1], at);ok('받침에 맞는 토씨', await f.evaluate(() => [['김영희', '을/를'], ['홍길동', '을/를'], ['서울', '으로/로'], ['그림 2', '을/를'], ['3', '으로/로'], ['명부.xlsx', '은/는'], ['"가람"', '이/가'], ['', '을/를']].map(a => seomuJosa(...a)).join()) === '를,을,로,를,으로,는,이,를');
    ok('영어 오류는 우리말로 바꾼다', await f.evaluate(() => [seomuWhy(new TypeError('x is undefined')), seomuWhy(new Error('양식이 다릅니다.')), seomuWhy(null)].map(t => /[A-Za-z]/.test(t) || !t).join()) === 'false,false,false');
    await close();
  }),
  group(4, '빠른 이동', async () => {
    const { p, close } = await open(b, 'home'); await p.keyboard.press('Control+k'); await p.keyboard.type('급식'); await sleep(p, 100); ok('도구 이름으로 찾는다', /급식비/.test(await p.locator('.pal-item').first().innerText())); await p.keyboard.press('Enter'); await sleep(p, 150); ok('Enter 로 연다', await p.locator('#panel-meal').isVisible());
    await p.keyboard.press('Control+k'); await p.keyboard.type('없는것'); await sleep(p, 100); ok('없으면 없다고 한다', /일치하는/.test(await p.locator('.pal-empty').innerText())); await p.keyboard.press('Escape'); await sleep(p, 100); ok('Esc 로 닫힌다', !await p.locator('.pal-item, .pal-empty').first().isVisible()); await close();
  }),
  group(5, '어두운 화면', async () => {
    const { p, f, close } = await open(b, 'travel'); const bg = () => f.evaluate(() => getComputedStyle(document.body).color), a = await bg(); await p.click('#darkToggle'); await sleep(p, 250); const z = await bg(); ok('도구 안까지 어두워진다', a !== z, [a, z]);
    await p.reload(); await sleep(p, 1800); ok('다시 열어도 그대로', await (await (await p.locator('#frame-travel').elementHandle()).contentFrame()).evaluate(() => getComputedStyle(document.body).color) === z); await close();
  }),
  group(6, '도구마다', async () => {
    await Promise.all(T.map(async t => { const { p, f, close } = await open(b, 'home'); await p.keyboard.press('Alt+' + KEY[t]); await sleep(p, 1500); const h = await (await p.locator('#frame-' + t).elementHandle()).contentFrame(), d = h.locator('.drop:visible').first();
      if (t === 'wage') await h.locator('.tabbtn[data-tab=files]').click(); const [fc] = await Promise.all([p.waitForEvent('filechooser', { timeout: 5000 }).catch(() => null), h.locator('.drop:visible').first().locator('b').first().click()]); ok(`${t}: Alt+${KEY[t]} 로 열리고, 파일 상자가 눌리고, 오류가 없다`, await p.locator('#panel-' + t).isVisible() && !!fc && !p.errs.length, [!!fc, p.errs]); await close(); }));
  }),
  group(8, '내려받기를 거듭 누를 때', async () => {
    const { p, f, close } = await open(b, 'outtrip'); await load.outtrip(p, f); await f.locator('.tabbtn[data-tab=output]').click(); await sleep(p, 300); const got = [], btn = await f.locator('#mk [data-get=detail]').boundingBox(), at = [btn.x + btn.width / 2, btn.y + btn.height / 2]; p.on('download', d => got.push(d.suggestedFilename()));
    await p.mouse.dblclick(...at); await sleep(p, 2500); ok('빠르게 두 번 눌러도 한 번만 받는다', got.length === 1, got); got.length = 0; await p.mouse.click(...at); for (let i = 0; i < 100 && !got.length; i++) await sleep(p, 30); await f.locator('#outTable [data-out]').first().uncheck(); await p.mouse.click(...at); await sleep(p, 2000); ok('고쳐서 곧바로 다시 누르면 또 받는다', got.length === 2, got);
    ok('파일 이름이 서류 이름과 같다', got.every(n => /여비상세입력/.test(n)), got); await close();
  }),
  group(7, '짧은 안내가 단추를 가리지 않는다', async () => {
    const msg = []; await Promise.all([1440, 1100, 820].map(async w => { const { p, f, close } = await open(b, 'outtrip', { width: w, height: 800 }); await load.outtrip(p, f); await f.locator('.tabbtn[data-tab=trip]').click();
      const over = async what => { await f.evaluate(() => seomuToast('출장 8건을 넣었습니다. 교통수단이 적혀 있지 않은 1건은 무엇을 탔는지 골라 주세요.')); await sleep(p, 350); const t = await p.locator('.toast').last().boundingBox(); for (const s of ['.bar .btn:visible', '.modal-bg.active .modal-actions .btn:visible']) for (const x of await f.locator(s).all()) { const r = await x.boundingBox(); if (r && Math.min(t.x + t.width, r.x + r.width) - Math.max(t.x, r.x) > 1 && Math.min(t.y + t.height, r.y + r.height) - Math.max(t.y, r.y) > 1) msg.push(`${w} ${what}: ${(await x.innerText()).trim()}`); } };
      await over('화면'); await f.click('#tripAdd'); await sleep(p, 200); await over('창'); await close(); }));
    ok('짧은 안내가 아래 단추를 가리지 않는다', !msg.length, [...new Set(msg)].join(', '));
  }),
]);
await b.close(); console.log(bad ? 'UI FAIL ' + bad : 'UI OK'); process.exit(bad ? 1 : 0);
