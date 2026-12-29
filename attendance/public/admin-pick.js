// 관리자 화면: 시간·날짜 읽기("10시 반", "11/20")와 큰 버튼으로 고르는 창
const DAY = '일월화수목금토';
const p2 = (n) => String(n).padStart(2, '0');
const today = () => new Date(Date.now() + 9 * 3600e3).toISOString().slice(0, 10); // 한국 날짜
const wdOf = (ds) => new Date(ds + 'T00:00:00Z').getUTCDay();
const addDays = (ds, n) => new Date(Date.parse(ds + 'T00:00:00Z') + n * 86400e3).toISOString().slice(0, 10);
const shortDate = (ds) => `${+ds.slice(5, 7)}/${+ds.slice(8)} (${DAY[wdOf(ds)]})`;
const longDate = (ds) => `${+ds.slice(5, 7)}월 ${+ds.slice(8)}일 (${DAY[wdOf(ds)]})`;
const minsOf = (hm) => { const [h, m] = hm.split(':').map(Number); return h * 60 + m; };
const addMin = (hm, n) => { const t = Math.min(minsOf(hm) + n, 23 * 60 + 59); return p2(Math.floor(t / 60)) + ':' + p2(t % 60); };
const durText = (m) => (m >= 60 ? `${Math.floor(m / 60)}시간${m % 60 ? ` ${m % 60}분` : ''}` : `${m}분`);

/** "10:30" · "1030" · "10시 반" · "오후 2시" · "2pm" · "14" → HH:MM  (오전/오후 없이 1~7시는 오후로 봅니다) */
function parseTime(raw) {
  let s = String(raw || '').trim().toLowerCase().replace(/\s+/g, ''), pm = null, h, mi = 0, m; if (!s) return null;
  if ((m = s.match(/^(오후|오전|pm|am|p|a)(.*)$/))) { pm = ['오후', 'pm', 'p'].includes(m[1]); s = m[2]; } else if ((m = s.match(/^(.*?)(pm|am)$/))) { pm = m[2] === 'pm'; s = m[1]; }
  if ((m = s.match(/^(\d{1,2})시(?:(\d{1,2})분?|반)?$/))) { h = +m[1]; mi = m[2] ? +m[2] : /반$/.test(s) ? 30 : 0; }
  else if ((m = s.match(/^(\d{1,2})[:.](\d{1,2})$/))) { h = +m[1]; mi = +m[2]; }
  else if ((m = s.match(/^(\d{3,4})$/))) { const t = m[1].padStart(4, '0'); h = +t.slice(0, 2); mi = +t.slice(2); }
  else if ((m = s.match(/^(\d{1,2})$/))) h = +m[1];
  else return null;
  if (pm === true && h < 12) h += 12; if (pm === false && h === 12) h = 0; if (pm === null && h >= 1 && h <= 7) h += 12;
  return h > 23 || mi > 59 ? null : p2(h) + ':' + p2(mi);
}
/** "11/20" · "1120" · "11월 20일" · "20일" · "2026-11-20" · "오늘/내일/모레" → YYYY-MM-DD */
function parseDate(raw) {
  const s = String(raw || '').trim().replace(/\s+/g, ''), t = today(), Y = +t.slice(0, 4); let m; if (!s) return null;
  const ymd = (y, mo, d) => { const x = new Date(Date.UTC(y, mo - 1, d)); return x.getUTCFullYear() === y && x.getUTCMonth() === mo - 1 && x.getUTCDate() === d ? `${y}-${p2(mo)}-${p2(d)}` : null; };
  const near = (mo, d) => { const r = ymd(Y, mo, d); return r && r < addDays(t, -60) ? ymd(Y + 1, mo, d) : r; }; // 한참 지난 날짜면 내년으로 봅니다
  if (s === '오늘') return t; if (s === '내일') return addDays(t, 1); if (s === '모레') return addDays(t, 2);
  if ((m = s.match(/^(\d{4})[-./](\d{1,2})[-./](\d{1,2})$/)) || (m = s.match(/^(\d{4})(\d{2})(\d{2})$/))) return ymd(+m[1], +m[2], +m[3]);
  if ((m = s.match(/^(\d{1,2})[-./](\d{1,2})$/)) || (m = s.match(/^(\d{1,2})월(\d{1,2})일?$/)) || (m = s.match(/^(\d{2})(\d{2})$/))) return near(+m[1], +m[2]);
  if ((m = s.match(/^(\d{1,2})일$/))) { const cur = +t.slice(5, 7), r = ymd(Y, cur, +m[1]); return r && r < t ? ymd(cur === 12 ? Y + 1 : Y, cur === 12 ? 1 : cur + 1, +m[1]) : r; }
  return null;
}

