import { useRef, useState } from 'react'
import { playAlert } from '../settings/alertSound'
import { useNavigate } from 'react-router'
import { canUseDemo, useSession } from '../auth/session'
import { usePreview } from './previewState'
import { isPreview, type Row } from './data'
import { ReferenceView } from './ReferenceView'
import templates from './templates.json'
export function DemoArrival() {
  const preview = usePreview(),
    { user } = useSession(),
    navigate = useNavigate(),
    [arrived, setArrived] = useState<Row | null>(null),
    [message, setMessage] = useState(''),
    counter = useRef(0)
  const account = preview.data?.users.find((u) => u.no === user?.login_id)
  if (!isPreview() || !canUseDemo(user) || !preview.data || !account)
    return null
  const slots = Object.entries(
      account.scope ?? { A: ['1', '2', '3'], B: ['1', '2', '3'] },
    ).flatMap(([line, ps]) => ps.map((p) => line + p)),
    other = ['A1', 'A2', 'A3', 'B1', 'B2', 'B3'].find((s) => !slots.includes(s))
  function arrive(kind: string) {
    if (!kind || !canUseDemo(user)) return
    const slot =
        kind === 'other' ? other! : slots[counter.current++ % slots.length],
      records = preview.data!.records,
      last = records[0],
      minutes =
        Number(last.time.slice(0, 2)) * 60 + Number(last.time.slice(3)) + 3,
      st = kind === 'ok' ? 'ok' : kind === 'hold' ? 'hold' : 'ng',
      p = Object.fromEntries(
        preview.data!.defects.map((d, i) => [d, Math.max(2, 30 - i * 3)]),
      )
    if (kind === 'ng1' || kind === 'other') p['기공'] = 90
    if (kind === 'hold') {
      p['스패터'] = 84
      p['오버랩'] = 82
      p['융합 불량'] = 81
    }
    const record: Row = {
      id: 'W-' + (Math.max(...records.map((r) => Number(r.id.slice(2)))) + 1),
      date: last.date,
      time:
        String(Math.floor(minutes / 60) % 24).padStart(2, '0') +
        ':' +
        String(minutes % 60).padStart(2, '0'),
      line: slot[0] + '라인',
      proc: slot[1],
      st,
      model: st,
      score: st === 'ok' ? 0.18 : 0.86,
      conf: st === 'ok' ? 96 : Math.max(...Object.values(p)),
      p,
      read: false,
      memo: null,
    }
    preview.addRecord(record)
    if (kind === 'other') {
      setMessage(
        record.id +
          ' ' +
          record.line +
          ' ' +
          record.proc +
          '공정 도착 — 담당 외 공정이라 이 계정에는 알림 없음',
      )
      return
    }
    playAlert(st === 'ok' ? 'ok' : 'alert')
    if (st !== 'ok') setArrived(record)
  }
  return (
    <>
      <select
        id="previewDemoArrive"
        aria-label="새 결과 도착 미리보기"
        value=""
        onChange={(e) => arrive(e.target.value)}
        style={{
          border: '1px solid var(--secondary)',
          background: 'transparent',
          color: 'var(--secondary)',
          padding: '5px 8px',
          fontSize: 15,
          cursor: 'pointer',
          maxWidth: 220,
          minWidth: 110,
          flexShrink: 1,
        }}
      >
        <option value="" hidden>
          시연 · 새 결과 도착 ▾
        </option>
        <option value="ng1">결함 1종 (기공 90%) → 주의음 · TASK</option>
        <option value="hold">판단 보류 (기준 초과 3건) → 주의음 · TASK</option>
        <option value="ok">정상 통과 → 정상음 · 이력만</option>
        {other && (
          <option value="other">담당 외 공정 결함 → 이 계정엔 알림 없음</option>
        )}
      </select>
      {arrived && (
        <ReferenceView
          html={templates.ovArrive.replace(
            'id="ovArrive"',
            'id="arrivalPreview"',
          )}
          fields={{
            arrivalPreview: {
              className: 'ov on ' + arrived.st,
              style: { zIndex: 160 },
            },
            arTitle: {
              children: arrived.st === 'hold' ? '판단 보류' : '결함 검출',
            },
            arTime: { children: arrived.time + ' 도착' },
            arId: { children: arrived.id },
            arWhere: { children: arrived.line + ' ' + arrived.proc + '공정' },
            arDefects: {
              children: Object.entries(arrived.p)
                .filter(([, p]) => p >= 80)
                .map(([d, p]) => d + ' ' + p + '%')
                .join(' · '),
            },
          }}
          onClick={(e) => {
            const t = e.target as Element
            if (t.closest('[data-close]')) setArrived(null)
            if (t.closest('#arGo')) {
              navigate('/result?inspection_id=' + arrived.id)
              setArrived(null)
            }
          }}
          onKeyDown={(e) => {
            if (e.key === 'Escape') setArrived(null)
          }}
        />
      )}
      {message && (
        <span
          role="status"
          onClick={() => setMessage('')}
          style={{
            position: 'fixed',
            bottom: 24,
            left: 24,
            zIndex: 150,
            background: 'var(--surface)',
            padding: 16,
          }}
        >
          {message}
        </span>
      )}
    </>
  )
}
