// 출석자 화면 공통: 강의 링크(checkin.html) · 개인 링크(member.html)
// 글자 처리, 서버 요청, 위치 재기, 출석하기와 그 결과 화면
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const ICON = {
  alert: '<circle cx="12" cy="12" r="9"/><path d="M12 7.5v5.5M12 16.4v.1"/>', pin: '<path d="M12 21s7-6.2 7-11.5A7 7 0 0 0 5 9.5C5 14.8 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.5"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.5 2"/>', calendar: '<rect x="4" y="5.5" width="16" height="14.5" rx="2"/><path d="M4 10h16M8.5 3.5v4M15.5 3.5v4"/>',
};
const ico = (n) => `<svg class="ico" viewBox="0 0 24 24" aria-hidden="true">${ICON[n]}</svg>`;

// ── 날짜·시각 (한국 시간) ──
const kstToday = () => new Date(Date.now() + 9 * 3600e3).toISOString().slice(0, 10);
const dateText = (d) => { const x = new Date(d + 'T00:00:00Z'); return `${x.getUTCMonth() + 1}월 ${x.getUTCDate()}일 (${'일월화수목금토'[x.getUTCDay()]})`; };
function clockText(t) { // '09:30' 또는 시각(ms) → '오전 9시 30분'
  const [h, m] = (typeof t === 'number' ? new Date(t + 9 * 3600e3).toISOString().slice(11, 16) : t).split(':').map(Number);
  return `${h < 12 ? '오전' : '오후'} ${h % 12 || 12}시${m ? ` ${m}분` : ''}`;
}
const farText = (m) => (m >= 1000 ? (m / 1000).toFixed(1) + 'km' : Math.round(m) + 'm');

// ── 이 휴대폰 ──
const UA = navigator.userAgent, IN_KAKAO = /KAKAOTALK/i.test(UA), APPLE = /iPhone|iPad|iPod/.test(UA);
let DEV = null; // 서버가 쿠키로도 기억하지만, 쿠키를 못 쓰는 브라우저를 위해 저장소에도 둡니다
try {
  DEV = localStorage.getItem('dev');
  if (!DEV) { DEV = crypto.randomUUID ? crypto.randomUUID() : String(Math.random()).slice(2) + Date.now() + String(Math.random()).slice(2); localStorage.setItem('dev', DEV); }
} catch { /* 저장소를 막은 브라우저: 서버가 심는 쿠키로 구분 */ }
const keepDevice = (id) => { if (id) { DEV = id; try { localStorage.setItem('dev', id); } catch { /* 위와 같음 */ } } };

// ── 서버 요청: 결과에 http(상태 번호)를 붙여 돌려줌. 연결이 안 되면 { http: 0, code: 'net' } ──
async function ask(url, body, method = body ? 'POST' : 'GET', headers = {}) {
  try {
    const r = await fetch(url, { method, headers: { ...(body ? { 'content-type': 'application/json' } : {}), ...headers }, body: body && JSON.stringify(body), cache: 'no-store' });
    return { ...(await r.json()), http: r.status };
  } catch { return { http: 0, code: 'net', error: '인터넷에 연결되지 않았습니다' }; }
}

