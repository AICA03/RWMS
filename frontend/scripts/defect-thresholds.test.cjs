const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const test = require('node:test')
const ts = require('typescript')

function load(name, modules = {}) {
  const source = fs.readFileSync(
    path.join(__dirname, '../src', name + '.ts'),
    'utf8',
  )
  const { outputText } = ts.transpileModule(source, {
    compilerOptions: {
      module: ts.ModuleKind.CommonJS,
      target: ts.ScriptTarget.ES2023,
    },
  })
  const exports = {}
  new Function('require', 'exports', outputText)((key) => modules[key], exports)
  return exports
}

const values = load('api/defectThresholdValues')
const initial = values.DEFAULT_DEFECT_THRESHOLDS
const { toRecord } = load('pages/result-model', {
  '../api/defectThresholdValues': values,
  './side': load('pages/side'),
})
const look = { processes: {}, users: {}, tasks: {}, calls: {} }
const defect = (defect_code, probability, is_over_threshold = false) => ({
  defect_code,
  name: defect_code,
  probability,
  is_over_threshold,
})
const inspection = (defects) => ({
  inspection_id: 11,
  process_id: 2,
  sample_id: 'test',
  inspected_at: '2026-11-26T01:00:00Z',
  status: 'NORMAL',
  threshold: 0.8,
  defects,
  image_urls: [],
})

function mountTest(t, apiRequest) {
  const oldWindow = global.window
  global.window = new EventTarget()
  const cleanup = []
  t.after(() => {
    cleanup.forEach((stop) => stop())
    global.window = oldWindow
  })
  let snapshot
  class ApiError extends Error {
    constructor(status, message) {
      super(message)
      this.status = status
    }
  }
  const api = load('api/defectThresholds', {
    './defectThresholdValues': values,
    './client': {
      ApiError,
      apiRequest: (path, options) => apiRequest(path, options, ApiError),
    },
    react: {
      useCallback: (fn) => fn,
      useSyncExternalStore(listen, read) {
        cleanup.push(listen(() => {}))
        snapshot = read
        return read()
      },
    },
  })
  return {
    ...api,
    mount(userId) {
      const { reload } = api.useDefectThresholds(userId)
      return { reload, read: snapshot }
    },
  }
}

test('원점수는 기준과 같으면 이상이며, 0%도 저장 가능한 기준이다', () => {
  assert.equal(values.meetsDefectThreshold(0.1399, initial.C08), false)
  assert.equal(values.meetsDefectThreshold(0.14, initial.C08), true)
  assert.equal(values.meetsDefectThreshold(0, 0), true)
  assert.equal(values.isDefectThresholdCode('C99'), false)
})

test('비드와 세트 모두 기준 충족 그룹을 먼저 두고 표시값이 같아도 원점수로 정렬한다', () => {
  const input = inspection([
    defect('C05', 0.29998),
    defect('C08', 0.14),
    defect('C01', 0.29999),
    defect('C09', 0.19001),
  ])
  const r = toRecord(input, look, initial)
  const expected = [
    ['크레이터 균열', 19, 19, true],
    ['용락', 14, 14, true],
    ['기공', 30, 30, false],
    ['과볼록', 30, 30, false],
  ]
  assert.deepEqual(r.probs, expected)
  assert.deepEqual(r.beads[0].probs, expected)
  assert.equal(r.over, 2)
})

test('서버 기록 모드는 저장된 결함 플래그를 따르고 표시 기준을 바꿔도 AI와 작업자 판정은 보존한다', () => {
  const input = inspection([
    defect('C01', 0.81),
    defect('C08', 0.79, true),
    defect('C11', 0.95, true),
    defect('C04', 1, true),
    defect('C10', 1, true),
  ])
  input.actions = [
    {
      content: '[판정:결함] 다시 용접',
      result_status: 'DEFECT',
      performed_by: 3,
      performed_at: input.inspected_at,
    },
  ]
  const recorded = toRecord(input, look)
  assert.deepEqual(
    recorded.probs.filter((row) => row[3]).map((row) => row[0]),
    ['편용접', '용락'],
  )
  const display = toRecord(input, look, initial)
  assert.equal(display.over, 3)
  assert.equal(display.model, 'ok')
  assert.equal(display.st, 'ng')
  assert.deepEqual(display.memo, recorded.memo)
  assert.equal(display.memo.text, '다시 용접')
})

