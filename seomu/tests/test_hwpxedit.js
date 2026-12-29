// node seomu/tests/test_hwpxedit.js — 한글 문서 본문에서 글자를 읽고 가리는 부분
const fs = require('fs'), path = require('path');
const m = new Function(fs.readFileSync(path.join(__dirname, '../shared/hwpxedit.js'), 'utf8') + ';return {hwpxText,hwpxMask,maskText,jpegTurn,withTurn,replaceManifestItemAttrs};')();
let bad = 0, n = 0; const eq = (name, a, e) => { n++; if (JSON.stringify(a) !== JSON.stringify(e)) { bad++; console.log('NG ', name, JSON.stringify(a), '≠', JSON.stringify(e)); } };
const p = t => `<hp:p id="0"><hp:run charPrIDRef="1"><hp:t>${t}</hp:t></hp:run></hp:p>`, tc = (t, c = 0, r = 0) => `<hp:tc><hp:subList>${p(t)}</hp:subList><hp:cellAddr colAddr="${c}" rowAddr="${r}"/><hp:cellSpan colSpan="1" rowSpan="1"/></hp:tc>`;
const xml = `<?xml version="1.0" encoding="UTF-8"?><hs:sec>${p('담당 홍길동 &amp; 010-1234-5678')}<hp:p><hp:run><hp:t>위 </hp:t><hp:tbl><hp:tr>${tc('성  명')}${tc('김영희', 1)}</hp:tr><hp:tr>${tc('주민번호', 0, 1)}${tc('900101-<hp:tab width="1"/>1234567', 1, 1)}</hp:tr></hp:tbl><hp:t>아래&#44;끝</hp:t></hp:run></hp:p><hp:p><hp:run><hp:t/></hp:run></hp:p></hs:sec>`;
const t = m.hwpxText(xml);
eq('읽는 차례', t.full, '담당 홍길동 & 010-1234-5678\n위 성  명\t김영희\t\n주민번호\t900101- 1234567\t\n아래,끝\n\n');
eq('표의 칸', t.tables.map(x => x.map(c => [t.full.slice(c.s, c.e), c.row, c.col])), [[['성  명', 0, 0], ['김영희', 0, 1], ['주민번호', 1, 0], ['900101- 1234567', 1, 1]]]);
const u = m.hwpxText(`<hs:sec><hp:p><hp:run><hp:ctrl><hp:fieldBegin type="HYPERLINK"><hp:parameters cnt="1"><hp:stringParam name="Command">mailto\\:hong@korea.kr;1;0;0;</hp:stringParam></hp:parameters></hp:fieldBegin></hp:ctrl><hp:t>메일</hp:t><hp:pic><hp:shapeComment>그림입니다. 원본 그림의 이름: 홍길동.jpg</hp:shapeComment></hp:pic></hp:run></hp:p></hs:sec>`);
eq('링크 주소와 그림 설명도 읽기', u.full, 'mailto\\:hong@korea.kr;1;0;0;\n메일\n그림입니다. 원본 그림의 이름: 홍길동.jpg\n\n');
const at = s => { const i = t.full.indexOf(s); return [i, i + s.length]; };
const out = m.hwpxMask(xml, t, [at('홍길동'), at('010-1234-5678'), at('김영희'), at('900101- 1234567')]);
eq('가린 뒤 글', m.hwpxText(out).full, t.full.replace('홍길동', '***').replace('010-1234-5678', '***-****-****').replace('김영희', '***').replace('900101- 1234567', '******- *******'));
eq('표시(태그)는 그대로', out.replace(/<[^>]*>/g, m => m).match(/<[^>]*>/g), xml.match(/<[^>]*>/g)); eq('길이도 그대로', out.length, xml.length);
eq('가릴 것이 없으면 원문', m.hwpxMask(xml, t, []), xml);
eq('목록 고치기', m.replaceManifestItemAttrs('<a:item id="i" href="BinData/a.bmp" media-type="image/bmp" x="1"/>', 'BinData/a.bmp', 'BinData/a.png', 'image/png'), '<a:item id="i" href="BinData/a.png" media-type="image/png" x="1"/>');
const j = Uint8Array.from([0xff, 0xd8, 0xff, 0xdb, 0, 4, 1, 2, 0xff, 0xda, 0, 2]); for (const k of [1, 3, 6, 8]) { const w = m.withTurn(j, k), r = m.jpegTurn(w); eq('방향 ' + k, [r.turn, [...r.raw]], [k, [...j]]); }
console.log(bad ? `HWPXEDIT FAIL ${bad}/${n}` : `HWPXEDIT OK (${n})`); process.exit(bad ? 1 : 0);
