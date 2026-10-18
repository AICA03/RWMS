import { Fragment, useEffect, useRef } from 'react'
import { useNavigate } from 'react-router'
import { useSession } from '../auth/session'
import { usePreview } from './PreviewContext'
import { ReferenceView } from './ReferenceView'
import { renderReference } from './renderReference'
export function Notifications({ close }: { close: () => void }) {
  const preview = usePreview(),
    { user } = useSession(),
    navigate = useNavigate(),
    ref = useRef<HTMLDivElement>(null),
    account = preview.data?.users.find((u) => u.no === user?.login_id)
  useEffect(() => {
    const handle = (e: MouseEvent) => {
      if (e.target instanceof Element && !e.target.closest('#notify,#bell'))
        close()
    }
    const key = (e: KeyboardEvent) => {
      if (e.key === 'Escape') close()
    }
    document.addEventListener('click', handle)
    document.addEventListener('keydown', key)
    return () => {
      document.removeEventListener('click', handle)
      document.removeEventListener('keydown', key)
    }
  }, [close])
  if (!preview.data || !account)
    return (
      <div id="notify" className="on">
        <p>알림 연결을 준비하고 있습니다.</p>
      </div>
    )
  const go = (id: string) => {
    close()
    navigate('/result?inspection_id=' + encodeURIComponent(id))
  }
  if (account.role === 'worker') {
    const html = renderReference('notify', {
      records: preview.data.records,
      defects: preview.data.defects,
      user: account,
      id: preview.data.records.find((r) =>
        account.scope?.[r.line[0]]?.includes(r.proc),
      )?.id,
    })
    return (
      <ReferenceView
        html={html}
        fields={{ notify: { className: 'on', style: { display: 'block' } } }}
        onClick={(e) => {
          const t = e.target as Element,
            confirm = t.closest<HTMLElement>('[data-confirm]'),
            row = t.closest<HTMLElement>('[data-go]')
          if (confirm) {
            preview.updateRecord(confirm.dataset.confirm!, {
              confirmed: {
                by: user!.login_id + ' ' + user!.name,
                at: new Date()
                  .toLocaleString('sv-SE', { timeZone: 'Asia/Seoul' })
                  .slice(0, 16),
              },
            })
            return
          }
          if (row) go(row.dataset.go!)
          if (t.closest('#nfAll')) {
            close()
            navigate('/history')
          }
        }}
      />
    )
  }
  const calls = preview.data.records
      .filter((r) => r.callAdmin)
      .sort((a, b) => b.callAdmin!.at.localeCompare(a.callAdmin!.at)),
    open = calls.filter((r) => !r.callAdmin!.completed),
    fresh = open.filter((r) => !preview.ack.includes(r.id))
  const groups: [string, typeof calls][] = [
    ['새 알림', fresh],
    ['확인됨', open.filter((r) => preview.ack.includes(r.id))],
    ['호출 완료', calls.filter((r) => r.callAdmin!.completed)],
  ]
  return (
    <div id="notify" className="on" ref={ref}>
      <div
        style={{
          padding: '11px 14px',
          borderBottom: '1px solid var(--border)',
          background: 'var(--surface)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
        }}
      >
        <span
          style={{
            fontSize: 15,
            fontWeight: 700,
            display: 'flex',
            alignItems: 'center',
            gap: 8,
          }}
        >
          TASK{' '}
          <span
            id="nfCount"
            style={{
              fontSize: 15,
              fontWeight: 700,
              color: '#222d3b',
              background: '#ff8077',
              borderRadius: 9,
              padding: '2px 7px',
            }}
          >
            미처리 {open.length} · 새 알림 {fresh.length}
          </span>
        </span>
      </div>
      <div id="nfBody" style={{ maxHeight: 420, overflowY: 'auto' }}>
        {groups
          .filter(([, items]) => items.length)
          .map(([title, items]) => (
            <Fragment key={title}>
              <div className="call-notify-heading">
                {title} {items.length}건
              </div>
              {items.map((r) => (
                <div
                  className={`call-notify-row ${title === '새 알림' ? 'is-new' : ''}`}
                  key={r.id}
                >
                  <button className="call-notify-link" onClick={() => go(r.id)}>
                    <span className="call-notify-dot" />
                    <span>
                      <strong>관리자 호출 {r.id}</strong>
                      <small>
                        {r.line} {r.proc}공정 · {r.callAdmin!.by}
                      </small>
                    </span>
                    <time>{r.callAdmin!.at.slice(5)}</time>
                  </button>
                  {title === '새 알림' ? (
                    <button
                      className="call-ack"
                      onClick={() => preview.acknowledge(r.id)}
                    >
                      확인
                    </button>
                  ) : (
                    <span className="call-notify-state">
                      {r.callAdmin!.completed ? '호출 완료' : '확인됨'}
                    </span>
                  )}
                </div>
              ))}
            </Fragment>
          ))}
        {!calls.length && (
          <div className="admin-empty">호출 요청이 없습니다.</div>
        )}
      </div>
    </div>
  )
}
