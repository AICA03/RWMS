const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const test = require('node:test')
const ts = require('typescript')

const source = fs.readFileSync(
  path.join(__dirname, '../src/api/noticeAudience.ts'),
  'utf8',
)
const { outputText } = ts.transpileModule(source, {
  compilerOptions: {
    module: ts.ModuleKind.CommonJS,
    target: ts.ScriptTarget.ES2023,
  },
})
class ApiError extends Error {
  constructor(status, message) {
    super(message)
    this.status = status
  }
}
const draft = { content: 'TEST', ends_at: null }
const notice = (notice_id, target_process_ids, extra = {}) => ({
  ...draft,
  notice_id,
  target_process_ids,
  closed_at: null,
  ...extra,
})
function api(apiRequest, legacy = {}) {
  const exports = {}
  const modules = {
    './client': { ApiError, apiRequest },
    './inspections': {
      ...legacy,
      isUnsupported: (e) =>
        e instanceof ApiError && [404, 405].includes(e.status),
    },
  }
  new Function('require', 'exports', outputText)((key) => modules[key], exports)
  return exports
}

test('구 서버는 전체 공지만 게시하며 RH, LH, RH+LH와 빈 선택을 전체로 전환하지 않는다', async () => {
  const sent = []
  const old = api(
    () => {
      throw new ApiError(404)
    },
    {
      listNotices: async () => [{ ...draft, notice_id: 1 }],
      createNotice: async (input) => {
        sent.push(input)
        return { ...draft, notice_id: 2 }
      },
    },
  )
  const board = await old.getNoticeBoard()
  assert.equal(board.scoped, false)
  assert.equal(board.notices[0].target_process_ids, null)
  for (const ids of [[1], [2], [1, 2], [], [3], [1, 1]]) {
    await assert.rejects(old.postBoardNotice(false, ids, draft))
  }
  assert.equal(sent.length, 0)
  await old.postBoardNotice(false, null, draft)
  assert.deepEqual(sent, [draft])
})

test('공정 지정은 별도 POST만 사용하고 서버 오류 후 전체 게시로 재시도하지 않는다', async () => {
  const captured = []
  const client = api(
    async (url, opts) => {
      captured.push([url, opts.method, JSON.parse(opts.body)])
      throw new ApiError(404)
    },
    { createNotice: () => assert.fail('전체 공지 경로 호출') },
  )
  await assert.rejects(client.postBoardNotice(true, [1, 2], draft))
  assert.deepEqual(captured, [
    ['/api/notices/scoped', 'POST', { ...draft, target_process_ids: [1, 2] }],
  ])
})

test('전체 + 담당 공지가 공존하고 권한 밖, 만료, 내린 공지는 제외한다', async () => {
  const rows = [
    notice(1, null),
    notice(2, [1]),
    notice(3, [2]),
    notice(4, [1, 2]),
    notice(4, [2, 1]),
    notice(5, null, { ends_at: '2000-01-01T00:00:00Z' }),
    notice(6, [1], { closed_at: '2000-01-01T00:00:00Z' }),
  ]
  const client = api(async (url) => {
    assert.equal(url, '/api/notices/scoped/current')
    return rows
  })
  assert.deepEqual(
    (await client.getCurrentNotices([1])).map((n) => n.notice_id),
    [1, 2, 4],
  )
  assert.deepEqual(
    (await client.getCurrentNotices([2])).map((n) => n.notice_id),
    [1, 3, 4],
  )
  assert.deepEqual(
    (await client.getCurrentNotices([])).map((n) => n.notice_id),
    [1],
  )
  assert.equal(client.sameNoticeAudience(null, [1, 2]), false)
  assert.equal(client.sameNoticeAudience([1, 2], [2, 1]), true)
})

test('구 서버의 작업자 전체 공지를 계속 표시하고 권한 오류·대상 미상 응답은 전체로 취급하지 않는다', async () => {
  const legacy = { getCurrentNotice: async () => ({ ...draft, notice_id: 7 }) }
  assert.deepEqual(
    await api(() => {
      throw new ApiError(405)
    }, legacy).getCurrentNotices([2]),
    [{ ...draft, notice_id: 7, target_process_ids: null }],
  )
  for (const fail of [
    async () => {
      throw new ApiError(403)
    },
    async () => [{ notice_id: 1 }],
    async () => [notice(8, [])],
    async () => [notice(8, [1, 1])],
    async () => [notice(8, [1]), notice(8, null)],
  ]) {
    await assert.rejects(api(fail, legacy).getCurrentNotices([1]))
  }
})
