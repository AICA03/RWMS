// 화면 문구 번역. 화면 파일은 한국어 그대로 두고, 그려진 DOM 의 한국어 글자를 사전(dict.ts)으로 바꿔 끼운다.
// 언어는 사번별로 기억한다(fp-lang.<사번>). 로그인 전(로그인 화면)은 항상 한국어
import { getSettings, LANGUAGES, updateSettings } from '../settings/settings'
import type { Language } from '../settings/settings'
import { P, R } from './dict'
import { getWorkerLanguage } from '../pages/workerLanguages'
import './i18n.css'

const D: Record<string, string[]> = {}
for (const k in R) D[k] = R[k].split('|')
const ATTRS = ['placeholder', 'title', 'aria-label']
const HAN = /[가-힣]/
// 계정 이름(백엔드 seed.py USERS와 같다). DB엔 한글만 있어서 한국어가 아닌 화면에선 로마자로 바꿔 보여 준다.
// 태국어 화면은 그 문자로 — [한글, 로마자, 태국어]
const NAMES: [string, string, string][] = [
  ['독고수진', 'Dokgo Su-jin', 'ทกโก ซูจิน'],
  ['크리스티나', 'Kristina', 'คริสตินา'],
  ['김길동', 'Kim Gil-dong', 'คิม กิลดง'],
  ['박수진', 'Park Su-jin', 'พัค ซูจิน'],
  ['김관리', 'Kim Gwan-ri', 'คิม กวานรี'],
]
let cur: Language = 'ko'
let user = ''
let manager = false
// 이 탭이 마지막으로 적어 둔 '사번|언어'. 값이 바뀔 때만 fp-lang.<사번> 에 적는다 — 0.4초마다 적으면 같은 사번으로
// 연 다른 탭의 선택을 덮어써서, 새로고침할 때 어느 탭이 마지막에 적었느냐에 따라 언어가 달라졌다 (11-23)
let saved = ''
// 노드마다 한국어 원문과 마지막으로 넣은 번역을 기억한다. 화면이 글자를 바꾸면 그걸 새 원문으로 본다
const texts = new WeakMap<Text, { orig: string; out: string }>()
const attrs = new WeakMap<
  Element,
  Record<string, { orig: string; out: string }>
>()

export function tr(s: string): string {
  if (cur === 'ko') return s
  const t = s.trim()
  if (!t) return s
  const li = LANGUAGES.indexOf(cur) - 1
  let v = D[t]?.[li]
  for (let j = 0; j < P.length && !v; j++) {
    const m = t.match(P[j][0])
    // 패턴 안 단어(결함 종류·라인 공정 등)도 사전·패턴으로 번역
    if (m) v = P[j][1].split('|')[li].replace(/\$(\d)/g, (_, n) => tr(m[n]))
  }
  // 사전에 없는 글이면 그 안의 계정 이름만 로마자로("20240002 크리스티나" 등), 태국어 화면은 그 문자로
  if (!v) {
    const k = cur === 'th' ? 2 : 1
    const n = NAMES.reduce((a, r) => a.split(r[0]).join(r[k]), t)
    if (n !== t) v = n
  }
  if (!v) return s
  const i = s.indexOf(t)
  return s.slice(0, i) + v + s.slice(i + t.length)
}

function skip(el: Element | null) {
  return !el || !!el.closest('script,style,[translate="no"]')
}

function text(n: Text) {
  let r = texts.get(n)
  if (!r || n.data !== r.out) {
    if (!r && !HAN.test(n.data)) return
    r = { orig: n.data, out: '' }
    texts.set(n, r)
  }
  if (skip(n.parentElement)) return
  r.out = spaceAfterNumber(n, tr(r.orig))
  if (n.data !== r.out) n.data = r.out
}

