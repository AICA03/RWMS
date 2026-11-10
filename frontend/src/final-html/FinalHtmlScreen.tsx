import { useEffect, useRef, useState } from 'react'
import { useLocation, useNavigate } from 'react-router'
import { canUseDemo, logout, useSession } from '../auth/session'
import { apiRequest } from '../api/client'
import type { Worker } from '../v82/data'
import { usePreview } from '../v82/previewState'
import { isPreview } from '../v82/data'
import source from '../prototype/reference-v43.html?raw'
import { createBridge, type Bridge } from './api-bridge'
import { createEnvironment } from './environment'
import { startFinalRuntime } from './runtime'

const routes: Record<string, string> = {
  '/result': 'navResult',
  '/history': 'navHistory',
  '/dashboard': 'navDashboard',
  '/knowhow': 'navKnowledge',
  '/reports': 'navReports',
  '/workers': 'navWorkers',
  '/operations': 'navOperations',
}
const logo = `<svg width="32" height="32" viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 26h26v3H3z"/><rect x="12" y="6" width="8" height="6" rx="1.2" fill="var(--bg)"/><path d="M16 12v4l3 3M17.5 20.5l3-3M19 19l2 2M9 25v-3h7l3 3"/><g stroke="#f2c777" stroke-width="1.5"><path d="M23 18.5l1-1.5M24 21h2M22.5 23l1 1.5"/></g></svg>`

