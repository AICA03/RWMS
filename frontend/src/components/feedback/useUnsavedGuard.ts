// 저장하지 않은 입력은 현재 화면의 저장 함수를 실행한 뒤에만 나간다.
// 화면 안 버튼은 confirmDiscard, 링크·뒤로 버튼·브라우저 닫기는 useUnsavedGuard로 처리한다.
import { useEffect, useRef } from 'react'
import { tr } from '../../i18n/domI18n'
import '../SettingsPanel.css'

const MSG = '저장하지 않은 내용이 있습니다. 저장하시겠습니까?'
type SaveChanges = () => Promise<boolean>
let pending = false
let replaying = false

function ask(
  msg: string,
  labels = { cancel: '취소', confirm: '확인' },
): Promise<boolean> {
  return new Promise((resolve) => {
    const back = document.createElement('div')
    back.className = 'sp-confirm-backdrop'
    back.innerHTML =
      '<div class="sp-confirm" role="alertdialog" aria-modal="true" aria-labelledby="unsavedMsg">' +
      '<h2 id="unsavedMsg" style="white-space:pre-line;word-break:keep-all;font-weight:500;line-height:1.5"></h2>' +
      '<div class="sp-confirm-foot">' +
      '<button type="button" data-ok="0"></button>' +
      '<button type="button" class="primary" data-ok="1"></button></div></div>'
    back.querySelector('h2')!.textContent = tr(msg).replace(
      /([.。])\s+/,
      '$1\n',
    )
    const [no, yes] = back.querySelectorAll('button')
    no.textContent = tr(labels.cancel)
    yes.textContent = tr(labels.confirm)
    const done = (ok: boolean) => {
      back.remove()
      resolve(ok)
    }
    back.addEventListener('click', (e) => {
      const b = (e.target as Element).closest('button')
      if (b) done(b.dataset.ok === '1')
      else if (e.target === back) done(false)
    })
    back.addEventListener('keydown', (e) => e.key === 'Escape' && done(false))
    document.body.append(back)
    no.focus()
  })
}

/** 삭제 등 일반 확인창의 취소/확인 동작은 유지한다. */
export function confirmAsk(msg: string) {
  return ask(msg)
}

/** 저장 성공 또는 변경 없음일 때만 원래 동작을 계속한다. */
export async function confirmDiscard(dirty: boolean, save: SaveChanges) {
  if (replaying) return true
  if (pending) return false
  if (!dirty) return true
  pending = true
  try {
    if (!(await ask(MSG, { cancel: '돌아가기', confirm: '저장' }))) return false
    return (await save()) === true
  } finally {
    pending = false
  }
}

function useGuard(dirty: boolean, save: SaveChanges, navigation: boolean) {
  const current = useRef({ dirty, save })
  current.current = { dirty, save }
  useEffect(() => {
    if (!dirty) return
    const leave = (e: BeforeUnloadEvent) => {
      e.preventDefault()
    }
    const click = (e: MouseEvent) => {
      if (replaying || !current.current.dirty) return
      const target = e.target as Element
      const logout = target.closest<HTMLElement>(
        '#logoutBtn,.sp-gear[aria-label="' + tr('로그아웃') + '"]',
      )
      const el =
        logout ??
        (navigation
          ? target.closest<HTMLElement>('a[href],.back-button')
          : null)
      if (!el) return
      e.preventDefault()
      e.stopImmediatePropagation()
      void confirmDiscard(current.current.dirty, () =>
        current.current.save(),
      ).then((ok) => {
        if (!ok) return
        if (logout) {
          document.dispatchEvent(new Event('unsaved:logout'))
          return
        }
        replaying = true
        try {
          el.click()
        } finally {
          replaying = false
        }
      })
    }
    if (navigation) window.addEventListener('beforeunload', leave)
    document.addEventListener('click', click, true)
    return () => {
      if (navigation) window.removeEventListener('beforeunload', leave)
      document.removeEventListener('click', click, true)
    }
  }, [dirty, navigation])
}

export function useUnsavedGuard(dirty: boolean, save: SaveChanges) {
  useGuard(dirty, save, true)
}

/** 보고서는 기존 링크·뒤로·새로고침 동작을 유지하고 로그아웃만 연결한다. */
export function useUnsavedLogout(dirty: boolean, save: SaveChanges) {
  useGuard(dirty, save, false)
}
