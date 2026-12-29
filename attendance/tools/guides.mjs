// 사용 안내서 만들기: 실제 화면을 찍어(guide-shots.mjs) A4 안내서 PDF 와 쪽별 그림을 docs/ 에 만듭니다. (Playwright 필요)
//   node tools/guides.mjs          화면부터 새로 찍어 만들기
//   node tools/guides.mjs --keep   찍어 둔 화면을 다시 씀 (글만 고쳤을 때)
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { createRequire } from 'node:module';
import { ROOT, capture } from './guide-shots.mjs';

const { chromium } = createRequire(import.meta.url)('playwright');
const SHOTS = path.join(os.tmpdir(), 'attendance-guide-shots'), OUT = path.join(ROOT, 'docs'), SITE = 'http://guide.local';

const CSS = `
@page{size:210mm 297mm;margin:0}
*{box-sizing:border-box}
body{margin:0;background:#fff;color:#1b1f24;font-family:"Pretendard Variable",sans-serif;font-size:11.5pt;line-height:1.5;letter-spacing:-.01em;word-break:keep-all;overflow-wrap:anywhere}
.page{width:210mm;height:297mm;padding:11mm 15mm 9mm;display:flex;flex-direction:column;break-after:page;overflow:hidden}
.hd,.ft{display:flex;justify-content:space-between;color:#6b7280;font-size:9.5pt}
.hd{padding-bottom:2.6mm;border-bottom:1px solid #d9dce0}.ft{padding-top:2.6mm}
main{flex:1;min-height:0}
h1{font-size:23pt;font-weight:750;letter-spacing:-.035em;line-height:1.25;margin:6mm 0 1mm}
h2{font-size:14.5pt;font-weight:700;letter-spacing:-.02em;margin:6mm 0 2.5mm}
.sub{color:#4b5563;font-size:12.5pt;margin:0 0 5mm}
p{margin:0 0 2mm}
b{font-weight:700}
.row{display:flex;gap:7mm;align-items:flex-start}.row>*{min-width:0}.grow{flex:1}
.half>*{flex:1 1 0}
.shot{display:block;border:1px solid #cfd3d8;border-radius:2.4mm;max-width:100%}
.mid{margin:0 auto}
.leg{list-style:none;margin:0;padding:0}
.leg li{display:flex;gap:2.4mm;margin:0 0 2.2mm;line-height:1.45}
.leg .n{flex:none;width:6mm;height:6mm;border-radius:50%;background:#e01b1b;color:#fff;font-weight:700;font-size:9.5pt;line-height:6mm;text-align:center;margin-top:.2mm}
.gap{margin-top:3mm}
.two{columns:2;column-gap:7mm}.two li{break-inside:avoid}
.box{border:1px solid #cfd3d8;border-radius:2.4mm;background:#f7f7f8;padding:3.4mm 4.4mm;margin:4mm 0 0}
.box h3{margin:0 0 1.4mm;font-size:12.5pt;font-weight:700}.box ul{margin:0;padding-left:5mm}.box li{margin:0 0 1mm}.box p:last-child{margin:0}
.imp{border:1.5px solid #0067c0;background:#fff}
.cap{font-weight:700;font-size:12.5pt;margin:0 0 2mm}
table{border-collapse:collapse;width:100%}
th,td{border:1px solid #cfd3d8;padding:1.8mm 2.8mm;text-align:left;vertical-align:top}
th{background:#f0f1f3;font-weight:650}
.p{color:#2b7a4b;font-weight:700}.l{color:#a96100;font-weight:700}.a{color:#b3261e;font-weight:700}.mut{color:#6b7280}
.chat{border:1px solid #cfd3d8;border-radius:3mm;background:#f7f7f8;padding:4mm}
.bubble{background:#fff;border:1px solid #d9dce0;border-radius:3mm;padding:3mm 4mm;white-space:pre-line;display:inline-block}.bubble u{color:#0067c0}
.flow{display:grid;grid-template-columns:repeat(3,1fr);gap:4mm}
.flow section{border:1px solid #cfd3d8;border-radius:2.4mm;padding:3.6mm 4.2mm}.flow h3{margin:0 0 2mm;font-size:13pt;font-weight:700}
.flow ol{margin:0;padding:0;list-style:none}.flow li{display:flex;gap:2.4mm;padding:1.5mm 0;border-top:1px solid #e3e5e8}.flow li span:last-child{margin-left:auto;color:#6b7280;white-space:nowrap}
.num{flex:none;width:6mm;height:6mm;border-radius:50%;background:#0067c0;color:#fff;font-weight:700;font-size:9.5pt;line-height:6mm;text-align:center}
/* 출석하시는 분용: 큰 글씨 */
.big{font-size:15pt;line-height:1.5}.big h1{font-size:30pt;margin-top:7mm}.big .sub{font-size:16.5pt;margin-bottom:6mm}.big h2{font-size:19pt}.big .cap{font-size:17pt}
.big .leg li{gap:3mm;margin-bottom:3mm}.big .leg .n{width:8mm;height:8mm;line-height:8mm;font-size:12.5pt}
.big .box{padding:4.4mm 5.4mm;margin-top:5mm}.big .box h3{font-size:17pt}.big .box ul{padding-left:6.5mm}.big .box li{margin-bottom:1.8mm}
.big th,.big td{padding:2.7mm 3.4mm}.big .hd,.big .ft{font-size:10.5pt}
.step{display:flex;gap:5mm;align-items:flex-start;padding:4.4mm 0;border-top:1px solid #d9dce0}.step:first-of-type{border-top:0;padding-top:0}
.step .num{width:13mm;height:13mm;line-height:13mm;font-size:20pt}.step b{display:block;font-size:19pt;letter-spacing:-.03em;line-height:1.3}
.write{height:12mm;border-bottom:1px solid #6b7280;display:flex;align-items:flex-end;padding-bottom:1.4mm}
`;