// '8' 과 '건' 이 따로 그려지는 곳: 번역이 영문자로 시작하고 바로 앞 글자가 숫자면 공백을 넣고, 1 이면 단수로
const SINGULAR: Record<string, string> = {
  items: 'item',
  people: 'person',
  cases: 'case',
  days: 'day',
}
function spaceAfterNumber(n: Text, out: string): string {
  if (cur === 'ko' || !/^[A-Za-z·]/.test(out)) return out
  const before =
    (
      n.previousSibling ?? n.parentElement?.previousSibling
    )?.textContent?.trimEnd() ?? ''
  if (!/\d$/.test(before)) return out
  let v = out
  if (cur === 'en' && /(^|\D)1$/.test(before)) {
    const w = v.split(/\s/)[0]
    if (SINGULAR[w]) v = SINGULAR[w] + v.slice(w.length)
  }
  return ' ' + v
}

function attr(el: Element) {
  if (skip(el)) return
  let rec = attrs.get(el)
  for (const a of ATTRS) {
    const v = el.getAttribute(a)
    if (v == null) continue
    let r = rec?.[a]
    if (!r || v !== r.out) {
      if (!r && !HAN.test(v)) continue
      r = { orig: v, out: '' }
      if (!rec) attrs.set(el, (rec = {}))
      rec[a] = r
    }
    r.out = tr(r.orig)
    if (v !== r.out) el.setAttribute(a, r.out)
  }
}

function walk(root: Node) {
  if (root.nodeType === Node.TEXT_NODE) return text(root as Text)
  if (root.nodeType !== Node.ELEMENT_NODE) return
  attr(root as Element)
  const w = document.createTreeWalker(
    root,
    NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT,
  )
  for (let n = w.nextNode(); n; n = w.nextNode())
    if (n.nodeType === Node.TEXT_NODE) text(n as Text)
    else attr(n as Element)
}

// 그 사번이 쓸 언어: 저장값(새로고침해도 유지), 없으면 계정의 기본 언어(작업자는 관리자가 정한 값, 관리자는 자기 계정 값·4개 전부 허용)
function langFor(id: string): Language {
  const w = getWorkerLanguage(id)
  let saved: string | null = null
  try {
    saved = localStorage.getItem(`fp-lang.${id}`)
  } catch {
    /* 무시 */
  }
  if (
    LANGUAGES.includes(saved as Language) &&
    (!w || w.allow.includes(saved as Language))
  )
    return saved as Language
  return w ? w.def : 'ko'
}

/** 작업자 로그인 때 session.ts 가 부른다 — 다른 언어로 바꾼 채 로그아웃해도 다음 로그인은 기본 언어 (10-28) */
export function forgetWorkerLang(loginId: string) {
  try {
    localStorage.removeItem(`fp-lang.${loginId}`)
  } catch {
    /* 무시 */
  }
}

function apply() {
  let l: Language = 'ko'
  if (user) {
    l = getSettings().language
    if (!LANGUAGES.includes(l)) {
      l = langFor(user)
      updateSettings({ language: l })
    }
    if (saved !== `${user}|${l}`) {
      saved = `${user}|${l}`
      try {
        localStorage.setItem(`fp-lang.${user}`, l)
      } catch {
        /* 무시 */
      }
    }
  }
  if (l === cur) return
  cur = l
  document.documentElement.lang = l
  walk(document.body)
}

/** 로그인·로그아웃 때 session.ts 가 부른다 — 그 사번의 언어로 바꾼다 */
export function setLangUser(loginId: string | null, isManager = false) {
  if ((loginId ?? '') === user && isManager === manager) return
  user = loginId ?? ''
  manager = isManager
  if (user) updateSettings({ language: langFor(user) })
  apply()
}

new MutationObserver((list) => {
  for (const m of list)
    if (m.type === 'characterData') text(m.target as Text)
    else if (m.type === 'attributes') attr(m.target as Element)
    else m.addedNodes.forEach(walk)
}).observe(document.body, {
  childList: true,
  subtree: true,
  characterData: true,
  attributes: true,
  attributeFilter: ATTRS,
})
// 설정 화면에서 언어를 바꾸면 여기서 따라간다 (settings.ts 는 구독 함수를 밖에 안 내놓는다)
setInterval(apply, 400)
apply()
