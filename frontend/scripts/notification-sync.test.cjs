const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const test = require('node:test')
const ts = require('typescript')

function loadSource(relative, modules = {}) {
  const filename = path.resolve(__dirname, '..', relative)
  const source = fs.readFileSync(filename, 'utf8')
  const { outputText } = ts.transpileModule(source, {
    compilerOptions: {
      module: ts.ModuleKind.CommonJS,
      target: ts.ScriptTarget.ES2023,
      jsx: ts.JsxEmit.ReactJSX,
    },
  })
  const loaded = { exports: {} }
  const resolve = (name) => {
    if (name in modules) return modules[name]
    if (name.endsWith('.css')) return {}
    return require(name)
  }
  new Function('require', 'module', 'exports', outputText)(
    resolve,
    loaded,
    loaded.exports,
  )
  return loaded.exports
}

test('도착 팝업이 열린 뒤 같은 effect에서 결함음을 한 번 재생한다', () => {
  const events = []
  const effects = []
  let refIndex = 0
  const refs = []
  const element = {
    showPopover: () => events.push('open'),
    matches: () => false,
  }
  const { NoticeToast } = loadSource(
    'src/components/feedback/NoticeToast.tsx',
    {
      react: {
        useRef(value) {
          const index = refIndex++
          return (refs[index] ??= { current: index === 0 ? element : value })
        },
        useEffect: (effect) => effects.push(effect),
      },
      'react-dom': { createPortal: (node) => node },
      'react/jsx-runtime': { jsx: () => null, jsxs: () => null },
      '../../settings/alertSound': {
        playAlert: (kind) => events.push('sound:' + kind),
      },
    },
  )
  const previousDocument = global.document
  const previousWindow = global.window
  global.document = { body: {} }
  global.window = { setTimeout: () => 1, clearTimeout: () => {} }
  try {
    NoticeToast({
      notice: { id: 1, message: '새 판정 도착', tone: 'info', sound: 'alert' },
      onClose() {},
    })
    effects.forEach((effect) => effect())
    assert.deepEqual(events, ['open', 'sound:alert'])
    // React StrictMode가 effect를 다시 실행해도 같은 도착음은 중복되지 않는다.
    effects.forEach((effect) => effect())
    assert.equal(events.filter((event) => event.startsWith('sound:')).length, 1)
    effects.length = 0
    refIndex = 0
    NoticeToast({
      notice: { id: 2, message: '저장되었습니다', tone: 'success' },
      onClose() {},
    })
    effects.forEach((effect) => effect())
    assert.equal(events.filter((event) => event.startsWith('sound:')).length, 1)
  } finally {
    global.document = previousDocument
    global.window = previousWindow
  }
})

test('정상 도착은 TASK 없이도 정상음이 있는 한 도착으로 전달한다', () => {
  const { takeInspectionArrival } = loadSource('src/pages/inspectionArrival.ts')
  const seen = new Set([100])
  const normal = { inspection_id: 101, status: 'NORMAL' }
  const arrival = takeInspectionArrival([normal], seen, 1)
  assert.equal(arrival.sound, 'ok')
  assert.deepEqual(arrival.inspections, [normal])
})

test('데모 즉시 도착 뒤 지연 폴링이 같은 ID를 받아도 한 번만 알린다', () => {
  const { takeInspectionArrival } = loadSource('src/pages/inspectionArrival.ts')
  const seen = new Set([100])
  const defect = { inspection_id: 101, status: 'DEFECT' }
  assert.equal(takeInspectionArrival([defect], seen, 1).sound, 'alert')
  assert.equal(takeInspectionArrival([defect], seen, 2), null)
})

test('도착 순서가 뒤바뀌어도 누락 없이 새 판정만 최신순으로 알린다', () => {
  const { takeInspectionArrival } = loadSource('src/pages/inspectionArrival.ts')
  const seen = new Set([100])
  const latest = { inspection_id: 102, status: 'NORMAL' }
  takeInspectionArrival([latest], seen, 1)
  const older = { inspection_id: 101, status: 'HOLD' }
  const arrival = takeInspectionArrival([older, latest], seen, 2)
  assert.deepEqual(arrival.inspections, [older])
  assert.equal(arrival.sound, 'alert')
})

