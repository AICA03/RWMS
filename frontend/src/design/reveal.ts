// 스크롤 등장 감시 (2026-11-09) — 차트가 화면에 들어오면 한 번 `is-in` 클래스를 붙인다.
// 실제 그리기 효과는 result.css 의 "스크롤 그리기" 절(CSS transition)에 있다. 반복 없음.
// 롤백: App.tsx 의 import 한 줄 + 이 파일 삭제 (+ result.css 해당 절).
const TARGETS = [
  '.rs-card-body', // 분석 결과 확률 막대
  '.result-series', // 날짜별 탐지 건수(면 그래프)
  '#adminDefects', // 결함 유형(막대사탕)
  '.summary-chart', // 요약 타일 스파크라인
  // 관리자 통계의 나머지 SVG(비드 품질 등)는 상자를 감시한다 — SVG 자체를 clip 으로 가리면 IO 가 「안 보임」으로 보고 영영 안 켜진다 (11-09)
  '#adminPane .admin-section:has(svg:not(.admin-pie))',
].join(',')

if (
  typeof window !== 'undefined' &&
  'IntersectionObserver' in window &&
  'MutationObserver' in window
) {
  const io = new IntersectionObserver(
    (entries) => {
      for (const e of entries)
        if (e.isIntersecting) {
          e.target.classList.add('is-in')
          io.unobserve(e.target)
        }
    },
    { threshold: 0.1 },
  )
  const seen = new WeakSet<Element>()
  const scan = () => {
    document.querySelectorAll(TARGETS).forEach((el) => {
      if (seen.has(el)) return
      seen.add(el)
      el.classList.add('reveal')
      io.observe(el)
    })
  }
  scan()
  new MutationObserver(scan).observe(document.body, {
    childList: true,
    subtree: true,
  })
}
export {}
