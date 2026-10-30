// 촬영·시연용 단건 도착 샘플 — 사진 5장 모두 기대대로 판정되는 샘플만.
// 최종 HTML 브리지(final-html/api-bridge.ts)와 React 상단 바(components/DemoControls.tsx)가 같은 목록을 쓴다.
// 두 체인을 둔다: 현장 데이터(field/ 접두사, 10-30 광수 — 시연 가중치로 val 200장을 돌려 기대대로 나오는 ID)와
// Intel 데이터(v80 어댑터와 같다). 어느 쪽인지는 GET /api/samples 첫 항목 ID 가 field/ 로 시작하는지로 고른다.
export const DEMO_OK_FIELD = [
  'field/gx5_0301',
  'field/gx5_0036',
  'field/gx5_0243',
  'field/dh5_0143',
]
// 기공 2 · 오버랩 3. 크랙·용락·작업 누락·편용접은 val 안에 0.80 을 넘는 정답 사진이 없어 뺐다(광수 10-30).
// 판정 규칙이 argmax 나 2단으로 바뀌면 크랙 field/gx5_0422 를 더할 수 있다 [확인 필요]
export const DEMO_NG_FIELD = [
  'field/dh5_0068',
  'field/dh5_0089',
  'field/dh5_0044',
  'field/dh5_0070',
  'field/dh5_0018',
]
export const DEMO_OK_INTEL = [
  '13_good_weld_butt/12-31-22-0018-00',
  '13_good_weld_butt/12-31-22-0019-00',
  '1_good_weld_1_02-09-23_Fe410/04-01-23-0001-00',
  '1_good_weld_1_02-09-23_Fe410/04-01-23-0002-00',
]
export const DEMO_NG_INTEL = [
  '7_spatter/12-31-22-0001-09',
  'porosity_weld_10_10-30-22_plane_plate/10-30-22-0161-03',
  '13_undercut_1_03-20-23_BSK46/04-03-23-0001-05',
  '14_overlap_2_03-22-23_Fe410/04-01-23-0001-06',
  '14_burn_through/12-31-22-0003-02',
  '10_crater_cracks_7_03-20-23_Fe410/04-03-23-0010-11',
  'lack_of_fusion_10_11-21-22_butt/11-21-22-0161-07',
  '7_spatter/12-31-22-0002-09',
  'porosity_weld_10_10-30-22_plane_plate/10-30-22-0162-03',
  '5_burn_through/12-31-22-0001-02',
]
/** 서버에 적재된 샘플 ID(첫 항목)로 어느 체인인지 고른다. 모르면(조회 실패) 현장 체인 */
export function demoLists(firstSampleId: string | null | undefined) {
  const intel = !!firstSampleId && !firstSampleId.startsWith('field/')
  return intel
    ? { ok: DEMO_OK_INTEL, ng: DEMO_NG_INTEL }
    : { ok: DEMO_OK_FIELD, ng: DEMO_NG_FIELD }
}
// 예전 이름 — api-bridge 가 쓴다 (Intel 체인 기준)
export const DEMO_OK = DEMO_OK_INTEL
export const DEMO_NG = DEMO_NG_INTEL