test('한 번에 정상과 결함이 도착하면 결함음 한 번으로 알린다', () => {
  const { takeInspectionArrival } = loadSource('src/pages/inspectionArrival.ts')
  const arrival = takeInspectionArrival(
    [
      { inspection_id: 101, status: 'DEFECT' },
      { inspection_id: 102, status: 'NORMAL' },
    ],
    new Set(),
    1,
  )
  assert.equal(arrival.sound, 'alert')
  assert.equal(arrival.representativeId, 101)
  assert.deepEqual(
    arrival.inspections.map((item) => item.inspection_id),
    [102, 101],
  )
})

test('과거 판정은 초기화된 ID 목록에서 다시 알리지 않는다', () => {
  const { takeInspectionArrival } = loadSource('src/pages/inspectionArrival.ts')
  assert.equal(
    takeInspectionArrival(
      [{ inspection_id: 100, status: 'DEFECT' }],
      new Set([100]),
      1,
    ),
    null,
  )
})

test('알림 설정 OFF이면 기존 합성음이 오디오 장치를 열지 않는다', () => {
  const { playAlert } = loadSource('src/settings/alertSound.ts', {
    './settings': { getSettings: () => ({ sound: false }) },
  })
  const previous = global.AudioContext
  let opened = 0
  global.AudioContext = class {
    constructor() {
      opened++
      throw new Error('설정 OFF에서는 생성하면 안 됩니다')
    }
  }
  try {
    playAlert('alert')
    playAlert('ok')
    assert.equal(opened, 0)
  } finally {
    global.AudioContext = previous
  }
})

function feedHarness(role = 'WORKER', announce = true) {
  const slots = []
  let index = 0
  let dirty = true
  let effects = []
  let result
  const equal = (left, right) =>
    left &&
    right &&
    left.length === right.length &&
    left.every((v, i) => Object.is(v, right[i]))
  const react = {
    useRef(value) {
      return (slots[index++] ??= { current: value })
    },
    useState(value) {
      const at = index++
      slots[at] ??= {
        value: typeof value === 'function' ? value() : value,
        set(update) {
          const next =
            typeof update === 'function' ? update(slots[at].value) : update
          if (!Object.is(next, slots[at].value)) {
            slots[at].value = next
            dirty = true
          }
        },
      }
      return [slots[at].value, slots[at].set]
    },
    useEffect(effect, deps) {
      const at = index++
      if (!equal(slots[at]?.deps, deps)) {
        const previous = slots[at]
        slots[at] = { deps, cleanup: previous?.cleanup }
        effects.push(() => {
          slots[at].cleanup?.()
          slots[at].cleanup = effect()
        })
      }
    },
    useMemo(factory, deps) {
      const at = index++
      if (!equal(slots[at]?.deps, deps)) slots[at] = { deps, value: factory() }
      return slots[at].value
    },
    useCallback(callback, deps) {
      return react.useMemo(() => callback, deps)
    },
  }
  const timers = new Map()
  const target = new EventTarget()
  const fakeWindow = {
    addEventListener: target.addEventListener.bind(target),
    removeEventListener: target.removeEventListener.bind(target),
    setInterval(fn, ms) {
      const id = Symbol()
      timers.set(id, { fn, ms })
      return id
    },
    clearInterval: (id) => timers.delete(id),
  }
  const previousWindow = global.window
  global.window = fakeWindow
  const sounds = []
  const state = {
    inspections: [
      { inspection_id: 99, status: 'DEFECT' },
      { inspection_id: 100, status: 'NORMAL' },
    ],
    calls: [],
    tasks: [{ inspection_id: 99, task_id: 1 }],
  }
  const afterId = (sinceId) =>
    state.inspections.filter((inspection) => inspection.inspection_id > sinceId)
  const api = {
    searchInspections: async ({ since_id, limit, offset = 0 }, signal) => {
      signal.throwIfAborted()
      const rows = afterId(since_id)
      return { rows: rows.slice(offset, offset + limit), total: rows.length }
    },
    listProcesses: async () => [],
    listUsers: async () => [],
    listTasks: async () => state.tasks,
    listCalls: async () => state.calls,
    listNewInspections: async (sinceId, signal) => {
      signal.throwIfAborted()
      return afterId(sinceId)
    },
    getInspections: async (ids, signal) => {
      signal?.throwIfAborted()
      return state.inspections.filter((row) => ids.includes(row.inspection_id))
    },
  }
  const { useTaskFeed } = loadSource('src/pages/taskFeed.ts', {
    react,
    './side': { sidesText: () => '' },
    '../api/inspections': api,
    './useInspectionThresholdRefresh': loadSource(
      'src/pages/useInspectionThresholdRefresh.ts',
      {
        react,
        '../api/inspections': api,
      },
    ),
    '../settings/alertSound': { playAlert: (kind) => sounds.push(kind) },
    './result-model': {
      callsByInspection: () => ({}),
      toRecord: (item) => ({
        id: item.inspection_id,
        memo: item.actions?.at(-1) ?? null,
        model: item.status === 'NORMAL' ? 'ok' : 'ng',
      }),
    },
    './inspectionArrival': loadSource('src/pages/inspectionArrival.ts'),
  })
  const user = {
    user_id: 1,
    login_id: 'test',
    name: 'test',
    role,
    process_ids: [],
  }
  function TestFeed() {
    return useTaskFeed(user, announce)
  }
  const render = () => {
    index = 0
    dirty = false
    effects = []
    result = TestFeed()
    effects.forEach((effect) => effect())
  }
  const flush = async () => {
    for (let n = 0; n < 12; n++) {
      await Promise.resolve()
      if (dirty) render()
    }
  }
  return {
    state,
    api,
    dispatch: (name, detail) =>
      target.dispatchEvent(new CustomEvent(name, { detail })),
    sounds,
    flush,
    get result() {
      return result
    },
    async tick(ms) {
      for (const timer of [...timers.values()])
        if (timer.ms === ms) await timer.fn()
      await flush()
    },
    async setAnnounce(value) {
      announce = value
      dirty = true
      await flush()
    },
    close() {
      slots.forEach((slot) => slot?.cleanup?.())
      global.window = previousWindow
    },
  }
}

