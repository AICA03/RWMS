// 저장 안 한 입력이 있을 때 나가기 전에 묻는다 (11-04). 원래 값과 달라졌을 때만(dirty) 묻는다.
// 사이드바 링크·뒤로 버튼·새로고침/닫기는 이 훅이, 화면 안 버튼은 confirmDiscard 로 막는다.
// 로그아웃(#logoutBtn)은 자체 확인창(로그아웃할까요?)만 쓴다 — 여기서 또 묻지 않는다
// 확인창은 로그아웃 팝업(sp-confirm)과 같은 모양으로 가운데 띄운다. 새로고침/닫기만 브라우저 기본 창
import { useEffect } from 'react'
import { tr } from '../../i18n/domI18n'
import '../SettingsPanel.css'

const MSG = '저장하지 않은 내용은 사라집니다. 진행하시겠습니까?'

function ask(msg = MSG): Promise<boolean> {
  return new Promise((resolve) => {
    const back = document.createElement('div')
    back.className = 'sp-confirm-backdrop'
    back.innerHTML =
      '<div class="sp-confirm" role="alertdialog" aria-modal="true" aria-labelledby="unsavedMsg">' +
      '<h2 id="unsavedMsg" style="white-space:pre-line;word-break:keep-all;font-weight:500;line-height:1.5"></h2>' +
      '<div class="sp-confirm-foot">' +
      '<button type="button" data-ok="0"></button>' +
      '<button type="button" class="primary" data-ok="1"></button></div></div>'
    // 문장 끝에서 줄바꿈 → "사라집니다." / "진행하시겠습니까?" 두 줄 (정렬·버튼 위치는 로그아웃 팝업과 같음)
    back.querySelector('h2')!.textContent = tr(msg).replace(
      /([.。])\s+/,
      '$1\n',
    )
    const [no, yes] = back.querySelectorAll('button')
    no.textContent = tr('취소')
    yes.textContent = tr('확인')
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

/** 11-10 같은 모양 확인창에 문구만 바꿔 묻는다 (근무 예정 삭제 등). 확인이면 true */
export function confirmAsk(msg: string) {
  return ask(msg)
}

/** 확인을 누르거나 바뀐 게 없으면 true */
export function confirmDiscard(dirty: boolean) {
  return dirty ? ask() : Promise.resolve(true)
}

export function useUnsavedGuard(dirty: boolean) {
  useEffect(() => {
    if (!dirty) return
    const leave = (e: BeforeUnloadEvent) => {
      e.preventDefault()
    }
    let pass = false
    // 캡처 단계라 React 의 onClick·라우터 링크보다 먼저 돈다. 일단 막고, 확인 누르면 다시 클릭
    const click = (e: MouseEvent) => {
      if (pass) return
      const el = (e.target as Element).closest<HTMLElement>(
        'a[href],.back-button',
      )
      if (!el || el.closest('#logoutBtn')) return
      e.preventDefault()
      e.stopImmediatePropagation()
      void ask().then((ok) => {
        if (!ok) return
        pass = true
        el.click()
        pass = false
      })
    }
    window.addEventListener('beforeunload', leave)
    document.addEventListener('click', click, true)
    return () => {
      window.removeEventListener('beforeunload', leave)
      document.removeEventListener('click', click, true)
    }
  }, [dirty])
}
