const fs = require('node:fs')
const path = require('node:path')
const root = path.resolve(__dirname, '..')
const source = fs.readFileSync(
  root + '/src/prototype/reference-v43.html',
  'utf8',
)
let count = 0
const scripts = [
  ...source.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script\s*>/gi),
].map((m) => {
  if (m[1].includes('const SEED=[')) {
    count++
    return `(()=>{const $=id=>document.getElementById(id); AUTH_SEED=environment.accounts.map(u=>({...u})); window.AUTH_SEED=AUTH_SEED; window.AUTH_USER=null;
      const user=environment.account; const label=$('userName');label.replaceChildren();
      for(const value of [user.name,user.no,user.role==='admin'?'관리자 · 전체':Object.entries(user.scope).map(([line,ps])=>line+'라인 '+ps.join('·')+'공정').join(' / ')]){const span=document.createElement('span');span.textContent=value;label.append(span)}
      label.children[0].style.color='var(--ink)';label.children[1].className='mono';label.children[2].style.cssText='border:1px solid var(--border);padding:2px 8px;font-size:15px';
      $('auth').classList.add('hidden');
      $('logoutBtn').addEventListener('click',async e=>{e.preventDefault();e.stopImmediatePropagation();const b=e.currentTarget;b.disabled=true;try{await environment.logout()}catch(error){b.disabled=false;window.FxToast?.show(error.message||'로그아웃하지 못했습니다.')}},true);
    })();`
  }
  return m[1]
    .replace(
      "$('wmAccountForm').onsubmit=e=>{",
      "$('wmAccountForm').onsubmit=async e=>{",
    )
    .replace(
      'e.preventDefault();if(!allowed())return;const no=',
      "e.preventDefault();if(!allowed()||$('wmAccountForm').dataset.saving)return;const no=",
    )
    .replace(
      "const user={no,name,pw,role:'worker',scope:{[line]:procs},managed:true};",
      "let user;const form=$('wmAccountForm'),button=form.querySelector('button[type=submit]');form.dataset.saving='true';button.disabled=true;try{user=await environment.createAccount({no,name,password:pw,scope:{[line]:procs}})}catch(error){$('wmAccountError').textContent=error.message||'계정을 추가하지 못했습니다.';return}finally{delete form.dataset.saving;button.disabled=false}",
    )
    .replace(
      "if(!save(accountKey,[...AUTH_SEED.filter(u=>u.managed),user],'wmAccountError'))return;",
      '// Account creation is handled by the preview server.',
    )
})
if (count !== 1)
  throw Error('Expected exactly one source authentication module')
// Source scripts remain compiled JavaScript, never eval or injected executable tags.
let code =
  `// Generated from the approved final HTML. Edit the source or generator, not this file.\nexport function startFinalRuntime(environment) {\nconst {document,window,sessionStorage,localStorage,setTimeout,clearTimeout,setInterval,clearInterval,requestAnimationFrame,cancelAnimationFrame,MutationObserver}=environment;\nlet AUTH_SEED=[];const AUTH_HOOKS=[];window.AUTH_HOOKS=AUTH_HOOKS;\nObject.defineProperties(window,{RECORDS:{get:()=>RECORDS},DEFECTS:{get:()=>DEFECTS}});\n` +
  scripts.join('\n;\n') +
  `\nreturn { window, activate(){window.AUTH_USER=environment.account;window.AUTH_HOOKS.forEach(f=>f(true));window.prototypeStatScope?.()} };\n}\n`