// ── 위치 ──
const Loc = {
  last: null,
  /** 위치를 여러 번 재면서 새 값이 나올 때마다 check(값)을 부릅니다. check 가 true 를 돌려주면 바로 끝냅니다.
   *  처음 찍히는 위치는 건물 안에서 오차가 큰 일이 많아, 첫 값 뒤로도 improve 만큼 더 재 봅니다.
   *  결과: 'ok' | 'denied'(권한 없음) | 'none'(못 찾음) | 'tried'(찾았지만 통과 못 함) */
  run(check, improve = 12000) {
    return new Promise((done) => {
      if (!navigator.geolocation) return done('none');
      let watch, best = null, sent = null, busy = false, over = false, late = false, t1 = 0;
      const t0 = setTimeout(() => end(best ? 'tried' : 'none'), 60000); // 허용 창을 한참 두는 경우까지 넉넉히 기다림
      const end = (r) => { if (over) return; over = true; clearTimeout(t0); clearTimeout(t1); navigator.geolocation.clearWatch(watch); done(r); };
      const push = async () => {
        if (busy || over || best === sent) return;
        busy = true; sent = best;
        const pass = await check(best); busy = false;
        if (pass) end('ok'); else if (late) end('tried'); else push();
      };
      const got = (x) => {
        if (best && x.accuracy > best.accuracy * 0.9 && x.t - best.t < 3000) return; // 별 차이 없는 값은 건너뜀
        best = Loc.last = x;
        if (!t1) t1 = setTimeout(() => { late = true; if (!busy) end('tried'); }, improve);
        push();
      };
      if (Loc.last && Date.now() - Loc.last.t < 60000) got(Loc.last);
      watch = navigator.geolocation.watchPosition((p) => got(Loc.read(p)), (e) => { if (e.code === 1) end('denied'); else if (!best) end('none'); }, { enableHighAccuracy: true, timeout: 20000, maximumAge: 0 });
    });
  },
  /** 화면을 열자마자 위치 권한을 물어 두기 (이름을 고르는 동안 준비) */
  warm(cb) {
    if (!navigator.geolocation) return cb('none');
    navigator.geolocation.getCurrentPosition((p) => { Loc.last = Loc.read(p); cb('ok'); }, (e) => cb(e.code === 1 ? 'denied' : 'none'), { enableHighAccuracy: true, timeout: 20000, maximumAge: 0 });
  },
  read: (p) => ({ lat: p.coords.latitude, lng: p.coords.longitude, accuracy: p.coords.accuracy, t: Date.now() }),
  pick: (x) => (x ? { lat: x.lat, lng: x.lng, accuracy: x.accuracy } : {}),
};
function locSteps() { // 위치 권한 켜는 순서: 지금 쓰는 휴대폰과 앱에 맞는 것만
  const app = IN_KAKAO ? '카카오톡' : '지금 쓰는 인터넷 앱';
  const steps = APPLE
    ? ['휴대폰 <b>설정</b>을 엽니다', IN_KAKAO ? '<b>카카오톡</b>을 찾아 누릅니다. 안 보이면 맨 아래 <b>앱</b> 안에 있습니다' : '<b>개인정보 보호 및 보안 → 위치 서비스 → Safari 웹 사이트</b>를 누릅니다', '<b>위치</b>에서 <b>앱을 사용하는 동안</b>을 고릅니다']
    : ['휴대폰 <b>설정 → 애플리케이션</b>을 엽니다', `<b>${app} → 권한 → 위치</b>를 누릅니다`, '<b>앱 사용 중에만 허용</b>을 고릅니다'];
  return `<ol class="steps">${steps.map((s) => `<li>${s}</li>`).join('')}</ol>`;
}

// ── 화면이 다시 보일 때 (휴대폰을 껐다 켜거나 다른 앱에서 돌아왔을 때) ──
let onReturn = null, openedOn = kstToday();
function returned() {
  if (document.hidden) return;
  if (kstToday() !== openedOn) return location.reload(); // 지난번에 열어 둔 화면이면 새로 읽음
  if (onReturn) onReturn();
}
document.addEventListener('visibilitychange', returned);
window.addEventListener('pageshow', (e) => { if (e.persisted) returned(); });

const busyHtml = (title, sub = '') => `<div class="status" role="status"><span class="spin"></span><div><b>${title}</b><span class="mut" id="busy-sub">${sub}</span></div></div>`;

/**
 * 출석하기: 위치를 재면서 서버에 보내고, 결과에 맞는 화면을 보여 줍니다.
 *  o.base      '/api/s/토큰' 또는 '/api/m/토큰'
 *  o.box       결과를 보여 줄 곳
 *  o.info()    { date, lecture, venue }  venue 가 없으면 위치를 재지 않음
 *  o.who()     본인 확인 값 (등록된 휴대폰이면 빈 값)
 *  o.other(j)  화면마다 다르게 처리할 응답이면 처리하고 true
 *  o.reload()  서버 상태를 다시 읽어 처음부터
 */
