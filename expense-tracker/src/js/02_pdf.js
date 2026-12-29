/* ===== PDF 읽기 (pdf.js) → 줄 단위 텍스트 ===== */
async function pdfToLines(file, onProgress) {
  if (typeof pdfjsLib === 'undefined') {   // 처음 PDF를 열 때 한 번만 읽어 들임
    const el = $('#pdf-lib'); if (!el) throw new Error('PDF 읽기 모듈을 불러오지 못했습니다.');
    const sc = document.createElement('script'); sc.textContent = el.textContent; document.head.appendChild(sc); sc.remove();
    if (typeof pdfjsLib === 'undefined') throw new Error('PDF 읽기 모듈을 불러오지 못했습니다.');
  }
  if (!pdfToLines._w) {
    pdfToLines._w = URL.createObjectURL(new Blob([$('#pdf-worker').textContent], { type: 'text/javascript' }));
    pdfjsLib.GlobalWorkerOptions.workerSrc = pdfToLines._w;
  }
  const data = new Uint8Array(await file.arrayBuffer());
  const doc = await pdfjsLib.getDocument({ data, isEvalSupported: false }).promise;
  const out = [];
  for (let p = 1; p <= doc.numPages; p++) {
    onProgress && onProgress(p, doc.numPages);
    const page = await doc.getPage(p);
    const tc = await page.getTextContent();
    const items = tc.items.filter(i => i.str !== '').map(i => ({ x: i.transform[4], y: i.transform[5], w: i.width, s: i.str }));
    items.sort((a, b) => b.y - a.y || a.x - b.x);
    const lines = [];
    for (const it of items) {
      const L = lines[lines.length - 1];
      if (L && Math.abs(L.y - it.y) <= 2.2) L.items.push(it); else lines.push({ y: it.y, items: [it] });
    }
    for (const L of lines) {
      L.items.sort((a, b) => a.x - b.x);
      let text = '', prevEnd = null, x0 = null;
      for (const it of L.items) {
        if (x0 === null && it.s.trim() !== '') x0 = it.x;
        if (prevEnd !== null && it.x - prevEnd > 1.5 && !/\s$/.test(text) && !/^\s/.test(it.s)) text += ' ';
        text += it.s; prevEnd = it.x + it.w;
      }
      out.push({ page: p, x0: x0 === null ? 0 : x0, text: text.replace(/\s+/g, ' ').trim() });
    }
  }
  return out;
}

