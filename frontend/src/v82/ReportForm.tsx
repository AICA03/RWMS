import { Link } from 'react-router'
import { count, type Row } from './data'
import {
  reportTemplates,
  type ReportTemplate,
  type ReportFields,
} from './reportTemplates'

function ActionRecords({ rows }: { rows: Row[] }) {
  const actions = rows
    .filter((r) => r.memo)
    .sort((a, b) => (b.date + b.time).localeCompare(a.date + a.time))
  return (
    <section className="s3-recorded-actions">
      <div className="s3-section-title">
        <h3>기존 조치 기록</h3>
        <span>{actions.length}건</span>
      </div>
      <p className="s3-footnote">
        작업자가 남긴 기록입니다. 실제 조치 완료와 재검사 결과는 별도로
        확인합니다.
      </p>
      {actions.length ? (
        <div className="s3-action-list">
          {actions.map((r) => (
            <div className="s3-action-record" key={r.id}>
              <Link to={'/result?inspection_id=' + r.id}>
                {r.id} · {r.line} {r.proc}공정
              </Link>
              <small>
                {r.date} · {r.memo!.by || '작성자 미기재'}
              </small>
              <p>{r.memo!.text}</p>
            </div>
          ))}
        </div>
      ) : (
        <p className="s3-muted">선택 범위에 남겨진 조치 기록이 없습니다.</p>
      )}
    </section>
  )
}

