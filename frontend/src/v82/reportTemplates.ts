import { count, escapeHtml, type Row } from './data'

export type ReportTemplate =
  'quality' | 'nonconformance' | 'notice' | 'performance'
export type ReportFields = Record<string, string>
export const reportTemplates: Record<
  ReportTemplate,
  {
    title: string
    purpose: string
    source: string
    sections: string[]
    fields: { key: string; label: string; type?: string }[]
  }
> = {
  quality: {
    title: '품질 현황 보고서',
    purpose: '선택 기간의 검사·정상·결함·보류 현황과 품질 추세를 검토합니다.',
    source: '프로젝트 기간별 품질 보고서 요구사항',
    sections: [
      '품질 현황',
      '일별 판정 추이',
      '주요 결함 빈도',
      '주요 변화와 검토 의견',
    ],
    fields: [],
  },
  nonconformance: {
    title: '불량·부적합 보고서',
    purpose:
      '발생한 불량의 원인과 시정조치, 재발방지 및 확인 결과를 기록합니다.',
    source: '부적합보고서.pdf · Non-Conformance-Report-Template.docx',
    sections: [
      '부적합 대상·사유',
      '원인 분석',
      '시정조치·처리방안',
      '재발방지 대책',
      '조치 확인 결과',
    ],
    fields: [
      { key: 'standard', label: '적용 규격·판정 근거' },
      { key: 'team', label: '시정 책임팀·담당자' },
      { key: 'cause', label: '원인 분석' },
      { key: 'correction', label: '시정조치·처리방안' },
      { key: 'disposition', label: '최종 처리방안' },
      { key: 'prevention', label: '재발방지 대책' },
      { key: 'verification', label: '조치 확인 결과·확인자' },
    ],
  },
  notice: {
    title: '부적합 통보서',
    purpose:
      '불량 발생 사실과 대상·수량을 정리하고 관련 담당자에게 요구사항을 전달합니다.',
    source: '부적합통보서.xlsx',
    sections: [
      '수신·발신 정보',
      '발생 일자·장소',
      '불량 내용·대상 목록',
      '수량·손실금액',
      '요구사항·회신 기한',
    ],
    fields: [
      { key: 'recipient', label: '수신 업체·담당자' },
      { key: 'product', label: '제품명·부품명' },
      { key: 'sender', label: '발신팀·담당자' },
      { key: 'quantity', label: '실제 불량 수량·단위' },
      { key: 'loss', label: '확인된 손실금액·통화' },
      { key: 'request', label: '요구사항' },
      { key: 'deadline', label: '요청 회신 기한', type: 'date' },
    ],
  },
  performance: {
    title: '품질 목표 대비 실적 보고서',
    purpose:
      '선택 기간의 품질 목표와 실제 불량률을 비교하고 문제점·대응 계획을 검토합니다.',
    source: '월간_품질_목표vs실적보고.xlsx',
    sections: [
      '공정 불량률 목표·실적',
      '고객 품질 불만',
      '당기 문제점·대응 계획',
      '전기 대응 실적',
    ],
    fields: [
      { key: 'target', label: '공정 불량률 목표 (%)', type: 'number' },
      { key: 'complaints', label: '고객 품질 불만 목표·실적' },
      { key: 'problem', label: '당기 문제점' },
      { key: 'plan', label: '대응 계획·담당자·예정일' },
      { key: 'previous', label: '전기 대응 실적·완료일' },
    ],
  },
}
export function reportInitialFields(
  template: ReportTemplate,
  rows: Row[],
): ReportFields {
  const ng = rows.filter((r) => r.st === 'ng')
  const actions = ng
    .filter((r) => r.memo)
    .map(
      (r) => `${r.id} · ${r.date} · ${r.line} ${r.proc}공정\n${r.memo!.text}`,
    )
    .join('\n\n')
  if (template === 'nonconformance')
    return {
      correction: actions
        ? '기존 작업자 기록에서 가져온 내용 · 실제 조치 및 완료 여부 검토 필요\n\n' +
          actions
        : '',
    }
  if (template === 'performance')
    return {
      problem: `결함 판정 ${ng.length}건. 조치 기록 ${ng.filter((r) => r.memo).length}건, 조치 기록 미입력 ${ng.filter((r) => !r.memo).length}건.\n반복 결함과 공정별 발생 현황을 확인하여 대응 우선순위를 작성합니다.`,
    }
  return {}
}
export function reportBody(
  template: ReportTemplate,
  rows: Row[],
  purpose: string,
) {
  const c = count(rows),
    ng = rows.filter((r) => r.st === 'ng')
  const dates = [...new Set(rows.map((r) => r.date))].sort()
  const groups = [...new Set(rows.map((r) => r.line + ' ' + r.proc + '공정'))]
    .sort()
    .map((name) => {
      const group = rows.filter((r) => r.line + ' ' + r.proc + '공정' === name),
        n = count(group)
      return `${name}: 검사 ${n.total}건 / 결함 ${n.ng}건 / 보류 ${n.hold}건 / 불량률 ${((n.ng / Math.max(1, n.total)) * 100).toFixed(2)}%`
    })
  const names = [...new Set(ng.flatMap((r) => Object.keys(r.p)))]
    .map((name) => ({ name, n: ng.filter((r) => r.p[name] >= 80).length }))
    .filter((x) => x.n)
    .sort((a, b) => b.n - a.n)
  const daily = dates
    .map((date) => ({ date, ng: ng.filter((r) => r.date === date).length }))
    .sort((a, b) => b.ng - a.ng)
  const actions = ng.filter((r) => r.memo)
  const focus =
    template === 'notice'
      ? '전달 사항: 아래 검사 기록을 근거로 대상 제품, 실제 불량 수량, 요청 조치와 회신 기한을 확인해 작성합니다.'
      : template === 'nonconformance'
        ? '검토 사항: 기존 조치 기록은 작업자의 기록입니다. 원인 분석, 최종 처리와 재검사 결과를 확인한 뒤 시정조치 내용을 확정합니다.'
        : template === 'performance'
          ? '목표 검토: 공정 불량률 목표를 입력하면 실적과 비교합니다. 고객 품질 불만과 전기 대응 실적은 별도 확인이 필요합니다.'
          : '품질 검토: 아래 공정별 현황과 조치 기록을 확인하고, 우선 점검할 공정 및 후속 조치 의견을 추가합니다.'
  return `작성 목적: ${purpose}\n\n1. 검사 현황\n${dates[0] || '—'} ~ ${dates.at(-1) || '—'} 기록 기준. 검사 ${c.total}건 중 정상 ${c.ok}건, 결함 ${c.ng}건, 판단 보류 ${c.hold}건입니다. 불량률은 ${((c.ng / Math.max(1, c.total)) * 100).toFixed(2)}%이며 보류는 결함 건수에서 제외합니다.\n\n2. 발생 현황\n${names.length ? names.map((x) => x.name + ' ' + x.n + '건').join(' / ') + ' (결함 판정 중 표시 기준 80% 이상, 중복 포함)' : '결함 판정 중 표시 기준을 초과한 항목이 없습니다.'}\n${
    daily[0]?.ng
      ? `결함 판정이 가장 많은 날: ${daily
          .filter((d) => d.ng === daily[0].ng)
          .map((d) => d.date)
          .join(', ')} · 각각 ${daily[0].ng}건`
      : '기간 내 결함 판정이 없습니다.'
  }\n${groups.join('\n')}\n\n3. 조치 기록 확인\n결함 ${ng.length}건 중 조치 기록 ${actions.length}건, 미입력 ${ng.length - actions.length}건입니다. 기록 존재 여부만으로 조치 완료를 판단하지 않습니다.\n${
    actions
      .slice(0, 3)
      .map((r) => `${r.id} · ${r.line} ${r.proc}공정: ${r.memo!.text}`)
      .join('\n') || '기존 조치 기록이 없습니다.'
  }\n\n4. 검토 의견\n${focus}\n판단 보류 ${c.hold}건의 최종 판정, 조치 후 재검사 결과 및 성공률은 확인이 필요합니다.`
}
export function templateDownload(
  template: ReportTemplate,
  fields: ReportFields,
  rows: Row[],
  purpose: string,
) {
  const meta = reportTemplates[template],
    defects = rows.filter((r) => r.st === 'ng')
  const c = count(rows),
    actual = c.total ? (c.ng / c.total) * 100 : 0,
    target = fields.target?.trim() ? Number(fields.target) : null
  return `${template === 'performance' ? `<section><h2>목표·실적 비교</h2><p>공정 불량률 목표: ${target === null ? '미입력' : escapeHtml(target) + '%'} / 실적: ${actual.toFixed(2)}% / ${target === null ? '목표 입력 필요' : actual <= target ? '목표 이내' : `목표보다 ${(actual - target).toFixed(2)}%p 높음`}</p></section>` : ''}<p>작성 목적: ${escapeHtml(purpose || meta.purpose)}</p><section><h2>${escapeHtml(meta.title)} 양식</h2><dl>${meta.fields.map((f) => `<dt><strong>${escapeHtml(f.label)}</strong></dt><dd style="white-space:pre-wrap">${escapeHtml(fields[f.key] || '[확인 필요] 미입력')}</dd>`).join('')}</dl>${template === 'nonconformance' || template === 'notice' ? `<h3>전체 부적합 대상 ${defects.length}건</h3><table border="1" cellspacing="0" cellpadding="6"><tr><th>작업</th><th>발생일</th><th>공정</th><th>조치 기록</th></tr>${defects.map((r) => `<tr><td>${escapeHtml(r.id)}</td><td>${escapeHtml(r.date)}</td><td>${escapeHtml(r.line + ' ' + r.proc + '공정')}</td><td>${escapeHtml(r.memo?.text || '기록 없음')}</td></tr>`).join('')}</table>` : ''}</section>`
}
