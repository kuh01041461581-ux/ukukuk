/* 한글 문서(.hwpx) 안의 사진과 글자를 손볼 때 같이 쓰는 것 (이미지 압축, 얼굴·개인정보 블러) */
const getExt = p => ((p.match(/\.([a-zA-Z0-9]+)$/) || [])[1] || '').toLowerCase();
const SRC_MIME = { jpg: 'image/jpeg', jpeg: 'image/jpeg', png: 'image/png', bmp: 'image/bmp', gif: 'image/gif', tif: 'image/tiff', tiff: 'image/tiff' };

// ───────── 매니페스트(content.hpf) 읽기 ─────────
async function readManifest(zip) {
  const res = { hpfPath: null, text: null, pathToItem: {} };
  for (const p of Object.keys(zip.files)) {
    if (/(^|\/)content\.hpf$/i.test(p)) { res.hpfPath = p; break; }
  }
  if (!res.hpfPath) return res;
  res.text = await zip.files[res.hpfPath].async('string');
  let doc = null;
  try {
    doc = new DOMParser().parseFromString(res.text, 'application/xml');
    if (doc.getElementsByTagName('parsererror').length) doc = null;
  } catch (e) { doc = null; }
  if (!doc) return res;
  const lowerMap = {};
  for (const p of Object.keys(zip.files)) lowerMap[p.toLowerCase()] = p;
  for (const item of Array.from(doc.getElementsByTagName('*')).filter(el => el.localName === 'item')) {
    const href = item.getAttribute('href') || '';
    if (!/^bindata\//i.test(href)) continue;
    const actual = lowerMap[href.toLowerCase()];
    if (!actual) continue;
    res.pathToItem[actual.toLowerCase()] = { id: item.getAttribute('id'), href, actualPath: actual };
  }
  return res;
}

// 원본 텍스트에서 해당 href의 item 태그의 href/media-type 값만 치환 (나머지는 바이트 그대로)
function replaceManifestItemAttrs(text, oldHref, newHref, newMediaType) {
  const esc = oldHref.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const m = text.match(new RegExp('<[^>]*\\shref="' + esc + '"[^>]*/?>'));
  if (!m) return text;
  let tag = m[0].replace(`href="${oldHref}"`, `href="${newHref}"`);
  if (/\smedia-type="[^"]*"/.test(tag)) tag = tag.replace(/(\smedia-type=")[^"]*(")/, `$1${newMediaType}$2`);
  return text.slice(0, m.index) + tag + text.slice(m.index + m[0].length);
}

function isAnimatedGif(data) {
  let n = 0;
  for (let i = 0; i < data.length - 3; i++) {
    if (data[i] === 0x21 && data[i + 1] === 0xF9 && data[i + 2] === 0x04) { if (++n > 1) return true; }
  }
  return false;
}

/* 휴대폰 사진에는 '돌려서 보라'는 표시(EXIF 방향)가 붙는다. 표시를 떼고 픽셀만 줄인 뒤 같은 표시를 다시 붙여야
   문서 안에서 보이던 방향이 그대로 남는다. { turn: 1~8, raw: 표시를 뗀 자료 } */
function jpegTurn(d) {
  const v = new DataView(d.buffer, d.byteOffset, d.byteLength);
  try {
    for (let i = 2; i < d.length - 4 && d[i] === 0xFF;) {
      const m = d[i + 1], len = v.getUint16(i + 2);
      if (m === 0xDA) break;
      if (m === 0xE1 && d[i + 4] === 0x45 && d[i + 5] === 0x78 && d[i + 6] === 0x69 && d[i + 7] === 0x66) {
        const t = i + 10, le = d[t] === 0x49, at = t + v.getUint32(t + 4, le);
        for (let k = 0, n = v.getUint16(at, le); k < n; k++) {
          const e = at + 2 + k * 12;
          if (v.getUint16(e, le) !== 0x0112) continue;
          const turn = v.getUint16(e + 8, le);
          if (turn < 2 || turn > 8) return { turn: 1, raw: d };
          const raw = new Uint8Array(d.length - len - 2);
          raw.set(d.subarray(0, i)); raw.set(d.subarray(i + 2 + len), i);
          return { turn, raw };
        }
      }
      i += 2 + len;
    }
  } catch (e) {}
  return { turn: 1, raw: d };
}
function withTurn(jpg, turn) {
  if (turn === 1) return jpg;
  const seg = [0xFF, 0xE1, 0, 34, 0x45, 0x78, 0x69, 0x66, 0, 0, 0x4D, 0x4D, 0, 0x2A, 0, 0, 0, 8, 0, 1, 1, 0x12, 0, 3, 0, 0, 0, 1, 0, turn, 0, 0, 0, 0, 0, 0];
  const out = new Uint8Array(jpg.length + seg.length);
  out.set(jpg.subarray(0, 2)); out.set(seg, 2); out.set(jpg.subarray(2), 2 + seg.length);
  return out;
}