// ── 조각 ──
const shot = (name, mm, cls = '') => `<img class="shot ${cls}" style="width:${mm}mm" src="${SITE}/shots/${name}.png" alt="">`;
const leg = (items, cls = '') => `<ul class="leg ${cls}">${items.map((t, i) => `<li><span class="n">${i + 1}</span><span>${t}</span></li>`).join('')}</ul>`;
const box = (title, items, cls = '') => `<div class="box ${cls}"><h3>${title}</h3>${Array.isArray(items) ? `<ul>${items.map((x) => `<li>${x}</li>`).join('')}</ul>` : `<p>${items}</p>`}</div>`;
const table = (head, rows, widths = []) => `<table>${head ? `<tr>${head.map((x, i) => `<th${widths[i] ? ` style="width:${widths[i]}mm"` : ''}>${x}</th>`).join('')}</tr>` : ''}${rows.map((r) => `<tr>${r.map((x) => `<td>${x}</td>`).join('')}</tr>`).join('')}</table>`;
const beside = (picture, text) => `<div class="row"><div style="flex:none">${picture}</div><div class="grow">${text}</div></div>`;
const col = (cap, name, mm, items) => `<div>${cap ? `<div class="cap">${cap}</div>` : ''}${shot(name, mm, 'mid')}<div class="gap">${leg(items)}</div></div>`;
const chat = (msg) => `<div class="chat"><div class="bubble">${msg.trim().replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/^(.*)$/m, '<b>$1</b>').replace(/https?:\/\/\S+/, '<u>https://○○○○.workers.dev/c/○○○○○○</u>')}</div></div>`;

