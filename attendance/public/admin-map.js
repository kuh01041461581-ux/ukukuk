// 관리자 화면 [설정]: 교육 장소 — 지도(카카오 / OpenStreetMap) · 주소·장소 검색 · 좌표
// 지도와 검색 도구는 [설정]을 처음 열 때 불러옵니다.
(function(){
  const num=v=>{const n=parseFloat(v);return isFinite(n)?n:null};
  const valid=(la,ln)=>la!=null&&ln!=null&&Math.abs(la)<=90&&Math.abs(ln)<=180;
  const KR=[36.5,127.8];
  let P=null,readyP=null;
  // ── 공급자 ①: OpenStreetMap (키 불필요) ──
  function osmProvider(){let map,marker,circle,pick;return{
    name:'osm',label:'OpenStreetMap 지도 사용 중 · 주소로 찾을 때는 [주소 찾기]가 더 정확합니다',
    init(el){map=L.map(el).setView(KR,7);L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:19,attribution:'© OpenStreetMap'}).addTo(map);map.on('click',e=>pick&&pick(e.latlng.lat,e.latlng.lng))},
    onPick(cb){pick=cb},
    mark(la,ln,r){if(!marker){marker=L.marker([la,ln],{draggable:true}).addTo(map);marker.on('dragend',()=>{const p=marker.getLatLng();pick&&pick(p.lat,p.lng)})}else marker.setLatLng([la,ln]);
      if(!circle)circle=L.circle([la,ln],{radius:r,color:'#0067c0',weight:2,fillOpacity:.14}).addTo(map);else circle.setLatLng([la,ln]).setRadius(r)},
    clear(){if(marker){map.removeLayer(marker);marker=null}if(circle){map.removeLayer(circle);circle=null}},
    view(la,ln){map.setView([la,ln],17)},resize(){map.invalidateSize()},
    async search(q){const r=await fetch('https://nominatim.openstreetmap.org/search?format=json&limit=6&accept-language=ko&countrycodes=kr&q='+encodeURIComponent(q));
      return(await r.json()).map(x=>({title:x.name||x.display_name.split(', ')[0],sub:x.display_name,lat:+x.lat,lng:+x.lon,kind:x.type==='house'||x.class==='place'?'주소':'장소'}))}}}
  // ── 공급자 ②: 카카오(다음) 지도 ──
  function kakaoProvider(){const K=kakao.maps;let map,marker,circle,pick,geo,places;return{
    name:'kakao',label:'카카오(다음) 지도 사용 중 · 주소와 장소 이름으로 검색할 수 있습니다',
    init(el){map=new K.Map(el,{center:new K.LatLng(KR[0],KR[1]),level:12});geo=new K.services.Geocoder();places=new K.services.Places();
      K.event.addListener(map,'click',e=>pick&&pick(e.latLng.getLat(),e.latLng.getLng()))},
    onPick(cb){pick=cb},
    mark(la,ln,r){const p=new K.LatLng(la,ln);
      if(!marker){marker=new K.Marker({position:p,draggable:true,map});K.event.addListener(marker,'dragend',()=>{const q=marker.getPosition();pick&&pick(q.getLat(),q.getLng())})}else marker.setPosition(p);
      if(!circle)circle=new K.Circle({map,center:p,radius:r,strokeWeight:2,strokeColor:'#0067c0',strokeOpacity:.9,fillColor:'#0067c0',fillOpacity:.14});else{circle.setPosition(p);circle.setRadius(r)}},
    clear(){if(marker)marker.setMap(null);if(circle)circle.setMap(null);marker=circle=null},
    view(la,ln){map.setCenter(new K.LatLng(la,ln));map.setLevel(3)},resize(){map.relayout()},
    search(q){const OK=K.services.Status.OK;
      const a=new Promise(res=>geo.addressSearch(q,(r,s)=>res(s===OK?r.map(x=>({title:(x.road_address||x.address||{}).address_name||x.address_name,sub:x.address&&x.road_address?x.address.address_name:'',lat:+x.y,lng:+x.x,kind:'주소'})):[])));
      const b=new Promise(res=>places.keywordSearch(q,(r,s)=>res(s===OK?r.slice(0,6).map(x=>({title:x.place_name,sub:x.road_address_name||x.address_name,lat:+x.y,lng:+x.x,kind:'장소'})):[])));
      return Promise.all([a,b]).then(([x,y])=>[...x,...y])},
    test(){return new Promise(res=>geo.addressSearch('서울특별시 중구 세종대로 110',(r,s)=>res(s===K.services.Status.OK)))}}}
  function loadKakao(key){return new Promise((ok,no)=>{
    if(window.kakao&&kakao.maps&&kakao.maps.services)return ok();
    const s=document.createElement('script');s.src=`https://dapi.kakao.com/v2/maps/sdk.js?appkey=${encodeURIComponent(key)}&libraries=services&autoload=false`;
    const t=setTimeout(()=>no(new Error('시간 초과')),10000);
    s.onload=()=>{clearTimeout(t);try{kakao.maps.load(()=>ok())}catch(e){no(e)}};s.onerror=()=>{clearTimeout(t);no(new Error('불러오지 못함'))};document.head.appendChild(s)})}
  const say=(t,cls)=>{const e=$('vprov');e.textContent=t;e.className=cls||''};
  // 공급자 선택: 키가 있으면 카카오, 실패하거나 키가 없으면 OpenStreetMap
  function ready(){return readyP||(readyP=(async()=>{
    const key=($('kkey').value||'').trim();let p=null,warn='';
    if(key){try{await loadKakao(key);const kp=kakaoProvider();kp.init($('vmap'));if(await kp.test())p=kp;else warn='카카오 지도 연결에 실패했습니다. 키와 등록한 웹 주소, 카카오맵 사용 설정을 확인하세요. 지금은 OpenStreetMap으로 보여 드립니다.'}
      catch{warn='카카오 지도를 불러오지 못했습니다. 키와 등록한 웹 주소를 확인하세요. 지금은 OpenStreetMap으로 보여 드립니다.'}
      if(!p)$('vmap').innerHTML=''}
    if(!p){await loadCss('/vendor/leaflet/leaflet.css');await loadScript('/vendor/leaflet/leaflet.js');p=osmProvider();p.init($('vmap'))}
    P=p;P.onPick((la,ln)=>setPos(la,ln));$('vpost').hidden=P.name==='kakao';
    say(warn||P.label,warn?'late':'');return P})())}
  // ── 좌표 반영 ──
  function links(la,ln){const ok=valid(la,ln);$('vg').href=ok?`https://www.google.com/maps/search/?api=1&query=${la},${ln}`:'#';$('vnv').href=ok?`https://map.naver.com/p?c=17.00,${ln},${la},0,0,0,dh`:'#';$('vg').hidden=$('vnv').hidden=!ok}
  function draw(){if(!P)return;const la=num($('vlat').value),ln=num($('vlng').value),r=num($('vr').value)||150;links(la,ln);
    if(valid(la,ln))P.mark(la,ln,r);else P.clear();
    document.querySelectorAll('[data-rad]').forEach(b=>b.classList.toggle('on',+b.dataset.rad===r))}
  async function setPos(la,ln,zoom){await ready();$('vlat').value=la.toFixed(6);$('vlng').value=ln.toFixed(6);draw();setBar();if(zoom)P.view(la,ln)}
  // ── 검색 결과 목록 ──
  function showResults(list,onePick){const box=$('vres');
    if(!list.length){box.hidden=false;box.innerHTML='<div class="vr-empty">검색 결과가 없습니다. 주소를 더 자세히 쓰거나(예: 시·구·도로명), 장소 이름으로 검색하거나, 지도를 눌러 직접 지정하세요.</div>';return}
    box.hidden=false;box.innerHTML=list.map((r,i)=>`<button type="button" class="vr" data-vi="${i}"><span class="vk">${r.kind}</span><span class="vt"><b>${esc(r.title)}</b><small>${esc(r.sub||'')}</small></span></button>`).join('');
    box._list=list;if(list.length===1&&onePick)choose(list[0])}
  function choose(r){setPos(r.lat,r.lng,true);if(!$('vn').value.trim()&&r.kind==='장소'){$('vn').value=r.title;setBar()}$('vres').hidden=true;$('vsearch').value=r.title}
  $('vres').addEventListener('click',e=>{const b=e.target.closest('[data-vi]');if(b)choose($('vres')._list[+b.dataset.vi])});
  async function doSearch(){const q=$('vsearch').value.trim();if(!q)return;
    const c=parseCoord(q);if(c){setPos(c.lat,c.lng,true);$('vres').hidden=true;return}   // 좌표·지도 링크를 붙여넣은 경우
    const box=$('vres');box.hidden=false;box.innerHTML='<div class="vr-empty">검색 중…</div>';
    try{await ready();showResults(await P.search(q),true)}catch{box.innerHTML='<div class="vr-empty">검색에 실패했습니다. 잠시 뒤 다시 시도하거나 지도를 눌러 지정해 주세요.</div>'}}
  $('vfind').onclick=doSearch;$('vsearch').onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();doSearch()}};
  // ── 다음 우편번호 찾기 (OpenStreetMap일 때 주소를 정확히 고르기 위함, 키 불필요) ──
  function loadPostcode(){return new Promise((ok,no)=>{if(window.daum&&daum.Postcode)return ok();const s=document.createElement('script');s.src='https://t1.daumcdn.net/mapjsapi/bundle/postcode/prod/postcode.v2.js';s.onload=ok;s.onerror=()=>no(new Error('불러오지 못함'));document.head.appendChild(s)})}
  $('vpost').onclick=async()=>{
    try{await loadPostcode()}catch{return toast('우편번호 검색 서비스를 불러오지 못했습니다. 인터넷 연결을 확인하거나 주소를 직접 입력해 검색해 주세요.',true)}
    const layer=document.createElement('div');layer.className='post-layer';layer.innerHTML='<div class="post-box"><div class="post-hd"><b>주소 찾기</b><button type="button" id="post-x">닫기</button></div><div id="post-body"></div></div>';document.body.appendChild(layer);
    const close=()=>layer.remove();layer.querySelector('#post-x').onclick=close;layer.addEventListener('click',e=>{if(e.target===layer)close()});
    new daum.Postcode({width:'100%',height:'100%',oncomplete:async d=>{close();
      const road=d.roadAddress||d.address,qs=[...new Set([road,d.jibunAddress||d.autoJibunAddress,[d.sido,d.sigungu,d.roadname].filter(Boolean).join(' ')].filter(Boolean))];
      await ready();let found=[];for(const q of qs){try{found=await P.search(q)}catch{}if(found.length)break}
      $('vsearch').value=road;if(!$('vn').value.trim()&&d.buildingName){$('vn').value=d.buildingName;setBar()}
      if(found.length){showResults(found.slice(0,1),true);say('주소로 찾은 위치입니다. 건물 위치와 다르면 핀을 끌어서 맞춰 주세요.','')}
      else{$('vres').hidden=false;$('vres').innerHTML='<div class="vr-empty">주소는 찾았지만 지도 좌표를 찾지 못했습니다. 지도에서 해당 건물을 찾아 눌러 주세요.</div>'}}}).embed(layer.querySelector('#post-body'))};
  // ── 좌표·링크 붙여넣기 (구글·네이버 지도) ──
  window.parseCoord=function(t){
    t=String(t||'').trim();try{t=decodeURIComponent(t)}catch{}let m,la,ln;const N='(-?\\d{1,3}(?:\\.\\d+)?)';
    if(m=t.match(new RegExp('^\\s*'+N+'\\s*[,\\s]\\s*'+N+'\\s*$')))[la,ln]=[+m[1],+m[2]];
    else if(m=t.match(new RegExp('!3d'+N+'!4d'+N)))[la,ln]=[+m[1],+m[2]];
    else if(m=t.match(new RegExp('@'+N+','+N)))[la,ln]=[+m[1],+m[2]];
    else if(m=t.match(new RegExp('[?&](?:q|query|ll|destination)='+N+',\\+?'+N)))[la,ln]=[+m[1],+m[2]];
    else if(m=t.match(new RegExp('[?&]lat='+N+'.*?[?&]lng='+N))||t.match(new RegExp('[?&]lng='+N+'.*?[?&]lat='+N)))
      [la,ln]=/lat=.*lng=/.test(m[0])?[+m[1],+m[2]]:[+m[2],+m[1]];
    else if(m=t.match(new RegExp('[?&]c='+N+','+N+','+N)))[la,ln]=[+m[3],+m[2]];
    else return null;
    if(Math.abs(la)>90&&Math.abs(ln)<=90)[la,ln]=[ln,la];
    return valid(la,ln)?{lat:la,lng:ln}:null};
  $('vpb').onclick=()=>{const p=parseCoord($('vpaste').value);
    if(!p)return toast('좌표를 찾지 못했습니다.\n지도에서 장소를 오른쪽 클릭(휴대폰은 길게 누르기)해서 나오는 좌표(예: 37.5665, 126.9780)나 주소창의 링크를 붙여넣어 주세요. 짧은 링크(naver.me, goo.gl)는 읽을 수 없습니다.',true);
    setPos(p.lat,p.lng,true);$('vpaste').value=''};
  $('vpaste').onkeydown=e=>{if(e.key==='Enter')$('vpb').click()};
  $('here').onclick=()=>navigator.geolocation.getCurrentPosition(p=>setPos(p.coords.latitude,p.coords.longitude,true),()=>toast('위치 권한을 허용해 주세요',true),{enableHighAccuracy:true});
  document.querySelectorAll('[data-rad]').forEach(b=>b.onclick=()=>{$('vr').value=b.dataset.rad;draw();setBar()});
  ['vlat','vlng','vr'].forEach(id=>$(id).addEventListener('input',()=>{draw();const la=num($('vlat').value),ln=num($('vlng').value);if(P&&valid(la,ln)&&id!=='vr')P.view(la,ln)}));
  // 카카오 키 연결 시험
  $('kdom').textContent=location.origin;
  $('ktest').onclick=async()=>{const key=$('kkey').value.trim(),st=$('kstat');if(!key){st.textContent='키를 입력하세요';st.className='hint bad';return}
    st.textContent='확인 중…';st.className='hint';
    try{await loadKakao(key);const g=new kakao.maps.services.Geocoder();const ok=await new Promise(res=>g.addressSearch('서울특별시 중구 세종대로 110',(r,s)=>res(s===kakao.maps.services.Status.OK)));
      st.textContent=ok?'연결되었습니다. [설정 저장]을 누르고 새로고침하면 카카오 지도로 바뀝니다':'키는 불러왔지만 검색이 거부되었습니다. 웹 주소 등록과 카카오맵 사용 설정을 확인하세요';st.className='hint '+(ok?'ok':'bad')}
    catch(e){st.textContent='연결 실패: '+e.message+' — 키를 다시 확인하세요';st.className='hint bad'}};
  window.syncMap=async function(){await ready();P.resize();draw();const la=num($('vlat').value),ln=num($('vlng').value);if(valid(la,ln))P.view(la,ln)};
})();