/** React owns authentication and lifecycle; final HTML rendering is preserved in an isolated DOM. */
export default function FinalHtmlScreen() {
  const { user } = useSession(),
    preview = usePreview(),
    navigate = useNavigate(),
    location = useLocation()
  const previewRef = useRef(preview)
  useEffect(() => {
    previewRef.current = preview
  }, [preview])
  // 실제 모드: 미리보기 고정 데이터 대신 백엔드 어댑터(api-bridge)가 판정·계정을 준다
  const live = !isPreview()
  const demoEnabled = canUseDemo(user)
  // 어댑터는 로그인 계정에 묶인다 — 계정이 바뀌면 옛 어댑터를 쓰지 않도록 login_id 와 함께 둔다
  const [loaded, setLoaded] = useState<{
    login: string
    bridge: Bridge | null
    error: string
  } | null>(null)
  const bridge =
    loaded && loaded.login === user?.login_id ? loaded.bridge : null
  const bridgeError =
    loaded && loaded.login === user?.login_id ? loaded.error : ''
  useEffect(() => {
    if (!live || !user) return
    let cancelled = false
    const login = user.login_id
    createBridge(user)
      .then((b) => {
        if (!cancelled) setLoaded({ login, bridge: b, error: '' })
      })
      .catch((e: unknown) => {
        if (!cancelled)
          setLoaded({
            login,
            bridge: null,
            error:
              e instanceof Error
                ? e.message
                : '판정 데이터를 불러오지 못했습니다.',
          })
      })
    return () => {
      cancelled = true
    }
  }, [live, user])
  const ready = live ? Boolean(bridge) : Boolean(preview.data)
  const host = useRef<HTMLDivElement>(null),
    go = useRef<((path: string, search: string) => void) | null>(null)
  const initial = useRef(location),
    navigateRef = useRef(navigate),
    [error, setError] = useState('')
  useEffect(() => {
    navigateRef.current = navigate
  }, [navigate])
  useEffect(() => {
    const snapshot = previewRef.current.data
    const account = live
      ? bridge?.account
      : snapshot?.users.find((u) => u.no === user?.login_id)
    const accounts = live ? bridge?.accounts : snapshot?.users
    if (!host.current || !account || !accounts) return
    const root =
      host.current.shadowRoot ?? host.current.attachShadow({ mode: 'open' })
    const parsed = new DOMParser().parseFromString(source, 'text/html')
    parsed.querySelectorAll('script').forEach((s) => s.remove())
    const body = document.createElement('div')
    body.className = 'v43-body'
    body.innerHTML = parsed.body.innerHTML
    const styles = document.createElement('style')
    styles.textContent = Array.from(parsed.head.querySelectorAll('style'))
      .map((s) => s.textContent)
      .join('\n')
    root.append(styles, body)
    root.querySelectorAll('style').forEach((style) => {
      style.textContent = style
        .textContent!.replace(/:root\b/g, ':host')
        .replace(/(?<![\w-])html\b(?=[\s.#:{,])/g, ':host')
        .replace(/(?<![\w-])body\b(?=[\s.#:{,])/g, '.v43-body')
    })
    const { env, dispose } = createEnvironment(root)
    const extra = document.createElement('style')
    extra.textContent =
      ':host{display:block;min-height:calc(100vh / var(--pz, 1));color-scheme:light}.topbar .brand{display:flex;align-items:center;gap:12px;flex-shrink:0;letter-spacing:-.03em;white-space:nowrap}.topbar .brand svg{width:32px;height:32px;flex:none;color:#adc9df!important}.topbar .brand span{font-size:24px;font-weight:700;color:#fff}.concept-note{display:none!important}'
    extra.textContent += `.v43-body #demoArrive,.v43-body.admin-mode #demoArrive{display:${demoEnabled ? 'inline-block' : 'none'}!important}`
    root.append(extra)
    try {
      const runtime = startFinalRuntime({
        ...env,
        account,
        accounts,
        demoEnabled,
        api: live ? bridge : null,
        createAccount: async (input: {
          no: string
          name: string
          password: string
          scope: Record<string, string[]>
        }) => {
          if (live && bridge) return bridge.createAccount(input)
          const account = await apiRequest<Worker>('/__preview/accounts', {
            method: 'POST',
            body: JSON.stringify(input),
          })
          previewRef.current.addUser(account)
          return account
        },
        logout: async () => {
          await logout()
          navigateRef.current('/login', { replace: true })
        },
      })
      root
        .querySelector('.topbar .brand')
        ?.insertAdjacentHTML('afterbegin', logo)
      runtime.activate()
      // 실제 모드: 새 판정(1초)·관리자 호출(3초) 폴링을 화면 수명에 묶는다
      const stopPolling: (() => void)[] = []
      if (live && bridge) {
        stopPolling.push(
          bridge.pollNew((r) => runtime.window.__pushRecord?.(r)),
          bridge.pollCalls((r) => {
            runtime.window.prototypeReceiveAdminCall?.(r)
            runtime.window.renderAdminCallNotifications?.()
          }),
        )
      }
      const apply = (path: string, search: string) => {
        const navId =
          routes[path] ??
          (account.role === 'admin' ? 'navDashboard' : 'navResult')
        const nav = root.getElementById(navId) as HTMLElement | null
        if (nav && nav.getAttribute('aria-current') !== 'page') nav.click()
        const id = new URLSearchParams(search).get('inspection_id')
        if (
          path === '/result' &&
          id &&
          runtime.window.RECORDS.some(
            (r: any) => r.id === id && runtime.window.inScope(r),
          )
        )
          runtime.window.prototypeOpen?.(id)
      }
      go.current = apply
      apply(initial.current.pathname, initial.current.search)
      const observer = new MutationObserver(() => {
        const active = root.querySelector('.topnav [aria-current="page"]')?.id
        const path = Object.keys(routes).find((p) => routes[p] === active)
        if (path && path !== window.location.pathname)
          navigateRef.current(path, { replace: false })
      })
      observer.observe(root.querySelector('.topnav')!, {
        attributes: true,
        subtree: true,
        attributeFilter: ['aria-current'],
      })
      return () => {
        observer.disconnect()
        stopPolling.forEach((stop) => stop())
        go.current = null
        dispose()
      }
    } catch (e) {
      dispose()
      queueMicrotask(() =>
        setError(
          e instanceof Error ? e.message : '화면을 불러오지 못했습니다.',
        ),
      )
    }
  }, [user?.login_id, ready, live, bridge, demoEnabled])
  useEffect(() => {
    go.current?.(location.pathname, location.search)
  }, [location.pathname, location.search])
  return (
    <>
      <div ref={host} data-final-html="v4-3" />
      {(error || preview.error || bridgeError) && (
        <p role="alert">{error || preview.error || bridgeError}</p>
      )}
      {!ready && !error && !bridgeError && (
        <p role="status">화면을 불러오고 있습니다.</p>
      )}
    </>
  )
}
