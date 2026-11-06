import { getSettings } from '../settings/settings'
// Keep the preserved HTML's DOM, listeners, timers and storage inside its own lifetime.
export function createEnvironment(root: ShadowRoot) {
  const realWindow = window
  const realDocument = document
  const body = root.querySelector<HTMLElement>('.v43-body')!
  const cleanup: (() => void)[] = []
  const timeouts = new Set<number>(),
    intervals = new Set<number>(),
    frames = new Set<number>()
  const listen = (
    target: EventTarget,
    type: string,
    handler: EventListenerOrEventListenerObject,
    options?: AddEventListenerOptions | boolean,
  ) => {
    target.addEventListener(type, handler, options)
    cleanup.push(() => target.removeEventListener(type, handler, options))
  }
  const domEvents = new Set([
    'click',
    'keydown',
    'keyup',
    'pointerdown',
    'pointerup',
    'mousedown',
    'mouseup',
    'input',
    'change',
    'submit',
  ])
  const scope: Record<string, any> = {}
  const eventTarget = (type: string) =>
    domEvents.has(type) ? body : realWindow
  const scopedWindow = new Proxy(scope, {
    get(target, key) {
      if (key in target) return target[key as string]
      if (key === 'addEventListener')
        return (
          type: string,
          handler: EventListener,
          options?: AddEventListenerOptions | boolean,
        ) => {
          const wrapped =
            type === 'storage'
              ? (((event: StorageEvent) => {
                  if (event.key?.startsWith('fp-final-html:'))
                    handler(
                      new StorageEvent('storage', {
                        key: event.key.slice('fp-final-html:'.length),
                        oldValue: event.oldValue,
                        newValue: event.newValue,
                        url: event.url,
                      }),
                    )
                }) as EventListener)
              : handler
          listen(eventTarget(type), type, wrapped, options)
        }
      if (key === 'removeEventListener')
        return (
          type: string,
          handler: EventListener,
          options?: EventListenerOptions | boolean,
        ) => eventTarget(type).removeEventListener(type, handler, options)
      if (key === 'dispatchEvent')
        return (event: Event) => realWindow.dispatchEvent(event)
      const value = (realWindow as any)[key]
      return typeof value === 'function' ? value.bind(realWindow) : value
    },
  })
  const scopedDocument = new Proxy(realDocument, {
    get(target, key) {
      if (key === 'body') return body
      if (key === 'head') return root
      if (key === 'documentElement') return root.host
      if (key === 'activeElement') return root.activeElement
      if (key === 'getElementById')
        return (id: string) => root.getElementById(id)
      if (key === 'querySelector')
        return (selector: string) =>
          selector === 'body' ? body : root.querySelector(selector)
      if (key === 'querySelectorAll')
        return (selector: string) => root.querySelectorAll(selector)
      if (key === 'addEventListener')
        return (
          type: string,
          handler: EventListener,
          options?: AddEventListenerOptions | boolean,
        ) => listen(body, type, handler, options)
      if (key === 'removeEventListener')
        return (
          type: string,
          handler: EventListener,
          options?: EventListenerOptions | boolean,
        ) => body.removeEventListener(type, handler, options)
      const value = Reflect.get(target, key, target)
      return typeof value === 'function' ? value.bind(target) : value
    },
  })
  const storage = (target: Storage) => ({
    getItem: (key: string) => target.getItem('fp-final-html:' + key),
    setItem: (key: string, value: string) =>
      target.setItem('fp-final-html:' + key, value),
    removeItem: (key: string) => target.removeItem('fp-final-html:' + key),
  })
  class ScopedObserver extends MutationObserver {
    constructor(callback: MutationCallback) {
      super(callback)
      cleanup.push(() => this.disconnect())
    }
  }
  const env = {
    document: scopedDocument,
    window: scopedWindow,
    localStorage: storage(realWindow.localStorage),
    sessionStorage: storage(realWindow.sessionStorage),
    MutationObserver: ScopedObserver,
    soundOn: () => getSettings().sound,
    setTimeout(callback: TimerHandler, delay?: number) {
      const id = realWindow.setTimeout(() => {
        timeouts.delete(id)
        if (typeof callback === 'function') callback()
      }, delay)
      timeouts.add(id)
      return id
    },
    clearTimeout(id: number) {
      realWindow.clearTimeout(id)
      timeouts.delete(id)
    },
    setInterval(callback: TimerHandler, delay?: number) {
      const id = realWindow.setInterval(callback, delay)
      intervals.add(id)
      return id
    },
    clearInterval(id: number) {
      realWindow.clearInterval(id)
      intervals.delete(id)
    },
    requestAnimationFrame(callback: FrameRequestCallback) {
      const id = realWindow.requestAnimationFrame((time) => {
        frames.delete(id)
        callback(time)
      })
      frames.add(id)
      return id
    },
    cancelAnimationFrame(id: number) {
      realWindow.cancelAnimationFrame(id)
      frames.delete(id)
    },
  }
  Object.assign(scope, env)
  if (realWindow.AudioContext) {
    scope.AudioContext = class extends AudioContext {
      constructor(options?: AudioContextOptions) {
        super(options)
        cleanup.push(() => {
          void this.close()
        })
      }
    }
  }
  return {
    env,
    dispose() {
      cleanup.forEach((f) => f())
      timeouts.forEach((id) => realWindow.clearTimeout(id))
      intervals.forEach((id) => realWindow.clearInterval(id))
      frames.forEach((id) => realWindow.cancelAnimationFrame(id))
      root
        .querySelectorAll('dialog[open]')
        .forEach((d) => (d as HTMLDialogElement).close())
      root.replaceChildren()
    },
  }
}
