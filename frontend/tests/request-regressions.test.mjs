import { after, afterEach, test } from 'node:test'
import assert from 'node:assert/strict'
import { mkdtemp, readFile, writeFile, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'
import ts from 'typescript'

const temp = await mkdtemp(join(tmpdir(), 'rwms-request-test-'))
for (const name of ['client', 'inspections']) {
  const source = await readFile(
    new URL(`../src/api/${name}.ts`, import.meta.url),
    'utf8',
  )
  const code = ts
    .transpileModule(source, {
      compilerOptions: {
        module: ts.ModuleKind.ESNext,
        target: ts.ScriptTarget.ES2022,
      },
    })
    .outputText.replace("from './client'", "from './client.mjs'")
    .replace('import.meta.env.VITE_API_BASE_URL', 'undefined')
  await writeFile(join(temp, `${name}.mjs`), code)
}
const api = await import(pathToFileURL(join(temp, 'inspections.mjs')))
const client = await import(pathToFileURL(join(temp, 'client.mjs')))
const realFetch = globalThis.fetch
const realTimeout = AbortSignal.timeout
const json = (data, total) =>
  new Response(JSON.stringify(data), {
    headers: total === undefined ? {} : { 'X-Total-Count': String(total) },
  })
afterEach(() => {
  globalThis.fetch = realFetch
  AbortSignal.timeout = realTimeout
})
after(() => rm(temp, { recursive: true, force: true }))

test('1,000건 밖의 기록까지 페이지를 순차 조회한다', async () => {
  const rows = Array.from({ length: 1101 }, (_, i) => ({
    inspection_id: i + 1,
  }))
  const offsets = []
  let active = 0
  globalThis.fetch = async (url) => {
    const q = new URL(url, 'http://localhost').searchParams
    const offset = Number(q.get('offset'))
    offsets.push(offset)
    assert.equal(++active, 1, '전체 페이지를 동시에 요청하면 안 됨')
    await new Promise((resolve) => setTimeout(resolve, 1))
    active--
    return json(rows.slice(offset, offset + 200), rows.length)
  }
  const found = await api.listInspections(new AbortController().signal)
  assert.equal(found.length, 1101)
  assert.equal(found.at(-1).inspection_id, 1101)
  assert.deepEqual(offsets, [0, 200, 400, 600, 800, 1000])
})

test('전체 건수가 페이지 경계와 같으면 빈 페이지를 추가 요청하지 않는다', async () => {
  let calls = 0
  globalThis.fetch = async () => {
    calls++
    return json(
      Array.from({ length: 200 }, (_, i) => ({ inspection_id: i + 1 })),
      200,
    )
  }
  assert.equal(
    (await api.listInspections(new AbortController().signal)).length,
    200,
  )
  assert.equal(calls, 1)
})

test('판정 ID는 중복을 제거하고 최대 200개씩 순차 묶음 조회한다', async () => {
  assert.equal(typeof api.getInspections, 'function', '묶음 조회 함수가 필요함')
  const sizes = []
  globalThis.fetch = async (url) => {
    const u = new URL(url, 'http://localhost')
    assert.equal(u.pathname, '/api/inspections')
    const ids = u.searchParams.get('ids').split(',').map(Number)
    assert.equal(u.searchParams.get('limit'), '200')
    sizes.push(ids.length)
    return json(
      ids.map((inspection_id) => ({ inspection_id })),
      ids.length,
    )
  }
  const ids = Array.from({ length: 405 }, (_, i) => i + 1)
  const rows = await api.getInspections(
    [...ids, 1, 2],
    new AbortController().signal,
  )
  assert.equal(rows.length, 405)
  assert.deepEqual(sizes, [200, 200, 5])
})

function slowResponse(delay) {
  // 실제 타이머와 취소 신호를 사용하되 1초를 1ms로 줄인다.
  AbortSignal.timeout = (ms) => realTimeout(ms / 1000)
  globalThis.fetch = (_url, options) =>
    new Promise((resolve, reject) => {
      const timer = setTimeout(() => resolve(json({ ok: true })), delay)
      options.signal.addEventListener(
        'abort',
        () => {
          clearTimeout(timer)
          reject(options.signal.reason)
        },
        { once: true },
      )
    })
}
test('오래 걸리는 보고서 생성은 일반 요청 제한 이후에도 응답을 받는다', async () => {
  slowResponse(90)
  assert.deepEqual(await api.createReport('quality', {}), { ok: true })
})
test('번역 저장·음성 인식은 15초가 지나도 서버 응답을 기다린다', async () => {
  slowResponse(25)
  for (const run of [
    () => api.saveAction(7, '정상', 'test', ''),
    () =>
      api.createKnowhow({ title: 'test', content: 'test', defect_codes: [] }),
    () =>
      api.updateKnowhow(7, {
        title: 'test',
        content: 'test',
        defect_codes: [],
      }),
    () => api.transcribeAudio(new Blob(['audio'], { type: 'audio/webm' })),
  ])
    assert.deepEqual(await run(), { ok: true })
})
test('일반 조회는 계속 15초 제한을 적용하고 시간 초과를 구분한다', async () => {
  slowResponse(25)
  await assert.rejects(
    () => client.apiRequest('/api/processes'),
    (e) => e.name === 'ApiTimeoutError',
  )
})
test('화면이 취소한 요청은 시간 초과로 바꾸지 않는다', async () => {
  slowResponse(90)
  const controller = new AbortController()
  const request = client.apiRequest('/api/processes', {
    signal: controller.signal,
  })
  controller.abort()
  await assert.rejects(request, (e) => e.name === 'AbortError')
})
test('요청별 대기 옵션을 fetch 옵션으로 흘리지 않는다', async () => {
  globalThis.fetch = async (_url, options) => {
    assert.equal('timeoutMs' in options, false)
    assert.equal(options.credentials, 'include')
    return json({ ok: true })
  }
  assert.deepEqual(
    await client.apiRequest('/api/processes', { timeoutMs: 40000 }),
    { ok: true },
  )
})