/* 줄 끝의 숫자 덩어리를 떼어내 {label, tokens} 로 */
const NUMISH = /^[()△\-,\d.%]+$/;
function splitLine(text) {
  const t = text.split(' ').filter(Boolean); const nums = [];
  while (t.length && (NUMISH.test(t[t.length - 1]) || t[t.length - 1] === 'N' || t[t.length - 1] === 'Y')) nums.unshift(t.pop());
  return { label: t.join(' '), nums };
}
function amt(tok) {
  if (tok == null) return null; const neg = /△|^\(?-/.test(tok);
  const d = tok.replace(/[^\d]/g, ''); if (d === '') return null; return (neg ? -1 : 1) * parseInt(d, 10);
}
const firstAmt = nums => { const t = nums.find(x => /\d/.test(x)); return t == null ? null : amt(t); };
const normName = s => String(s || '').replace(/[\s·ㆍ・]/g, '');

function detectDoc(lines) {
  const head = lines.slice(0, 30).map(l => l.text.replace(/\s/g, '')).join('|');
  if (head.includes('세출예산사업명세서')) return 'budget';
  if (head.includes('통계목별조회')) return 'ledger';
  if (head.includes('세출예산') && head.includes('사업명세서')) return 'budget';
  return null;
}

/* ===== 합본예산서(세출예산사업명세서, 천원) ===== */
const FUND_LINE = /^\(?([가-힣])\)?\s+(△?[\d,]+)(?:\s+△?[\d,]+){0,2}\)?$/;   // 재원 줄: 「국 162,630」, 추경은 「시 84,125 79,125 5,000」(예산액·기정액·증감)
function parseBudgetDoc(lines) {
  const SKIP = /^(부서|정책|단위)\s*:|부서ㆍ정책|경정액|^예산액|전년도예산액|^- ?\d+ ?-$|^\(단위|^전년도$|^기 ?정 ?액$|^세 ?출 ?예 ?산 ?사 ?업/;
  const entries = new Map(); const order = [];
  // 편성목(3자리 코드) 줄의 들여쓰기 = xMok
  let xMok = null;
  for (const l of lines) { if (/^\d{3}\s+\S/.test(l.text) && splitLine(l.text).nums.length) { xMok = l.x0; break; } }
  if (xMok == null) throw new Error('편성목(201 일반운영비 등) 줄을 찾지 못했습니다. 세출예산사업명세서 PDF가 맞는지 확인하세요.');
  const funds = new Map(); let to = null;   // to: 바로 앞에 나온 사업·편성목의 재원을 담을 곳
  // 재원 줄은 모두 같은 세로 위치에 있다. 산출내역에도 글자 하나로 시작하는 줄이 있어서 글자만으로 고르지 않는다
  const at = {}; for (const l of lines) { const m = l.x0 > xMok + 100 && l.text.match(FUND_LINE); if (m && /[국균기도시군구]/.test(m[1])) { const k = Math.round(l.x0); at[k] = (at[k] || 0) + 1; } }
  const xFund = +(Object.entries(at).sort((a, b) => b[1] - a[1])[0] || [NaN])[0];
  const whole = {}, depts = []; let dept = '';           // 여러 과가 한 파일에 든 예산서: 쪽마다 있는 ‘부서:’ 줄로 나눈다
  const stack = []; let cur = null, mok = null, block = 'base', lastParent = '', lastDetail = null, prevHeader = null;
  let sub = null, lab = null;   // sub: 세목마다 산출내역의 이름(d[].t)과 그 밑에 적힌 재원(d[].f). 한 사업 안에서도 산출내역마다 재원이 다를 수 있다
  for (const l of lines) {
    const t = l.text; if (!t) continue; const dl = t.match(/^부서\s*:\s*(\S+)/); if (dl) { dept = dl[1]; if (!depts.includes(dept)) depts.push(dept); }
    if (SKIP.test(t)) continue;
    const fl = Math.abs(l.x0 - xFund) < 4 && t.match(FUND_LINE);
    if (fl) { if (!to && sub && lab) to = lab.f = lab.f || {}; if (to) to[fl[1]] = (to[fl[1]] || 0) + amt(fl[2]) * 1000; continue; }
    if (/^\(?[국균도시]\s/.test(t) || /^[국균도시]$/.test(t)) continue;        // 재원(국·도·시) 줄
    const { label, nums } = splitLine(t);
    if (!label) continue;
    if (sub && l.x0 > xMok + 6) {                                                                   // 산출내역 줄: 이름만 모으고(오른쪽에 있는 산출기초 줄은 제외) 아래에서 이어서 읽는다
      to = null; const s = label.replace(/(^|\s+)\d[\d,]*\s*원(?![가-힣]).*$/, '').trim();
      if (s && l.x0 < xMok + 60 && !/^(본예산|추경)/.test(s)) { if (lab && !lab.f && !/^([○o◦●▪■□※*ㆍ·<[(-]|(\d+|[가나다라마바사아자차카타파하])[.)])/.test(s)) lab.t += ' ' + s; else sub.d.push(lab = { t: s, blk: block }); }
    } else if (sub) sub = lab = null;
    if (l.x0 < 50) { if (nums.length) to = whole; continue; }                                      // 부서·제목 (과 전체의 재원은 어느 것이 자체 재원인지 볼 때만 쓴다)
    const first = label.charAt(0);
    if (first === '○' || (first === 'o' && l.x0 >= xMok + 12)) {                  // 산출내역
      to = null; if (!cur) continue; const lvl = first === '○' ? 1 : 2; const text = label.slice(1).trim();
      if (lvl === 1) lastParent = text;
      lastDetail = { lvl, text, parent: lvl === 2 ? lastParent : '', amt: firstAmt(nums), blk: block };
      cur.raw.push(lastDetail); prevHeader = null; continue;
    }
    if (l.x0 > xMok + 12 && cur && lastDetail) {                                  // 산출내역 줄바꿈·산출기초
      if (/\d+원\*|\*\d/.test(label)) { /* 산출기초 */ } else lastDetail.text = (lastDetail.text + (/\s$/.test(lastDetail.text) ? '' : '') + label).trim();
      if (nums.length && lastDetail.amt == null) lastDetail.amt = firstAmt(nums);
      if (nums.length && lastDetail.amt != null && /\d+원\*|\*\d/.test(label)) lastDetail.amt = firstAmt(nums);
      continue;
    }
    if (/^(본예산|추경)/.test(label)) { block = label.startsWith('본예산') ? 'base' : 'chg'; lastParent = ''; lastDetail = null; continue; }
    let m;
    if ((m = label.match(/^(\d{3})\s+(.+)$/)) && nums.length) { mok = { code: m[1], name: m[2] }; prevHeader = null; lastDetail = null; to = null;
      const top = stack[stack.length - 1]; if (top) { const b = top.by[m[1]] = top.by[m[1]] || { a: 0, f: {} }; b.a += (firstAmt(nums) || 0) * 1000; to = b.f; } continue; }
    if ((m = label.match(/^(\d{2})\s+(.+)$/)) && nums.length && mok && stack.length) {
      const biz = stack[stack.length - 1];
      const unit = stack.length > 1 ? stack[stack.length - 2].name : '', path = [dept, unit, biz.name].join('|');
      const code = mok.code + m[1]; const key = path + '|' + code;
      cur = { biz: biz.name, unit, dept, mok: mok.name, code, name: m[2], amount: (firstAmt(nums) || 0) * 1000, raw: [] };
      if (Object.keys(biz.f).length) { const was = funds.get(path); funds.set(path, { biz: biz.name, dept, f: biz.f, by: biz.by, sub: biz.sub, prev: was && (was.f === biz.f ? was.prev : was) }); } to = null; lab = null; sub = biz.sub[code] = { a: cur.amount, d: [] };
      if (!entries.has(key)) order.push(key); entries.set(key, cur);   // 같은 줄이 또 나오면(본예산서 뒤에 추경 예산서) 뒤의 것을 쓴다
      block = 'base'; lastParent = ''; lastDetail = null; prevHeader = null; continue;
    }
    // 정책·단위·세부사업 머리줄
    if (nums.length && l.x0 < xMok - 3) {
      while (stack.length && stack[stack.length - 1].x0 >= l.x0 - 0.5) stack.pop();
      const node = { x0: l.x0, name: label, f: {}, by: {}, sub: {} }; to = node.f; stack.push(node); prevHeader = node; cur = null; mok = null; lastDetail = null; continue;
    }
    if (!nums.length && prevHeader && Math.abs(l.x0 - prevHeader.x0) < 1.5) {    // 긴 세부사업명 줄바꿈
      prevHeader.name = (prevHeader.name + label).replace(/\s+/g, ' '); continue;
    }
  }
  // 산출내역 확정 (추경 값이 본예산 값을 덮어씀)
  const result = [];
  for (const key of order) {
    const e = entries.get(key); const map = new Map();
    for (const d of e.raw) { const k = d.parent + '/' + normName(d.text); map.set(k, { ...d }); }
    const details = [...map.values()];
    const parents = new Set(details.filter(d => d.lvl === 2).map(d => d.parent));
    e.leaves = details.filter(d => d.lvl === 2 || (d.lvl === 1 && !parents.has(d.text))).filter(d => d.amt != null)
      .map(d => ({ text: d.text, parent: d.parent, amount: d.amt * 1000 }));
    delete e.raw; result.push(e);
  }
  const title = lines.slice(0, 6).map(l => l.text).find(t => /추경|본예산|예산/.test(t) && /20\d\d/.test(t)) || '';
  const dm = lines.slice(0, 12).map(l => l.text.match(/부서\s*:\s*([^\s]+)/)).find(Boolean);
  // 본예산 0, 추경은 회차. 한 파일에 함께 있으면 마지막 회차
  const rk = lines.reduce((a, l) => { const m = l.x0 < 60 && /20\d\d\s*년도/.test(l.text) && l.text.match(/추\s*경\s*(?:예산)?\s*(\d+)?|(\d+)\s*회\s*추(?:경|가경정)/); return m ? Math.max(a, +(m[1] || m[2] || 1)) : a; }, 0);
  return { kind: 'budget', rk, entries: result, title, dept: dm ? dm[1] : '', depts, funds: [...funds.values()],
    own: ['구', '군', '시'].find(ch => whole[ch] || [...funds.values()].some(x => x.f[ch])) || '시' };   // 자체 재원의 글자: 자치구 예산서의 ‘시’는 시도비
}
/* 여러 과가 함께 든 예산서면 한 과만 남긴다: 지금 장부의 과가 있으면 그 과, 없으면 고르게 한다 */
async function budgetOneDept(doc) {
  if (doc.depts.length < 2) return doc;
  const d = doc.depts.includes(S.dept) ? S.dept : await new Promise(resolve => {
    let done = false; const fin = v => { if (done) return; done = true; closeDlg(); resolve(v); };
    openDlg(`<h3>어느 과 예산을 읽을까요?</h3><p class="sub" style="margin:0 0 10px">이 예산서에는 ${doc.depts.length}개 과가 함께 들어 있습니다. 고른 과의 사업만 읽습니다.</p>
      <select id="bd-sel" class="fsel" style="width:100%">${doc.depts.map(x => `<option>${esc(x)}</option>`).join('')}</select>
      <div class="row" style="justify-content:flex-end;margin-top:14px"><button class="btn" data-bd="">취소</button><button class="btn primary" data-bd="ok">이 과만 읽기</button></div>`, d => {
      d.onclose = () => { if (!done) { done = true; resolve(''); } };
      d.onclick = ev => { const b = ev.target.closest('[data-bd]'); if (b) fin(b.dataset.bd ? $('#bd-sel', d).value : ''); };
    });
  });
  return d ? { ...doc, dept: d, entries: doc.entries.filter(e => e.dept === d), funds: doc.funds.filter(x => x.dept === d) } : null;
}

/* 공공운영비 산출내역에서 전기·상하수도·통신 예산 추정 */
function utilBudgetFromBudget(doc, biz) {
  // 공공운영비(20102)의 산출내역에서 전기·상하수도·통신 항목을 합산. biz 를 주면 그 사업만, 없으면 모든 사업(다른 과 포함)
  const out = { elec: 0, water: 0, tel: 0, found: false };
  if (!biz && doc.entries.some(x => x.code === '20102' && normName(x.biz) === normName('문화유적지 보존관리'))) biz = '문화유적지 보존관리';   // 기존 장부와 같은 결과를 내기 위한 호환 처리
  const es = doc.entries.filter(x => x.code === '20102' && (!biz || normName(x.biz) === normName(biz))); if (!es.length) return out;
  for (const e of es) for (const d of e.leaves || []) {
    if (/전기요금/.test(d.text)) { out.elec += d.amount; out.found = true; }
    else if (/상하수도/.test(d.text)) { out.water += d.amount; out.found = true; }
    else if (/통신요금|인터넷\s*사용료/.test(d.text)) { out.tel += d.amount; out.found = true; }
  }
  return out;
}

function findEntry(doc, l) {
  const nb = normName(l.biz);
  return doc.entries.find(e => normName(e.biz) === nb && e.code === l.code) ||
    doc.entries.find(e => e.code === l.code && (normName(e.biz).includes(nb) || nb.includes(normName(e.biz))) && nb.length > 3);
}