// ═══════════ 출석하시는 분 ═══════════
const attendee = (msg) => [
  ['출석하는 방법', '카카오톡으로 받은 링크를 누르면 됩니다', `
    <div class="step"><span class="num">1</span><div><b>교육장에 와서 링크를 누릅니다</b>카카오톡으로 받은 출석 링크입니다. 매주 같은 링크를 씁니다.</div></div>
    <div class="step"><span class="num">2</span><div><b>처음 한 번만 이름을 등록합니다</b>소속 단체, 본인 이름, 전화번호 뒤 4자리를 넣습니다.</div></div>
    <div class="step"><span class="num">3</span><div><b>다음부터는 링크만 누르면 끝입니다</b>이름을 다시 고르지 않아도 저절로 출석됩니다.</div></div>
    <h2>카카오톡으로 이런 글이 옵니다</h2>${chat(msg)}
    ${box('꼭 지켜 주세요', ['늘 <b>카카오톡에서</b> 링크를 눌러 여세요.', '위치를 허용할지 물으면 <b>[허용]</b>을 눌러 주세요.', '휴대폰 한 대에는 <b>본인 한 분만</b> 등록됩니다.'], 'imp')}`],
  ['처음 한 번만: 이름 등록하기', '위에서부터 차례로 누르면 다음 칸이 나타납니다', `<div class="row half">
    ${col('먼저', 'a-group', 66, ['<b>소속 단체</b>를 누릅니다'])}
    ${col('그다음', 'a-phone', 66, ['<b>본인 이름</b>을 누릅니다', '<b>전화번호 뒤 4자리</b>를 넣습니다', '<b>[등록하고 출석하기]</b>를 누릅니다'])}</div>`],
  ['이 화면이 보이면 끝입니다', '도장과 본인 이름이 보이면 화면을 닫으셔도 됩니다', `<div class="row half">
    ${col('처음 등록한 날', 'a-done', 71, ['<b>출석되었습니다</b>라고 나옵니다'])}
    ${col('그다음 주부터', 'a-auto', 71, ['링크만 누르면 <b>저절로</b> 출석됩니다. 누를 것이 없습니다'])}</div>
    ${box('늦게 오셨을 때', '<b class="l">지각 처리되었습니다</b>라고 나옵니다. 마감되었다고 나오면 담당자에게 말씀해 주세요.')}`],
  ['일찍 오셨을 때', '기다렸다가 다시 누르지 않으셔도 됩니다', `${beside(shot('a-early', 64), `${leg(['출석이 시작되기 전에 누르면 <b>접수</b>라고 나옵니다'])}<p class="gap">시간이 되면 <b>저절로 출석</b>으로 바뀝니다.</p><p>휴대폰을 넣어 두셔도 됩니다.</p>`)}
    <h2>강의가 오전 10시에 시작할 때</h2>${table(['누른 시각', '결과'], [['8시 30분 ~ 9시 30분', '<b>접수</b> (9시 30분에 저절로 출석)'], ['9시 30분 ~ 10시 10분', '<span class="p">출석</span>'], ['10시 10분 ~ 10시 30분', '<span class="l">지각</span>'], ['10시 30분이 지난 뒤', '<span class="a">마감</span> 담당자에게 말씀해 주세요']], [68])}
    <p class="mut gap" style="font-size:12.5pt">담당자가 시간을 바꿀 수 있습니다.</p>`],
  ['위치 권한을 켜 달라고 나올 때', '교육장에 오셨는지 확인하는 데 필요합니다', `<div class="row half">
    ${col('삼성 갤럭시 등', 'a-denied', 67, ['화면에 적힌 <b>순서대로</b> 켭니다', '돌아와서 <b>[위치 다시 확인]</b>을 누릅니다'])}
    ${col('아이폰', 'a-denied-ios', 67, ['화면에 적힌 <b>순서대로</b> 켭니다', '돌아와서 <b>[위치 다시 확인]</b>을 누릅니다'])}</div>
    <p class="gap">어려우시면 담당자에게 휴대폰을 보여 주세요.</p>`],
  ['위치가 잘 안 잡힐 때', '건물 안에서는 위치가 흐리게 잡힐 때가 있습니다', `<div class="row half">
    ${col('이렇게 나오면', 'a-acc', 74, ['<b>창가나 문 앞</b>에서 다시 눌러 봅니다', '그래도 안 되면 <b>[담당자에게 확인 요청]</b>을 누릅니다'])}
    ${col('요청한 뒤', 'a-wait', 74, ['담당자가 확인하면 화면이 <b>저절로</b> 출석으로 바뀝니다'])}</div>
    <p class="gap">화면을 닫아도 요청은 담당자에게 그대로 남아 있습니다.</p>`],
  ['그 밖의 화면', '이런 화면이 나오면 이렇게 하세요', `<div class="row half">
    ${col('휴대폰을 바꾸셨을 때', 'a-other', 74, ['<b>변경 요청</b>을 누릅니다. 담당자가 승인한 뒤 링크를 다시 누르면 됩니다'])}
    ${col('쉬는 날', 'a-off', 74, ['휴강이나 공휴일입니다. 적혀 있는 <b>다음 강의 날</b>에 다시 누르세요'])}</div>`],
  ['자주 묻는 질문', '', `${table(null, [
    ['<b>휴대폰을 안 가져왔어요</b>', '담당자에게 말씀해 주세요. 담당자가 직접 출석으로 넣어 드립니다.'],
    ['<b>링크를 못 찾겠어요</b>', '담당자에게 다시 보내 달라고 하세요. 늘 같은 링크입니다.'],
    ['<b>번호 4자리가 틀렸대요</b>', '담당자가 가진 번호와 다른 경우입니다. 지금 쓰는 번호를 알려 주세요.'],
    ['<b>제 이름이 없어요</b>', '담당자에게 명단에 넣어 달라고 하세요.'],
    ['<b>이름을 잘못 눌러 등록했어요</b>', '담당자에게 말씀해 주세요. 지워 드리면 다시 등록할 수 있습니다.'],
    ['<b>집에서 눌러도 되나요?</b>', '안 됩니다. 교육장에 계셔야 출석됩니다.'],
    ['<b>다른 분 것을 대신 눌러도 되나요?</b>', '안 됩니다. 휴대폰 한 대에는 한 분만 등록됩니다.'],
    ['<b>글씨가 작아요</b>', '화면 오른쪽 위의 <b>[가+]</b>를 누르면 커집니다.'],
  ].map(([q, a]) => [`<div style="width:62mm">${q}</div>`, a]))}
    ${box('담당자 연락처', '<div class="write">이름</div><div class="write">전화</div>')}`],
];

