import {
  createElement,
  useMemo,
  type ReactNode,
  type CSSProperties,
  type HTMLAttributes,
} from 'react'

// 원본 마크업의 좌표와 스타일을 유지하면서 실제 요소·입력값·이벤트는 React가 관리합니다.
export function ReferenceView({
  html,
  fields = {},
  ...events
}: {
  html: string
  fields?: Record<string, Record<string, unknown>>
} & HTMLAttributes<HTMLDivElement>) {
  const tree = useMemo(() => {
    const template = document.createElement('template')
    template.innerHTML = html
    return template.content
  }, [html])
  function render(node: Node, key: string): ReactNode {
    if (node.nodeType === Node.TEXT_NODE) return node.textContent
    if (
      !(node instanceof Element) ||
      ['script', 'style'].includes(node.localName)
    )
      return null
    const props: Record<string, unknown> = { key },
      tag = node.localName
    for (const { name, value } of Array.from(node.attributes)) {
      if (/^on/i.test(name) || name === 'selected') continue
      if (name === 'style') {
        const style: Record<string, string> = {}
        const css = (node as HTMLElement).style
        for (const name of Array.from(css)) {
          const k = name.startsWith('--')
            ? name
            : name.replace(/-([a-z])/g, (_, c: string) => c.toUpperCase())
          style[k] = css
            .getPropertyValue(name)
            .replace(/!important/g, '')
            .trim()
        }
        props.style = style as CSSProperties
        props.ref = (element: Element | null) => {
          if (element) element.setAttribute('style', value)
        }
        continue
      }
      const aliases: Record<string, string> = {
        class: 'className',
        for: 'htmlFor',
        tabindex: 'tabIndex',
        maxlength: 'maxLength',
        readonly: 'readOnly',
        autocomplete: 'autoComplete',
        autofocus: 'autoFocus',
        colspan: 'colSpan',
        rowspan: 'rowSpan',
        inputmode: 'inputMode',
        novalidate: 'noValidate',
      }
      const k =
        aliases[name] ||
        (!name.startsWith('aria-') && !name.startsWith('data-')
          ? name.replace(/-([a-z])/g, (_, c: string) => c.toUpperCase())
          : name)
      props[k] = [
        'hidden',
        'disabled',
        'required',
        'multiple',
        'checked',
        'readOnly',
      ].includes(k)
        ? true
        : value
    }
    if (tag === 'select') {
      props.value = (node as HTMLSelectElement).value
      props.onChange = () => {}
    }
    if (tag === 'input') {
      props.onChange = () => {}
      if (['checkbox', 'radio'].includes(node.getAttribute('type') || ''))
        props.checked = node.hasAttribute('checked')
    }
    if (tag === 'textarea') {
      props.value = node.textContent
      props.onChange = () => {}
    }
    Object.assign(
      props,
      fields[node.id] || {},
      fields[
        (node.getAttribute('name') || '') + ':' + node.getAttribute('value')
      ] || {},
    )
    if (
      tag === 'textarea' ||
      ['input', 'img', 'br', 'hr', 'wbr', 'source', 'area', 'col'].includes(tag)
    )
      return createElement(tag, props)
    if ('children' in props) return createElement(tag, props)
    return createElement(
      tag,
      props,
      ...Array.from(node.childNodes).map((child, i) =>
        render(child, key + '.' + i),
      ),
    )
  }
  return (
    <div
      style={{ display: 'contents' }}
      {...events}
      onKeyDown={(e) => {
        events.onKeyDown?.(e)
        if (
          !e.defaultPrevented &&
          ['Enter', ' '].includes(e.key) &&
          e.target instanceof Element
        ) {
          const t = e.target.closest<HTMLElement>('[role="button"]')
          if (
            t &&
            t.tagName !== 'BUTTON' &&
            !e.target.closest('input,textarea,select')
          ) {
            e.preventDefault()
            t.click()
          }
        }
      }}
    >
      {Array.from(tree.childNodes).map((n, i) => render(n, String(i)))}
    </div>
  )
}