export function QualityDetail({ rows }: { rows: Row[] }) {
  const groups = [
    ...new Set(rows.map((r) => r.line + ' ' + r.proc + '공정')),
  ].sort()
  return (
    <div className="s3-quality-detail">
      <div className="s3-section-title">
        <h3>공정별 품질 현황</h3>
        <span>검사 기록 기준</span>
      </div>
      <div className="s3-template-table-wrap">
        <table className="s3-template-table">
          <thead>
            <tr>
              <th>라인·공정</th>
              <th>전체</th>
              <th>정상</th>
              <th>결함</th>
              <th>보류</th>
              <th>불량률</th>
              <th>조치 기록 없는 결함</th>
            </tr>
          </thead>
          <tbody>
            {groups.map((name) => {
              const group = rows.filter(
                  (r) => r.line + ' ' + r.proc + '공정' === name,
                ),
                c = count(group)
              return (
                <tr key={name}>
                  <th>{name}</th>
                  <td>{c.total}</td>
                  <td className="ok">{c.ok}</td>
                  <td className="ng">{c.ng}</td>
                  <td className="hold">{c.hold}</td>
                  <td>{((c.ng / Math.max(1, c.total)) * 100).toFixed(2)}%</td>
                  <td>
                    {group.filter((r) => r.st === 'ng' && !r.memo).length}건
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
      <p className="s3-footnote">
        불량률 = 결함 판정 ÷ 전체 검사 × 100. 판단 보류는 결함 건수에 포함하지
        않습니다.
      </p>
      <ActionRecords rows={rows.filter((r) => r.st !== 'ok')} />
    </div>
  )
}

const hints: Record<string, string> = {
  standard: '적용한 검사 규격·기준 번호와 판정 근거를 입력하세요.',
  team: '원인 조사 및 시정조치를 맡을 팀·담당자를 입력하세요.',
  cause:
    '확인한 원인과 근거를 작성하세요. 모델의 결함 확률만으로 원인을 확정하지 않습니다.',
  correction:
    '작업자가 남긴 조치 기록을 검토하고 실제 시행 내용·시행일을 보완하세요.',
  disposition:
    '재작업·선별·폐기 등 확인된 최종 처리방안과 대상 작업을 작성하세요.',
  prevention:
    '반복을 막기 위한 조건 변경·점검 방법과 담당자·예정일을 작성하세요.',
  verification: '재검사 결과, 확인 일자·확인자 및 적합 여부를 작성하세요.',
  recipient: '통보받을 업체·부서와 담당자',
  product: '확인된 제품명·부품명·식별번호',
  sender: '발신팀과 작성 담당자',
  quantity: '실제 제품 수량과 단위 (예: 3개). 검사 건수와 구분합니다.',
  loss: '확인된 금액과 통화. 산정 전이면 미입력으로 둡니다.',
  request: '요청 조치, 대상과 회신에 포함할 내용을 작성하세요.',
  complaints: '고객 불만 목표와 실제 접수 건수·자료 출처',
  problem: '반복 결함·집중 발생 공정 등 확인한 문제를 작성하세요.',
  plan: '문제별 대응방안 / 담당자 / 예정일 / 비고',
  previous: '전기 문제점 / 대응방안 / 담당자 / 예정일 / 실제 완료일',
}

export function ReportForm({
  template,
  fields,
  onChange,
  readOnly,
  rows,
}: {
  template: ReportTemplate
  fields: ReportFields
  onChange: (key: string, value: string) => void
  readOnly: boolean
  rows: Row[]
}) {
  const meta = reportTemplates[template],
    c = count(rows),
    defects = rows.filter((r) => r.st === 'ng'),
    actual = c.total ? (c.ng / c.total) * 100 : 0
  const target = fields.target?.trim() ? Number(fields.target) : null
  if (template === 'quality') return null
  function field(key: string) {
    const f = meta.fields.find((f) => f.key === key)
    if (!f) return null
    return (
      <label className="s3-form-row" key={key}>
        <span>
          {f.label}
          <small>{fields[key]?.trim() ? '작성 내용' : '확인 필요'}</small>
        </span>
        <div>
          {f.type ? (
            <input
              aria-label={f.label}
              readOnly={readOnly}
              type={f.type}
              min={f.type === 'number' ? 0 : undefined}
              max={f.type === 'number' ? 100 : undefined}
              step={f.type === 'number' ? 'any' : undefined}
              value={fields[key] || ''}
              onChange={(e) => onChange(key, e.target.value)}
              placeholder="확인한 값 입력"
            />
          ) : (
            <textarea
              aria-label={f.label}
              readOnly={readOnly}
              rows={key === 'correction' ? 6 : 3}
              maxLength={key === 'correction' ? 12000 : 1500}
              value={fields[key] || ''}
              onChange={(e) => onChange(key, e.target.value)}
              placeholder={hints[key] || '확인된 내용을 입력하세요.'}
            />
          )}
        </div>
      </label>
    )
  }
  function section(title: string, keys: string[]) {
    return (
      <section className="s3-form-section">
        <h3>{title}</h3>
        <div className="s3-form-ruled">{keys.map(field)}</div>
      </section>
    )
  }
  return (
    <section className="s3-template-form">
      {template === 'performance' ? (
        <>
          <div className="s3-section-title">
            <h3>01 품질 목표·실적</h3>
            <span>선택 기간 집계</span>
          </div>
          <table className="s3-template-table">
            <thead>
              <tr>
                <th>지표</th>
                <th>목표</th>
                <th>실적</th>
                <th>목표 대비</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <th>공정 불량률</th>
                <td>{target === null ? '미입력' : target + '%'}</td>
                <td>{actual.toFixed(2)}%</td>
                <td>
                  {target === null
                    ? '목표 입력 필요'
                    : actual <= target
                      ? '목표 이내'
                      : `목표보다 ${(actual - target).toFixed(2)}%p 높음`}
                </td>
              </tr>
              <tr>
                <th>고객 품질 불만</th>
                <td colSpan={3}>
                  {fields.complaints || '연결된 데이터 없음 · 별도 확인 필요'}
                </td>
              </tr>
            </tbody>
          </table>
          <p className="s3-footnote">
            검사 {c.total}건 중 결함 {c.ng}건. 판단 보류 {c.hold}건은 불량률의
            분자에서 제외합니다.
          </p>
          <div className="s3-form-ruled">
            {field('target')}
            {field('complaints')}
          </div>
          {section('02 당기 문제점 및 대응 계획', ['problem', 'plan'])}
          <ActionRecords rows={defects} />
          {section('03 전기 대응 실적', ['previous'])}
        </>
      ) : (
        <>
          {template === 'notice' &&
            section('01 수신·발신 및 제품 정보', [
              'recipient',
              'sender',
              'product',
            ])}
          <div className="s3-section-title">
            <h3>
              {template === 'notice'
                ? '02 불량 발생 내용'
                : '01 부적합 대상·사유'}
            </h3>
            <span>결함 {defects.length}건 · 보류 제외</span>
          </div>
          <p className="s3-form-intro">
            전체 검사 {c.total}건 중 결함 판정 {c.ng}건 ({actual.toFixed(2)}%).
            판단 보류 {c.hold}건은 부적합 대상에 합산하지 않았습니다.
          </p>
          <div className="s3-template-table-wrap s3-case-table">
            <table className="s3-template-table">
              <thead>
                <tr>
                  <th>작업·발생일</th>
                  <th>발생 공정</th>
                  <th>표시 기준 초과 결함</th>
                  <th>기록된 현상·조치 내용</th>
                </tr>
              </thead>
              <tbody>
                {defects.map((r) => (
                  <tr key={r.id}>
                    <td>
                      <Link to={'/result?inspection_id=' + r.id}>{r.id}</Link>
                      <small>{r.date}</small>
                    </td>
                    <td>
                      {r.line} {r.proc}공정
                    </td>
                    <td>
                      {Object.entries(r.p)
                        .filter(([, p]) => p >= 80)
                        .map(([name]) => name)
                        .join(', ') || '원본 확인'}
                    </td>
                    <td>{r.memo?.text || '조치 기록 없음 · 확인 필요'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="s3-footnote">
            전체 대상 {defects.length}건 · 표시 기준 80% 이상 (한 검사에 복수
            결함 가능). 작업 번호를 누르면 원본을 확인할 수 있습니다.
          </p>
          {template === 'notice' ? (
            <>
              {section('03 수량·손실금액', ['quantity', 'loss'])}
              {section('04 요구사항 및 회신', ['request', 'deadline'])}
            </>
          ) : (
            <>
              {section('02 적용 기준 및 책임', ['standard', 'team'])}
              {section('03 원인 분석', ['cause'])}
              {section('04 시정조치 및 최종 처리', [
                'correction',
                'disposition',
              ])}
              {section('05 재발방지 및 확인 결과', [
                'prevention',
                'verification',
              ])}
            </>
          )}
        </>
      )}
      <p className="s3-footnote">
        {template === 'notice'
          ? '검사 건수는 실제 불량 제품 수량과 다를 수 있습니다. 문서 작성으로 실제 통보·청구를 실행하지 않습니다.'
          : '문서 확정은 품질 승인이나 실제 시정 완료를 자동으로 의미하지 않습니다.'}
      </p>
    </section>
  )
}
