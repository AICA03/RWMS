// 촬영·시연용 단건 도착 샘플 — 비드 5장 모두 기대대로 판정되는 세트(부품)만.
// 최종 HTML 브리지(final-html/api-bridge.ts)와 React 상단 바(components/DemoControls.tsx)가 같은 목록을 쓴다.
// 현장 데이터만 쓴다(Intel 안 씀, 10-30 결정). ID 는 weld_sample.sample_id = field/<part_no> —
// 광수 10-30 저녁, 현행 0.80 규칙으로 val 200장(부품 40개)을 실측해 고른 것. 규칙이 바뀌면 다시 받는다 [확인 필요]
export const DEMO_OK = [
  'field/iphone5-41a',
  'field/iphone5-46',
  'field/galaxy5-47',
  'field/galaxy5-81',
]
// 오버랩은 판정에서 빼기로 해(10-30 팀 결정) 광수가 고른 오버랩 세트(iphone5-3a·16)는 정상이 된다.
// 남는 결함 세트는 기공이 섞인 iphone5-11 뿐. 용락·크레이터 균열·작업 누락은 val 안에 0.80 을 넘는 세트가 없다 [확인 필요]
export const DEMO_NG = ['field/iphone5-11']