test('0 기준에서는 실제 0점만 기준을 충족하고 점수가 없는 비드의 결함은 검출하지 않는다', () => {
  const input = inspection([])
  input.beads = [
    {
      bead_no: 2,
      status: 'HOLD',
      image_url: null,
      image_score: null,
      defects: [defect('C01', 0)],
    },
  ]
  const { beads, over } = toRecord(input, look, {
    C01: 0,
    C05: 0,
    C08: 0,
    C09: 0,
  })
  assert.equal(over, 0)
  assert.equal(beads[0].over, 1)
  assert.deepEqual(beads[0].probs[0], ['기공', 0, 0, true])
  assert.equal(beads[0].model, 'hold')
})

test('판정 당시 결함별 기준과 서버 플래그는 반올림된 점수와 변경된 설정값보다 우선한다', () => {
  const input = inspection([
    { ...defect('C08', 0.14, false), threshold: 0.14 },
    { ...defect('C09', 0, true), threshold: 0 },
    { ...defect('C01', 0.3, false), threshold: 1.01 },
  ])
  const r = toRecord(input, look, { ...initial, C08: 0.13 })
  assert.deepEqual(
    r.probs.find(([name]) => name === '용락'),
    ['용락', 14, 14, false],
  )
  assert.deepEqual(
    r.probs.find(([name]) => name === '크레이터 균열'),
    ['크레이터 균열', 0, 0, true],
  )
  assert.deepEqual(
    r.probs.find(([name]) => name === '기공'),
    ['기공', 30, 30, true],
  )
})

const directory = (rh = initial, lh = initial) => ({
  processes: [
    { process_id: 1, thresholds: rh },
    { process_id: 2, thresholds: lh },
  ],
})

test('로그인 계정별 공정 설정을 구분하고 일괄 변경 시 편집한 결함만 보낸다', async (t) => {
  const calls = []
  const lh = { ...initial, C09: 0.41 }
  let remote = directory(initial, lh)
  const api = mountTest(t, async (path, options) => {
    calls.push({ path, ...options })
    if (options.method === 'PATCH')
      remote = directory({ ...initial, C08: 0 }, { ...lh, C08: 0 })
    return remote
  })
  assert.equal(api.mount(null).read().status, 'idle')
  assert.equal(calls.length, 0)
  const one = api.mount(7)
  const two = api.mount(7)
  await one.reload()
  assert.equal(calls.length, 1)
  assert.equal(calls[0].path, '/api/settings/defect-thresholds/processes')
  assert.deepEqual(one.read().thresholds[2], lh)
  const patch = { C08: 0 }
  const saving = api.saveDefectThresholds(7, [1, 2], patch)
  patch.C08 = 1
  await saving
  assert.equal(calls[1].method, 'PATCH')
  assert.equal(calls[1].path, calls[0].path)
  assert.deepEqual(JSON.parse(calls[1].body), {
    process_ids: [1, 2],
    thresholds: { C08: 0 },
  })
  assert.equal(one.read().thresholds[1].C09, initial.C09)
  assert.equal(two.read().thresholds[2].C09, lh.C09)
  assert.equal(two.read().thresholds[2].C08, 0)
  remote = { processes: [{ process_id: 2, thresholds: lh }] }
  const other = api.mount(8)
  await other.reload()
  assert.equal(other.read().thresholds[1], undefined)
  assert.equal(other.read().thresholds[2].C08, lh.C08)
})