// ═══════════ 담당자 ═══════════
const manager = (msg) => {
  const flow = (title, items) => `<section><h3>${title}</h3><ol>${items.map(([t, page], i) => `<li><span class="num">${i + 1}</span><span>${t}</span><span>${page}쪽</span></li>`).join('')}</ol></section>`;
  return [
    ['출석 관리 사용법', '주소 뒤에 <b>/admin</b>을 붙여 엽니다. PC와 휴대폰 어디서 고쳐도 같은 내용이 보입니다', `
      <div class="flow">${flow('처음 한 번', [['교육 장소 정하기', 2], ['명단 넣기', 3], ['강의 만들기', 5], ['링크 보내기', 7]])}${flow('교육 당일', [['현황 보기', 8], ['요청 처리하기', 8], ['빠진 분 고치기', 9]])}${flow('매달', [['통계 보기', 10], ['출석부 인쇄', 10], ['백업 받아 두기', 13]])}</div>
      <h2>메뉴</h2><div class="row"><div style="flex:none">${shot('p-nav', 58)}</div><div class="grow">${table(null, [
        ['<b>현황</b>', '그날 누가 왔는지 보기, 요청 처리, 링크 보내기'], ['<b>강의</b>', '강의 만들기와 고치기, 쉬는 날'], ['<b>명단</b>', '단체와 구성원, 엑셀로 넣기, 개인 링크'],
        ['<b>출석 수정</b>', '직접 출석·지각·결석 넣기'], ['<b>통계</b>', '출석률, 엑셀(CSV), 출석부, 확인이 필요한 기록'], ['<b>설정</b>', '출석 시간, 교육 장소, 백업']])}
        <p class="mut gap">휴대폰에서는 같은 메뉴가 화면 아래에 있습니다.</p></div></div>
      <h2>처음 열면 준비 순서가 나옵니다</h2>${shot('p-start', 116)}<p class="gap">위에서부터 버튼을 누르면 해당 화면으로 바로 갑니다. 세 가지를 마치면 이 안내는 사라집니다.</p>`],
    ['처음 준비 ① 로그인, 장소, 시간', '[설정]에서 한 번만 정합니다', `
      ${beside(shot('p-login', 56), `${leg(['서버를 만들 때 정한 <b>관리자 비밀번호</b>를 넣습니다', '<b>[로그인]</b>을 누릅니다'])}<p class="mut">10번 틀리면 10분 동안 잠깁니다.</p>`)}
      <h2>교육 장소</h2>${beside(shot('p-place', 116), leg(['주소나 장소 이름을 넣고 <b>[검색]</b>을 누릅니다. 교육장에 계시면 <b>[지금 있는 곳으로]</b>가 가장 정확합니다', '핀이 맞는지 봅니다. <b>원 안에서만</b> 출석됩니다', '장소 이름과 반경입니다. 실내는 100~200m를 권합니다', '<b>[설정 저장]</b>을 눌러야 반영됩니다']))}
      <h2>출석 시간</h2>${beside(shot('p-time', 104), `${leg(['이때부터 출석을 받습니다', '이때까지 오면 <span class="p">출석</span>', '이때까지 오면 <span class="l">지각</span>, 그 뒤는 마감'])}<p>더 일찍 오신 분은 1시간 전부터 미리 눌러 둘 수 있고, 시간이 되면 저절로 출석됩니다.</p>`)}`],
    ['처음 준비 ② 명단 넣기', '[명단]에서 엑셀 파일로 한 번에 넣습니다', `
      <div class="cap">엑셀은 이렇게 준비합니다</div>${table(['단체', '이름', '전화번호'], [['판소리보존회', '김영자', '010-0000-1000'], ['판소리보존회', '이순희', '010-0000-7788'], ['전통목공회', '홍길동', '010-0000-1234']], [60, 50])}
      <p class="mut gap">첫 줄은 제목입니다. 전화번호는 전체를 적어도 되고 뒤 4자리만 적어도 됩니다. 저장되는 것은 뒤 4자리뿐입니다.</p>
      <h2>파일 올리기</h2>${shot('p-xls', 172)}<div class="gap">${leg(['<b>엑셀 파일</b>을 고릅니다 (.xlsx .xls .csv)', '빈 <b>양식</b>이 필요하면 내려받습니다', '무엇이 바뀌는지 <b>미리 봅니다</b>. 아직 저장된 것이 아닙니다', '<b>[명단에 반영]</b>을 누르면 바로 저장됩니다'], 'two')}</div>
      ${box('전화번호 뒤 4자리를 꼭 넣어 주세요', ['처음 등록할 때 본인인지 확인하는 번호입니다. 번호가 없는 분은 강의 링크로 등록할 수 없습니다. (개인 링크로는 됩니다)', '이름이 같은 분이 있으면 번호로 구분합니다.', '몇 분만 바꿀 때는 <b>파일에 있는 분만 추가·변경</b>을 그대로 두세요. 나머지 분은 바뀌지 않습니다.'], 'imp')}`],
    ['명단 고치기', '이름과 번호를 고치면 바로 저장됩니다', `
      ${beside(shot('p-mem', 118), leg(['이름으로 찾거나, <b>번호 없는 분만</b> 골라 봅니다', '이름을 고쳐도 지난 출석 기록과 휴대폰 등록은 <b>그대로</b>입니다', '번호가 비어 있는 분은 주황색 테두리로 보입니다', '<b>[더보기]</b>를 누르면 개인 링크, 휴대폰 등록 지우기, 명단에서 빼기가 나옵니다', '새로 오신 분을 넣습니다. <b>들어온 날부터</b> 출석률을 계산합니다']))}
      ${box('그만두신 분은 [명단에서 빼기]', ['지난 출석 기록과 통계는 그대로 남습니다.', '맨 아래 <b>명단에서 뺀 분</b>에서 다시 넣거나, 기록까지 완전히 지울 수 있습니다.'])}
      ${box('[휴대폰 등록 지우기]는 이럴 때', ['다른 분 이름으로 잘못 등록했을 때', '휴대폰을 바꿨는데 변경 요청을 보내지 못할 때. 지운 뒤 링크를 누르면 처음처럼 다시 등록합니다.'])}`],
    ['강의 만들기', '[강의] → 새 강의 만들기. 한 번 만들면 매주 저절로 출석이 열립니다', `
      ${beside(shot('p-new', 116), leg(['강의 이름', '<b>매주 반복</b> 또는 <b>하루만</b>', '요일. 여러 개를 고르면 요일마다 강의가 생깁니다', '들을 단체. 고르지 않으면 모든 단체입니다', '시간을 직접 넣거나 시계 버튼으로 고릅니다 (12쪽)', '자주 쓰는 시간과 강의 길이를 한 번에 넣는 버튼', '<b>[강의 만들기]</b>를 누르면 바로 저장됩니다']))}
      <h2>만든 뒤</h2>${shot('p-made', 150)}<div class="gap">${leg(['<b>[카톡용 복사]</b>를 누르고 단톡방에 붙여넣습니다. 강의마다 <b>한 번만</b> 보내면 됩니다'])}</div>
      ${box('첫 교육 날', '조금 일찍 가서 이름 등록을 도와 주세요. 그다음 주부터는 링크만 누르면 됩니다.')}
      ${box('출석은 저절로 열리고 닫힙니다', ['강의 날 시간이 되면 출석이 열리고, 정한 시간이 지나면 마감됩니다. 담당자가 누를 것은 없습니다.', '강의가 없는 날 링크를 누르면 다음 강의 날짜를 알려 줍니다.'])}`],
    ['강의 고치기와 쉬는 날', '고치면 바로 저장됩니다. 보낸 링크는 그대로 쓸 수 있습니다', `
      ${beside(shot('p-lec', 112), leg(['안내문과 링크를 복사합니다', '요일', '시작과 끝. 시작을 바꾸면 끝도 같은 길이로 따라갑니다', '들을 단체', '다가오는 쉬는 날. 공휴일에도 수업하면 <b>[진행하기]</b>를 누릅니다', '<b>이 강의만</b> 쉬는 날을 넣습니다']))}
      <h2>모든 강의가 쉬는 날</h2>${beside(shot('p-off', 112), leg(['공휴일과 대체공휴일에는 <b>저절로 휴강</b>됩니다', '앞으로 쉴 공휴일을 미리 보여 줍니다', '<b>선거일, 임시공휴일</b>, 단체 행사일은 여기에 직접 넣습니다']))}
      ${box('휴강한 날은 결석으로 세지 않습니다', '교육 당일에 갑자기 쉬게 되면 [현황]에서 그 강의의 <b>[더보기] → [이날 휴강]</b>을 누르세요. 되돌리려면 [이날은 진행하기]를 누릅니다.')}`],
    ['링크 보내기', '보통은 강의 링크를 단톡방에 한 번만 보내면 됩니다', `
      ${table(['', '강의 링크 (권장)', '개인 링크'], [['<b>어디서</b>', '[강의] 또는 [현황]', '[명단] → 구성원의 [더보기]'], ['<b>누구에게</b>', '단톡방에 한 번', '한 분에게 따로'], ['<b>받는 분</b>', '처음 한 번 이름을 등록합니다', '등록 없이 바로 출석됩니다'], ['<b>이럴 때</b>', '대부분의 경우', '이름 등록을 어려워하시는 분, 본인 출석률을 보고 싶은 분']], [26, 70])}
      <h2>보내는 글은 저절로 만들어집니다</h2>${chat(msg)}
      <div class="row half" style="margin-top:5mm"><div class="box" style="margin:0"><h3>PC에서</h3><ul><li><b>[카톡용 복사]</b>를 누릅니다.</li><li>PC 카카오톡 단톡방에 붙여넣고(Ctrl+V) 보냅니다.</li></ul></div><div class="box" style="margin:0"><h3>휴대폰에서</h3><ul><li><b>[카톡 공유]</b>를 누릅니다.</li><li>공유 창에서 카카오톡과 단톡방을 고릅니다.</li></ul></div></div>
      ${box('이렇게 하면 편합니다', ['단톡방에서 보낸 글을 길게 눌러 <b>공지</b>로 올려 두면 매주 찾기 쉽습니다.', '강의가 여러 개인 날은 [현황]에서 그날 안내문을 <b>한꺼번에</b> 복사할 수 있습니다.'])}
      ${box('링크가 밖으로 새어 나가면', ['강의 링크는 교육장 안에서, 등록한 본인 휴대폰으로만 출석되므로 그대로 쓰셔도 됩니다.', '개인 링크는 [더보기] → <b>[새 링크 발급]</b>을 누르면 전에 보낸 링크가 막힙니다.'])}`],
    ['교육 당일 ① 현황 보기', '화면을 켜 두면 저절로 새로 고쳐집니다', `
      ${shot('p-ov', 180)}<div class="gap">${leg(['보고 있는 날짜', '그날 전체 인원', '출석을 받는 중인지, 언제까지인지', '단체별 인원과 지각한 분. <b>아직 2명</b>을 누르면 안 오신 분 이름이 나옵니다', '링크 보내기, 출석 고치기. <b>[더보기]</b>에 지금 마감과 이날 휴강이 있습니다', '끝난 강의는 안 오신 분이 <span class="a">결석</span>으로 나옵니다'], 'two')}</div>
      <h2>요청이 오면 맨 위에 나옵니다</h2>${beside(shot('p-req', 112), leg(['<b>위치가 안 잡힌 분</b>입니다. 교육장에 계신지 보고 [출석]이나 [지각]을 누르면 그분 휴대폰 화면도 바뀝니다', '<b>휴대폰을 바꾼 분</b>입니다. 본인이 맞으면 [승인]을 누릅니다. 전에 쓰던 휴대폰은 쓸 수 없게 됩니다']))}`],
    ['교육 당일 ② 출석 고치기', '[출석 수정]에서 직접 넣습니다. 지난 날짜도 고칠 수 있습니다', `
      ${beside(shot('p-man', 122), leg(['날짜와 강의를 고릅니다', '<b>출석, 지각, 결석</b>을 누릅니다. 한 번 더 누르면 기록이 지워집니다', '사유를 적어 둘 수 있습니다', '아직 기록이 없는 분을 모두 출석으로 바꿉니다', '<b>[저장]</b>을 눌러야 반영됩니다']))}
      ${box('이럴 때 씁니다', ['휴대폰이 없거나 두고 오신 분', '마감된 뒤에 오신 분', '잘못 찍힌 기록을 바로잡을 때'])}
      <p class="gap">누가 넣었는지 이름 옆에 나옵니다. <b>본인 09:52</b>는 본인 휴대폰으로, <b>담당자</b>는 이 화면에서 넣은 것입니다.</p>`],
    ['통계와 출석부', '[통계]에서 기간을 고릅니다', `
      ${beside(shot('p-stat', 112), `${leg(['기간을 고르고 <b>[조회]</b>를 누릅니다', '<b>엑셀(CSV)</b>로 내려받습니다. 안 오신 분도 결석으로 들어 있습니다', '단체별 출석률입니다. 아래에 강의별, 구성원별도 나옵니다'])}<p class="mut">출석률 = (출석 + 지각) ÷ 전체. 휴강한 날과 들어오기 전의 강의는 빼고 셉니다.</p>`)}
      <div class="row half" style="margin-top:6mm"><div><div class="cap">구성원별: 자주 빠지는 분부터</div>${shot('p-stat2', 87)}</div><div><div class="cap">출석부: 인쇄하거나 PDF로 저장</div>${shot('p-print', 87)}</div></div>
      <h2>확인이 필요한 기록</h2>${shot('p-flags', 150)}
      <p class="gap">같은 휴대폰을 여러 분이 쓴 것 같거나, 위치가 애매한 기록을 모아 보여 줍니다. 부부가 같은 와이파이를 쓰는 경우처럼 문제가 없을 때도 나오므로, 필요할 때 본인에게 확인하는 용도로 쓰세요.</p>`],
    ['휴대폰에서 쓰기', '현장에서 휴대폰만으로 모두 할 수 있습니다', `<div class="row half" style="gap:5mm">
      ${col('현황', 'm-req', 56, ['요청이 오면 맨 위에 나옵니다', '메뉴는 화면 아래에 있습니다'])}
      ${col('강의 카드', 'm-ov', 56, ['단체별 인원과 이름', '<b>카톡 공유</b>', '<b>출석 고치기</b>'])}
      ${col('출석 수정', 'm-man', 56, ['강의를 고릅니다', '눌러서 바꾼 뒤 아래 <b>[저장]</b>을 누릅니다'])}</div>
      ${box('홈 화면에 두면 앱처럼 열립니다', ['안드로이드(크롬): 오른쪽 위 점 세 개 → <b>홈 화면에 추가</b>', '아이폰(사파리): 아래 공유 버튼 → <b>홈 화면에 추가</b>'])}`],
    ['시간과 날짜 넣기', '직접 적어도 되고, 칸 옆의 시계·달력 버튼으로 골라도 됩니다', `<div class="row half">
      ${col('시간 고르기', 'm-time', 60, ['오전 / 오후', '시', '분', '<b>[확인]</b>'])}
      ${col('날짜 고르기', 'm-date', 60, ['달을 옮깁니다', '날짜를 누르면 바로 정해집니다'])}</div>
      <h2>이렇게 적어도 알아듣습니다</h2>${table(['적은 것', '시간', '적은 것', '날짜'], [['10시 반 · 1030 · 10:30', '10:30', '11/20 · 1120 · 11월 20일', '11월 20일'], ['오후 2시 · 2시 · 14:00', '14:00', '오늘 · 내일 · 모레', '그 날짜']])}
      <p class="mut gap">오전·오후를 적지 않으면 1시부터 7시까지는 오후로 봅니다. 알아듣지 못하면 빨간 글로 알려 줍니다.</p>`],
    ['자주 생기는 일과 백업', '', `${table(['이런 일이 생기면', '이렇게 하세요'], [
      ['위치가 자꾸 멀다고 나옴', '[설정] → 교육 장소에서 핀 위치를 확인하고 반경을 150~200m로 늘려 보세요'], ['출석이 열리지 않음', '교육 장소가 정해져 있는지, 그날이 쉬는 날로 되어 있지 않은지 보세요'],
      ['이미 다른 휴대폰에 등록되어 있다고 나옴', '카카오톡이 아닌 다른 앱으로 연 경우가 많습니다. 휴대폰을 바꾼 분은 변경 요청을 승인합니다'], ['전화번호가 맞지 않는다고 나옴', '[명단]에서 그분의 번호 뒤 4자리를 고칩니다'],
      ['지난 강의가 사실은 휴강이었음', '[현황]에서 그 날짜로 가서 [더보기] → [이날 휴강]'], ['PC와 휴대폰에서 같이 고침', '서로 지워지지 않습니다. 같은 칸을 고치면 나중에 고친 것이 남습니다']], [62])}
      <h2>백업</h2>${beside(shot('p-backup', 112), `${leg(['명단, 강의, 설정, 출석 기록을 <b>파일 하나</b>로 받습니다. 한 달에 한 번 받아 두세요', '명단이나 강의를 실수로 지웠을 때 그날로 되돌립니다. 최근 14일치가 저절로 보관됩니다'])}`)}
      ${box('매주 확인하면 좋은 것', ['[현황]에 처리하지 않은 요청이 남아 있는지', '선거일, 임시공휴일처럼 새로 정해진 쉬는 날이 있는지', '교육이 끝난 뒤 결석으로 나온 분 가운데 실제로 오신 분이 있는지'])}`],
  ];
};

