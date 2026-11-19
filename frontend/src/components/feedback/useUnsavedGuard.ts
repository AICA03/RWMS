// 저장하지 않은 입력은 현재 화면의 저장 함수를 실행한 뒤에만 나간다.
// 화면 안 버튼은 confirmDiscard, 링크·뒤로 버튼·브라우저 닫기는 useUnsavedGuard로 처리한다.
import { useEffect, useLayoutEffect, useRef } from 'react'
import { tr } from '../../i18n/domI18n'
import '../SettingsPanel.css'

const MSG = '저장하지 않은 내용이 있습니다. 저장하시겠습니까?'
type SaveChanges = () => Promise<boolean>
let pending = false
let replaying = false
let historyGuard: ((event: PopStateEvent) => void) | null = null
// 라우터의 popstate 처리보다 먼저 등록해야 화면이 사라지기 전에 복귀시킬 수 있다.
const dispatchHistory = (event: PopStateEvent) => historyGuard?.(event)
window.addEventListener('popstate', dispatchHistory, true)
import.meta.hot?.dispose(() =>
  window.removeEventListener('popstate', dispatchHistory, true),
)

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
  const position = useRef<number | undefined>(window.history.state?.idx)
  const traversal = useRef<{
    from: number
    to: number
    phase: 'restore' | 'ask' | 'leave'
    answer?: boolean
  } | null>(null)
  useLayoutEffect(() => {
    current.current = { dirty, save }
    if (!traversal.current) position.current = window.history.state?.idx
  })
  useEffect(() => {
    let active = true
    const leave = (e: BeforeUnloadEvent) => {
      if (current.current.dirty) e.preventDefault()
    }
    // popstate는 취소할 수 없다. 라우터가 화면을 바꾸기 전에 원래 위치로 복귀한다.
    // 새 기록을 끼워 넣지 않아 앞으로가기 목록과 라우터의 key·idx를 유지한다.
    const pop = (e: PopStateEvent) => {
      const to: unknown = e.state?.idx
      const from = position.current
      if (typeof to !== 'number' || typeof from !== 'number') return
      const move = traversal.current
      if (move?.phase === 'leave') {
        traversal.current = null
        position.current = to
        return
      }
      if (move) {
        e.stopImmediatePropagation()
        if (to !== move.from) {
          window.history.go(move.from - to)
          return
        }
        const finish = (ok: boolean) => {
          if (!active || traversal.current !== move) return
          move.answer = ok
          if (window.history.state?.idx !== move.from) return
          if (ok) {
            move.phase = 'leave'
            window.history.go(move.to - move.from)
          } else traversal.current = null
        }
        if (move.phase === 'restore') {
          move.phase = 'ask'
          void confirmDiscard(current.current.dirty, () =>
            current.current.save(),
          ).then(finish, () => finish(false))
        } else if (move.answer !== undefined) finish(move.answer)
        return
      }
      if (!current.current.dirty || to === from) {
        position.current = to
        return
      }
      e.stopImmediatePropagation()
      traversal.current = { from, to, phase: 'restore' }
      window.history.go(from - to)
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
      if (traversal.current) return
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
    if (navigation) {
      window.addEventListener('beforeunload', leave)
      historyGuard = pop
    }
    document.addEventListener('click', click, true)
    return () => {
      active = false
      if (navigation) {
        window.removeEventListener('beforeunload', leave)
        if (historyGuard === pop) historyGuard = null
      }
      document.removeEventListener('click', click, true)
    }
  }, [navigation])
}

export function useUnsavedGuard(dirty: boolean, save: SaveChanges) {
  useGuard(dirty, save, true)
}

/** 보고서는 기존 링크·뒤로·새로고침 동작을 유지하고 로그아웃만 연결한다. */
export function useUnsavedLogout(dirty: boolean, save: SaveChanges) {
  useGuard(dirty, save, false)
}
