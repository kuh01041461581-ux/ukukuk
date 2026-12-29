/* 개인정보로 보이는 글자 찾기 (얼굴·개인정보 블러). 화면 없이 글자와 자리만 다룬다 → tests/test_pii.js 로 바로 시험한다.
   runs  읽는 차례로 놓인 글자 조각 [{str, sep, rect(f0,f1)→{x,y,w,h}, cw?, chars?}]  (sep: 앞 조각과의 사이. '\t' 는 떨어진 칸, '\n' 은 다음 줄)
   keys  찾을 종류 ['rrn','name',…]      words  함께 가릴 단어 */
var SEOMU_PII=(function(){
  var DASH='[-–−‐‑—－~_]',N='[0-9０-９]',S1='[ \\t]?',NB='(?<![0-9０-９])',NA='(?![0-9０-９])',SEP='(?:\\s*[-–−‐‑—－~_.·/)]\\s*|[ \\t]*)';
  function D(n){return Array(n).fill(N).join(S1);} /* 칸마다 띄어 쓴 숫자(9 0 0 1 …)까지 */
  function W(list){return '(?:'+list.map(function(w){return w.split('').join('[ \\t]{0,8}');}).join('|')+')';} /* "성      명" 처럼 벌려 쓴 말 */
  var REGION='(?:서울|부산|대구|인천|광주|대전|울산|세종|경기|강원|충북|충남|전북|전남|경북|경남|제주)';
  var PLATE='가나다라마거너더러머버서어저고노도로모보소오조구누두루무부수우주아바사자배하허호';
  var BANKS='(?:농협|축협|수협|신협|산림조합|새마을금고|우체국|저축은행|(?:KB|NH|IBK|KEB|SC)?[ \\t]?(?:국민|신한|우리|하나|기업|제일|씨티|부산|대구|광주|전북|경남|제주|산업|외환)(?:은행)?|(?:카카오|케이|토스|iM|아이엠)[ \\t]?뱅크)';
  var ACCT='((?:\\d{2,6}[ \\t]?[-–−‐‑—－]\\s?){1,3}\\d{1,8}|\\d{10,16})';
  var DATE='(?:(?:19|20)?\\d{2}[ \\t]*[.\\-/년][ \\t]*\\d{1,2}[ \\t]*[.\\-/월][ \\t]*\\d{1,2}(?:[ \\t]*일)?|(?:19|20)\\d{6}|\\d{6})(?!\\d)';
  /* 이름: 붙여 쓴 것, 한 글자씩 띄운 것, 성만 띄운 것 */
  var NAME='((?:[가-힣]{2,4}|[가-힣](?:[ \\t]{1,3}[가-힣]){1,3}|[가-힣]{1,2}[ \\t][가-힣]{2}))(?![가-힣])';
  var WHO=['성명','성함','이름','예금주명','예금주'],WHO2=['신청인','신청자','수령인','수령자','대표자','보호자','세대주','위임인','위임자','수임인','수임자','대리인','서약자','서약인','청구인','청구자','동의자','동의인','참가자','참석자','민원인','근로자','계약자','납세자','납세의무자','소유자','임차인','임대인','영수인','강사명','강사','채주'];
  var SUR='김이박최정강조윤장임한오서신권황안송류유전홍고문양손배백허남심노하곽성차주우구민진지엄채원천방공현함변염여추도소석선설마길연위표명기반왕금옥육인맹제모탁국어은편용예경봉사부가복태목형피두감호동';
  var NOT_NAME=new RegExp('^(?:및|직[급위책업]|소속|부서|기관|단체|업체|회사|학교|학년|서명|날인|연락|연번|연장|연차|전화|전원|전체|전문|전결|휴대|핸드폰|이메일|이력|이상|이하|이체|이용|이수|전자|메일|주소|주민|주요|주무|생년|나이|성별|성명|확인|기재|기타|기간|기준|기안|계좌|은행|입금|예금|예산|예정|금액|청구|지급|지원|지정|지출|지역|지침|수당|여비|여부|여백|출장|비고|번호|구분|내용|일자|날짜|인원|인적|인감|인부|합계|소계|소재|소유|총계|누계|차량|없음|미정|해당|석자|이름|농협|축협|수협|신협|우체국|새마을|산림조합|농업협동|방문|방법|문의|문서|변경|현황|현재|공고|공통|공무|안내|작성|제출|제목|제공|대상|참석|참여|사업|사유|사용|사항|사무|사본|시설|운영|관리|교육|행사|회의|업무|담당|팀장|과장|국장|계장|실장|소장|시장|의장|위원|위임|위촉|이사|부장|부여|차장|대리|사원|주임|선임|선정|선택|책임|연구|교수|강사|강의|강좌|선생|학생|대표|회장|총무|간사|서기|서류|서약|서식|근로|직원|보조|감독|감사|검수|입회|결재|협조|수신|발신|경유|붙임|별지|양식|표지|표시|표준|목차|목적|목록|순번|일련|모집|모두|임금|임대|임차|명부|명단|명의|명세|유의|유무|유형|유효|신고|신규|신분|신청|정보|정산|정기|정규|장소|장비|장애|조건|조치|조회|조서|한도|한글|한자|한문|본인|본사|배정|배우|동의|동일|동행|동반|동승|노선|노무|노인|심사|심의|안전|추가|추천|추진|도착|도로|도청|시청|군청|구청|구입|구매|구성|편성|편의|경력|경비|경우|경과|국가|국적|국민|국내|국외|원본|원천|원인|원금|고용|고객|고지|고유|고시|양도|양수|양성|손해|손실|백분|남녀|남자|여자|하루|하단|하나|차례|차감|차수|우선|우편|우대|민간|민감|진행|진단|진흥|채권|채무|채용|천원|만원|방지|방향|공개|공급|공동|공제|공공|공사|현금|현장|함께|변동|변호|변제|도장|도서|석사|선급|선불|설명|설치|설비|마감|마을|길이|위치|위하여|위와|위의|표기|표제|명칭|명예|기록|기부|기본|기업|기초|반납|반환|반드시|반영|왕복|금융|금지|금년|금월|금회|금번|육아|인계|인수|인증|인정|인쇄|인사|제외|제한|제도|제안|제시|제작|제반|모든|모바일|국비|국고|어린이|은퇴|편도|용도|용역|용지|예약|예외|경로|경제|봉사|사진|사업자|부담|부대|부과|부가|부모|부분|부터|가족|가능|가입|가산|가구|가계|가격|복지|복사|복무|태도|형태|형식|피해|피보험|두고|감면|감액|호실|호봉|호수|.{2,3}(?:은행|뱅크)$)');
  var ORG=/(?:주무관|사무관|서기관|담당관|센터장|위원장|위원회|사무소|사업소|주민센터|복지관|도서관|박물관|보건소|어린이집|유치원|초등학교|중학교|고등학교|대학교|협의회|협동조합|주식회사|시청|군청|구청|도청)$/;
  function bare(s){return s.replace(/\s+/g,'');}
  function person(v){var s=bare(v).replace(/(?:님|씨)$/,'');return s.length>=2&&s.length<=4&&(SUR.indexOf(s[0])>=0||/^(?:남궁|황보|제갈|사공|선우|서문|독고|동방)/.test(s))&&!NOT_NAME.test(s)&&!ORG.test(s);}
  function digits(v){return v.replace(/[^0-9]/g,'');}
  function luhn(v){var d=digits(v),t=0;for(var i=0;i<d.length;i++){var x=+d[d.length-1-i];if(i%2){x*=2;if(x>9)x-=9;}t+=x;}return t%10===0;}
  function before(full,s,n){return full.slice(Math.max(0,s-n),s);}
  function acctOk(v,full,s){
    var d=digits(v);if(d.length<10||d.length>16)return false;
    if(d.length===13&&/^\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])[1-8]/.test(d)&&/^\d{6}\D*\d{7}$/.test(v.trim()))return false; /* 주민등록번호 */
    if(/^0(?:2|[3-6]\d|70|80)[^0-9]+\d{3,4}[^0-9]+\d{4}$/.test(v.trim()))return false;              /* 은행 옆에 적힌 전화번호 */
    if(/^20\d{2}[^0-9]/.test(v)&&/(?:공고|관리|문서|계약|접수|사업|신청|발급)[ \t]*(?:번호)?[^0-9]{0,6}$/.test(before(full,s,16)))return false;
    return !/(?:사업자|법인)[ \t]*(?:등록)?[ \t]*(?:번호)?[^0-9]{0,8}$/.test(before(full,s,22));
  }
  function re(s,f){return new RegExp(s,'gd'+(f||''));}

  /* 종류마다 찾는 모양. g=1 이면 첫 묶음만 가린다. ok(글자, 전체, 자리) 가 아니라고 하면 지나간다 */
  var RULES={
    rrn:{label:'주민등록번호',res:[re(NB+D(2)+S1+'(?:[0０]'+S1+'[1-9１-９]|[1１]'+S1+'[0-2０-２])'+S1+'(?:[0０]'+S1+'[1-9１-９]|[12１２]'+S1+N+'|[3３]'+S1+'[01０１])\\s*(?:[-–−‐‑—－~_./]\\s*)?[1-8１-８]'+S1+D(6)+NA)],
      ok:function(v,full,s){return !/법인[ \t]*(?:등록)?[ \t]*(?:번호)?[^0-9]{0,8}$/.test(before(full,s,20));}},
    passport:{label:'여권번호',res:[re('(?<![A-Za-z0-9])[MSRODG][ \\t]?\\d{3}[ \\t]?[A-Z0-9][ \\t]?\\d{4}(?![A-Za-z0-9])'),re('여권[ \\t]*(?:번호)?[ \\t]*(?:[(（][^)）\\n]{1,12}[)）])?[^A-Za-z0-9\\n]{0,12}\\n?([A-Z]{1,2}[ \\t]?\\d[0-9A-Z]{5,8})(?![A-Za-z0-9])','i')],g:1},
    license:{label:'운전면허번호',res:[re('(?<![0-9-])(?:(?:1[1-9]|2[0-8])[ \\t]?[-–−‐‑—－.]|'+REGION+'[ \\t]?[-–−‐‑—－.]?)[ \\t]?\\d{2}[ \\t]?[-–−‐‑—－.][ \\t]?\\d{6}[ \\t]?[-–−‐‑—－.][ \\t]?\\d{2}(?![0-9-])'),re('면허[ \\t]*(?:증)?[ \\t]*(?:번호)?[^0-9\\n]{0,10}\\n?((?:'+REGION+'[ \\t]?)?\\d{2}[-– ]?\\d{2}[-– ]?\\d{6}[-– ]?\\d{2})'+NA)],g:1},
    mobile:{label:'휴대전화',res:[re('(?:(?<![0-9])\\+?82'+SEP+'\\(?0?|(?<![0-9０-９])\\(?[0０])'+S1+'[1１]'+S1+'[016789０１６７８９]'+SEP+D(3)+'(?:'+S1+N+')?'+SEP+D(4)+NA),re('(?<![0-9-])(?:10|\\d{3})-\\d{4}-\\d{4}(?![0-9-])')]},
    phone:{label:'전화번호',res:[re(NB+'\\(?0'+S1+'(?:2|[3-6]'+S1+'[1-5]|[78]'+S1+'0|5'+S1+'0'+S1+'[0-9]?)'+SEP+D(3)+'(?:'+S1+'\\d)?'+SEP+D(4)+NA)]},
    email:{label:'이메일',res:[re('(?:(?<![A-Za-z0-9._%+\\-])(?!(?:e-?mail|mail|tel|fax|h\\.?p|id|sns)\\n)[A-Za-z][A-Za-z0-9._%+\\-]*\\n)?[A-Za-z0-9._%+\\-]+[ \\t]?[@＠]\\s?[A-Za-z0-9\\-]+(?:\\n[A-Za-z0-9\\-]+(?=\\.))?(?:\\n?\\.\\n?[A-Za-z0-9\\-]+)*\\n?\\.\\n?[A-Za-z]{2,12}','i'),re('[A-Za-z0-9._%+\\-]+[@＠][A-Za-z0-9\\-]{4,}')]},
    account:{label:'계좌번호',g:1,ok:acctOk,res:[re('계좌[^0-9\\n]{0,25}\\n?[^0-9\\n]{0,15}'+ACCT),re(BANKS+'[^0-9\\n]{0,20}(?:\\n[ \\t]*)?'+ACCT),re(ACCT+'[ \\t]*[(（]?[ \\t]*'+BANKS)]},
    card:{label:'카드번호',res:[re(NB+'(?:\\d{4}[ \\t]?[-–−‐‑—－. ][ \\t]?){3}\\d{4}'+NA),re('(?<![0-9])3[47]\\d{2}[- ]\\d{6}[- ]\\d{5}(?![0-9])'),re('(?<![0-9])[3-69]\\d{15}(?![0-9])')],
      ok:function(v){return !/^(?:19|20)\d{2}/.test(v)&&(/[^0-9]/.test(v)||luhn(v));}},
    car:{label:'차량번호',res:[re('(?<![0-9\\-제])\\d{2,3}[ \\t]?['+PLATE+']\\s?\\d{4}(?![0-9]|[ \\t]*(?:[.년]|억|만|천|원|명|개|건))'),re(REGION+'[ \\t]?\\d{1,2}[ \\t]?['+PLATE+']\\s?\\d{4}(?![0-9])')]},
    name:{label:'이름',g:1,ok:function(v,full,s,i){
      if(/^(?:은|도|가|의|과|와)\s/.test(v)||/[가-힣]/.test(full[s-1]||'')&&(!/^[가-힣]{3,4}$/.test(v)||/^(?:은|는|가|을|를|의|도|과|와|에|로|께|만|및|이[라며고란나든신었였므지야거니시])/.test(v)))return false; /* '신청인은 위와 같이' 의 토씨 */
      return person(v)&&(i!==1||bare(v).length>2||/[:：]\s*$/.test(before(full,s,4)));},res:[
      re(W(WHO)+'[ \\t]*(?:[(（][^)）\\n]{1,8}[)）])?[ \\t]*[:：]?[ \\t]*\\n?[ \\t]*'+NAME),
      re('(?<![가-힣])'+W(WHO2)+'[ \\t]*(?:[(（][^)）\\n]{1,8}[)）])?[ \\t]*[:：]?[ \\t]*\\n?[ \\t]*'+NAME),
      re('(?<![가-힣])((?:[가-힣]{3,4}|[가-힣](?:[ \\t]{1,3}[가-힣]){2,3}))[ \\t]*[(（][ \\t]*(?:인|印|서명|날인|서명[ \\t]*또는[ \\t]*(?:날?인))[ \\t]*[)）]')]},
    birth:{label:'생년월일',g:1,res:[re('(?:'+W(['생년월일'])+'|출생(?:년월일|일자|일)?|생일)[^0-9\\n]{0,12}\\n?[ \\t]*('+DATE+')')]},
    addr:{label:'주소',g:1,ok:function(v){return /[0-9]/.test(v)||/(?:시|군|구|읍|면|동|리|로|길)(?:\s|$)/.test(v);},res:[
      re('(?:자택|현|본|집)?'+W(['주소'])+'(?:지)?[ \\t]*(?:[(（][^)）\\n]{1,10}[)）])?[ \\t]*[:：]?[ \\t]*\\n?[ \\t]*([가-힣(（][^\\t\\n]{4,70}?)(?=[ \\t]*(?:\\t|\\n|$|연락처|전화|휴대|성명|생년|주민|이메일|소속|직업|계좌))'),
      re('((?:'+REGION+'[가-힣]{0,6}[ \\t]+)?[가-힣]{1,5}(?:시|군|구)[ \\t]+(?:[가-힣]{1,5}(?:구|읍|면)[ \\t]+)?[가-힣0-9·]{1,14}(?:로|길|동|리)[ \\t]*(?:\\d+번?길[ \\t]*)?\\d+(?:-\\d+)?(?:번지)?(?:[ \\t]*,?[ \\t]*(?:[가-힣A-Za-z0-9]{1,12}(?:아파트|빌라|맨션)?[ \\t]*)?\\d+동[ \\t]*\\d+호)?)')]}
  };
  /* 표의 제목 칸 아래로 이어지는 값 */
  var HEAD=['성명','성함','이름','예금주명','예금주','수령인','수령자','신청인','신청자','강사명','강사','대표자','참석자','참가자','근로자','근로자명','보호자','세대주','성명한글'].join('|');
  var COLS={
    account:{label:'계좌번호',head:/^.{0,6}계좌(?:번호)?(?:[(（].*)?$/,re:re(ACCT),ok:acctOk},
    name:{label:'이름',head:new RegExp('^(?:'+HEAD+')(?:[(（].*)?$'),re:re('^[ \\t]*([가-힣]{2,4}|[가-힣](?:[ \\t]{1,3}[가-힣]){1,3}|[가-힣]{1,2}[ \\t][가-힣]{2})(?=[ \\t]*(?:$|[(（]))','m'),ok:person},
    birth:{label:'생년월일',head:/^(?:생년월일|생일|출생일)(?:[(（].*)?$/,re:re('('+DATE+')'),ok:function(){return true;}},
    addr:{label:'주소',head:/^.{0,3}(?:주소지?|거주지)(?:[(（].*)?$/,re:re('([가-힣(（][^\\n]{4,})'),ok:RULES.addr.ok}
  };

  /* 글 하나에서 찾은 자리 [{kind,label,s,e}]. words 는 띄어쓰기를 무시하고 찾는다("홍 길 동") */
  function ranges(full,keys,words,wordKind){
    var out=[];
    keys.forEach(function(k){
      var R=RULES[k];if(!R)return;
      R.res.forEach(function(src,i){
        var r=new RegExp(src.source,src.flags),m;
        while((m=r.exec(full))){
          if(!m[0].length){r.lastIndex++;continue;}
          var q=R.g&&m.indices[1]||m.indices[0],v=full.slice(q[0],q[1]);
          if(R.ok&&!R.ok(v,full,q[0],i)){r.lastIndex=Math.max(m.index+1,Math.min(r.lastIndex,q[0]+(k==='name'?0:1)));continue;}
          out.push({kind:k,label:R.label,s:q[0],e:q[1]});
        }
      });
    });
    if(words&&words.length){
      var sq='',map=[];
      for(var k=0;k<full.length;k++){if(/\s/.test(full[k]))continue;var c=full[k].toLowerCase();sq+=c.length===1?c:full[k];map.push(k);}
      words.forEach(function(w){
        var n=bare(w).toLowerCase(),at=0,i;if(!n)return;
        while((i=sq.indexOf(n,at))>=0){
          at=i+n.length;
          if(wordKind==='name'&&/[가-힣]/.test(full[map[i]-1]||''))continue; /* 다른 낱말의 가운데 */
          out.push({kind:wordKind||'word',label:wordKind?RULES[wordKind].label:'적어 둔 단어',word:w,s:map[i],e:map[i+n.length-1]+1});
        }
      });
    }
    return out;
  }

  /* ---------- 자리가 있는 글자(PDF, OCR) ---------- */
  function weight(ch){ /* 글자 폭 어림값: 글꼴 폭을 모를 때만 쓴다 */
    if(/[0-9]/.test(ch))return .55;if(/[A-Za-z]/.test(ch))return /[mMWw]/.test(ch)?.85:.58;if(/\s/.test(ch))return .3;if(ch==='@')return .9;
    return /[-–−.,:;()\[\]\/·'"_]/.test(ch)?.35:1;
  }
  function part(str,c0,c1,cw){
    var t=0,a=0,b=0;for(var i=0;i<str.length;i++){var w=cw?cw[i]:weight(str[i]);if(i<c0)a+=w;if(i<c1)b+=w;t+=w;}
    return t>0?[a/t,b/t]:[0,1];
  }
  function doc(runs){
    var full='',own=[];
    runs.forEach(function(run,r){
      if(r)for(var i=0;i<(run.sep||'').length;i++){full+=run.sep[i];own.push(null);}
      for(var c=0;c<run.str.length;c++){full+=run.str[c];own.push([r,c]);}
    });
    return {full:full,own:own};
  }
  function rectsOf(own,runs,s,e){
    var per=new Map(),out=[];
    for(var k=s;k<e;k++){var o=own[k];if(!o)continue;var v=per.get(o[0]);if(v){v[0]=Math.min(v[0],o[1]);v[1]=Math.max(v[1],o[1]+1);}else per.set(o[0],[o[1],o[1]+1]);}
    per.forEach(function(v,r){
      var run=runs[r],f=v[0]===0&&v[1]===run.str.length?[0,1]:part(run.str,v[0],v[1],run.cw&&run.cw[0]);
      if(run.cw&&f[1]-f[0]<1){var g=part(run.str,v[0],v[1],run.cw[1]);f=[Math.min(f[0],g[0]),Math.max(f[1],g[1])];} /* 두 가지로 잰 자리 중 바깥쪽 */
      var q=run.rect(f[0],f[1]),c=run.chars&&run.chars(v[0],v[1]);
      if(c){var x=Math.min(q.x,c.x);q.w=Math.max(q.x+q.w,c.x+c.w)-x;q.x=x;}
      out.push(q);
    });
    return out;
  }
  function scan(runs,keys,words,wordKind){
    var d=doc(runs);
    return ranges(d.full,keys,words,wordKind).map(function(h){return {kind:h.kind,label:h.label,word:h.word,text:d.full.slice(h.s,h.e),ctx:[d.full.slice(Math.max(0,h.s-16),h.s),d.full.slice(h.e,h.e+16)],rects:rectsOf(d.own,runs,h.s,h.e)};}).filter(function(h){return h.rects.length;});
  }
  function same(a,b){return Math.abs(a.cy-b.cy)<.6*Math.min(a.h,b.h);}
  /* 붙어 있는 조각(OCR 은 한 글자씩 나뉜다)을 한 덩어리로 */
  function segsOf(runs){
    var segs=[];
    runs.map(function(run){var r=run.rect(0,1);return {run:run,x:r.x,y:r.y,w:r.w,h:r.h,cy:r.y+r.h/2};}).filter(function(q){return q.run.str.trim();}).sort(function(a,b){return a.x-b.x;}).forEach(function(q){
      var g=segs.find(function(g){return same(g,q)&&q.x-g.x-g.w<.7*Math.max(g.h,q.h);});
      if(g){g.q.push(q);g.w=Math.max(g.x+g.w,q.x+q.w)-g.x;var b=Math.max(g.y+g.h,q.y+q.h);g.y=Math.min(g.y,q.y);g.h=b-g.y;g.cy=g.y+g.h/2;}
      else segs.push({x:q.x,y:q.y,w:q.w,h:q.h,cy:q.cy,q:[q]});
    });
    segs.forEach(function(g){g.cx=g.x+g.w/2;g.t=bare(g.q.map(function(q){return q.run.str;}).join(''));});
    return segs;
  }
  function runsOf(g,first){return g.q.map(function(q,i){var d=i?q.x-g.q[i-1].x-g.q[i-1].w:0;return Object.assign({},q.run,{sep:!i?first:d>.25*q.h||d<-.5*q.h?' ':''});});}
  /* 줄 단위로 섞여 읽힌 표: 위아래로 붙은 줄끼리 한 칸으로 모은 차례("900101-" 아래 "1234567") */
  function cellOrder(runs){
    var cells=[];
    segsOf(runs).sort(function(a,b){return a.cy-b.cy||a.x-b.x;}).forEach(function(g){
      var c=cells.find(function(c){var p=c[c.length-1];return g.y>=p.y+p.h*.5&&g.y-p.y-p.h<.75*Math.min(g.h,p.h)&&Math.min(g.x+g.w,p.x+p.w)-Math.max(g.x,p.x)>.5*Math.min(g.w,p.w)&&(Math.abs(g.x-p.x)<p.h||Math.abs(g.cx-p.cx)<p.h);});
      if(c)c.push(g);else cells.push([g]);
    });
    if(!cells.some(function(c){return c.length>1;}))return null;
    return [].concat.apply([],cells.map(function(c){return [].concat.apply([],c.map(function(g,i){return runsOf(g,i?'\n':'\n\u0001\n');}));}));
  }
  /* 제목 칸 바로 아래로 이어지는 글자(좌우 끝 = 제목 줄의 옆 칸) */
  function columnHits(runs,keys){
    keys=keys.filter(function(k){return COLS[k];});if(!keys.length)return [];
    var segs=segsOf(runs),out=[];
    var heads=segs.map(function(a){var tail={'성':'명','예금':'주','계좌':'번호','생년':'월일','주':'소'}[a.t],b=tail&&segs.find(function(q){return q.t===tail&&same(a,q)&&q.x>a.x&&q.x-a.x<8*a.h;});return b?Object.assign({},a,{w:b.x+b.w-a.x,cx:(a.x+b.x+b.w)/2,t:a.t+tail}):a;});
    keys.forEach(function(key){
      var R=COLS[key],mine=heads.filter(function(h){return R.head.test(h.t);});
      function hit(cr,d,m){if(R.ok(m[1],d.full,m.indices[1][0]))out.push({kind:key,label:R.label,text:m[1],rects:rectsOf(d.own,cr,m.indices[1][0],m.indices[1][1])});}
      mine.forEach(function(h){
        var right=h.x+h.w,low=h.y+h.h,line=segs.filter(function(q){return same(q,h)&&(q.x>=right-1||q.x+q.w<=h.x+1);});
        var L=Math.max.apply(null,[-1e9].concat(line.filter(function(q){return q.x<h.x;}).map(function(q){return q.x+q.w;}))),X=Math.min.apply(null,[1e9].concat(line.filter(function(q){return q.x>h.x;}).map(function(q){return q.x;})));
        var next=Math.min.apply(null,[1e9].concat(mine.filter(function(o){return o.y>low;}).map(function(o){return o.y-1;}))); /* 다음 표의 제목 줄에서 멈춘다 */
        function near(q,c){return Math.abs(q.cx-c);}
        var col=[],bottom=low,below=segs.filter(function(q){return q.cy>low&&q.cx>L&&q.cx<X&&q.y<next;}).sort(function(a,b){return a.cy-b.cy||a.x-b.x;});
        for(var i=0;i<below.length;i++){if(below[i].y-bottom>8*h.h)break;bottom=Math.max(bottom,below[i].y+below[i].h);col.push(below[i]);}
        if(key==='name')col.forEach(function(g){ /* 줄마다 제목에 가장 가까운 칸 하나만(옆 칸의 '농협'을 이름으로 잡지 않게) */
          if(col.some(function(o){return o!==g&&same(o,g)&&near(o,h.cx)<near(g,h.cx);})||line.some(function(o){return near(g,o.cx)<near(g,h.cx);}))return;
          var cr=runsOf(g,''),d=doc(cr),m=new RegExp(R.re.source,R.re.flags).exec(d.full);if(m)hit(cr,d,m);
        });
        else{
          var cr=[].concat.apply([],col.map(function(g,i){return runsOf(g,!i?'':same(col[i-1],g)?' ':'\n');})),d=doc(cr),r=new RegExp(R.re.source,R.re.flags),m;
          while((m=r.exec(d.full))){if(!m[0].length)r.lastIndex++;else hit(cr,d,m);}
        }
      });
    });
    return out;
  }
  /* 한 쪽에서 찾기. names 는 다른 곳에서 이미 찾은 이름(같은 이름을 문서 전체에서 가린다) */
  function find(runs,keys,words,names){
    var by=cellOrder(runs),out=scan(runs,keys,words);
    if(by)out=out.concat(scan(by,keys,words));
    out=out.concat(columnHits(runs,keys));
    return uniq(names&&names.length?out.concat(scan(runs,[],names,'name')):out);
  }
  /* 여러 차례로 읽어 같은 자리를 거듭 찾은 것은 하나로(더 길게 찾은 것을 남긴다). any: 종류가 달라도 하나로 */
  function uniq(hits,any){
    var out=[];
    hits.forEach(function(h){
      var t=bare(h.text),i=out.findIndex(function(o){
        if(!any&&(o.kind!==h.kind||o.word!==h.word))return false;
        var u=bare(o.text);
        return (u.indexOf(t)>=0||t.indexOf(u)>=0)&&o.rects.some(function(a){return h.rects.some(function(b){return Math.min(a.x+a.w,b.x+b.w)-Math.max(a.x,b.x)>.5*Math.min(a.w,b.w)&&Math.min(a.y+a.h,b.y+b.h)-Math.max(a.y,b.y)>.5*Math.min(a.h,b.h);});})
          ||cover(o.rects,h.rects)>.6&&cover(h.rects,o.rects)>.6; /* 두 번 읽어 글자가 조금 달라도 같은 자리 */
      });
      if(i<0){out.push(h);return;}
      var o=out[i],big=t.length>bare(o.text).length;out[i]=Object.assign({},big?h:o,{rects:(big?h:o).rects.concat((big?o:h).rects)});
    });
    return out;
  }
  /* a 의 넓이 가운데 b 에 덮인 몫 */
  function cover(a,b){var n=0,all=0;a.forEach(function(p){all+=p.w*p.h;n+=Math.max.apply(null,b.map(function(q){return Math.max(0,Math.min(p.x+p.w,q.x+q.w)-Math.max(p.x,q.x))*Math.max(0,Math.min(p.y+p.h,q.y+q.h)-Math.max(p.y,q.y));}));});return all?n/all:0;}
  /* 같은 줄의 조각은 네모 하나로 */
  function lines(rects){
    var out=[];
    rects.map(function(r){return {x:r.x,y:r.y,w:r.w,h:r.h};}).sort(function(a,b){return a.y-b.y||a.x-b.x;}).forEach(function(r){
      var m=out.find(function(o){return Math.min(o.y+o.h,r.y+r.h)-Math.max(o.y,r.y)>.5*Math.min(o.h,r.h)&&r.x<=o.x+o.w+o.h&&r.x+r.w>=o.x-o.h;});
      if(m)grow(m,r);else out.push(r);
    });
    return out;
  }
  function grow(m,r){var X=Math.max(m.x+m.w,r.x+r.w),Y=Math.max(m.y+m.h,r.y+r.h);m.x=Math.min(m.x,r.x);m.y=Math.min(m.y,r.y);m.w=X-m.x;m.h=Y-m.y;}
  function iou(a,b){var w=Math.max(0,Math.min(a.x+a.w,b.x+b.w)-Math.max(a.x,b.x)),h=Math.max(0,Math.min(a.y+a.h,b.y+b.h)-Math.max(a.y,b.y)),i=w*h,u=a.w*a.h+b.w*b.h-i;return u>0?i/u:0;}
  /* 찾은 것 → 가릴 네모. 겹치는 것은 버리지 않고 합친다(끝자리가 남지 않게) */
  function boxes(hits,W0,H0){
    var out=[];
    hits.forEach(function(hit){lines(hit.rects).forEach(function(r){
      var px=Math.max(2,r.h*.12),py=Math.max(1,r.h*.06),x=Math.max(0,r.x-px),y=Math.max(0,r.y-py),b={x:x,y:y,w:Math.min(W0,r.x+r.w+px)-x,h:Math.min(H0,r.y+r.h+py)-y,type:'text',kind:hit.kind,label:hit.label};
      if(b.w<3||b.h<3)return;
      var o=out.find(function(q){return iou(q,b)>.5||(q.kind===b.kind&&Math.abs(q.y+q.h/2-b.y-b.h/2)<.35*Math.min(q.h,b.h)&&b.x<q.x+q.w&&b.x+b.w>q.x);});
      if(o)grow(o,b);else out.push(b);
    });});
    return out;
  }

  /* ---------- 한글 문서 본문: hwpxText() 가 준 글과 표 ---------- */
  function text(T,keys,words,names){return merge(T,raw(T,keys,words,names));}
  function raw(T,keys,words,names){
    var full=T.full,hits=ranges(full,keys,words);
    if(names&&names.length)hits=hits.concat(ranges(full,[],names,'name'));
    (T.tables||[]).forEach(function(cells){keys.forEach(function(key){
      var R=COLS[key];if(!R)return;
      var hs=cells.filter(function(c){return R.head.test(bare(full.slice(c.s,c.e)));});
      if(hs.length)cells.forEach(function(c){
        if(!hs.some(function(h){return h!==c&&c.col>=h.col&&c.col<h.col+h.span&&c.row>h.row;}))return;
        var t=full.slice(c.s,c.e),r=new RegExp(R.re.source,R.re.flags),m;
        while((m=r.exec(t))){if(!m[0].length){r.lastIndex++;continue;}var q=m.indices[1];if(R.ok(t.slice(q[0],q[1]),t,q[0]))hits.push({kind:key,label:R.label,s:c.s+q[0],e:c.s+q[1]});}
      });
    });});
    return hits;
  }
  function merge(T,hits){
    var full=T.full,out=[];
    hits.slice().sort(function(a,b){return a.s-b.s||b.e-a.e;}).forEach(function(h){var p=out[out.length-1];if(p&&h.s<p.e){if(h.e>p.e)p.e=h.e;if(h.kind==='word'&&!p.word)p.word=h.word;}else out.push(Object.assign({},h));}); /* 겹치면 하나로 */
    out.forEach(function(h){h.text=full.slice(h.s,h.e);});
    return out;
  }
  /* 문서 전체에서 같이 가릴 이름(두 글자 이름은 다른 낱말과 겹쳐서 뺀다) */
  function names(hits){var o={};hits.forEach(function(h){if(h.kind==='name'){var s=bare(h.text).replace(/(?:님|씨)$/,'');if(s.length>=3)o[s]=1;}});return Object.keys(o);}
  /* 함께 가릴 단어: 한 줄에 하나. 이름만 쉼표로 늘어놓았으면 나눈다 */
  function words(s){
    var out=[];
    String(s||'').split(/\r?\n/).forEach(function(l){l=l.trim();if(!l)return;var p=l.split(/[,，;、\/]/).map(function(x){return x.trim();}).filter(Boolean);
      (p.length>1&&p.every(function(x){return /^[가-힣]{2,5}$/.test(x);})?p:[l]).forEach(function(x){if(out.indexOf(x)<0)out.push(x);});});
    return out;
  }
  return {RULES:RULES,ranges:ranges,find:find,uniq:uniq,boxes:boxes,text:text,raw:raw,merge:merge,names:names,words:words,weight:weight,person:person,iou:iou};
})();
if(typeof module!=='undefined')module.exports=SEOMU_PII;
