import { useMemo, useState, type CSSProperties } from 'react'
import { DEFECT_THRESHOLD_NAMES } from '../api/defectThresholdValues'
import type { InspectionOut, ProcessOut } from '../api/inspections'
import { BEAD_DEFECT_CODES, summarizeBeadDefects } from './beadDefectStats'
import { SIDES, type Side } from './side'
import './BeadDefectHeatmap.css'

type Props = {
  inspections: InspectionOut[]
  processes: ProcessOut[]
  scope: 'all' | Side
  start: string
  end: string
}

export function BeadDefectHeatmap({
  inspections,
  processes,
  scope,
  start,
  end,
}: Props) {
  const [chosenSide, setChosenSide] = useState<Side>('RH')
  const [bead, setBead] = useState(4)
  const side =
    scope === 'all'
      ? (processes.find((p) => p.code === chosenSide)?.code ??
        processes[0]?.code ??
        chosenSide)
      : scope
  const processId = processes.find((p) => p.code === side)?.process_id
  const rows = useMemo(
    () =>
      processId == null ? [] : summarizeBeadDefects(inspections, processId),
    [inspections, processId],
  )
  const selected = rows[bead - 1]
  const peak = Math.max(1, ...rows.flatMap((row) => row.counts))
  const hasDecisions = rows.some((row) => row.n > 0)

  return (
    <section
      className="admin-section bead-heatmap"
      aria-labelledby="beadDefectTitle"
    >
      <header className="bdh-heading">
        <h2 id="beadDefectTitle">비드별 결함 통계</h2>
        <span>
          <time dateTime={start}>{start}</time> —{' '}
          <time dateTime={end}>{end}</time>
        </span>
      </header>
      <div
        className="shift-picker process-picker"
        role="group"
        aria-label="공정"
      >
        {SIDES.map((s) => (
          <button
            key={s}
            type="button"
            aria-pressed={side === s}
            disabled={
              (scope !== 'all' && scope !== s) ||
              !processes.some((p) => p.code === s)
            }
            onClick={() => setChosenSide(s)}
          >
            {s}
          </button>
        ))}
      </div>
      <div className="bdh-readout" aria-live="polite" aria-atomic="true">
        <h3>
          {`${side} 공정`} <span>·</span> {`${bead}번 비드`}
        </h3>
        <span>
          판정 가능 <b>{(selected?.n ?? 0).toLocaleString()}</b>건
        </span>
      </div>
      {hasDecisions && selected ? (
        <>
          <div className="bdh-scroll">
            <table aria-label="비드 위치별 결함 검출 건수">
              <thead>
                <tr>
                  <th scope="col">비드</th>
                  {BEAD_DEFECT_CODES.map((code) => (
                    <th key={code} scope="col">
                      {DEFECT_THRESHOLD_NAMES[code]}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((row, index) => {
                  const n = index + 1
                  return (
                    <tr
                      key={n}
                      className={n === bead ? 'bdh-selected' : undefined}
                      onClick={() => setBead(n)}
                    >
                      <th scope="row">
                        <button
                          type="button"
                          className="bdh-pick"
                          aria-label={`${n}번 비드 선택`}
                          aria-pressed={bead === n}
                        >
                          {`${n}번`}
                        </button>
                      </th>
                      {BEAD_DEFECT_CODES.map((code, type) => (
                        <td
                          key={code}
                          style={
                            {
                              '--bdh-heat': row.counts[type] / peak,
                            } as CSSProperties
                          }
                        >
                          {row.n ? row.counts[type].toLocaleString() : '—'}
                        </td>
                      ))}
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
          <div className="bdh-detail" aria-live="polite" aria-atomic="true">
            <strong>{`${bead}번 비드 검출률`}</strong>
            {BEAD_DEFECT_CODES.map((code, i) => (
              <span key={code}>
                {DEFECT_THRESHOLD_NAMES[code]}{' '}
                <b>
                  {selected.n
                    ? `${((100 * selected.counts[i]) / selected.n).toFixed(1)}%`
                    : '—'}
                </b>
              </span>
            ))}
          </div>
          <p className="bdh-note">진한 칸일수록 검출 건수가 많습니다.</p>
        </>
      ) : (
        <p role="status">
          선택한 기간과 공정에 판정 가능한 비드 기록이 없습니다.
        </p>
      )}
      <footer>
        검출률은 해당 비드의 정상·결함 판정 건수 대비 비율입니다. 한 비드에서
        여러 결함이 검출되면 종류별로 한 번씩 셉니다.
      </footer>
    </section>
  )
}