/* 압축을 풀어 준다. 한글 문서가 아니거나 깨졌으면 무엇을 하면 되는지 적어서 던진다 */
async function openHwpx(file) {
  await seomuNeed('jszip');
  const head = new Uint8Array(await file.slice(0, 4).arrayBuffer());
  if (head[0] === 0xD0 && head[1] === 0xCF) throw new Error('이름만 .hwpx이고 속은 옛 형식(.hwp)입니다. 한글에서 열어 [다른 이름으로 저장]을 눌러 HWPX로 저장해 주세요.');
  let zip; try { zip = await JSZip.loadAsync(file); } catch (e) { throw new Error('파일이 손상되었거나 한글 문서(.hwpx)가 아닙니다. 한글에서 열리는지 먼저 확인해 주세요.'); }
  if (!Object.keys(zip.files).some(p => /^contents\//i.test(p))) throw new Error('한글 문서(.hwpx)가 아닙니다. 한글에서 열리는지 먼저 확인해 주세요.');
  return zip;
}

/* 본문 XML에서 글자만 읽는 차례로 뽑는다. full 의 k번째 글자가 원문 at[k] = [시작, 끝] 자리에 있다(사이 띄움은 null).
   문단이 바뀌면 줄바꿈, 같은 줄의 표 칸 사이는 탭 하나로 이어 '성명 | 홍길동' 같은 칸도 함께 읽히게 한다.
   링크 주소(stringParam)와 그림 설명(shapeComment: 원본 파일 이름이 남는다)도 한 줄씩 읽는다.
   tables = 표마다 칸 목록 [{ s, e, row, col, span }] (s~e 는 full 에서의 자리)
   차트(Chart/*.xml)는 글자가 든 이름이 달라 tags 로 알려 준다 */
function hwpxText(xml, tags) {
  const full = [], at = [], tables = [], re = /<(\/?)(?:[\w-]+:)?([\w-]+)[^>]*?(\/?)>|([^<]+)/g, last = () => full[full.length - 1];
  const gap = c => { full.push(c); at.push(null); }, line = () => { if (full.length && last() !== '\n') gap('\n'); };
  const ENT = { lt: '<', gt: '>', amp: '&', quot: '"', apos: "'" }, open = [], cell = [];
  const num = (tag, k) => +((tag.match(new RegExp('\\s' + k + '="(\\d+)"')) || [])[1] || 0);
  let m, inT = 0;
  while ((m = re.exec(xml))) {
    if (m[4] !== undefined) {
      if (!inT) continue;
      const seg = /&(#x[0-9a-f]+|#\d+|\w+);|[\s\S]/gi; let c;
      while ((c = seg.exec(m[4]))) {
        const s = m.index + c.index, e = s + c[0].length;
        const ch = c[1] ? (c[1][0] === '#' ? String.fromCodePoint(c[1][1] === 'x' || c[1][1] === 'X' ? parseInt(c[1].slice(2), 16) : +c[1].slice(1)) : ENT[c[1]] || c[0]) : c[0];
        for (const u of ch) { full.push(u.length === 1 ? u : '\u25A1'); at.push([s, e]); }
      }
      continue;
    }
    const close = m[1], tag = m[2], self = m[3];
    if (tags ? tags.test(tag) : tag === 't') { if (!self) { inT += close ? -1 : 1; if (tags) line(); } }
    else if (tag === 'stringParam' || tag === 'shapeComment') { if (!self) { inT += close ? -1 : 1; line(); } }
    else if (inT && !close && /^(tab|nbSpace|fwSpace)$/.test(tag)) gap(' ');
    else if (inT && !close && tag === 'lineBreak') gap('\n');
    else if (tag === 'p' && !close) { if (full.length && !/\s/.test(last())) gap('\n'); }
    else if (tag === 'p' && close && !self) gap('\n');
    else if (tag === 'tbl' && !self) { if (close) { const t = open.pop(); if (t && t.length) tables.push(t); } else open.push([]); }
    else if (tag === 'tc' && !close) cell.push({ s: full.length, e: 0, row: 0, col: 0, span: 1 });
    else if (tag === 'cellAddr' && cell.length) Object.assign(cell[cell.length - 1], { row: num(m[0], 'rowAddr'), col: num(m[0], 'colAddr') });
    else if (tag === 'cellSpan' && cell.length) cell[cell.length - 1].span = num(m[0], 'colSpan') || 1;
    else if (tag === 'tc' && close) {
      while (full.length && at[at.length - 1] === null && last() === '\n') { full.pop(); at.pop(); }
      const c = cell.pop(), t = open[open.length - 1]; if (c) { c.e = Math.max(c.s, full.length); if (t) t.push(c); }
      gap('\t');
    }
    else if (tag === 'tr' && close) gap('\n');
  }
  return { full: full.join(''), at, tables };
}
/* 찾은 자리의 글자와 숫자만 * 로 바꾼다. 글자 수와 나머지 원문은 그대로라 줄 나눔과 서식이 흐트러지지 않는다 */
const maskText = s => s.replace(/[\p{L}\p{N}]/gu, '*');
function hwpxMask(xml, text, ranges) {
  const hit = new Map();
  ranges.forEach(([s, e]) => { for (let k = s; k < e; k++) if (text.at[k] && /[\p{L}\p{N}]/u.test(text.full[k])) hit.set(text.at[k][0], text.at[k][1]); });
  let out = '', pos = 0;
  [...hit].sort((a, b) => a[0] - b[0]).forEach(([s, e]) => { out += xml.slice(pos, s) + '*'; pos = e; });
  return out + xml.slice(pos);
}