test('실제 taskFeed: 정상 신규 조회와 중복 방지, 화면 이동 때 재생 금지', async () => {
  const h = feedHarness()
  try {
    await h.flush()
    // 마지막 기존 판정(100)은 정상이라 TASK가 없다. 첫 폴링에서 알리면 안 된다.
    await h.tick(2000)
    assert.deepEqual(h.sounds, [])
    assert.equal(h.result.arrival, null)
    h.state.inspections.push({ inspection_id: 101, status: 'NORMAL' })
    await h.tick(2000)
    assert.equal(h.result.arrival.sound, 'ok')
    assert.deepEqual(h.sounds, ['ok'])
    await h.tick(2000)
    await h.setAnnounce(false)
    await h.setAnnounce(true)
    assert.deepEqual(h.sounds, ['ok'])
  } finally {
    h.close()
  }
})

test('실제 taskFeed: 분석 결과 화면에서는 팝업의 재생을 기다린다', async () => {
  const h = feedHarness('WORKER', false)
  try {
    await h.flush()
    h.state.inspections.push({ inspection_id: 101, status: 'DEFECT' })
    await h.tick(2000)
    assert.equal(h.result.arrival.sound, 'alert')
    h.state.tasks = [{ inspection_id: 101, task_id: 1 }]
    await h.tick(5000)
    assert.deepEqual(h.sounds, [])
  } finally {
    h.close()
  }
})

test('초기 화면 조회 중 결함 다음 정상이 도착해도 두 건과 주의음을 보존한다', async () => {
  const h = feedHarness('WORKER', false)
  try {
    await h.flush()
    h.state.inspections.push({ inspection_id: 101, status: 'DEFECT' })
    await h.tick(2000)
    h.state.inspections.push({ inspection_id: 102, status: 'NORMAL' })
    await h.tick(2000)
    // 화면의 초기 API 응답은 아직 대기 중이었다고 가정한다.
    const { takeInspectionArrival } = loadSource(
      'src/pages/inspectionArrival.ts',
    )
    const pending = takeInspectionArrival(
      (h.result.arrivals ?? [h.result.arrival]).flatMap(
        (arrival) => arrival.inspections,
      ),
      new Set(),
      h.result.arrival.id,
    )
    assert.deepEqual(
      pending.inspections.map((item) => item.inspection_id),
      [102, 101],
    )
    assert.equal(pending.sound, 'alert')
    assert.equal(pending.representativeId, 101)
    assert.deepEqual(h.sounds, [])
  } finally {
    h.close()
  }
})