// ── 고르는 창 (휴대폰에서는 아래에서 올라옵니다) ──
(function () {
  const svg = (d) => `<svg class="i" viewBox="0 0 24 24" aria-hidden="true">${d}</svg>`;
  const CLOCK = svg('<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>'), CAL = svg('<rect x="4" y="5" width="16" height="15" rx="2"/><path d="M8 3v4M16 3v4M4 10h16"/>');
  let host = null;
  const close = () => { host.hidden = true; };
  function sheet(title, html) {
    if (!host) {
      host = document.createElement('div'); host.className = 'sheet';
      host.innerHTML = '<div class="sheet-bg"></div><div class="sheet-box" role="dialog" aria-modal="true"><div class="sheet-hd"><b></b><button type="button">닫기</button></div><div></div></div>'; document.body.appendChild(host);
      host.querySelector('.sheet-bg').onclick = host.querySelector('.sheet-hd button').onclick = close;
      document.addEventListener('keydown', (e) => { if (e.key === 'Escape') close(); });
    }
    host.querySelector('b').textContent = title; const body = host.querySelector('.sheet-box').lastElementChild; body.innerHTML = html; host.hidden = false; return body;
  }
  function pickTime(init, cb) { // 오전/오후 → 시 → 분(5분 단위)
    const [H, M] = init.split(':').map(Number); let pm = H >= 12, h = H % 12 || 12, m = M;
    const out = () => p2((h % 12) + (pm ? 12 : 0)) + ':' + p2(m), grid = (k, list, on, show) => `<div class="pk-grid">${list.map((x) => `<button type="button" data-${k}="${x}" class="${x === on ? 'on' : ''}">${show(x)}</button>`).join('')}</div>`;
    const draw = () => {
      const b = sheet('시간 고르기', `<div class="pk-seg"><button type="button" data-ap="0" class="${pm ? '' : 'on'}">오전</button><button type="button" data-ap="1" class="${pm ? 'on' : ''}">오후</button></div>
        <div class="pk-lbl">시</div>${grid('h', Array.from({ length: 12 }, (_, i) => i + 1), h, String)}<div class="pk-lbl">분</div>${grid('m', Array.from({ length: 12 }, (_, i) => i * 5), m, p2)}
        <div class="pk-prev">${pm ? '오후' : '오전'} ${h}:${p2(m)}</div><div class="sheet-ft"><button type="button" data-no>취소</button><button type="button" class="pri" data-yes>확인</button></div>`);
      b.querySelectorAll('[data-ap]').forEach((x) => { x.onclick = () => { pm = x.dataset.ap === '1'; draw(); }; });
      b.querySelectorAll('[data-h]').forEach((x) => { x.onclick = () => { h = +x.dataset.h; draw(); }; });
      b.querySelectorAll('[data-m]').forEach((x) => { x.onclick = () => { m = +x.dataset.m; draw(); }; });
      b.querySelector('[data-no]').onclick = close; b.querySelector('[data-yes]').onclick = () => { close(); cb(out()); };
    };
    draw();
  }
  function pickDate(init, cb, clearable) {
    const t = today(), sel = parseDate(init) || ''; let [y, mo] = (sel || t).split('-').map(Number);
    const draw = () => {
      const first = wdOf(`${y}-${p2(mo)}-01`), n = new Date(Date.UTC(y, mo, 0)).getUTCDate();
      const cells = [...DAY].map((d, i) => `<div class="dow ${i ? '' : 'sun'}">${d}</div>`).join('') + '<span></span>'.repeat(first) + Array.from({ length: n }, (_, i) => { const ds = `${y}-${p2(mo)}-${p2(i + 1)}`; return `<button type="button" data-d="${ds}" class="${ds === sel ? 'sel' : ''} ${ds === t ? 'today' : ''}">${i + 1}</button>`; }).join('');
      const b = sheet('날짜 고르기', `<div class="cal-hd"><button type="button" data-mv="-1" aria-label="지난달">${svg('<path d="M14.5 5.5L8 12l6.5 6.5"/>')}</button><b>${y}년 ${mo}월</b><button type="button" data-mv="1" aria-label="다음 달">${svg('<path d="M9.5 5.5L16 12l-6.5 6.5"/>')}</button></div><div class="cal">${cells}</div>
        <div class="sheet-ft"><button type="button" data-t>오늘</button>${clearable ? '<button type="button" data-clear>지우기</button>' : ''}</div>`);
      b.querySelectorAll('[data-mv]').forEach((x) => { x.onclick = () => { mo += +x.dataset.mv; if (mo < 1) { mo = 12; y--; } if (mo > 12) { mo = 1; y++; } draw(); }; });
      b.querySelectorAll('[data-d]').forEach((x) => { x.onclick = () => { close(); cb(x.dataset.d); }; });
      b.querySelector('[data-t]').onclick = () => { close(); cb(t); }; const c = b.querySelector('[data-clear]'); if (c) c.onclick = () => { close(); cb(''); };
    };
    draw();
  }
  /** 시간(tin)·날짜(din) 입력 칸 옆에 고르기 버튼을 붙임 */
  window.enhance = (root = document) => root.querySelectorAll('input.tin:not([data-enh]),input.din:not([data-enh])').forEach((inp) => {
    const isTime = inp.classList.contains('tin'), w = document.createElement('span'), b = document.createElement('button'); inp.dataset.enh = '1'; w.className = 'fld'; inp.before(w); w.append(inp, b);
    b.type = 'button'; b.className = 'pkbtn'; b.innerHTML = isTime ? CLOCK : CAL; b.title = isTime ? '시간 고르기' : '날짜 고르기'; b.setAttribute('aria-label', b.title);
    const put = (v) => { inp.value = v; inp.dispatchEvent(new Event('input', { bubbles: true })); inp.dispatchEvent(new Event('change', { bubbles: true })); };
    b.onclick = () => (isTime ? pickTime(parseTime(inp.value) || (inp.dataset.hint && window[inp.dataset.hint]()) || '10:00', put) : pickDate(inp.value, put, 'clear' in inp.dataset));
  });
})();
