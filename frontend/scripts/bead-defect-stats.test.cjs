const assert = require('node:assert/strict')
const { readFileSync } = require('node:fs')
const path = require('node:path')
const test = require('node:test')
const ts = require('typescript')

const code = readFileSync(
  path.join(__dirname, '../src/pages/beadDefectStats.ts'),
  'utf8',
)
const { outputText } = ts.transpileModule(code, {
  compilerOptions: {
    module: ts.ModuleKind.CommonJS,
    target: ts.ScriptTarget.ES2023,
  },
})
const stats = {}
new Function('exports', outputText)(stats)
const { summarizeBeadDefects } = stats
const defect = (defect_code, is_over_threshold) => ({
  defect_code,
  is_over_threshold,
})
const bead = (bead_no, status, defects = []) => ({ bead_no, status, defects })

test('선택 공정의 비드별 정상·결함을 분모로 삼고 복합 결함은 유형마다 한 번씩 센다', () => {
  const hits = [
    defect('C08', true),
    defect('C09', true),
    defect('C09', true),
    defect('C01', false),
  ]
  const inspections = [
    {
      process_id: 1,
      status: 'DEFECT',
      defects: hits,
      beads: [bead(4, 'DEFECT', hits), bead(3, 'NORMAL')],
    },
    { process_id: 1, beads: [bead(4, 'NORMAL'), bead(3, 'HOLD', hits)] },
    {
      process_id: 1,
      beads: [
        bead(5, 'DEFECT', [
          defect('C01', true),
          defect('C05', true),
          defect('C11', true),
        ]),
      ],
    },
    { process_id: 2, beads: [bead(4, 'DEFECT', hits)] },
  ]
  assert.deepEqual(summarizeBeadDefects(inspections, 1), [
    { n: 0, counts: [0, 0, 0, 0] },
    { n: 0, counts: [0, 0, 0, 0] },
    { n: 1, counts: [0, 0, 0, 0] },
    { n: 2, counts: [0, 1, 1, 0] },
    { n: 1, counts: [1, 0, 0, 1] },
  ])
})

test('단일 사진은 저장된 순번만 사용하고 누락·보류·범위 밖 비드는 제외한다', () => {
  const single = {
    process_id: 2,
    status: 'DEFECT',
    defects: [defect('C01', true)],
    beads: [],
  }
  const rows = [
    { ...single, image_no: 1 },
    { ...single, image_no: 4, image_missing: true },
    { ...single, image_no: 0, status: 'HOLD' },
    { ...single, image_no: null },
    single,
    { ...single, beads: undefined, image_urls: ['/photo'] },
    { ...single, image_no: -1 },
    { ...single, image_no: 5 },
    {
      ...single,
      beads: [
        bead(1.5, 'DEFECT', single.defects),
        bead(4, 'UNKNOWN', single.defects),
      ],
    },
  ]
  const result = summarizeBeadDefects(rows, 2)
  assert.deepEqual(
    result.map((b) => b.n),
    [0, 1, 0, 0, 0],
  )
  assert.deepEqual(result[1].counts, [1, 0, 0, 0])
})
