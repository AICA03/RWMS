// 촬영·시연용 단건 도착 샘플 — 비드 5장 모두 기대대로 판정되는 세트(부품)만.
// 최종 HTML 브리지(final-html/api-bridge.ts)와 React 상단 바(components/DemoControls.tsx)가 같은 목록을 쓴다.
// 현장 데이터만 쓴다(Intel 안 씀, 10-30 결정). ID 는 weld_sample.sample_id = field/<part_no>(v5, 27일 촬영 부품 40개).
// 10-30 밤 소민 PC 에서 시연 가중치(field_cls_demo_1030)로 40세트 전부를 실측해 고른 것 — 현행 0.80 규칙 + 오버랩(C04) 판정 제외.
// 임계값이 바뀌면 다시 돌려 고른다 [확인 필요]
// 정상: 비드 5장 전부 NORMAL, 표시 5종 확률이 모두 기준에서 넉넉히 떨어진 부품만
export const DEMO_OK = [
  'field/iphone5-41a',
  'field/iphone5-46',
  'field/galaxy5-47',
  'field/iphone5-16',
]
// 결함: 기공(C01) 99% · 기공 92/94%+크레이터 균열 84% · 크레이터 균열 94% · 기공 96/95%
export const DEMO_NG = [
  'field/iphone5-11',
  'field/galaxy5-58',
  'field/iphone5-70',
  'field/galaxy5-48',
]