// ── 백엔드 어댑터 연결 (2026-10-13, 김광수) ─────────────────────────────────
// environment.api (src/final-html/api-bridge.ts) 가 있으면 HTML 의 목 동작을 API 로 잇는다.
// 없으면(미리보기) 원본 그대로 돈다. 앵커가 원본에서 사라지거나 둘 이상이면 생성이 멈춘다 —
// 최종 HTML 이 바뀌었을 때 조용히 연결이 끊기는 것을 막기 위해서다.
function patch(label, before, after) {
  const n = code.split(before).length - 1
  if (n !== 1)
    throw Error(
      `api-bridge patch "${label}": anchor found ${n} times (expected 1)`,
    )
  code = code.replace(before, after)
}
// 0. 알림음 (2026-11-06 수진, 11-09 소민이 생성기로 옮김) — 결함·보류 = 880 사각파 3회(U2),
//    설정 「알림 소리」 끄면 안 울림(environment.soundOn). runtime.js 를 직접 고치면 빌드 때 사라지므로 여기서 치환한다.
patch(
  'beep',
  "  // 알림음 2종(FR-11): 정상 = 딩↑동 벨(F) / 결함·보류 = 동일 주의음(2회)\n  function beep(kind){ if(window.AUTH_USER && window.AUTH_USER.role === 'admin') return;\n    try{\n      var AC = window.AudioContext||window.webkitAudioContext; if(!AC) return; var ac = beep.ac && beep.ac.state !== 'closed' ? beep.ac : (beep.ac = new AC()); if(ac.state === 'suspended') ac.resume();\n      var t = ac.currentTime, times = kind==='ok' ? [0] : [0, 0.22];\n      if(kind==='ok'){ [[0,784,.45,1.1],[0,1568,.108,.55],[.3,1047,.55,1.3],[.3,2094,.132,.65]].forEach(function(n){ var o=ac.createOscillator(), g=ac.createGain(), s=t+n[0]; o.type='sine'; o.frequency.value=n[1]; g.gain.setValueAtTime(0.0001,s); g.gain.exponentialRampToValueAtTime(n[2],s+0.01); g.gain.exponentialRampToValueAtTime(0.0001,s+n[3]); o.connect(g); g.connect(ac.destination); o.start(s); o.stop(s+n[3]+0.05); }); return; }\n      times.forEach(function(off){\n        var o = ac.createOscillator(), g = ac.createGain();\n        o.type = kind==='ok' ? 'sine' : 'square'; o.frequency.value = kind==='ok' ? 660 : 880;\n        g.gain.setValueAtTime(0.0001, t+off); g.gain.exponentialRampToValueAtTime(kind==='ok'?0.45:0.2, t+off+0.02); g.gain.exponentialRampToValueAtTime(0.0001, t+off+(kind==='ok'?0.7:0.15));\n        o.connect(g); g.connect(ac.destination); o.start(t+off); o.stop(t+off+(kind==='ok'?0.8:0.4));\n      });\n    }catch(e){}\n  }",
  "  // 알림음 2종(FR-11): 정상 = 딩↑동 벨(F) / 결함·보류 = 880 사각파 3회(U2), 설정에서 끄면 안 울림\n  function beep(kind){ if(window.AUTH_USER && window.AUTH_USER.role === 'admin') return; if(environment.soundOn && !environment.soundOn()) return;\n    try{\n      var AC = window.AudioContext||window.webkitAudioContext; if(!AC) return; var ac = beep.ac && beep.ac.state !== 'closed' ? beep.ac : (beep.ac = new AC()); if(ac.state === 'suspended') ac.resume();\n      var t = ac.currentTime;\n      if(kind==='ok'){ [[0,784,.45,1.1],[0,1568,.108,.55],[.3,1047,.55,1.3],[.3,2094,.132,.65]].forEach(function(n){ var o=ac.createOscillator(), g=ac.createGain(), s=t+n[0]; o.type='sine'; o.frequency.value=n[1]; g.gain.setValueAtTime(0.0001,s); g.gain.exponentialRampToValueAtTime(n[2],s+0.01); g.gain.exponentialRampToValueAtTime(0.0001,s+n[3]); o.connect(g); g.connect(ac.destination); o.start(s); o.stop(s+n[3]+0.05); }); return; }\n      var n = ac.sampleRate*0.6, buf = ac.createBuffer(2, n, ac.sampleRate);\n      for(var c=0;c<2;c++){ var d = buf.getChannelData(c); for(var i=0;i<n;i++) d[i] = (Math.random()*2-1)*Math.pow(1-i/n,3); }\n      var verb = ac.createConvolver(), wet = ac.createGain(); verb.buffer = buf; wet.gain.value = 0.25; verb.connect(wet); wet.connect(ac.destination);\n      [0, 0.2, 0.4].forEach(function(off){\n        var o = ac.createOscillator(), g = ac.createGain(), s = t+off;\n        o.type = 'square'; o.frequency.value = 880;\n        g.gain.setValueAtTime(0, s); g.gain.linearRampToValueAtTime(0.6, s+0.004); g.gain.setValueAtTime(0.6, s+0.091); g.gain.exponentialRampToValueAtTime(0.0001, s+0.31);\n        o.connect(g); g.connect(ac.destination); g.connect(verb); o.start(s); o.stop(s+0.33);\n      });\n    }catch(e){}\n  }",
)
// 0-1. 제품명 (2026-11-11 소민) — React 화면은 11-10 에 「용접 품질 관리」→ RWMS 로 바꿨다(design/BrandMark).
//      원본 HTML 을 그대로 쓰는 이 화면(미리보기 모드·React 로 안 옮긴 경로)의 상단바도 같은 이름으로 맞춘다.
patch(
  'brand-name',
  '<div class="brand"><span>용접 품질 관리</span></div>',
  '<div class="brand"><span>RWMS</span></div>',
)
// 1. 판정 목록 — 목 RECORDS 대신 백엔드 판정
patch(
  'records',
  'var RECORDS = [',
  'var RECORDS = environment.api ? environment.api.records : [',
)
// 2. 근거 사진 — 판정 단위가 사진 1장이라 연동이면 1장
patch(
  'nimg',
  'var img = 1, NIMG = 5;',
  'var img = 1, NIMG = environment.api ? 1 : 5;',
)
// 3. 새 판정 도착 입구 — React 쪽 폴링이 window.__pushRecord 로 넣는다 (v80 어댑터와 같은 규칙:
//    담당 외는 토스트만, 정상은 소리만, 결함·보류는 소리 + 팝업, 관리자는 팝업 없음)
patch(
  'push',
  '  // 새 결과 도착 팝업(FR-11 주의음과 동시',
  `  window.__pushRecord = function(r){
    if (rec(r.id)) return;
    r.model = r.st; RECORDS.unshift(r);
    try { labelDemo(); } catch(e){}
    var fT = $('fTo'); if (fT && r.date > fT.value) fT.value = r.date;
    if (window.prototypeBumpDate) window.prototypeBumpDate(r.date);
    var mine = inScope(r);
    if (!mine){ alertLine(r.id + ' ' + where(r) + ' 도착 — 담당 외 공정이라 이 계정에는 알림 없음'); return; }
    beep(r.st === 'ok' ? 'ok' : 'alert');
    renderLog(); renderNotify(); renderBanner(); renderCard(); renderPopups();
    try { render(); } catch(e){}
    var isAdmin = window.AUTH_USER && window.AUTH_USER.role === 'admin';
    if (r.st !== 'ok' && !isAdmin) arrive(r.st, r);
    if (window.prototypeStatScope) window.prototypeStatScope();
  };
  // 새 결과 도착 팝업(FR-11 주의음과 동시`,
)
// 4. 시연 드롭다운 — 연동이면 실제 모델을 거친 단건 도착·스트림으로 바꾼다
patch(
  'demo-options',
  "  $('demoArrive').addEventListener('change', function(){\n    var sel = this.value; this.value = ''; if (!sel) return;\n",
  `  var demoAllowed = environment.demoEnabled === true;
  $('demoArrive').hidden = !demoAllowed;
  $('demoArrive').disabled = !demoAllowed;
  if (demoAllowed && environment.api){
    $('demoArrive').innerHTML = '<option value="" hidden>시연 · 새 결과 도착 ▾</option>'
      + '<option value="arrive_ok">▶ 정상 1건 도착</option><option value="arrive_ng">▶ 결함 1건 도착</option>'
      + '<option value="start10">▶ 시작 — 10초마다 1건 (30건)</option><option value="start30">▶ 시작 — 30초마다 1건 (20건)</option>'
      + '<option value="start5">▶ 빠르게 — 5초마다 1건 (12건)</option><option value="stop">■ 정지</option>';
    var apiStatus = document.createElement('span'); apiStatus.id = 'apiStreamStatus'; apiStatus.className = 'mono';
    apiStatus.style.cssText = 'font-size:14px; margin-left:8px; white-space:nowrap; color:#9aa3b2;'; apiStatus.textContent = '○ 대기';
    $('demoArrive').insertAdjacentElement('afterend', apiStatus);
    var refreshStatus = function(){ environment.api.streamStatus().then(function(t){ apiStatus.textContent = t; apiStatus.style.color = t.charAt(0) === '●' ? '#ff8077' : '#9aa3b2'; }).catch(function(){}); };
    refreshStatus(); setInterval(refreshStatus, 1000);
  }
  $('demoArrive').addEventListener('change', function(){
    var sel = this.value; this.value = ''; if (!sel || !demoAllowed) return;
    if (environment.api){ environment.api.demoSelect(sel).catch(function(e){ alertLine(e.message); }); return; }
`,
)
// 5. TASK 일방향 확인 — 백엔드 TASK 확인 처리 (PATCH /api/tasks/{id}/acknowledge)
patch(
  'ack',
  '    r.confirmed = { by: who(), at: stampNow() };',
  '    if (environment.api) environment.api.ack(r).catch(function(e){ alertLine(e.message); });\n    r.confirmed = { by: who(), at: stampNow() };',
)
// 6. 통계 기준일 — 도착한 판정이 기준일보다 뒤면 기준일을 옮긴다 (안 옮기면 새로고침 전까지 안 보인다)
patch(
  'date-let',
  "const allDates=RECORDS.map(r=>r.date).sort(),spanFrom=allDates[0],demoDate=allDates[allDates.length-1];\nconst demoDay=new Date(demoDate+'T12:00:00');",
  "const allDates=RECORDS.map(r=>r.date).sort(),spanFrom=allDates[0];let demoDate=allDates[allDates.length-1];\nlet demoDay=new Date(demoDate+'T12:00:00');",
)
patch(
  'date-bump',
  "let shift='all',from=spanFrom,to=demoDate;",
  "let shift='all',from=spanFrom,to=demoDate;\nwindow.prototypeBumpDate=function(d){if(!d||d<=demoDate)return;demoDate=d;demoDay=new Date(d+'T12:00:00');to=demoDate;if($('dashTo'))$('dashTo').value=to;if($('defectPeriod')&&$('defectPeriod').value!=='custom')defectPreset();if(window.prototypeStatScope)window.prototypeStatScope();};",
)
// 7. 판정·조치 저장 — 백엔드 조치 기록(FR-06)이 먼저, 실패하면 화면 저장도 하지 않는다
patch(
  'save',
  "msg('저장 중…');await log('저장 시도',r.id,'시도');",
  "msg('저장 중…');await log('저장 시도',r.id,'시도');if(environment.api){try{await environment.api.saveAction(r,chosen,text,reason);}catch(e){msg('저장에 실패하였습니다. '+e.message);await log('판정 저장 실패',r.id,'실패',{message:e.message});busy=false;document.body.removeAttribute('aria-busy');return false;}}",
)
// 8. 관리자 호출 요청·확인 — 백엔드 호출(FR-27)이 먼저. 완료는 백엔드 API 가 없어 화면 저장만
patch(
  'call',
  'try{await locked(()=>{const db=read(),prev=db.records[id]||{',
  'try{if(environment.api)await environment.api.callAction(r,action);await locked(()=>{const db=read(),prev=db.records[id]||{',
)
// 9. 관리자 호출 수신 입구 — React 쪽 폴링이 다른 브라우저의 호출을 넣는다
patch(
  'receive',
  ' window.prototypeSendAdminCall=r=>',
  ' window.prototypeReceiveAdminCall=receive;\n window.prototypeSendAdminCall=r=>',
)
// 10. 근거 사진 — 연동이면 빗금 자리 대신 실제 사진 (/api/samples/…/images/n, 세션 쿠키로 받는다)
patch(
  'image',
  "$('iBig').textContent = '용접부 이미지';",
  `$('iBig').textContent = '용접부 이미지';
    var apiUrl = environment.api ? environment.api.imageUrl(r, img) : null;
    [[$('mainLabel'), $('mainLabel').parentElement], [$('iBig'), $('iBig').parentElement]].forEach(function(pair){
      var label = pair[0], box = pair[1]; if (!box) return;
      // 최종 HTML 의 .image-stage { background: … !important } 와 ::before/::after 자리표시 글자를 이기려면
      // 인라인도 !important 여야 하고, 가상 요소는 클래스로 꺼야 한다 (2026-10-19 확인)
      var root = box.getRootNode();
      if (root && !root.querySelector('#api-photo-style')) {
        var st = document.createElement('style'); st.id = 'api-photo-style';
        st.textContent = '.has-api-photo::before, .has-api-photo::after { content: none !important; }';
        (root.head || root).appendChild(st);
      }
      ['background-image', 'background-size', 'background-repeat', 'background-position', 'background-color'].forEach(function (p) { box.style.removeProperty(p); });
      if (apiUrl) {
        box.style.setProperty('background-image', 'url("' + apiUrl + '")', 'important');
        box.style.setProperty('background-size', 'contain', 'important');
        box.style.setProperty('background-repeat', 'no-repeat', 'important');
        box.style.setProperty('background-position', 'center', 'important');
        box.style.setProperty('background-color', '#222d3b', 'important');
      }
      box.classList.toggle('has-api-photo', !!apiUrl);
      label.style.display = apiUrl ? 'none' : '';
    });`,
)
patch(
  'detail-image',
  `        +   '</span></div>'
        ;
    } else {
      var nm = dTab === 'audio'`,
  `        +   '</span></div>'
        ;
      // 상세 창 이미지 탭에도 실제 사진 — 자리표시 줄무늬 대신 (2026-10-19)
      try {
        var dBox = $('dTabBody').firstElementChild;
        var dUrl = environment.api && dBox ? environment.api.imageUrl(rec(cur), 1) : null;
        if (dUrl) {
          dBox.style.setProperty('background-image', 'url("' + dUrl + '")', 'important');
          dBox.style.setProperty('background-size', 'contain', 'important');
          dBox.style.setProperty('background-repeat', 'no-repeat', 'important');
          dBox.style.setProperty('background-position', 'center', 'important');
          dBox.style.setProperty('background-color', '#222d3b', 'important');
        }
      } catch (e) { console.warn('detail image', e); }
    } else {
      var nm = dTab === 'audio'`,
)
code = code
  .replace(/body\.admin-mode/g, '.v43-body.admin-mode')
  .replace(/body\.mvp3-view-active/g, '.v43-body.mvp3-view-active')
fs.mkdirSync(root + '/src/final-html', { recursive: true })
fs.writeFileSync(root + '/src/final-html/runtime.js', code)
fs.writeFileSync(
  root + '/src/final-html/runtime.d.ts',
  `export function startFinalRuntime(environment: any): {window: any;activate:()=>void};\n`,
)
console.log(
  `Synced ${scripts.length} final HTML modules; server authentication preserved.`,
)