// ═══════════ 만들기 ═══════════
if (!process.argv.includes('--keep') || !fs.existsSync(path.join(SHOTS, 'message.txt'))) { fs.rmSync(SHOTS, { recursive: true, force: true }); await capture(SHOTS); }
const msg = fs.readFileSync(path.join(SHOTS, 'message.txt'), 'utf8'), MIME = { '.css': 'text/css', '.woff2': 'font/woff2', '.png': 'image/png' };
const BOOKS = [['출석자_사용법', '출석하시는 분 안내', attendee(msg), 'big'], ['관리자_사용법', '담당자 안내', manager(msg), '']];
const html = ([, who, pages, cls]) => `<!doctype html><html lang="ko"><head><meta charset="utf-8"><link rel="stylesheet" href="${SITE}/vendor/pretendard/pretendardvariable-dynamic-subset.css"><style>${CSS}</style></head><body>${pages.map(([h, sub, body], i) => `
  <section class="page ${cls}"><div class="hd"><span>국가무형유산 교육 출석</span><span>${who}</span></div><main><h1>${h}</h1>${sub ? `<div class="sub">${sub}</div>` : '<div style="height:4mm"></div>'}${body}</main><div class="ft"><span>화면의 이름과 번호는 모두 지어낸 것입니다</span><span>${i + 1} / ${pages.length}</span></div></section>`).join('')}</body></html>`;

