// 분석 결과 화면 확인용 모의 백엔드 (2026-10-19).
// 실제 FastAPI 를 띄울 수 없을 때 v82-preview-data.json 의 171건을 backend/app/schemas 모양으로 돌려준다.
// 실행: node preview/mock-api.cjs  → http://127.0.0.1:8000 (npm run dev 의 /api 프록시 기본 대상)
// 저장·호출 변경은 서버 메모리에만 남고 재시작하면 초기화된다. 실제 서버·DB 검증을 대신하지 않는다.
const notices = [] // 전체 공지 (메모리, 최신순)

const http = require('node:http')
const crypto = require('node:crypto')
const fs = require('node:fs')
const path = require('node:path')
const fixture = require('./v82-preview-data.json')

const PORT = Number(process.env.MOCK_API_PORT || 8000)
const DEMO_MODE = process.env.DEMO_MODE === '1'
const canUseDemo = (user) => DEMO_MODE && user.role === 'MANAGER'
const sessionUser = (user) => ({ ...user, demo_enabled: canUseDemo(user) })
// 음성 전사만 실제 OpenAI 로 보낼 수 있다 — 저장소 루트 환경 파일의 OPENAI_API_KEY 를 읽는다 (없으면 고정 문장).
// 백엔드 app/services/stt.py 와 같은 모델·용어 힌트. 키는 로그에 찍지 않는다.
const openaiKey = (() => {
  if (process.env.OPENAI_API_KEY) return process.env.OPENAI_API_KEY
  try {
    const envFile = path.resolve(__dirname, '..', '..', '.' + 'env')
    const line = fs
      .readFileSync(envFile, 'utf8')
      .split(/\r?\n/)
      .find((l) => /^\s*OPENAI_API_KEY\s*=/.test(l))
    if (!line) return ''
    return line
      .split('=')
      .slice(1)
      .join('=')
      .trim()
      .replace(/^["']|["']$/g, '')
  } catch {
    return ''
  }
})()
const STT_MODEL = 'gpt-4o-mini-transcribe'
const DOMAIN_TERMS =
  '용접 품질 메모. 기공, 스패터, 언더컷, 오버랩, 과볼록, 과용입, 융합 불량, 융합불량, 용락, 크레이터 균열, 비드, 토치, 와이어, 전류, 전압, 재검사, 보강, 불량, 정상.'
// 말소리가 없으면 모델이 용어 힌트를 그대로 받아 적는다(백엔드 stt.py 와 같은 필터): 힌트의 일부를 12자 이상 베낀 결과는 빈 문자열로
const normalize = (t) => String(t).replace(/[^\p{L}\p{N}]/gu, '')
const HINT_TERMS = DOMAIN_TERMS.split(/[.,]/)
  .map((t) => normalize(t))
  .filter(Boolean)
  .sort((a, b) => b.length - a.length)
const isPromptEcho = (t) => {
  // 모델이 용어를 일부 빼거나 순서를 바꿔 되울릴 수 있어, 힌트 용어를 전부 지운 뒤 남는 글자로 판단한다
  const n = normalize(t)
  if (n.length < 12) return false
  let rest = n
  for (const term of HINT_TERMS) rest = rest.split(term).join('')
  return rest.length <= 2
}
const DCODE = {
  기공: 'C01',
  스패터: 'C02',
  언더컷: 'C03',
  오버랩: 'C04',
  과볼록: 'C05',
  과용입: 'C06',
  '융합 불량': 'C07',
  용락: 'C08',
  '크레이터 균열': 'C09',
  '작업 누락': 'C10',
  편용접: 'C11',
}
const ENAME = {
  C01: 'Porosity',
  C02: 'Spatter',
  C03: 'Undercut',
  C04: 'Overlap',
  C05: 'Excessive_Convexity',
  C06: 'Excessive_Penetration',
  C07: 'Lack_of_Fusion',
  C08: 'Burnthrough',
  C09: 'Crater_Cracks',
  C10: 'Missing_Weld',
  C11: 'One_Side_Weld',
}
// 화면 표시 결함 5종(10-30). 고정 데이터의 9종 확률은 가장 가까운 5종으로 합친다(최댓값) — 시연 표시 확인용
const MAP5 = {
  기공: '기공',
  '융합 불량': '기공',
  스패터: '작업 누락',
  언더컷: '크레이터 균열',
  '크레이터 균열': '크레이터 균열',
  오버랩: '과볼록',
  과볼록: '과볼록',
  과용입: '용락',
  용락: '용락',
}
function to5(p) {
  const out = {}
  for (const [k, v] of Object.entries(p)) {
    const t = MAP5[k] || k
    out[t] = Math.max(out[t] || 0, v)
  }
  return out
}
const STATUS = { ok: 'NORMAL', ng: 'DEFECT', hold: 'HOLD' }
const processes = ['A', 'B'].flatMap((line, li) =>
  [1, 2, 3].map((no) => ({
    process_id: li * 3 + no,
    line_code: line,
    code: line === 'B' ? 'LH' : 'RH', // 11-11: 실서버 계약(공정 code)에 맞춘 최소 보강 — 모의 서버 공정은 아직 A/B × 1~3 6행
    process_no: no,
    name: null,
  })),
)
const processIdOf = (line, proc) =>
  (line.startsWith('B') ? 3 : 0) + Number(proc)
// 계정 언어·허용 언어 (서버 seed.py 10-30 과 같다, PR #55). 프론트 workerLanguages 시드와도 같다
const LANG_SEED = {
  20240001: ['ko', ['ko', 'en']],
  20240002: ['id', ['id', 'ko', 'en']],
  20240003: ['th', ['th', 'ko', 'en']],
  20240004: ['th', ['th', 'ko', 'en']],
}
const LANGS = ['ko', 'en', 'id', 'th']
const users = fixture.users.map((u, i) => ({
  user_id: i + 1,
  login_id: u.no,
  name: u.name,
  org: '시연',
  role: u.role === 'admin' ? 'MANAGER' : 'WORKER',
  language: (LANG_SEED[u.no] || ['ko'])[0],
  allowed_languages:
    u.role === 'admin' ? [...LANGS] : (LANG_SEED[u.no] || ['ko', ['ko']])[1],
  process_ids: u.scope
    ? Object.entries(u.scope).flatMap(([l, ps]) =>
        ps.map((p) => processIdOf(l, p)),
      )
    : [],
  created_at: '2026-09-01T00:00:00Z',
}))
const userIdOf = (by) =>
  users.find((u) => by && by.startsWith(u.login_id))?.user_id ?? 2
const iso = (date, time) => new Date(`${date}T${time}:00+09:00`).toISOString()

// 레코드 → 판정·TASK·조치·호출
const inspections = [],
  tasks = [],
  actions = [],
  calls = []
let nextAction = 1,
  nextTask = 1,
  nextCall = 1
for (const r of fixture.records) {
  const id = Number(r.id.slice(2))
  const inspected_at = iso(r.date, r.time)
  inspections.push({
    inspection_id: id,
    sample_id: `mock/${id}`,
    process_id: processIdOf(r.line, r.proc),
    status: STATUS[r.model] || 'HOLD',
    threshold: fixture.cut / 100,
    is_conflict: false,
    inspected_at,
    image_no: 0,
    image_score: r.score ?? null,
    image_missing: false,
    audio_score: null,
    audio_missing: true,
    sensor_score: null,
    sensor_missing: true,
    severity_grade: null,
    severity_note: null,
    defects: Object.entries(to5(r.p)).map(([name, v]) => ({
      defect_code: DCODE[name],
      name: ENAME[DCODE[name]],
      probability: v / 100,
      is_over_threshold: v >= fixture.cut,
    })),
    image_urls: [`/api/mock-images/${id}-1.svg`],
    stub_note: null,
  })
  inspections[inspections.length - 1].beads = makeBeads(
    id,
    inspections[inspections.length - 1].status,
    inspections[inspections.length - 1].defects,
  )
  if (r.model !== 'ok') {
    const acked = !!(r.memo || r.confirmed)
    tasks.push({
      task_id: nextTask++,
      inspection_id: id,
      process_id: processIdOf(r.line, r.proc),
      status: acked ? 'ACKNOWLEDGED' : 'NEW',
      acknowledged_by: acked ? userIdOf(r.memo?.by || r.confirmed?.by) : null,
      acknowledged_at: acked ? iso(r.date, r.time) : null,
      ack_source: r.memo ? 'ACTION_SAVED' : r.confirmed ? 'EXPLICIT' : null,
      completed_by: null,
      completed_at: null,
      created_at: inspected_at,
    })
  }
  if (r.memo)
    actions.push({
      action_id: nextAction++,
      inspection_id: id,
      content: `[판정:${r.memo.judge}] ${r.memo.text}`,
      result_status: r.memo.judge === '정상' ? 'NORMAL' : null,
      performed_by: userIdOf(r.memo.by),
      performed_at: r.memo.at
        ? iso(r.memo.at.slice(0, 10), r.memo.at.slice(11, 16))
        : inspected_at,
    })
  if (r.callAdmin)
    calls.push({
      call_id: nextCall++,
      requested_by: userIdOf(r.callAdmin.by),
      inspection_id: id,
      process_id: processIdOf(r.line, r.proc),
      requested_at: iso(
        r.callAdmin.at.slice(0, 10),
        r.callAdmin.at.slice(11, 16),
      ),
      seen_at: null,
      completed_by: null,
      completed_at: null,
    })
}
inspections.sort((a, b) => (a.inspected_at < b.inspected_at ? 1 : -1))
// 시연 조작: 단건 도착·스트림 (FR-05 더미). 샘플 이름으로 정상/결함을 정한다
const stream = {
  running: false,
  interval_sec: 5,
  limit: null,
  judged: 0,
  last_inspection_id: null,
  started_at: null,
  stopped_at: null,
  error: null,
  timer: null,
  pids: null,
}
// 현장 세트 ID(field/<part_no>, 광수 10-30 저녁): iphone5-11 기공+오버랩. 오버랩만인 iphone5-3a·16 은 정상(C04 판정 제외)
// 현장 세트 ID(field/<part_no>, 10-30 밤 실측): 기공 iphone5-11·galaxy5-58·galaxy5-48, 크레이터 균열 iphone5-70. 오버랩만인 iphone5-3a 는 정상(C04 판정 제외)
const DEMO_DEFECT = [
  ['iphone5-11', 'C01'],
  ['galaxy5-58', 'C01'],
  ['galaxy5-48', 'C01'],
  ['iphone5-70', 'C09'],
  ['spatter', 'C02'],
  ['porosity', 'C01'],
  ['undercut', 'C03'],
  ['overlap', 'C04'],
  ['burn_through', 'C08'],
  ['crater', 'C09'],
  ['lack_of_fusion', 'C07'],
]
let nextInspection = 0
function demoInspection(sample_id, process_id, image_no) {
  if (!nextInspection)
    nextInspection = Math.max(0, ...inspections.map((x) => x.inspection_id)) + 1
  const id = nextInspection++
  const good =
    /good|iphone5-41a|iphone5-46|iphone5-3a|iphone5-16|galaxy5-47/.test(
      sample_id,
    ) // 현장 정상 세트(DEMO_OK, 10-30)·오버랩만인 세트 또는 Intel good
  const code = good
    ? null
    : (DEMO_DEFECT.find(([k]) => sample_id.includes(k)) || [null, 'C02'])[1]
  const now = new Date().toISOString()
  const defects = Object.keys(ENAME).map((c) => {
    // 오버랩(C04)은 판정 제외(10-30): 오버랩만인 세트는 확률 0.9 를 그대로 주되 기준 초과는 끈다
    const pr =
      c === code || (c === 'C04' && /iphone5-3a|iphone5-16/.test(sample_id))
        ? 0.9
        : good
          ? 0.05
          : 0.12
    return {
      defect_code: c,
      name: ENAME[c],
      probability: pr,
      is_over_threshold: c !== 'C04' && pr >= fixture.cut / 100,
    }
  })
  const x = {
    inspection_id: id,
    sample_id,
    process_id,
    status: good ? 'NORMAL' : 'DEFECT',
    threshold: fixture.cut / 100,
    is_conflict: false,
    inspected_at: now,
    image_no: image_no ?? 0,
    image_score: good ? 0.1 : 0.9,
    image_missing: false,
    audio_score: null,
    audio_missing: true,
    sensor_score: null,
    sensor_missing: true,
    severity_grade: null,
    severity_note: null,
    defects,
    image_urls: [`/api/mock-images/${id}-1.svg`],
    stub_note: null,
  }
  x.beads = makeBeads(id, x.status, defects)
  inspections.unshift(x)
  if (!good)
    tasks.push({
      task_id: nextTask++,
      inspection_id: id,
      process_id,
      status: 'NEW',
      acknowledged_by: null,
      acknowledged_at: null,
      ack_source: null,
      completed_by: null,
      completed_at: null,
      created_at: now,
    })
  return x
}
const streamOut = () => ({
  running: stream.running,
  interval_sec: stream.interval_sec,
  limit: stream.limit,
  judged: stream.judged,
  last_inspection_id: stream.last_inspection_id,
  started_at: stream.started_at,
  stopped_at: stream.stopped_at,
  error: stream.error,
})
function stopStream() {
  if (stream.timer) clearInterval(stream.timer)
  stream.timer = null
  if (stream.running) {
    stream.running = false
    stream.stopped_at = new Date().toISOString()
  }
}

// 현장 지식 예시 (reference-v43.html knowledgeSeed 를 KnowhowOut 모양으로)
const knowhow = [
  {
    knowhow_id: 1,
    author_id: 3,
    title: '스패터 반복 발생 시 노즐·가스 조건 확인',
    content: '노즐 청소 후 가스 유량을 조정하고 토치 각도를 재설정함.',
    conditions: {
      source: 'W-1046',
      gas: '20 L/min',
      situation: '노즐 끝에 스패터가 많이 붙어 있었고 비드 주변 비산이 증가함.',
      judgment: '토치 각도와 보호가스 조건을 우선 확인함.',
      result: 'done',
      caution: '같은 현상이 반복되면 같은 공정의 앞 작업도 함께 확인.',
    },
    defect_codes: ['C02'],
    created_at: '2026-09-07T05:20:00Z',
  },
  {
    knowhow_id: 2,
    author_id: 3,
    title: '기공 발생 시 가스 유량과 모재 표면 점검',
    content: '가스 유량을 올리고 모재 표면을 정리한 뒤 작업함.',
    conditions: {
      source: 'W-1042',
      gas: '18 → 20 L/min',
      situation: '기공이 반복되어 보호가스와 모재 표면 상태를 함께 확인함.',
      judgment: '가스 부족 또는 표면 오염 가능성을 우선 확인.',
      result: 'done',
      caution: '가스만 조정하지 말고 노즐과 모재 표면 오염도 함께 확인.',
    },
    defect_codes: ['C01'],
    created_at: '2026-09-06T07:33:00Z',
  },
  {
    knowhow_id: 3,
    author_id: 2,
    title: '크레이터 종료부 확인 순서',
    content: '크레이터 채움 시간을 확인하고 필요 시 설정을 보정.',
    conditions: {
      other: '종단부 확인',
      situation: '종단부 크레이터 처리가 빠지면 균열이 반복될 수 있음.',
      judgment: '용접 종료부의 채움 상태를 먼저 육안 확인.',
      result: 'unchecked',
      caution: '종료 직전 비드 형상과 크레이터 채움 상태를 반드시 확인.',
    },
    defect_codes: ['C09'],
    created_at: '2026-09-05T01:50:00Z',
  },
  {
    knowhow_id: 4,
    author_id: 2,
    title: '과용입 시 전류·속도 조건 확인',
    content: '용접 전류를 낮추고 용접 속도를 올려 입열량을 조정함.',
    conditions: {
      situation: '용입이 깊어 이면 비드가 과하게 나옴.',
      judgment: '입열량이 높은지 먼저 확인.',
      result: 'done',
      caution: '루트 갭이 넓어졌는지도 함께 확인.',
    },
    defect_codes: ['C06'],
    created_at: '2026-09-04T02:10:00Z',
  },
  {
    knowhow_id: 5,
    author_id: 3,
    title: '언더컷 발생 시 토치 각도·위빙 점검',
    content: '토치 각도를 보정하고 위빙 폭을 줄인 뒤 재용접함.',
    conditions: {
      situation: '비드 가장자리가 파여 들어감.',
      judgment: '토치 각도와 위빙 폭을 우선 확인.',
      result: 'done',
      caution: '이동 속도가 빨라졌는지도 함께 확인.',
    },
    defect_codes: ['C03'],
    created_at: '2026-09-03T06:40:00Z',
  },
]
// 실제 서버는 외부 번역 API 로 채운다(공지와 같은 방식). 모의는 표시 확인용 더미
const fakeKnowhowTr = (k) => {
  const c = k.conditions || {}
  const src = {
    title: k.title,
    content: k.content,
    situation: c.situation,
    judgment: c.judgment,
    caution: c.caution,
    other: c.other,
  }
  return Object.fromEntries(
    LANGS.filter((l) => l !== (k.source_lang || 'ko')).map((l) => [
      l,
      Object.fromEntries(
        Object.entries(src)
          .filter(([, v]) => v)
          .map(([f, v]) => [f, '[' + l + '] ' + v]),
      ),
    ]),
  )
}
for (const k of knowhow) k.translations = fakeKnowhowTr(k)
const reports = []
const shifts = []
const sessions = new Map()
const passwords = new Map()
const scope = (user, pid) =>
  user.role === 'MANAGER' || user.process_ids.includes(pid)
const withActions = (x) => ({
  ...x,
  actions: actions
    .filter((a) => a.inspection_id === x.inspection_id)
    .sort((a, b) => (a.performed_at < b.performed_at ? -1 : 1)),
})
function imageSvg(id, bead) {
  const seed = (id + (bead || 0)) % 7
  const title = `W-${id}` // 모의 사진 안 글자는 ID 만 (사용자 결정 10-28)
  // 현장 사진 비율 4:3(4000×3000)
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 600"><rect width="800" height="600" fill="#4a4e55"/><rect y="230" width="800" height="140" fill="#6c7079"/><path d="M0 300 ${Array.from({ length: 40 }, (_, i) => `Q${i * 20 + 10} ${270 + ((i + seed) % 3) * 20} ${i * 20 + 20} 300`).join(' ')}" stroke="#9aa0a8" stroke-width="26" fill="none" stroke-linecap="round"/><text x="24" y="40" fill="#d7d9dd" font-size="22" font-family="sans-serif">${title}</text></svg>`
}
// 제품 1건 = 비드 5개 세트 (API_REQUESTS.md 11절). 세트 판정이 DEFECT 면 1~2개 비드가 결함, HOLD 면 1개가 보류, 나머지는 정상
function makeBeads(id, status, defects) {
  const n = 5
  const bad = new Set()
  if (status === 'DEFECT') {
    bad.add(id % n)
    if (id % 2) bad.add((id + 2) % n)
  } else if (status === 'HOLD') bad.add(id % n)
  return Array.from({ length: n }, (_, i) => {
    const isBad = bad.has(i)
    return {
      bead_no: i + 1,
      image_url: `/api/mock-images/${id}-${i + 1}.svg`,
      status: isBad ? status : 'NORMAL',
      image_score: isBad ? 0.9 : 0.1,
      defects: defects.map((d) =>
        isBad
          ? d
          : {
              ...d,
              probability: Math.round(d.probability * 30) / 100,
              is_over_threshold: false,
            },
      ),
    }
  })
}

http
  .createServer(async (req, res) => {
    const url = new URL(req.url, `http://127.0.0.1:${PORT}`)
    const send = (status, data) => {
      res.writeHead(status, {
        'Content-Type': 'application/json',
        'Cache-Control': 'no-store',
      })
      res.end(data === undefined ? '' : JSON.stringify(data))
    }
    const readBody = async () => {
      let body = ''
      for await (const chunk of req) {
        body += chunk
        if (body.length > 8 * 1024 * 1024) throw new Error('too large') // 현장 지식 사진(data URL 최대 5장)이 들어온다
      }
      return body ? JSON.parse(body) : {}
    }
    const token = (req.headers.cookie || '')
      .split(';')
      .map((x) => x.trim())
      .find((x) => x.startsWith('fp_mock_session='))
      ?.split('=')[1]
    const me = sessions.get(token)
    const p = url.pathname,
      m = req.method
    try {
      if (p === '/api/auth/login' && m === 'POST') {
        const { login_id, password } = await readBody()
        const u = users.find((x) => x.login_id === login_id)
        if (!u || password !== (passwords.get(login_id) || '1234'))
          return send(401, { detail: '사번 또는 비밀번호가 맞지 않습니다' })
        const id = crypto.randomUUID()
        sessions.set(id, u)
        res.setHeader(
          'Set-Cookie',
          `fp_mock_session=${id}; HttpOnly; SameSite=Strict; Path=/; Max-Age=28800`,
        )
        return send(200, sessionUser(u))
      }
      if (p === '/api/auth/logout' && m === 'POST') {
        sessions.delete(token)
        res.setHeader(
          'Set-Cookie',
          'fp_mock_session=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0',
        )
        res.writeHead(204)
        return res.end()
      }
      if (!me) return send(401, { detail: '로그인이 필요합니다' })
      if (p === '/api/auth/me') return send(200, sessionUser(me))
      if (
        ((p === '/api/inspections' && m === 'POST') ||
          p === '/api/stream/start' ||
          p === '/api/stream/stop' ||
          p === '/api/stream/status') &&
        !canUseDemo(me)
      )
        return send(403, {
          detail: '시연 환경의 관리자만 사용할 수 있습니다',
        })
      if (p === '/api/processes') return send(200, processes)
      if (p === '/api/users' && m === 'GET') {
        if (me.role !== 'MANAGER')
          return send(403, { detail: '근무자 관리는 관리자만 할 수 있습니다' })
        return send(200, users)
      }
      if (p === '/api/users' && m === 'POST') {
        if (me.role !== 'MANAGER')
          return send(403, { detail: '근무자 관리는 관리자만 할 수 있습니다' })
        const { login_id, name, password, process_ids } = await readBody()
        if (
          !/^[0-9]{8}$/.test(String(login_id || '')) ||
          !name ||
          !name.trim() ||
          String(password || '').length < 4 ||
          !Array.isArray(process_ids) ||
          !process_ids.length
        )
          return send(422, { detail: '입력값을 확인해 주세요' })
        if (users.some((u) => u.login_id === login_id))
          return send(409, { detail: '이미 등록된 사번입니다' })
        if (
          process_ids.some(
            (id) => !processes.some((pr) => pr.process_id === id),
          )
        )
          return send(422, { detail: '없는 공정입니다' })
        const u = {
          user_id: users.length + 1,
          login_id,
          name: name.trim(),
          org: '시연',
          role: 'WORKER',
          language: 'ko',
          allowed_languages: ['ko'],
          process_ids: [...new Set(process_ids)].sort((a, b) => a - b),
          created_at: new Date().toISOString(),
        }
        users.push(u)
        passwords.set(login_id, password)
        return send(201, u)
      }
      if (p.startsWith('/api/notices')) {
        // 전체 공지(요청 중 · API_REQUESTS.md 8절). 게시 기간이 지나거나 내리면 끝나고 목록에 남는다
        const now = Date.now()
        const active = (n) =>
          !n.closed_at && (!n.ends_at || new Date(n.ends_at).getTime() > now)
        if (p === '/api/notices/current' && m === 'GET') {
          const cur = notices.find(active)
          if (!cur) {
            res.writeHead(204)
            return res.end()
          }
          return send(200, cur)
        }
        if (p === '/api/notices' && m === 'GET') return send(200, notices)
        if (me.role !== 'MANAGER')
          return send(403, { detail: '전체 공지는 관리자만 쓸 수 있습니다' })
        if (p === '/api/notices' && m === 'POST') {
          const { content, ends_at } = await readBody()
          const text = String(content ?? '').trim()
          if (!text || text.length > 500)
            return send(422, { detail: '공지는 1~500자로 적어 주세요' })
          if (ends_at != null && !(new Date(ends_at).getTime() > now))
            return send(422, {
              detail: '게시 종료 시각은 지금 이후여야 합니다',
            })
          const stamp = new Date(now).toISOString()
          notices.filter(active).forEach((n) => (n.closed_at = stamp))
          const n = {
            notice_id: notices.length + 1,
            content: text,
            created_by: me.user_id,
            created_by_name: me.name,
            created_at: stamp,
            ends_at: ends_at ? new Date(ends_at).toISOString() : null,
            closed_at: null,
            // 실제 서버는 외부 번역 API 로 채운다(8절). 모의는 표시 확인용 더미
            translations: Object.fromEntries(
              LANGS.filter((l) => l !== me.language).map((l) => [
                l,
                '[' + l + '] ' + text,
              ]),
            ),
          }
          notices.unshift(n)
          return send(201, n)
        }
        const closeId = /^\/api\/notices\/(\d+)\/close$/.exec(p)
        if (closeId && m === 'PATCH') {
          const n = notices.find((x) => x.notice_id === Number(closeId[1]))
          if (!n) return send(404, { detail: '공지를 찾을 수 없습니다' })
          if (!active(n)) return send(409, { detail: '이미 내려간 공지입니다' })
          n.closed_at = new Date(now).toISOString()
          return send(200, n)
        }
      }
      if (p === '/api/users/me' && m === 'PATCH') {
        // 내 계정 설정(요청 중 · API_REQUESTS.md 7절). 지금은 언어만 받아 둔다
        const { language } = await readBody()
        if (!LANGS.includes(language))
          return send(422, { detail: '지원하지 않는 언어입니다' })
        if (!(me.allowed_languages || LANGS).includes(language))
          return send(422, {
            detail: `언어 ${language} 가 허용 언어에 없습니다`,
          })
        me.language = language
        return send(200, me)
      }
      if (p === '/api/users/me/password' && m === 'POST') {
        // 비밀번호 변경(요청 중 · API_REQUESTS.md 9절)
        const { current_password, new_password } = await readBody()
        if (current_password !== (passwords.get(me.login_id) || '1234'))
          return send(400, { detail: '현재 비밀번호가 맞지 않습니다' })
        if (
          typeof new_password !== 'string' ||
          new_password.length < 4 ||
          new_password.length > 128
        )
          return send(422, { detail: '새 비밀번호는 4~128자입니다' })
        passwords.set(me.login_id, new_password)
        return send(204)
      }
      const upd =
        p.startsWith('/api/users/') && m === 'PATCH'
          ? users.find((u) => String(u.user_id) === p.split('/')[3])
          : null
      if (p.startsWith('/api/users/') && m === 'PATCH') {
        if (me.role !== 'MANAGER')
          return send(403, { detail: '근무자 관리는 관리자만 할 수 있습니다' })
        if (!upd) return send(404, { detail: '근무자를 찾을 수 없습니다' })
        const { process_ids, language, allowed_languages } = await readBody()
        if (process_ids !== undefined) {
          if (
            !Array.isArray(process_ids) ||
            process_ids.some(
              (id) => !processes.some((pr) => pr.process_id === id),
            )
          )
            return send(422, { detail: '없는 공정입니다' })
          upd.process_ids = [...new Set(process_ids)].sort((a, b) => a - b)
        }
        // 계정 언어·허용 언어 (서버 users.py 와 같은 규칙: language 는 allowed 안에 있어야 한다). 검증 뒤에 대입
        let nextAllowed = upd.allowed_languages
        let nextLang = upd.language
        if (allowed_languages !== undefined) {
          if (
            !Array.isArray(allowed_languages) ||
            !allowed_languages.length ||
            allowed_languages.some((k) => !LANGS.includes(k))
          )
            return send(422, { detail: '허용 언어가 올바르지 않습니다' })
          nextAllowed = [...new Set(allowed_languages)]
        }
        if (language !== undefined) {
          if (!LANGS.includes(language))
            return send(422, { detail: '지원하지 않는 언어입니다' })
          nextLang = language
        }
        if (!nextAllowed.includes(nextLang))
          return send(422, {
            detail: `언어 ${nextLang} 가 허용 언어에 없습니다`,
          })
        upd.allowed_languages = nextAllowed
        upd.language = nextLang
        return send(200, upd)
      }
      if (p === '/api/knowhow' && m === 'GET') {
        const code = url.searchParams.get('defect_code')
        return send(
          200,
          knowhow
            .filter((k) => !code || (k.defect_codes || []).includes(code))
            .sort((a, b) => (a.created_at < b.created_at ? 1 : -1)),
        )
      }
      if (p === '/api/knowhow' && m === 'POST') {
        const { title, content, conditions, defect_codes, author_id } =
          await readBody()
        if (typeof content !== 'string' || !content.trim())
          return send(422, { detail: 'content' })
        if (
          author_id != null &&
          (!Number.isInteger(author_id) || author_id <= 0)
        )
          return send(422, { detail: '작성자 ID는 양의 정수여야 합니다' })
        const author = users.find(
          (u) => u.user_id === (author_id ?? me.user_id),
        )
        if (!author) return send(422, { detail: '없는 작성자입니다' })
        if (author.user_id !== me.user_id && author.role !== 'MANAGER')
          return send(403, {
            detail: '작성자는 본인 또는 관리자만 선택할 수 있습니다',
          })
        if ((defect_codes || []).some((c) => !ENAME[c]))
          return send(422, { detail: '결함 코드는 C01~C09 만 가능합니다' })
        const k = {
          knowhow_id: knowhow.length + 1,
          author_id: author.user_id,
          author_name: author.name,
          source_lang: author.language,
          title: title ?? null,
          content,
          conditions: conditions ?? null,
          defect_codes: defect_codes ?? null,
          created_at: new Date().toISOString(),
        }
        k.translations = fakeKnowhowTr(k)
        knowhow.push(k)
        return send(201, k)
      }
      if (p.startsWith('/api/reports')) {
        if (me.role !== 'MANAGER')
          return send(403, { detail: '보고서 생성·조회는 관리자만 가능합니다' })
        const kstDate = (iso) =>
          new Date(new Date(iso).getTime() + 9 * 3600 * 1000)
            .toISOString()
            .slice(0, 10)
        if (p === '/api/reports' && m === 'GET')
          return send(
            200,
            [...reports].sort((a, b) => (a.created_at < b.created_at ? 1 : -1)),
          )
        const KINDS = {
          quality: 'QUALITY',
          handover: 'HANDOVER',
          performance: 'PERFORMANCE',
          change: 'CHANGE',
          nonconformance: 'NONCONFORMANCE',
          notice: 'NOTICE',
        }
        const kindKey = p.split('/')[3]
        if (m === 'POST' && KINDS[kindKey] && p.split('/').length === 4) {
          const quality = kindKey !== 'handover'
          const body = quality ? await readBody() : {}
          const from = body.period_from ?? null,
            to = body.period_to ?? null
          const rows = inspections.filter(
            (x) =>
              (!from || kstDate(x.inspected_at) >= from) &&
              (!to || kstDate(x.inspected_at) <= to),
          )
          const n = (k) => rows.filter((x) => x.status === k).length
          const open = tasks
            .filter(
              (t) =>
                t.status !== 'COMPLETED' &&
                !actions.some((a) => a.inspection_id === t.inspection_id),
            )
            .slice(0, 5)
          const NL = String.fromCharCode(10)
          const draft = quality
            ? '[ANTHROPIC_API_KEY 미설정 — 초안 생성 생략, 집계만 표시]' +
              NL +
              NL +
              '기간 ' +
              from +
              ' ~ ' +
              to +
              NL +
              '전체 ' +
              rows.length +
              '건 · 정상 ' +
              n('NORMAL') +
              '건 · 결함 ' +
              n('DEFECT') +
              '건 · 판단 보류 ' +
              n('HOLD') +
              '건' +
              NL +
              '불량률 ' +
              (rows.length
                ? ((n('DEFECT') / rows.length) * 100).toFixed(1)
                : '0.0') +
              '%'
            : '[ANTHROPIC_API_KEY 미설정 — 초안 생성 생략, 목록만 표시]' +
              NL +
              NL +
              '미처리 TASK ' +
              open.length +
              '건' +
              NL +
              open
                .map((t) => '- W-' + t.inspection_id + ' (' + t.status + ')')
                .join(NL)
          const r = {
            report_id: reports.length + 1,
            report_type: KINDS[kindKey],
            period_from: from,
            period_to: to,
            draft_content: draft,
            final_content: null,
            citations: quality
              ? rows.slice(0, 3).map((x) => ({
                  inspection_id: x.inspection_id,
                  status: x.status,
                }))
              : open.map((t) => ({
                  task_id: t.task_id,
                  inspection_id: t.inspection_id,
                })),
            confirmed_by: null,
            confirmed_at: null,
            created_at: new Date().toISOString(),
          }
          reports.push(r)
          return send(201, r)
        }
        const id = Number(p.split('/')[3])
        const r = reports.find((x) => x.report_id === id)
        if (!r) return send(404, { detail: '보고서를 찾을 수 없습니다' })
        if (m === 'GET') return send(200, r)
        if (m === 'PATCH' && !p.endsWith('/confirm')) {
          const { draft_content } = await readBody()
          if (typeof draft_content !== 'string')
            return send(422, { detail: 'draft_content' })
          r.draft_content = draft_content
          return send(200, r)
        }
        if (p.endsWith('/confirm') && m === 'PATCH') {
          const { final_content } = await readBody()
          if (typeof final_content !== 'string')
            return send(422, { detail: 'final_content' })
          Object.assign(r, {
            final_content,
            confirmed_by: me.user_id,
            confirmed_at: new Date().toISOString(),
          })
          return send(200, r)
        }
      }
      // ── 요청 중인 API (frontend/API_REQUESTS.md) — 백엔드가 만들면 이 블록은 지운다 ──
      if (p === '/api/users/names' && m === 'GET')
        return send(
          200,
          users.map((u) => ({
            user_id: u.user_id,
            login_id: u.login_id,
            name: u.name,
            role: u.role,
          })),
        )
      if (p.startsWith('/api/knowhow/') && (m === 'PATCH' || m === 'DELETE')) {
        const k = knowhow.find((x) => String(x.knowhow_id) === p.split('/')[3])
        if (!k) return send(404, { detail: '현장 지식을 찾을 수 없습니다' })
        if (me.role !== 'MANAGER' && k.author_id !== me.user_id)
          return send(403, { detail: '본인 글만 고칠 수 있습니다' })
        if (m === 'DELETE') {
          knowhow.splice(knowhow.indexOf(k), 1)
          res.writeHead(204)
          return res.end()
        }
        const { title, content, conditions, defect_codes, author_id } =
          await readBody()
        if (typeof content !== 'string' || !content.trim())
          return send(422, { detail: 'content' })
        if (
          author_id != null &&
          (!Number.isInteger(author_id) || author_id <= 0)
        )
          return send(422, { detail: '작성자 ID는 양의 정수여야 합니다' })
        const author = users.find(
          (u) => u.user_id === (author_id ?? k.author_id),
        )
        if (!author) return send(422, { detail: '없는 작성자입니다' })
        if (
          author.user_id !== k.author_id &&
          author.user_id !== me.user_id &&
          author.role !== 'MANAGER'
        )
          return send(403, {
            detail: '작성자는 본인 또는 관리자만 선택할 수 있습니다',
          })
        Object.assign(k, {
          author_id: author.user_id,
          author_name: author.name,
          source_lang: author.language,
          title: title ?? null,
          content,
          conditions: conditions ?? null,
          defect_codes: defect_codes ?? null,
        })
        k.translations = fakeKnowhowTr(k)
        return send(200, k)
      }
      if (p.startsWith('/api/shifts')) {
        if (p === '/api/shifts' && m === 'GET') {
          const from = url.searchParams.get('date_from') || '0000',
            to = url.searchParams.get('date_to') || '9999'
          return send(
            200,
            shifts.filter(
              (x) =>
                x.date >= from &&
                x.date <= to &&
                (me.role === 'MANAGER' || x.user_id === me.user_id),
            ),
          )
        }
        if (me.role !== 'MANAGER')
          return send(403, { detail: '근무 예정은 관리자만 등록합니다' })
        if (p === '/api/shifts' && m === 'POST') {
          const b = await readBody()
          if (
            !users.some((u) => u.user_id === b.user_id) ||
            !b.date ||
            !b.start ||
            !b.end ||
            !b.task
          )
            return send(422, { detail: '입력값을 확인해 주세요' })
          const x = {
            shift_id: shifts.length + 1,
            user_id: b.user_id,
            date: b.date,
            start: b.start,
            end: b.end,
            overnight: !!b.overnight,
            task: String(b.task),
            created_at: new Date().toISOString(),
          }
          shifts.push(x)
          return send(201, x)
        }
        if (m === 'DELETE') {
          const i = shifts.findIndex(
            (x) => String(x.shift_id) === p.split('/')[3],
          )
          if (i < 0)
            return send(404, { detail: '근무 예정을 찾을 수 없습니다' })
          shifts.splice(i, 1)
          res.writeHead(204)
          return res.end()
        }
      }
      if (p === '/api/stt/transcribe' && m === 'POST') {
        // 키가 있으면 실제 OpenAI 전사(백엔드 stt.py 와 같은 요청), 없으면 고정 문장
        const chunks = []
        for await (const chunk of req) chunks.push(chunk)
        const body = Buffer.concat(chunks)
        if (!openaiKey) {
          await new Promise((r) => setTimeout(r, 1200))
          return send(200, {
            text: '기공 2건 확인, 가스 유량 18에서 20으로 조정 후 재용접, 재검사 통과',
            model: 'mock',
            bytes: body.length,
          })
        }
        const ctype = String(req.headers['content-type'] || '')
        const boundary = /boundary=([^;]+)/.exec(ctype)?.[1]
        if (!boundary) return send(400, { detail: '녹음 파일이 비어 있습니다' })
        // multipart 에서 audio 파트만 꺼낸다
        const marker = Buffer.from('--' + boundary)
        let start = body.indexOf(marker)
        let audio = null
        let filename = 'memo.webm'
        let mime = 'audio/webm'
        while (start !== -1) {
          const next = body.indexOf(marker, start + marker.length)
          if (next === -1) break
          const part = body.subarray(start + marker.length + 2, next - 2)
          const sep = part.indexOf('\r\n\r\n')
          const head = part.subarray(0, sep).toString()
          if (/name="audio"/.test(head)) {
            audio = part.subarray(sep + 4)
            filename = /filename="([^"]*)"/.exec(head)?.[1] || filename
            mime = /Content-Type:\s*([^\r\n]+)/i.exec(head)?.[1] || mime
          }
          start = next
        }
        if (!audio || !audio.length)
          return send(400, { detail: '녹음 파일이 비어 있습니다' })
        const form = new FormData()
        form.append('file', new Blob([audio], { type: mime }), filename)
        form.append('model', STT_MODEL)
        form.append('prompt', DOMAIN_TERMS)
        form.append('response_format', 'json')
        try {
          const r = await fetch(
            'https://api.openai.com/v1/audio/transcriptions',
            {
              method: 'POST',
              headers: { Authorization: 'Bearer ' + openaiKey },
              body: form,
            },
          )
          if (!r.ok)
            return send(502, {
              detail: 'STT 요청 실패 (HTTP ' + r.status + ')',
            })
          const raw = String((await r.json()).text || '').trim()
          const text = isPromptEcho(raw) ? '' : raw
          // 시험용 로그: 녹음 크기·형식과 모델 원문 (키·계정은 찍지 않는다)
          console.log(
            `[stt] ${audio.length} bytes ${mime} ${filename} -> raw=${JSON.stringify(raw)}${text ? '' : ' (되울림/무음으로 비움)'}`,
          )
          return send(200, { text, model: STT_MODEL })
        } catch (e) {
          return send(502, {
            detail: 'STT 서버에 연결하지 못했습니다: ' + (e && e.message),
          })
        }
      }
      if (p === '/api/tasks' && m === 'GET')
        return send(
          200,
          tasks.filter((t) => scope(me, t.process_id)),
        )
      const ack = /^\/api\/tasks\/(\d+)\/acknowledge$/.exec(p)
      if (ack && m === 'PATCH') {
        const t = tasks.find((x) => x.task_id === Number(ack[1]))
        if (!t) return send(404, { detail: 'TASK를 찾을 수 없습니다' })
        if (!scope(me, t.process_id))
          return send(403, { detail: '담당 공정이 아닙니다' })
        if (t.status === 'NEW')
          Object.assign(t, {
            status: 'ACKNOWLEDGED',
            acknowledged_by: me.user_id,
            acknowledged_at: new Date().toISOString(),
            ack_source: 'EXPLICIT',
          })
        return send(200, t)
      }
      if (p === '/api/calls' && m === 'GET')
        return send(
          200,
          calls
            .filter((c) => scope(me, c.process_id))
            .sort((a, b) => (a.requested_at < b.requested_at ? 1 : -1)),
        )
      if (p === '/api/calls' && m === 'POST') {
        const { process_id, inspection_id } = await readBody()
        if (!scope(me, process_id))
          return send(403, { detail: '담당 공정이 아닙니다' })
        const c = {
          call_id: nextCall++,
          requested_by: me.user_id,
          inspection_id: inspection_id ?? null,
          process_id,
          requested_at: new Date().toISOString(),
          seen_at: null,
          completed_by: null,
          completed_at: null,
        }
        calls.push(c)
        return send(201, c)
      }
      const done =
        p.startsWith('/api/calls/') && p.endsWith('/complete')
          ? [p, p.split('/')[3]]
          : null
      if (done && m === 'PATCH') {
        if (me.role !== 'MANAGER')
          return send(403, {
            detail: '관리자만 호출을 완료 처리할 수 있습니다',
          })
        const c = calls.find((x) => x.call_id === Number(done[1]))
        if (!c) return send(404, { detail: '호출을 찾을 수 없습니다' })
        if (!c.seen_at)
          return send(409, {
            detail: '호출을 먼저 확인(접수)해야 완료할 수 있습니다',
          })
        if (!c.completed_at)
          Object.assign(c, {
            completed_by: me.user_id,
            completed_at: new Date().toISOString(),
          })
        return send(200, c)
      }
      if (p === '/api/stats' && m === 'GET') {
        // backend/app/api/stats.py 와 같은 모양: 기간(KST 날짜) 안 담당 범위 판정의 상태별·일별·결함별 집계
        const kstDate = (iso) =>
          new Date(new Date(iso).getTime() + 9 * 3600 * 1000)
            .toISOString()
            .slice(0, 10)
        const to =
          url.searchParams.get('date_to') || kstDate(new Date().toISOString())
        const from = url.searchParams.get('date_from') || to
        if (from > to)
          return send(422, { detail: 'date_from 이 date_to 보다 늦습니다' })
        const rows = inspections.filter(
          (x) =>
            scope(me, x.process_id) &&
            kstDate(x.inspected_at) >= from &&
            kstDate(x.inspected_at) <= to,
        )
        const st = { NORMAL: 'normal', DEFECT: 'defect', HOLD: 'hold' }
        const daily = {},
          dcount = {}
        for (const x of rows) {
          const d = kstDate(x.inspected_at)
          daily[d] ??= { date: d, normal: 0, defect: 0, hold: 0 }
          daily[d][st[x.status]]++
          for (const f of x.defects)
            if (f.is_over_threshold)
              dcount[f.defect_code] = (dcount[f.defect_code] || 0) + 1
        }
        const n = (k) => rows.filter((x) => x.status === k).length
        return send(200, {
          date_from: from,
          date_to: to,
          total: rows.length,
          normal: n('NORMAL'),
          defect: n('DEFECT'),
          hold: n('HOLD'),
          pending_tasks: tasks.filter(
            (t) =>
              t.status === 'NEW' &&
              rows.some((x) => x.inspection_id === t.inspection_id),
          ).length,
          defects: Object.entries(dcount)
            .map(([defect_code, count]) => ({
              defect_code,
              name: ENAME[defect_code],
              count,
            }))
            .sort(
              (a, b) =>
                b.count - a.count || a.defect_code.localeCompare(b.defect_code),
            ),
          daily: Object.values(daily).sort((a, b) =>
            a.date < b.date ? -1 : 1,
          ),
        })
      }
      const seen = /^\/api\/calls\/(\d+)\/seen$/.exec(p)
      if (seen && m === 'PATCH') {
        if (me.role !== 'MANAGER')
          return send(403, {
            detail: '관리자만 호출을 접수 처리할 수 있습니다',
          })
        const c = calls.find((x) => x.call_id === Number(seen[1]))
        if (!c) return send(404, { detail: '호출을 찾을 수 없습니다' })
        if (!c.seen_at) c.seen_at = new Date().toISOString()
        return send(200, c)
      }
      if (p === '/api/inspections' && m === 'POST') {
        // 시연 단건 도착: 샘플 이름으로 정상/결함을 정해 판정을 하나 만든다 (모델 호출 없음)
        const { sample_id, process_id, image_no } = await readBody()
        if (!sample_id || !processes.some((pr) => pr.process_id === process_id))
          return send(422, { detail: 'sample_id·process_id 를 확인해 주세요' })
        if (!scope(me, process_id))
          return send(403, { detail: '담당 공정이 아닙니다' })
        return send(
          201,
          withActions(demoInspection(String(sample_id), process_id, image_no)),
        )
      }
      if (p === '/api/stream/status' && m === 'GET')
        return send(200, streamOut())
      if (p === '/api/stream/start' && m === 'POST') {
        if (stream.running)
          return send(409, { detail: '이미 스트림이 돌고 있습니다' })
        const { interval_sec, limit, process_ids } = await readBody()
        const sec = Number(interval_sec) || 5
        const ids =
          Array.isArray(process_ids) && process_ids.length
            ? process_ids
            : processes.map((pr) => pr.process_id)
        if (me.role !== 'MANAGER' && ids.some((id) => !scope(me, id)))
          return send(403, { detail: '담당 공정이 아닙니다' })
        Object.assign(stream, {
          running: true,
          interval_sec: sec,
          limit: limit ?? null,
          judged: 0,
          started_at: new Date().toISOString(),
          stopped_at: null,
          error: null,
          pids: ids,
        })
        let n = 0
        const samples = [
          '13_good_weld_butt/12-31-22-0018-00',
          '7_spatter/12-31-22-0001-09',
          'porosity_weld_10_10-30-22_plane_plate/10-30-22-0161-03',
          '13_good_weld_butt/12-31-22-0019-00',
          '13_undercut_1_03-20-23_BSK46/04-03-23-0001-05',
        ]
        stream.timer = setInterval(() => {
          const x = demoInspection(
            samples[n % samples.length],
            ids[n % ids.length],
            n % 5,
          )
          n++
          stream.judged++
          stream.last_inspection_id = x.inspection_id
          if (stream.limit && stream.judged >= stream.limit) stopStream()
        }, sec * 1000)
        return send(200, streamOut())
      }
      if (p === '/api/stream/stop' && m === 'POST') {
        stopStream()
        return send(200, streamOut())
      }
      if (p === '/api/inspections' && m === 'GET') {
        let list = inspections.filter((x) => scope(me, x.process_id))
        const since = url.searchParams.get('since_id')
        if (since !== null)
          list = list
            .filter((x) => x.inspection_id > Number(since))
            .sort((a, b) => a.inspection_id - b.inspection_id)
        const limit = Math.min(Number(url.searchParams.get('limit') || 50), 200)
        const offset = Number(url.searchParams.get('offset') || 0)
        res.setHeader('X-Total-Count', String(list.length))
        return send(200, list.slice(offset, offset + limit).map(withActions))
      }
      const one = /^\/api\/inspections\/(\d+)$/.exec(p)
      if (one && m === 'GET') {
        const x = inspections.find((i) => i.inspection_id === Number(one[1]))
        if (!x || !scope(me, x.process_id))
          return send(404, {
            detail: '판정을 찾을 수 없거나 담당 공정 밖입니다',
          })
        return send(200, withActions(x))
      }
      const act = /^\/api\/inspections\/(\d+)\/actions$/.exec(p)
      if (act && m === 'POST') {
        const x = inspections.find((i) => i.inspection_id === Number(act[1]))
        if (!x) return send(404, { detail: '판정을 찾을 수 없습니다' })
        if (!scope(me, x.process_id))
          return send(403, { detail: '담당 공정이 아닙니다' })
        const { content, result_status } = await readBody()
        if (typeof content !== 'string' || !content)
          return send(422, { detail: 'content' })
        const a = {
          action_id: nextAction++,
          inspection_id: x.inspection_id,
          content,
          result_status: result_status ?? null,
          performed_by: me.user_id,
          performed_at: new Date().toISOString(),
        }
        actions.push(a)
        const t = tasks.find((t) => t.inspection_id === x.inspection_id)
        if (t && t.status === 'NEW')
          Object.assign(t, {
            status: 'ACKNOWLEDGED',
            acknowledged_by: me.user_id,
            acknowledged_at: a.performed_at,
            ack_source: 'ACTION_SAVED',
          })
        return send(201, a)
      }
      if (p === '/api/samples' && req.method === 'GET')
        return send(200, [
          {
            sample_id: 'field/iphone5-41a',
            batch_id: 'iphone5-41a',
            category: 'good',
            image_paths: null,
            image_urls: [],
          },
        ])
      const img = /^\/api\/mock-images\/(\d+)(?:-(\d))?\.svg$/.exec(p)
      if (img) {
        res.writeHead(200, {
          'Content-Type': 'image/svg+xml',
          'Cache-Control': 'no-store',
        })
        return res.end(imageSvg(Number(img[1]), img[2] ? Number(img[2]) : 0))
      }
      return send(404, { detail: 'Mock only' })
    } catch (e) {
      return send(400, { detail: e.message })
    }
  })
  .listen(PORT, '127.0.0.1', () =>
    console.log(
      `Mock API: http://127.0.0.1:${PORT} — 계정은 preview/v82-preview-data.json 의 users, 비밀번호 1234`,
    ),
  )