function attendance(o) {
  let running = false, last = null, timer = 0;
  const post = (path, more) => ask(o.base + path, { deviceId: DEV, scr: `${screen.width}x${screen.height}x${devicePixelRatio}`, ...o.who(), ...more });

  function show(html, buttons = [], back = null) { // back: 화면이 다시 보일 때 할 일
    clearInterval(timer); onReturn = back; if (o.onShow) o.onShow();
    o.box.innerHTML = html + buttons.map((b, i) => `<button class="btn ${b.sub ? 'ghost' : ''}" data-act="${i}">${esc(b.label)}</button>`).join('');
    o.box.querySelectorAll('[data-act]').forEach((el) => { el.onclick = buttons[el.dataset.act].fn; });
    window.scrollTo(0, 0);
  }
  /** 안내 한 장: 제목 + 설명 + 버튼 */
  const say = (icon, title, text, buttons, back) => show(`<section class="say ${icon === 'alert' ? 'bad' : ''}">${ico(icon)}<h2>${title}</h2>${text ? `<div class="say-t">${text}</div>` : ''}</section>`, buttons, back);

  async function go(extra = {}) {
    if (running) return; running = true;
    show(busyHtml('위치를 확인하고 있어요', '허용 창이 보이면 <b>[허용]</b>을 눌러 주세요'));
    const slow = setTimeout(() => { const el = $('busy-sub'); if (el) el.textContent = '건물 안에서는 조금 더 걸릴 수 있어요'; }, 7000);
    let j = null, r = 'ok';
    const check = async (p) => { last = p; j = await post('/checkin', { ...extra, ...Loc.pick(p) }); return !['far', 'acc', 'noloc'].includes(j.code); }; // 위치 문제면 더 재 봄
    if (o.info().venue) r = await Loc.run(check); else await check(null);
    clearTimeout(slow); running = false;
    settle(r === 'denied' || r === 'none' ? { code: r } : j, extra);
  }
  function settle(j, extra = {}) {
    if (j.ok) return j.early ? accepted(j) : done(j);
    if (o.other && o.other(j)) return;
    const again = { label: '위치 다시 확인', fn: () => go(extra) }, retry = { label: '다시 시도', fn: () => go(extra) }, help = { label: '담당자에게 확인 요청', sub: true, fn: () => askHelp(j.code) };
    if (j.code === 'denied') return say('pin', '위치 권한을 켜 주세요', `교육장에 오셨는지 확인하는 데 필요합니다.${locSteps()}권한을 켜고 이 화면으로 돌아오면 다시 확인합니다.`, [again, help], () => go(extra));
    if (j.code === 'none') return say('alert', '위치를 찾지 못했습니다', '휴대폰 맨 위를 아래로 쓸어내려 <b>위치</b>가 켜져 있는지 보고, 창가에서 다시 눌러 주세요.', [again, help]);
    if (j.code === 'acc') return say('alert', '위치가 정확하게 잡히지 않습니다', `건물 안에서는 오차가 커질 수 있습니다 (지금 약 ${farText(j.acc)}). 창가나 문 앞에서 다시 눌러 보고, 그래도 안 되면 담당자에게 확인을 요청해 주세요.`, [again, help]);
    if (j.code === 'far') return say('alert', `교육장에서 약 ${farText(j.dist)} 떨어진 곳으로 나옵니다`, '교육장에 도착한 뒤 다시 눌러 주세요. 교육장에 계신데도 이렇게 나오면 담당자에게 확인을 요청해 주세요.', [again, help]);
    if (j.code === 'target') return say('alert', '이 강의의 대상 단체가 아닙니다', '다른 강의의 링크일 수 있습니다. 이 강의에 오신 것이 맞으면 아래 버튼을 눌러 주세요.', [{ label: '맞습니다. 출석합니다', fn: () => go({ ...extra, anyway: true }) }]);
    if (j.code === 'absent') return say('alert', '결석으로 처리되어 있습니다', '교육에 오셨다면 담당자에게 확인을 요청해 주세요.', [{ ...help, sub: false }]);
    if (j.code === 'net') return say('alert', '인터넷에 연결되지 않았습니다', '와이파이나 데이터가 켜져 있는지 보고 다시 눌러 주세요.', [retry]);
    if (['closed', 'soon'].includes(j.code) || j.notToday) return o.reload();
    say('alert', esc(j.error || '출석을 처리하지 못했습니다'), '', [retry]);
  }

  async function askHelp(why) { // 위치로 안 되는 분: 담당자 화면에 이름이 뜨고, 확인하면 출석
    show(busyHtml('담당자에게 보내고 있어요'));
    const j = await post('/help', { why, ...Loc.pick(last) });
    if (j.ok) return j.state === 'ok' ? done(j) : waiting(j);
    settle(j);
  }
  function waiting({ id, name }) {
    const look = async () => {
      const j = await ask(`${o.base}/help/${id}`);
      if (j.state === 'ok') done({ ...j, name }); else if (j.http === 404) o.reload();
      else if (j.state === 'no') say('alert', '담당자가 출석을 확인하지 못했습니다', '교육장에 계시면 담당자에게 직접 말씀해 주세요.', [{ label: '위치로 다시 해 보기', fn: () => go() }]);
    };
    show(`${busyHtml('담당자가 확인하고 있습니다', `${esc(name)}님, 잠시만 기다려 주세요`)}<p class="note">담당자가 확인하면 이 화면이 저절로 바뀝니다. 화면을 닫아도 요청은 그대로 남아 있습니다.</p>`, [{ label: '위치로 다시 해 보기', sub: true, fn: () => go() }], look);
    timer = setInterval(() => { if (!document.hidden) look(); }, 8000);
  }

  const ring = (cls, word) => `<div class="okring ${cls}"><b>${word}</b><i>${o.info().date.slice(5).replace('-', '.')}</i></div>`;
  const newPhone = (j) => (j.registered ? `<div class="card"><b>이 휴대폰을 ${esc(j.name)}님 전용으로 등록했습니다.</b><div class="mut">다음부터는 링크만 누르면 저절로 출석됩니다.</div></div>` : '');
  function done(j) {
    const late = j.status === 'L';
    show(`<div class="card done-card">${ring(late ? 'late' : '', late ? '지각' : '출석')}<div class="nm">${esc(j.name)}님</div><div class="st ${late ? 'late' : ''}">${late ? '지각 처리되었습니다' : '출석되었습니다'}</div>
      <div class="mut">${esc(j.lecture || o.info().lecture)}${j.time ? ` · ${clockText(j.time)}` : ''}</div></div>${newPhone(j)}<p class="note center">이제 화면을 닫으셔도 됩니다.</p>`);
    if (o.onDone) o.onDone(j);
  }
  function accepted(j) { // 일찍 온 분: 시간이 되면 서버가 저절로 출석으로 바꿈
    show(`<div class="card done-card">${ring('', '접수')}<div class="nm">${esc(j.name)}님</div><div class="st">${clockText(j.opensAt)}에 저절로 출석됩니다</div>
      <div class="mut">${esc(j.lecture || o.info().lecture)}</div></div>${newPhone(j)}<p class="note center">다시 누르지 않아도 됩니다. 이제 화면을 닫으셔도 됩니다.</p>`, [], o.reload);
    timer = setInterval(() => { if (Date.now() > j.opensAt + 2000) o.reload(); }, 5000);
  }
  return { show, say, go, waiting, done, accepted, post, every: (sec, fn) => { timer = setInterval(() => { if (!document.hidden) fn(); }, sec * 1000); } };
}
