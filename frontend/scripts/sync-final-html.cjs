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