const br = await chromium.launch(); let bad = 0;
await Promise.all(BOOKS.map(async (book) => {
  const [name] = book, c = await br.newContext({ viewport: { width: 794, height: 1123 }, deviceScaleFactor: 2 }), p = await c.newPage();
  await c.route(SITE + '/**', (r) => {
    const u = decodeURIComponent(new URL(r.request().url()).pathname); if (u === '/') return r.fulfill({ contentType: 'text/html; charset=utf-8', body: html(book) });
    const f = u.startsWith('/shots/') ? path.join(SHOTS, path.basename(u)) : path.join(ROOT, 'public', u);
    if (!fs.existsSync(f)) { bad++; console.log('  없는 파일', u); return r.abort(); } return r.fulfill({ contentType: MIME[path.extname(f)], body: fs.readFileSync(f) });
  });
  await p.goto(SITE + '/', { waitUntil: 'networkidle' }); await p.evaluate(() => document.fonts.ready);
  for (const f of fs.existsSync(OUT) ? fs.readdirSync(OUT) : []) if (f.startsWith(name + '_') && f.endsWith('.png')) fs.rmSync(path.join(OUT, f)); // 쪽수가 줄었을 때 옛 그림이 남지 않게
  fs.mkdirSync(OUT, { recursive: true });
  const pages = await p.locator('.page').all(), room = [];
  for (const [i, el] of pages.entries()) {
    const over = await el.locator('main').evaluate((m) => { const b = m.getBoundingClientRect(), k = [...m.querySelectorAll('*')].map((e) => e.getBoundingClientRect()); return [Math.round(Math.max(...k.map((r) => r.bottom)) - b.bottom), Math.round(Math.max(...k.map((r) => r.right)) - b.right)]; });
    if (over[0] > 0 || over[1] > 1) { bad++; console.log(`  ${name} ${i + 1}쪽: 아래로 ${over[0]}px, 옆으로 ${over[1]}px 넘침`); } room.push(-over[0]);
    await el.screenshot({ path: path.join(OUT, `${name}_${String(i + 1).padStart(2, '0')}.png`) });
  }
  await p.pdf({ path: path.join(OUT, name + '.pdf'), preferCSSPageSize: true, printBackground: true });
  console.log(`${name} ${pages.length}쪽 (쪽마다 남은 자리 px: ${room.join(' ')})`);
}));
await br.close(); process.exit(bad ? 1 : 0);
