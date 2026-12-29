/* 서무 종합프로그램 공통 스크립트 (모든 도구 화면에 같이 들어간다) */
(function(){
  var framed=window.parent!==window,root=document.documentElement;
  function tell(m){if(framed)window.parent.postMessage(m,'*');}
  function dark(on){
    root.classList.toggle('seomu-dark',on);
    if(root.hasAttribute('data-theme'))root.setAttribute('data-theme',on?'dark':'light'); /* 자체 data-theme 를 쓰는 도구(수료증 취합) */
  }

  /* 1) 바깥 화면과 주고받기: 어두운 화면, 알림·확인 창, 단축키 */
  try{if(framed&&window.parent.document.documentElement.classList.contains('dark'))dark(true);}catch(e){}
  var asks={},askNo=0;
  window.addEventListener('message',function(e){
    var d=e.data;if(!d||typeof d!=='object')return;
    if(d.__seomuTheme)dark(d.__seomuTheme==='dark');
    if(d.__seomuDo)act(d.__seomuDo);
    if(d.__seomuAnswer&&asks[d.__seomuAnswer.id]){asks[d.__seomuAnswer.id](d.__seomuAnswer.ok);delete asks[d.__seomuAnswer.id];}
  });
  tell({__seomuReady:1});
  var nativeAlert=window.alert;
  window.alert=function(m){if(framed)tell({__seomuAlert:String(m)});else nativeAlert.call(window,m);};
  window.seomuToast=function(m){if(framed)tell({__seomuToast:String(m),up:room()});else nativeAlert.call(window,m);};
  /* 예/아니오 묻기: seomuConfirm('본문',{title,ok,danger}).then(예면 true). 고를 것이 둘이면 alt 에 다른 단추 이름을 적는다(누르면 'alt') */
  window.seomuConfirm=function(text,o){
    o=o||{};
    if(!framed)return Promise.resolve(window.confirm((o.title?o.title+'\n\n':'')+text));
    return new Promise(function(res){var id=++askNo;asks[id]=res;tell({__seomuAsk:{id:id,text:String(text),title:o.title,ok:o.ok,alt:o.alt,danger:o.danger}});});
  };
  var hot=/*@include hotkey.js*/;
  document.addEventListener('keydown',function(e){
    var k=hot(e);if(!k)return;
    if(k==='Escape'){ /* 이 화면에 열린 창이 있으면 그것부터 닫는다 */
      var open=[].filter.call(document.querySelectorAll('.modal-bg'),function(m){return m.offsetParent!==null||getComputedStyle(m).display!=='none';}).pop();
      var x=open&&open.querySelector('[data-close]');
      if(open){if(x){commit();x.click();}return;}
    }else{
      e.preventDefault();
      if(ACTS[k]){act(k);return;}
    }
    if(/^\d$/.test(k))commit();
    tell({__seomuKey:k});
  });

  /* 단축키로 하는 일: Ctrl+O 파일 넣기, Ctrl+Enter 파란 단추, Ctrl+S 내려받기, Alt+←/→ 단계, / 찾기.
     단추나 상자에 data-key="open|run|save" 를 적어 두면 그것을 먼저 쓴다 */
  function seen(x){return x.checkVisibility?x.checkVisibility({visibilityProperty:true}):x.offsetParent!==null;}
  function all(sel){
    var top=[].filter.call(document.querySelectorAll('.modal-bg'),seen).pop();
    return [].filter.call((top||document).querySelectorAll(sel),seen);
  }
  function room(){ /* 열린 창의 단추 줄과 겹칠 자리면 그 위에 띄운다 */
    var a=[].filter.call(document.querySelectorAll('.modal-bg .modal-actions'),seen).pop(),r=a&&a.getBoundingClientRect();
    return r&&r.bottom>innerHeight-160?Math.round(innerHeight-r.top+10):0;
  }
  function commit(){var a=document.activeElement;if(a&&a!==document.body&&a.blur)a.blur();} /* 적던 값을 먼저 확정한다: 마우스로 누를 때처럼 */
  function blues(){return all('.btn:not(.outline,.ghost,.danger)');}
  function press(b,none){
    if(!b){seomuToast(none);return;}
    if(b.disabled||b.classList.contains('disabled')){
      var say=b.closest('.bar'),t=say&&say.querySelector('.say');
      seomuToast((t&&t.textContent.trim())||'아직 누를 수 없습니다. 비어 있는 칸이나 파일을 확인해 주세요.');return;
    }
    commit();b.click();
  }
  function runBtn(){var b=blues();return all('[data-key~="run"]')[0]||b.filter(function(x){return x.closest('.bar');}).pop()||b[0];}
  function saveBtn(){
    var b=all('.btn').filter(function(x){return /내려받기|ZIP/.test(x.textContent);});
    return all('[data-key~="save"]')[0]||b.filter(function(x){return !x.disabled&&!/outline|ghost/.test(x.className);})[0]||b.filter(function(x){return !x.disabled;})[0]||b[0];
  }
  var ACTS={
    open:function(){
      var d=all('[data-key~="open"],.drop');
      var x=d.filter(function(e){var h=e.closest('.pick')||e.parentNode;return !h.querySelector('.file-chip');})[0]||d[0];
      if(x){commit();x.click();}else seomuToast('이 화면에는 파일을 넣는 칸이 없습니다.');
    },
    run:function(){press(runBtn(),'이 화면에는 누를 단추가 없습니다.');},
    save:function(){
      var b=saveBtn(),n=!b&&all('.seomu-stepnav')[0]; /* 단계가 있는 도구에서 '다음' 단추를 대신 누르지 않게 */
      if(n)seomuToast('이 단계에는 내려받을 것이 없습니다. 마지막 단계에서 내려받을 수 있습니다.');else press(b||runBtn(),'이 화면에는 내려받을 것이 없습니다.');
    },
    prev:function(){var b=all('[data-key~="prev"],.seomu-stepnav [data-d="-1"]')[0];if(b){commit();b.click();}},
    next:function(){var b=all('[data-key~="next"],.seomu-stepnav [data-d="1"]')[0];if(b){commit();b.click();}},
    find:function(){var i=all('.search input')[0];if(i){i.focus();i.select();}}
  };
  function act(k){if(ACTS[k])ACTS[k]();}
  document.addEventListener('pointerover',function(e){ /* 단추에 올리면 듣는 단축키를 알려준다 */
    var b=e.target.closest&&e.target.closest('.btn,.drop');if(!b||b.title||b._k)return;b._k=1;
    if(b===saveBtn())b.title='Ctrl+S';else if(b===runBtn())b.title='Ctrl+Enter';else if(b.matches('.drop')&&b===all('.drop')[0])b.title='Ctrl+O';
  });
  document.addEventListener('pointerdown',function(){tell({__seomuDown:1});});

  /* 스크롤: 숫자칸 위에서 바퀴를 굴리면 값이 바뀌던 것을 막는다(칸에서 빠져나와 화면만 넘어간다) */
  document.addEventListener('wheel',function(e){
    var a=document.activeElement;
    if(a&&a===e.target&&(a.type==='number'||a.tagName==='SELECT'))a.blur();
  },{passive:true,capture:true});

  /* 금액 칸 <input type="text" inputmode="numeric" data-won>: 화면에는 12,000 으로 보이고, 프로그램이 읽는 value 는 숫자만이다.
     적는 동안에는 건드리지 않고(되돌리기가 살아 있게) 칸을 떠날 때 쉼표를 붙인다 */
  var RAW=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value');
  function plain(v){
    v=String(v==null?'':v).replace(/[０-９]/g,function(c){return String.fromCharCode(c.charCodeAt(0)-65248);}).replace(/[^\d.-]/g,'');
    return v===''||isNaN(+v)?'':v;
  }
  function comma(v){v=plain(v);return v===''?'':(+v).toLocaleString('ko-KR');}
  function money(e){
    if(e._won)return;e._won=1;var v=RAW.get.call(e);
    Object.defineProperty(e,'value',{configurable:true,get:function(){return plain(RAW.get.call(e));},set:function(v){RAW.set.call(e,comma(v));}});
    e.value=v;
  }
  function moneys(n){if(n.nodeType!==1)return;if(n.matches('input[data-won]'))money(n);[].forEach.call(n.querySelectorAll('input[data-won]'),money);}
  moneys(document.documentElement);
  new MutationObserver(function(l){l.forEach(function(m){[].forEach.call(m.addedNodes,moneys);});}).observe(document.documentElement,{childList:true,subtree:true});
  ['change','focusout'].forEach(function(t){document.addEventListener(t,function(e){var x=e.target;if(x._won){var v=RAW.get.call(x),c=comma(v);if(v!==c)RAW.set.call(x,c);}},true);});

  /* 2) 큰 라이브러리는 필요할 때만 내려받는다. 같은 주소는 도구끼리 브라우저 캐시를 같이 쓴다 */
  var CD='https://cdnjs.cloudflare.com/ajax/libs/';
  var LIBS={
    xlsx:{u:CD+'xlsx/0.18.5/xlsx.full.min.js',g:'XLSX'},
    jszip:{u:CD+'jszip/3.10.1/jszip.min.js',g:'JSZip'},
    exceljs:{u:CD+'exceljs/4.4.0/exceljs.min.js',g:'ExcelJS'},
    ocr:{u:'https://cdn.jsdelivr.net/npm/tesseract.js@5.1.1/dist/tesseract.min.js',g:'Tesseract'},
    face:{u:'https://cdn.jsdelivr.net/npm/face-api.js@0.22.2/dist/face-api.min.js',g:'faceapi'},
    pdf:{u:CD+'pdf.js/3.11.174/pdf.min.js',g:'pdfjsLib',after:function(){
      try{window.pdfjsLib.GlobalWorkerOptions.workerSrc=CD+'pdf.js/3.11.174/pdf.worker.min.js';}catch(e){}
    }}
  };
  var pending={};
  window.seomuLoad=function(name){
    var L=LIBS[name];
    if(!L)return Promise.resolve(false);
    if(window[L.g]){if(L.after)L.after();return Promise.resolve(true);}
    if(pending[name])return pending[name];
    pending[name]=new Promise(function(res){
      var s=document.createElement('script');
      s.src=L.u;s.async=true;
      s.onload=function(){if(L.after)L.after();res(!!window[L.g]);};
      s.onerror=function(){delete pending[name];res(false);};
      document.head.appendChild(s);
    });
    return pending[name];
  };
  /* 꼭 있어야 할 때: 못 받으면 무엇을 하면 되는지 적어서 던진다 */
  window.seomuNeed=function(){
    return Promise.all([].map.call(arguments,window.seomuLoad)).then(function(r){
      if(r.indexOf(false)>=0)throw new Error('파일을 다루는 부품을 내려받지 못했습니다. 인터넷 연결을 확인하고 다시 해 주세요.');
    });
  };

  /* PDF 열기. 글꼴이 들어 있지 않은 한글 PDF(민원·행정 시스템에서 뽑은 것)도 읽히게 글자표 주소를 함께 준다 */
  window.seomuPdf=async function(file,opt){
    await seomuNeed('pdf');
    var o={data:new Uint8Array(await file.arrayBuffer()),cMapUrl:'https://cdn.jsdelivr.net/npm/pdfjs-dist@3.11.174/cmaps/',cMapPacked:true};
    for(var k in opt||{})o[k]=opt[k];
    try{return await pdfjsLib.getDocument(o).promise;}
    catch(e){throw new Error('"'+file.name+'"'+seomuJosa(file.name,'을/를')+' 열지 못했습니다.\n'+(e&&e.name==='PasswordException'?'암호가 걸린 PDF입니다. 암호를 푼 PDF로 저장한 뒤 넣어 주세요.':'파일이 손상되었거나 PDF가 아닙니다. 다른 프로그램에서 열리는지 먼저 확인해 주세요.'));}
  };

  /* 글자 인식 일꾼 하나(기본은 한글만, 영문·숫자가 많으면 'kor+eng'). 부품이나 글자 자료를 못 받거나 45초가 넘으면 null → 부른 쪽이 '글자는 못 읽었다'고 알린다 */
  window.seomuOcr=async function(lang){
    if(!(await seomuLoad('ocr')))return null;
    return new Promise(function(res){
      var t=setTimeout(function(){res(null);},45000),end=function(w){clearTimeout(t);res(w);},no=function(e){console.warn('글자 인식 준비 실패',e);end(null);};
      try{Tesseract.createWorker(lang||'kor',1,{errorHandler:no}).then(end,no);}catch(e){no(e);}
    });
  };

  /* 엑셀·CSV 열기. CSV 는 저장된 글자 방식(UTF-8, 한글 윈도우)을 알아내고 값은 적힌 그대로 둔다 */
  window.seomuBook=async function(file){
    await seomuNeed('xlsx');
    var buf=await file.arrayBuffer(),t;
    if(/\.(csv|txt)$/i.test(file.name)){
      try{t=new TextDecoder('utf-8',{fatal:true}).decode(buf);}catch(e){t=new TextDecoder('euc-kr').decode(buf);}
      return XLSX.read(t,{type:'string',raw:true});
    }
    try{return XLSX.read(buf,{type:'array',cellNF:true});}
    catch(e){throw new Error(/password|encrypt/i.test(e.message)?'암호가 걸린 엑셀입니다. 암호를 풀어 저장한 뒤 넣어 주세요.':'엑셀을 열지 못했습니다. 엑셀에서 열어 .xlsx 로 다시 저장한 뒤 넣어 주세요.');}
  };
  /* 시트 → 글자 표. 날짜로 저장된 칸은 '2026-09-01 09:00' 꼴로, 계좌처럼 긴 숫자는 3.0E+12 가 아니라 그대로 읽는다. raw: 금액은 숫자 그대로 두고 날짜만 글자로 */
  window.seomuRows=function(ws,empty,raw){
    var p2=function(n){return ('0'+n).slice(-2);};
    for(var k in ws){
      var c=ws[k];if(k.charAt(0)==='!'||!c||c.t!=='n')continue;
      if(c.z&&XLSX.SSF.is_date(c.z)){
        var d=XLSX.SSF.parse_date_code(c.v);if(!d||d.y<1901)continue;
        c.w=d.y+'-'+p2(d.m)+'-'+p2(d.d)+(d.H||d.M?' '+p2(d.H)+':'+p2(d.M):'');
        if(raw){c.t='s';c.v=c.w;}
      }else if(/\d[eE][+-]?\d/.test(c.w||''))c.w=String(c.v);
    }
    return XLSX.utils.sheet_to_json(ws,{header:1,defval:empty===undefined?'':empty,raw:!!raw});
  };

  /* 3) 파일 넣기 */
  document.addEventListener('click',function(e){ /* 같은 파일을 다시 골라도 다시 읽게 */
    var t=e.target;if(t&&t.type==='file'&&t.tagName==='INPUT')t.value='';
  },true);
  ['dragover','drop'].forEach(function(t){ /* 상자 밖에 놓아도 브라우저가 그 파일을 열어 작업이 날아가지 않게 */
    window.addEventListener(t,function(e){
      if(e.dataTransfer&&[].indexOf.call(e.dataTransfer.types||[],'Files')>=0)e.preventDefault();
    });
  });
  /* 끌어다 놓은 폴더 속 파일을 모두 꺼낸다(폴더 안의 폴더까지). 어느 폴더에 있었는지는 _path 에 적어 둔다 */
  function flat(a){return [].concat.apply([],a);}
  function walk(en){
    if(en.isFile)return new Promise(function(ok){en.file(function(f){try{f._path=en.fullPath.replace(/^\//,'');}catch(e){}ok([f]);},function(){ok([]);});});
    var r=en.createReader(),got=[];
    return new Promise(function(ok){(function next(){r.readEntries(function(l){if(l.length){got=got.concat(l);next();}else ok(got);},function(){ok(got);});})();}).then(function(l){return Promise.all(l.map(walk));}).then(flat);
  }
  /* 상자 하나에 누르기·끌어놓기·글쇠를 한 번에 단다: seomuDrop(상자, 입력칸, 파일들을 받을 함수) */
  window.seomuDrop=function(box,input,fn){
    var depth=0;
    function hasFiles(e){return e.dataTransfer&&[].indexOf.call(e.dataTransfer.types||[],'Files')>=0;}
    function give(list){
      var a=[].slice.call(list||[]);if(!a.length)return;
      if(!input.multiple&&a.length>1)seomuToast('여기에는 파일을 하나만 넣을 수 있어 "'+a[0].name+'"만 넣었습니다.');
      fn(input.multiple?a:a.slice(0,1));
    }
    if(!box.hasAttribute('tabindex')&&box.tagName!=='LABEL'){box.tabIndex=0;box.setAttribute('role','button');}
    box.addEventListener('click',function(e){if(e.target.closest('button,a,input,select')||box.tagName==='LABEL')return;input.click();});
    box.addEventListener('keydown',function(e){if(e.target===box&&(e.key==='Enter'||e.key===' ')){e.preventDefault();input.click();}});
    box.addEventListener('dragenter',function(e){if(hasFiles(e)){depth++;box.classList.add('over');}});
    box.addEventListener('dragleave',function(e){if(hasFiles(e)&&--depth<=0){depth=0;box.classList.remove('over');}});
    box.addEventListener('dragover',function(e){if(hasFiles(e)){e.preventDefault();e.dataTransfer.dropEffect='copy';}});
    box.addEventListener('drop',function(e){
      depth=0;box.classList.remove('over');if(!hasFiles(e))return;e.preventDefault();e.stopPropagation();
      var en=[].map.call(e.dataTransfer.items||[],function(i){return i.webkitGetAsEntry&&i.webkitGetAsEntry();}).filter(Boolean);
      if(!en.some(function(x){return x.isDirectory;})){give(e.dataTransfer.files);return;}
      if(!input.multiple){seomuToast('여기에는 폴더가 아니라 파일을 하나 넣어 주세요.');return;}
      Promise.all(en.map(walk)).then(function(a){a=flat(a);if(a.length)give(a);else seomuToast('폴더에 파일이 없습니다.');});
    });
    input.addEventListener('click',function(e){e.stopPropagation();});
    input.addEventListener('change',function(){give(input.files);});
  };
  /* 넣은 파일 표시: seomuChip(자리, 이름, 덧붙일 말, 빼기를 눌렀을 때) — 이름을 비우면 지운다 */
  window.seomuChip=function(host,name,sub,onRemove){
    host.textContent='';if(!name)return;
    var c=document.createElement('span'),n=document.createElement('span');
    c.className='file-chip';n.className='nm';n.textContent=name;n.title=name;c.appendChild(n);
    if(sub){var s=document.createElement('small');s.textContent=sub;c.appendChild(s);}
    if(onRemove){var x=document.createElement('button');x.type='button';x.textContent='빼기';x.title='이 파일 빼기';x.addEventListener('click',onRemove);c.appendChild(x);}
    host.appendChild(c);
  };

  /* 내려받기: 못 쓰는 글자를 뺀 이름으로 저장하고 짧게 알린다 */
  var saved={},again=true;
  document.addEventListener('click',function(e){again=e.detail!==1;},true); /* 따로 한 번 누른 것인지, 거듭 누르거나 글쇠를 꾹 누른 것인지 */
  window.seomuSave=function(data,name,type){
    var blob=data instanceof Blob?data:new Blob([data],{type:type||'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'}),a=document.createElement('a');
    name=name.replace(/[\\\/:*?"<>|\x00-\x1f]/g,' ').replace(/\s+/g,' ').trim();
    if(again&&saved.name===name&&Date.now()-saved.t<1200)return; /* 거듭 눌러도 한 번만. 내용을 고쳐 곧바로 다시 누른 것은 받는다 */
    saved={name:name,t:Date.now()};
    a.href=URL.createObjectURL(blob);a.download=name;document.body.appendChild(a);a.click();
    setTimeout(function(){URL.revokeObjectURL(a.href);a.remove();},4000);
    seomuToast('내려받았습니다: '+name);
  };

  /* 받침에 맞는 토씨: '김영희'+seomuJosa('김영희','을/를') → 김영희를. 숫자와 영문은 읽는 소리로 본다 */
  window.seomuJosa=function(word,pair){
    var p=pair.split('/'),c=String(word==null?'':word).replace(/[^가-힣A-Za-z0-9]+$/,'').slice(-1),k=c.charCodeAt(0),b=0; /* b: 0 받침 없음, 8 ㄹ */
    if(k>=0xAC00&&k<=0xD7A3)b=(k-0xAC00)%28;else if(/\d/.test(c))b=[21,8,0,16,0,0,1,8,8,0][c];else if(/[lr]/i.test(c))b=8;else if(/[mn]/i.test(c))b=4;
    return b&&!(b===8&&p[0]==='으로')?p[0]:p[1];
  };
  /* 오류를 우리말로. 브라우저가 낸 영어 오류는 보이지 않고 할 일을 적는다 */
  window.seomuWhy=function(e,todo){var m=e&&e.message||'';return /[가-힣]/.test(m)?m:todo||'화면을 닫지 말고 잠시 뒤에 다시 눌러 주세요.';};

  /* 오래 걸리는 일을 하는 동안 단추 글자를 바꾼다. 폭은 그대로 두어 옆이 밀리지 않게: seomuBusy(단추,'읽는 중 3/10'), 끝나면 seomuBusy(단추) */
  window.seomuBusy=function(b,text){
    if(text==null){if(b._t!=null){b.textContent=b._t;b._t=null;}b.style.minWidth='';b.disabled=false;return;}
    if(b._t==null){b._t=b.textContent;b.style.minWidth=Math.ceil(b.getBoundingClientRect().width)+'px';}
    b.disabled=true;b.textContent=text;
  };

  /* 표: 폭이 다 들어가면 쪽과 함께 넘기고 머리줄만 위에 붙인다(.fits). 넘치면 표 안에서 옆으로 넘긴다 */
  var sizes=window.ResizeObserver&&new ResizeObserver(function(es){
    var done=[];es.forEach(function(e){var t=e.target.closest('.tbl');if(t&&done.indexOf(t)<0){done.push(t);fit(t);}});
  });
  function fit(t){var g=t.querySelector('table');if(!g||!t.offsetWidth)return;t.classList.toggle('fits',g.offsetWidth<=t.offsetWidth+1);more(t);}
  function more(t){t.classList.toggle('more',!t.classList.contains('fits')&&t.scrollLeft+t.clientWidth<t.scrollWidth-2);} /* 오른쪽에 더 있으면 끝을 흐리게 */
  document.addEventListener('scroll',function(e){var t=e.target;if(t.classList&&t.classList.contains('tbl'))more(t);},true);
  function watch(){
    [].forEach.call(document.querySelectorAll('.tbl'),function(t){
      var g=t.querySelector('table');if(!g||t._g===g)return;
      t._g=g;if(sizes){sizes.observe(t);sizes.observe(g);}fit(t);
    });
  }
  if(window.MutationObserver)new MutationObserver(watch).observe(document.documentElement,{childList:true,subtree:true});
  document.addEventListener('DOMContentLoaded',watch);

  /* 창 크기를 바꾸면 줄이 접히고 펴지면서 보던 줄이 밀려난다. 적고 있던 칸이나 화면 가운데 줄을 기억해 두었다가 같은 높이에 붙잡아 둔다.
     (resize 는 이미 밀려난 뒤에 오므로 스크롤을 멈췄을 때, 칸을 옮겼을 때, 마우스가 화면 밖으로 나갈 때 미리 적어 둔다) */
  var held=null,sizing=false,calm=0,due=0,size='',moved=0;
  function now(){return innerWidth+'x'+innerHeight;}
  function isBox(e){return e.scrollHeight>e.clientHeight+1&&/auto|scroll/.test(getComputedStyle(e).overflowY);} /* 표처럼 안에서 따로 스크롤되는 상자 */
  function boxes(e){var a=[];for(e=e.parentElement;e&&e!==document.body;e=e.parentElement)if(isBox(e))a.push(e);return a;}
  function loose(e){for(var c;e&&e!==document.body&&!isBox(e);e=e.parentElement){c=getComputedStyle(e);if(c.position==='fixed'||c.position==='sticky'&&(c.top!=='auto'||c.bottom!=='auto'))return true;}return false;} /* 위아래 스크롤과 따로 노는 것 */
  function road(e){var a=[];for(;e&&e!==document.body&&!e.id;e=e.parentElement)a.unshift([].indexOf.call(e.parentElement.children,e));return {id:e&&e.id,a:a};} /* 표를 새로 그려도 같은 자리를 다시 찾게 */
  function walkTo(r){var e=r.id?document.getElementById(r.id):document.body;r.a.forEach(function(i){e=e&&e.children[i];});return e;}
  function rowOf(e){ /* e 가 든 줄. 줄이 화면 절반보다 크면(펼쳐 둔 줄) e 만 */
    if(!e||loose(e))return null;var big=function(x){return x.getBoundingClientRect().height>innerHeight*.5;},x=e.closest('tr,li,p,summary,.field,.drop,.sec-h');
    return x&&!big(x)?x:x&&!big(e)?e:null;
  }
  function hold(){
    if(sizing||!innerHeight||size&&size!==now())return; /* 크기가 막 바뀌어 이미 밀려난 뒤면 적지 않는다 */
    held=null;size=now();
    var a=document.activeElement,r=a&&a!==document.body&&a.getBoundingClientRect(),x=r&&r.height&&r.top>=0&&r.bottom<=innerHeight?rowOf(a):null;
    for(var j=0;j<9&&!x;j++){ /* 가운데가 빈 곳이면 조금씩 옮겨 본다 */
      var L=document.elementsFromPoint(innerWidth*[.5,.3,.7][j%3],innerHeight*[.4,.46,.52][j/3|0]);for(var i=0;i<L.length&&!x;i++)x=rowOf(L[i]);
    }
    if(x&&(scrollY>8||boxes(x).some(function(b){return b.scrollTop>8;})))held={e:x,road:road(x),at:x.getBoundingClientRect().top/innerHeight};
  }
  function soon(e){if(e.type==='scroll'&&Date.now()-moved<150)return;clearTimeout(due);due=setTimeout(hold,120);} /* 아래 keep 이 옮긴 것은 사용자가 스크롤한 것이 아니다 */
  ['scroll','focusin','pointerup','keyup'].forEach(function(t){window.addEventListener(t,soon,{passive:true,capture:true});});
  document.documentElement.addEventListener('mouseleave',hold);
  function keep(){if(!held||!innerHeight)return;if(!held.e.isConnected)held.e=walkTo(held.road)||held.e;
    var r=held.e.getBoundingClientRect(),d=r.top-held.at*innerHeight;if(!r.height)return;
    boxes(held.e).forEach(function(b){var y=b.scrollTop;if(Math.abs(d)>1){b.scrollTop+=d;d-=b.scrollTop-y;}});if(Math.abs(d)>.5)scrollBy(0,d);moved=Date.now();
  }
  window.addEventListener('resize',function(){
    if(!innerHeight)return;if(!held){size=now();return;}
    sizing=true;clearTimeout(calm);calm=setTimeout(function(){keep();sizing=false;size=now();},300); /* 처음 자리를 그대로 기억해 두어야 창을 되돌렸을 때 똑같다 */
    keep();requestAnimationFrame(keep); /* 표가 옆으로 넘기는 모양으로 바뀌고 나서 한 번 더 */
  });

  /* 표에 적기: 엑셀처럼 Enter·↑↓ 로 위아래 칸, Ctrl+D 로 윗칸 값, 엑셀에서 복사한 여러 칸을 한 번에 붙여넣기.
     .tbl 에 data-add="#단추" 를 적어 두면 줄이 모자랄 때 그 단추로 줄을 늘린다 */
  var CELL='input:not([type=checkbox],[type=radio],[type=file],[type=hidden]),select,textarea';
  function place(x){
    var td=x.closest&&x.closest('td'),t=td&&td.closest('.tbl');if(!t||!x.matches(CELL))return null;
    var tr=td.parentNode,b=tr.parentNode;return {t:t,b:b,g:b.parentNode,r:[].indexOf.call(b.rows,tr),c:td.cellIndex,k:[].indexOf.call(td.querySelectorAll(CELL),x),bi:[].indexOf.call(b.parentNode.tBodies,b)};
  }
  function cellAt(p,r,c){ /* 값을 넣으면 표를 새로 그리는 도구가 있어 그때그때 다시 찾는다 */
    var g=p.g.isConnected?p.g:p.t.querySelector('table'),b=g&&g.tBodies[p.bi],tr=b&&b.rows[r],td=tr&&tr.cells[c];
    if(!td||tr.hidden)return null;
    var x=td.querySelectorAll(CELL);x=x[p.k]||x[0];return x&&!x.disabled&&!x.readOnly&&seen(x)?x:null;
  }
  function step(p,d){
    var n=(p.g.tBodies[p.bi]||{rows:[]}).rows.length;
    for(var r=p.r+d;r>=0&&r<n;r+=d){var x=cellAt(p,r,p.c);if(x)return x;}
    return null;
  }
  function addRow(p){var s=p.t.getAttribute('data-add'),b=s&&document.querySelector(s);if(!b||b.disabled)return false;b.click();return true;}
  function goTo(x){x.focus();if(x.select&&x.type!=='date'&&x.type!=='time')try{x.select();}catch(e){}}
  function put(x,v){
    v=String(v).trim();
    if(x.tagName==='SELECT'){
      var q=v.replace(/\s/g,''),o=[].filter.call(x.options,function(o){return o.value===v||o.text.replace(/\s/g,'')===q;})[0]||
        [].filter.call(x.options,function(o){var t=o.text.replace(/\s/g,'');return q&&t&&(t.indexOf(q)>=0||q.indexOf(t)>=0);})[0];
      if(!o)return false;x.value=o.value;
    }else if(x.type==='number'||x._won){var n=v.replace(/[^\d.-]/g,'');if(v&&(n===''||isNaN(+n)))return false;x.value=n;}
    else if(x.type==='date'){var m=/(\d{4})\D+(\d{1,2})\D+(\d{1,2})/.exec(v);if(v&&!m)return false;x.value=m?m[1]+'-'+('0'+m[2]).slice(-2)+'-'+('0'+m[3]).slice(-2):'';}
    else x.value=v;
    x.dispatchEvent(new Event('input',{bubbles:true}));x.dispatchEvent(new Event('change',{bubbles:true}));return true;
  }
  document.addEventListener('keydown',function(e){
    if(e.isComposing||e.defaultPrevented||e.altKey)return;
    var x=e.target,p,y,ctrl=e.ctrlKey||e.metaKey;
    if(ctrl&&!e.shiftKey&&e.code==='KeyD'){
      p=place(x);if(!p)return;e.preventDefault();y=step(p,-1);if(y)put(x,y.value);return;
    }
    if(ctrl)return;
    var d=e.key==='Enter'?(e.shiftKey?-1:1):e.key==='ArrowDown'?1:e.key==='ArrowUp'?-1:0;
    if(!d||(x.tagName==='SELECT'&&e.key!=='Enter')||x.tagName==='TEXTAREA'||(/^(date|time|month)$/.test(x.type)&&e.key!=='Enter'))return;
    p=place(x);if(!p)return;
    y=step(p,d);
    if(!y&&e.key==='Enter'&&d>0&&addRow(p))y=cellAt(p,p.r+1,p.c);
    if(y||e.key!=='Enter'||p.t.hasAttribute('data-add'))e.preventDefault();
    if(y)goTo(y);
  });
  document.addEventListener('paste',function(e){
    var p=place(e.target),s=e.clipboardData&&e.clipboardData.getData('text/plain');
    if(!p||!s||!/[\t\n]/.test(s.replace(/\r?\n$/,'')))return;
    e.preventDefault();
    var rows=s.replace(/\r/g,'').replace(/\n$/,'').split('\n').map(function(l){return l.split('\t');}),r=p.r,left=0,bad=0,n=0;
    rows.forEach(function(v){
      var b=p.t.querySelectorAll('table')[0].tBodies[p.bi];
      while(b.rows[r]&&(b.rows[r].hidden||b.rows[r].cells.length<=p.c))r++; /* 걸러서 숨은 줄, 설명만 있는 줄은 건너뛴다 */
      if(r>=b.rows.length&&!addRow(p)){left++;return;}
      v.forEach(function(w,i){var x=cellAt(p,r,p.c+i);if(!x)return;if(put(x,w))n++;else bad++;});
      r++;
    });
    seomuToast(n+'칸에 붙여넣었습니다.'+(left?' 줄이 모자라 '+left+'줄은 넣지 못했습니다.':'')+(bad?' 맞지 않는 값 '+bad+'개는 건너뛰었습니다.':''));
  });

  /* 4) 글꼴(Pretendard, 필요한 글자만 조각으로 받음)은 첫 그림을 막지 않게 뒤늦게 불러온다 (그 전엔 기본 한글 글꼴) */
  var f=document.createElement('link');
  f.rel='stylesheet';f.media='print';
  f.href='https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css';
  f.onload=function(){f.media='all';};
  document.head.appendChild(f);

  /* 5) 단계가 있는 도구(.tabbtn 단계 + .tab 화면)에는 아래에 '이전, 다음' 단추 줄을 붙인다 */
  window.seomuStepNav=function(opt){
    var btns=[].slice.call(document.querySelectorAll(opt.btns)),host=document.querySelector(opt.host);
    if(btns.length<2||!host)return;
    var bar=document.createElement('div');bar.className='bar seomu-stepnav';
    bar.innerHTML='<button type="button" class="btn outline" data-d="-1"></button><span class="say"></span><button type="button" class="btn" data-d="1"></button>';
    host.appendChild(bar);
    var prev=bar.querySelector('[data-d="-1"]'),next=bar.querySelector('[data-d="1"]');
    function cur(){for(var i=0;i<btns.length;i++)if(btns[i].classList.contains('active'))return i;return 0;}
    function name(b){return b.getAttribute('data-title')||b.textContent.trim();}
    function sync(){
      var i=cur();
      prev.hidden=i===0;next.hidden=i===btns.length-1;
      if(i>0)prev.textContent='이전: '+name(btns[i-1]);
      if(i<btns.length-1)next.textContent='다음: '+name(btns[i+1]);
      (document.scrollingElement||root).scrollTop=0;
    }
    bar.addEventListener('click',function(e){
      var t=e.target.closest('[data-d]');if(!t)return;
      var j=cur()+parseInt(t.getAttribute('data-d'),10);
      if(btns[j])btns[j].click();
    });
    btns.forEach(function(b){b.addEventListener('click',function(){setTimeout(sync,0);});});
    sync();
    return bar.querySelector('.say');
  };
})();