test('공정 응답 확인 전에 쓰지 않고 오류·구버전 응답에서 전체 공정 저장으로 우회하지 않는다', async (t) => {
  let reply = directory()
  let failed = false
  const writes = []
  const api = mountTest(t, async (path, options, ApiError) => {
    if (options.method === 'PATCH') writes.push(path)
    if (failed) throw new ApiError(404, 'not found')
    return reply
  })
  const user = api.mount(9)
  await assert.rejects(api.saveDefectThresholds(9, [1], { C08: 0.4 }), {
    status: 409,
  })
  await user.reload()
  const confirmed = user.read().thresholds
  for (const invalid of [
    {},
    { C99: 0.4 },
    { C08: -0.01 },
    { C08: 1.01 },
    { C08: NaN },
  ])
    await assert.rejects(api.saveDefectThresholds(9, [1], invalid), {
      status: 400,
    })
  await assert.rejects(api.saveDefectThresholds(9, [3], { C08: 0.2 }), {
    status: 409,
  })
  await assert.rejects(api.saveDefectThresholds(8, [1], { C08: 0.2 }), {
    status: 401,
  })
  reply = { thresholds: initial }
  await user.reload()
  assert.equal(user.read().thresholds, confirmed)
  await assert.rejects(api.saveDefectThresholds(9, [1], { C08: 0.2 }), {
    status: 409,
  })
  assert.deepEqual(writes, [])
  reply = directory()
  await user.reload()
  failed = true
  await assert.rejects(api.saveDefectThresholds(9, [1], { C08: 0.2 }), {
    status: 404,
  })
  assert.deepEqual(writes, ['/api/settings/defect-thresholds/processes'])
  assert.match(user.read().error, /아직 지원하지 않습니다/)
  assert.equal(user.read().thresholds, confirmed)
})

test('일괄 변경 결과에서 공정이 빠지거나 반영한 값이 다르면 저장 성공으로 표시하지 않는다', async (t) => {
  let response = directory()
  const api = mountTest(t, async () => response)
  const user = api.mount(9)
  for (const bad of [
    { processes: [{ process_id: 1, thresholds: { ...initial, C05: 1 } }] },
    {
      processes: [
        { process_id: 1, thresholds: initial },
        { process_id: 1, thresholds: initial },
      ],
    },
    directory({ ...initial, C05: 1 }, initial),
    directory({ ...initial, C05: 1 }, { ...initial, C05: NaN }),
  ]) {
    response = directory()
    await user.reload()
    const previous = user.read().thresholds
    response = bad
    await assert.rejects(api.saveDefectThresholds(9, [1, 2], { C05: 1 }), {
      status: 502,
    })
    assert.equal(user.read().thresholds, previous)
  }
})

test('저장 성공하거나 서버값이 달라진 공정만 판정 갱신을 알린다', async (t) => {
  let remote = directory()
  const api = mountTest(t, async () => remote)
  const affected = []
  global.window.addEventListener('wd:defect-thresholds-applied', (e) => {
    affected.push(e.detail)
  })
  const user = api.mount(7)
  await user.reload()
  await user.reload()
  assert.deepEqual(affected, [])
  remote = directory({ ...initial, C08: 0.2 })
  await api.saveDefectThresholds(7, [1], { C08: 0.2 })
  remote = directory({ ...initial, C08: 0.2 }, { ...initial, C01: 0.6 })
  await user.reload()
  await user.reload()
  assert.deepEqual(affected, [[1], [2]])
})

test('저장 도중 두 번째 변경을 막고 늦은 재조회가 적용된 값을 덮어쓰지 않는다', async (t) => {
  let previousRead, finishSave, readSignal
  let wait = false
  const api = mountTest(t, (_, options) => {
    if (options.method === 'PATCH')
      return new Promise((resolve) => {
        finishSave = resolve
      })
    if (!wait) return Promise.resolve(directory())
    readSignal = options.signal
    return new Promise((resolve) => {
      previousRead = resolve
    })
  })
  const user = api.mount(7)
  await user.reload()
  wait = true
  const reading = user.reload()
  const saving = api.saveDefectThresholds(7, [2], { C01: 0.38 })
  assert.equal(readSignal.aborted, true)
  await assert.rejects(api.saveDefectThresholds(7, [1], { C08: 0.77 }), {
    status: 409,
  })
  const saved = { ...initial, C01: 0.38 }
  finishSave(directory(initial, saved))
  await saving
  previousRead(directory())
  await reading
  assert.deepEqual(user.read().thresholds, { 1: initial, 2: saved })
  assert.equal(user.read().status, 'ready')
})
