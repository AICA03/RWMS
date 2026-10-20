// 분석 결과 화면 확인용 모의 백엔드 (2026-10-19).
// 실제 FastAPI 를 띄울 수 없을 때 v82-preview-data.json 의 171건을 backend/app/schemas 모양으로 돌려준다.
// 실행: node preview/mock-api.cjs  → http://127.0.0.1:8000 (npm run dev 의 /api 프록시 기본 대상)
// 저장·호출 변경은 서버 메모리에만 남고 재시작하면 초기화된다. 실제 서버·DB 검증을 대신하지 않는다.
const http = require('node:http')
const crypto = require('node:crypto')
const fixture = require('./v82-preview-data.json')

const PORT = Number(process.env.MOCK_API_PORT || 8000)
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
}
const STATUS = { ok: 'NORMAL', ng: 'DEFECT', hold: 'HOLD' }
const processes = ['A', 'B'].flatMap((line, li) =>
  [1, 2, 3].map((no) => ({
    process_id: li * 3 + no,
    line_code: line,
    process_no: no,
    name: null,
  })),
)
const processIdOf = (line, proc) =>
  (line.startsWith('B') ? 3 : 0) + Number(proc)
const users = fixture.users.map((u, i) => ({
  user_id: i + 1,
  login_id: u.no,
  name: u.name,
  org: '시연',
  role: u.role === 'admin' ? 'MANAGER' : 'WORKER',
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
    defects: Object.entries(r.p).map(([name, v]) => ({
      defect_code: DCODE[name],
      name: ENAME[DCODE[name]],
      probability: v / 100,
      is_over_threshold: v >= fixture.cut,
    })),
    image_urls: [`/api/mock-images/${id}.svg`],
    stub_note: null,
  })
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
function imageSvg(id) {
  const seed = id % 7
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 440"><rect width="800" height="440" fill="#4a4e55"/><rect y="150" width="800" height="140" fill="#6c7079"/><path d="M0 220 ${Array.from({ length: 40 }, (_, i) => `Q${i * 20 + 10} ${190 + ((i + seed) % 3) * 20} ${i * 20 + 20} 220`).join(' ')}" stroke="#9aa0a8" stroke-width="26" fill="none" stroke-linecap="round"/><text x="24" y="40" fill="#d7d9dd" font-size="22" font-family="sans-serif">모의 용접부 이미지 W-${id}</text></svg>`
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
        if (body.length > 8192) throw new Error('too large')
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
        return send(200, u)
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
      if (p === '/api/auth/me') return send(200, me)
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
          process_ids: [...new Set(process_ids)].sort((a, b) => a - b),
          created_at: new Date().toISOString(),
        }
        users.push(u)
        passwords.set(login_id, password)
        return send(201, u)
      }
      const upd =
        p.startsWith('/api/users/') && m === 'PATCH'
          ? users.find((u) => String(u.user_id) === p.split('/')[3])
          : null
      if (p.startsWith('/api/users/') && m === 'PATCH') {
        if (me.role !== 'MANAGER')
          return send(403, { detail: '근무자 관리는 관리자만 할 수 있습니다' })
        if (!upd) return send(404, { detail: '근무자를 찾을 수 없습니다' })
        const { process_ids } = await readBody()
        if (
          !Array.isArray(process_ids) ||
          process_ids.some(
            (id) => !processes.some((pr) => pr.process_id === id),
          )
        )
          return send(422, { detail: '없는 공정입니다' })
        upd.process_ids = [...new Set(process_ids)].sort((a, b) => a - b)
        return send(200, upd)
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
      const img = /^\/api\/mock-images\/(\d+)\.svg$/.exec(p)
      if (img) {
        res.writeHead(200, {
          'Content-Type': 'image/svg+xml',
          'Cache-Control': 'no-store',
        })
        return res.end(imageSvg(Number(img[1])))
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
