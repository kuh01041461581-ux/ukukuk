function(e){ /* 화면 틀과 도구가 같이 쓰는 단축키의 이름을 준다. 아니면 '' (한글 자판에서도 듣게 code 로 본다) */
  if(e.isComposing)return '';
  if(e.key==='Escape')return 'Escape';
  if(e.key==='F1')return 'help';
  var c=e.code||'',ctrl=e.ctrlKey||e.metaKey,m;
  if(ctrl&&!e.altKey&&!e.shiftKey)return {KeyK:'k',KeyB:'b',KeyO:'open',KeyS:'save',Enter:'run',NumpadEnter:'run'}[c]||'';
  if(e.altKey&&!ctrl){m=/^(?:Digit|Numpad)([0-9])$/.exec(c);return m?m[1]:{ArrowLeft:'prev',ArrowRight:'next'}[c]||'';}
  if(c==='Slash'&&!ctrl&&!e.altKey&&!/^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName||''))return e.shiftKey?'help':'find';
  return '';
}
