const http = require('node:http')
const fs = require('node:fs')
const path = require('node:path')
const crypto = require('node:crypto')
const root = path.resolve(__dirname, '../dist')
const passwords = new Map()
const sessions = new Map()
const demoMode = process.env.DEMO_MODE === '1'
const fixture = JSON.parse(
  fs.readFileSync(__dirname + '/v82-preview-data.json', 'utf8'),
)
function demoStats(from, to) {
  const day = new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Seoul',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(new Date())
  const daily = []
  for (let i = 44; i >= 0; i--) {
    const d = new Date(day + 'T00:00:00Z')
    d.setUTCDate(d.getUTCDate() - i)
    const date = d.toISOString().slice(0, 10)
    if (date >= from && date <= to)
      daily.push({
        date,
        normal: 42 + (i % 15),
        defect: 3 + (i % 7),
        hold: 1 + (i % 3),
      })
  }
  const sum = (key) => daily.reduce((n, r) => n + r[key], 0)
  const normal = sum('normal'),
    defect = sum('defect'),
    hold = sum('hold')
  return {
    date_from: from,
    date_to: to,
    total: normal + defect + hold,
    normal,
    defect,
    hold,
    pending_tasks: Math.floor((defect + hold) / 2),
    daily,
    defects: [
      'Porosity',
      'Spatter',
      'Undercut',
      'Overlap',
      'Excessive_Convexity',
      'Excessive_Penetration',
      'Lack_of_Fusion',
      'Burnthrough',
      'Crater_Cracks',
    ].map((name, i) => ({
      name,
      defect_code: 'C0' + (i + 1),
      count: Math.floor(
        defect * [0.6, 0.45, 0.3, 0.2, 0.12, 0.1, 0.08, 0.05, 0.02][i],
      ),
    })),
  }
}
const mime = {
  '.js': 'text/javascript',
  '.css': 'text/css',
  '.svg': 'image/svg+xml',
  '.html': 'text/html',
  '.png': 'image/png',
}
http
  .createServer(async (req, res) => {
    const url = new URL(req.url, 'http://127.0.0.1:5187')
    const send = (status, data) => {
      res.writeHead(status, {
        'Content-Type': 'application/json',
        'Cache-Control': 'no-store',
      })
      res.end(JSON.stringify(data))
    }
    const token = (req.headers.cookie || '')
      .split(';')
      .map((x) => x.trim())
      .find((x) => x.startsWith('ui_preview_session='))
      ?.split('=')[1]
    if (url.pathname === '/__preview/accounts' && req.method === 'POST') {
      if (sessions.get(token)?.role !== 'MANAGER') return send(403, {})
      let body = ''
      for await (const chunk of req) {
        body += chunk
        if (body.length > 4096) return send(413, {})
      }
      let input
      try {
        input = JSON.parse(body)
      } catch {
        return send(400, {})
      }
      const { no, name, password, scope } = input
      if (
        !/^\d{8}$/.test(no) ||
        fixture.users.some((u) => u.no === no) ||
        typeof name !== 'string' ||
        !name.trim() ||
        /[<>&"']/.test(name) ||
        typeof password !== 'string' ||
        password.length < 4 ||
        !scope ||
        !Object.keys(scope).length ||
        !Object.entries(scope).every(
          ([l, ps]) =>
            ['A', 'B'].includes(l) &&
            Array.isArray(ps) &&
            ps.length &&
            ps.every((p) => ['1', '2', '3'].includes(p)),
        )
      )
        return send(422, {})
      const account = { no, name: name.trim(), role: 'worker', scope }
      fixture.users.push(account)
      passwords.set(no, password)
      return send(201, account)
    }
    if (url.pathname === '/__preview/v82-data') return send(200, fixture)
    if (url.pathname.startsWith('/api/')) {
      if (url.pathname === '/api/auth/me' && req.method === 'GET')
        return send(sessions.has(token) ? 200 : 401, sessions.get(token) || {})
      if (url.pathname === '/api/auth/login' && req.method === 'POST') {
        let body = ''
        for await (const chunk of req) {
          body += chunk
          if (body.length > 4096) return send(413, {})
        }
        let data
        try {
          data = JSON.parse(body)
        } catch {
          return send(400, {})
        }
        const aliases = {
          manager: '20150031',
          worker: '20240001',
          worker1: '20240001',
          worker2: '20240002',
        }
        const no = aliases[data.login_id] || data.login_id
        const account = fixture.users.find((u) => u.no === no)
        if (
          !account ||
          data.password !==
            (passwords.get(no) || (aliases[data.login_id] ? 'demo' : '1234'))
        )
          return send(401, {})
        const user = {
          user_id: fixture.users.indexOf(account) + 1,
          login_id: no,
          name: account.name,
          org: '시연',
          role: account.role === 'admin' ? 'MANAGER' : 'WORKER',
          demo_enabled: demoMode && account.role === 'admin',
          process_ids: account.scope
            ? Object.entries(account.scope).flatMap(([l, ps]) =>
                ps.map((p) => Number(p) + (l === 'B' ? 3 : 0)),
              )
            : [],
        }
        const id = crypto.randomUUID()
        sessions.set(id, user)
        res.setHeader(
          'Set-Cookie',
          `ui_preview_session=${id}; HttpOnly; SameSite=Strict; Path=/; Max-Age=3600`,
        )
        return send(200, user)
      }
      if (url.pathname === '/api/auth/logout' && req.method === 'POST') {
        sessions.delete(token)
        res.setHeader(
          'Set-Cookie',
          'ui_preview_session=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0',
        )
        res.writeHead(204)
        return res.end()
      }
      if (!sessions.has(token)) return send(401, {})
      if (
        (url.pathname === '/api/inspections' && req.method === 'POST') ||
        url.pathname.startsWith('/api/stream/')
      ) {
        if (!demoMode || sessions.get(token).role !== 'MANAGER')
          return send(403, {
            detail: '시연 모드의 관리자만 사용할 수 있습니다.',
          })
      }
      if (url.pathname === '/api/stats') {
        const from = url.searchParams.get('date_from'),
          to = url.searchParams.get('date_to')
        if (!from || !to || from > to) return send(422, {})
        return send(200, demoStats(from, to))
      }
      if (url.pathname === '/api/calls')
        return send(200, [
          {
            call_id: 1,
            requested_by: 2,
            inspection_id: 101,
            process_id: 1,
            requested_at: new Date().toISOString(),
            seen_at: null,
          },
          {
            call_id: 2,
            requested_by: 3,
            inspection_id: null,
            process_id: 2,
            requested_at: new Date(Date.now() - 3600000).toISOString(),
            seen_at: new Date().toISOString(),
          },
        ])
      return send(404, { detail: 'Preview only' })
    }
    if (req.method !== 'GET') return send(405, {})
    const candidate = path.resolve(root, '.' + url.pathname)
    if (!candidate.startsWith(path.resolve(root) + path.sep)) {
      if (url.pathname !== '/') return send(403, {})
    }
    let file = candidate
    if (!fs.existsSync(file) || !fs.statSync(file).isFile())
      file = path.join(root, 'index.html')
    let content = fs.readFileSync(file)
    if (file.endsWith('.html'))
      content = content
        .toString()
        .replace('</head>', '<meta name="ui-preview" content="v82"></head>')
    res.writeHead(200, {
      'Content-Type': mime[path.extname(file)] || 'application/octet-stream',
      'Cache-Control': 'no-store',
    })
    res.end(content)
  })
  .listen(5187, '127.0.0.1', () =>
    console.log('Preview: http://127.0.0.1:5187 — v82 관리자 20150031 / 1234'),
  )