test('실제 taskFeed: 관리자 판정음은 없고 새 호출음은 한 번 유지한다', async () => {
  const h = feedHarness('MANAGER')
  try {
    await h.flush()
    h.state.inspections.push({ inspection_id: 101, status: 'DEFECT' })
    await h.tick(2000)
    assert.deepEqual(h.sounds, [])
    h.state.calls = [
      { call_id: 1, inspection_id: 101, seen_at: null, completed_at: null },
    ]
    await h.tick(5000)
    await h.tick(5000)
    assert.deepEqual(h.sounds, ['alert'])
  } finally {
    h.close()
  }
})

test('관리자 팝업은 로그인 후 새 호출만 순서대로 표시하고 닫은 호출을 다시 열지 않는다', async () => {
  const h = feedHarness('MANAGER')
  const manual = {
    call_id: 1,
    requested_by: 7,
    seen_at: null,
    completed_at: null,
  }
  try {
    h.state.calls = [manual]
    await h.flush()
    assert.equal(h.result.popupCall, null)
    h.state.calls = [
      { ...manual, call_id: 3 },
      {
        ...manual,
        call_id: 2,
        requested_by: null,
        reason: '동일 결함 5건 발생',
      },
      manual,
    ]
    await h.tick(5000)
    assert.equal(h.result.popupCall.reason, '동일 결함 5건 발생')
    h.result.dismissCallPopup(2)
    await h.flush()
    assert.equal(h.result.popupCall.call_id, 3)
    h.state.calls = h.state.calls.map((c) =>
      c.call_id === 3 ? { ...c, seen_at: '2026-11-27T09:00:00Z' } : c,
    )
    await h.tick(5000)
    assert.equal(h.result.popupCall, null)
    assert.deepEqual(h.sounds, ['alert'])
  } finally {
    h.close()
  }
})

test('작업자가 담당 공정의 자동 호출을 조회해도 관리자 팝업이나 호출음은 뜨지 않는다', async () => {
  const h = feedHarness('WORKER')
  try {
    await h.flush()
    h.state.calls = [
      {
        call_id: 2,
        requested_by: null,
        reason: '동일 결함 5건 발생',
        seen_at: null,
        completed_at: null,
      },
    ]
    await h.tick(5000)
    assert.equal(h.result.popupCall, null)
    assert.deepEqual(h.sounds, [])
  } finally {
    h.close()
  }
})

test('공정별 임계값 저장 시 해당 공정의 기존 검사만 다시 읽는다', async () => {
  const h = feedHarness()
  try {
    h.state.inspections[0].process_id = 1
    h.state.inspections[1].process_id = 2
    h.state.tasks.push({ inspection_id: 100, task_id: 2 })
    await h.flush()
    const requests = []
    h.api.getInspections = async (ids) => {
      requests.push(ids)
      return h.state.inspections.filter((row) =>
        ids.includes(row.inspection_id),
      )
    }
    h.dispatch('wd:defect-thresholds-applied', [2])
    await h.flush()
    h.dispatch('wd:defect-thresholds-applied', [1, 2])
    await h.flush()
    assert.deepEqual(requests, [[100], [99, 100]])
  } finally {
    h.close()
  }
})

test('기준 저장 후 기존 TASK의 AI만 갱신하고 재시도 중 도착한 검사와 작업자 조치를 보존한다', async () => {
  const h = feedHarness()
  try {
    const saved = { action_id: 4, content: '작업자 조치' }
    h.state.inspections[0] = { ...h.state.inspections[0], actions: [saved] }
    await h.flush()
    const requests = []
    let finish
    h.api.getInspections = async (ids) => {
      requests.push(ids)
      if (requests.length === 1) throw new Error('일시적 조회 실패')
      return new Promise((resolve) => {
        finish = resolve
      })
    }
    h.dispatch('wd:defect-thresholds-applied')
    await h.flush()
    h.dispatch('focus')
    await h.flush()
    h.state.inspections.push({ inspection_id: 101, status: 'NORMAL' })
    await h.tick(2000)
    finish([{ inspection_id: 99, status: 'NORMAL', actions: [] }])
    await h.flush()
    assert.deepEqual(requests, [[99], [99]])
    assert.deepEqual(
      h.result.records.map((r) => r.id),
      [101, 99],
    )
    assert.deepEqual(h.result.records[1], { id: 99, model: 'ok', memo: saved })
    assert.deepEqual(h.sounds, ['ok'])
    assert.equal(h.result.arrivals.length, 1)
  } finally {
    h.close()
  }
})
