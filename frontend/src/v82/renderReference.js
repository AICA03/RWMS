// v82 원본의 표시 계산과 마크업을 보존합니다. 연결되지 않은 DOM에서만 계산하며 실제 DOM은 React가 렌더링합니다.
import templates from './templates.json'
import PAST from './past.json'
import { statusPie } from './statusPie.js'
export function renderReference(kind, state) {
  const host = globalThis.document.createElement('div')
  host.innerHTML =
    '<span id="badge"></span>' + Object.values(templates).join('')
  const document = {
    getElementById: (id) => host.querySelector('#' + id),
    querySelectorAll: (s) => host.querySelectorAll(s),
    activeElement: null,
  }
  const $ = document.getElementById
  const window = { AUTH_USER: state.user, statusPie }
  const escape = (v) =>
    String(v ?? '').replace(
      /[&<>"']/g,
      (c) =>
        ({
          '&': '&amp;',
          '<': '&lt;',
          '>': '&gt;',
          '"': '&quot;',
          "'": '&#39;',
        })[c],
    )
  const RECORDS = state.records.map((r) => ({
      ...r,
      memo: r.memo
        ? { ...r.memo, text: escape(r.memo.text), by: escape(r.memo.by) }
        : null,
    })),
    DEFECTS = state.defects,
    CUT = 80,
    DCODE = {
      기공: 'C01',
      스패터: 'C02',
      언더컷: 'C03',
      오버랩: 'C04',
      과볼록: 'C05',
      과용입: 'C06',
      '융합 불량': 'C07',
      용락: 'C08',
      '크레이터 균열': 'C09',
    },
    ST = {
      ok: {
        name: '정상',
        dot: '#65d69a',
        fg: '#82e3b0',
        bg: '#1d3026',
        bd: '#355947',
        line: '#65d69a',
        soft: '#1c2721',
      },
      ng: {
        name: '결함',
        dot: '#ff8077',
        fg: '#ff9b93',
        bg: '#352522',
        bd: '#663e39',
        line: '#ff8077',
        soft: '#2a211f',
      },
      hold: {
        name: '판단 보류',
        dot: '#efb858',
        fg: '#f2c777',
        bg: '#332c1f',
        bd: '#625036',
        line: '#efb858',
        soft: '#29251e',
      },
    }
  let cur = state.id || RECORDS[0]?.id,
    img = state.img || 1,
    NIMG = 5,
    dTab = state.tab || 'img',
    dEdit = !!state.edit,
    needOpen = !!state.needOpen,
    jSnap = null
  const rec = (id) => RECORDS.find((r) => r.id === id),
    qBanner = $('qBanner'),
    needInline = $('needInline'),
    closeJudge = () => {
      $('judgePanel').hidden = true
    }
  function pad(n) {
    return (n < 10 ? '0' : '') + n
  }
  function stampNow() {
    var d = new Date()
    return (
      d.getFullYear() +
      '-' +
      pad(d.getMonth() + 1) +
      '-' +
      pad(d.getDate()) +
      ' ' +
      pad(d.getHours()) +
      ':' +
      pad(d.getMinutes())
    )
  }
  function who() {
    var u = window.AUTH_USER
    return u ? u.no + ' ' + u.name : '-'
  }
  function where(r) {
    return r.line + ' ' + r.proc + '공정'
  }
  function inScope(r) {
    var u = window.AUTH_USER
    if (!u || u.role === 'admin') return true
    var sc = u.scope[r.line[0]]
    return !!sc && sc.indexOf(r.proc) >= 0
  }
  function SCOPED() {
    return RECORDS.filter(inScope)
  }
  function taskState(r) {
    return r.memo ? '조치 완료' : r.confirmed ? '확인됨' : '새 알림'
  }
  function queue() {
    return SCOPED()
      .filter(function (r) {
        return window.AUTH_USER?.role === 'admin'
          ? !!r.callAdmin && !r.callAdmin.completed
          : r.model !== 'ok' && !r.memo
      })
      .sort(function (a, b) {
        return a.id < b.id ? -1 : 1
      })
  }
  function sorted(r) {
    return Object.keys(r.p)
      .map(function (k) {
        return [k, r.p[k]]
      })
      .sort(function (a, b) {
        return b[1] - a[1]
      })
  }
  function overCount(r) {
    var n = 0
    for (var k in r.p) if (r.p[k] >= CUT) n++
    return n
  }
  function md(d) {
    var p = d.split('-')
    return +p[1] + '/' + +p[2]
  }
  function bars(list, color, size) {
    var big = size !== 'sm'
    var h = big ? 11 : 13,
      nameW = big ? 66 : 74,
      valW = big ? 42 : 34
    var out = '',
      cut = false
    list.forEach(function (row) {
      var over = row[1] >= CUT
      if (!over && !cut && size === 'sm') {
        out +=
          '<div style="height:1px; background:var(--divider); margin:3px 0;"></div>'
        cut = true
      }
      var c = over ? color : '#a0a0a0'
      var fg = over ? '#e5e7eb' : '#a0a0a0'
      var w = over ? '600' : '400'
      out +=
        '<div style="display:flex; align-items:center; gap:' +
        (big ? 12 : 9) +
        'px;">' +
        '<span style="width:' +
        nameW +
        'px; font-size:' +
        (big ? 14 : 12) +
        'px; color:' +
        fg +
        '; font-weight:' +
        (over ? '700' : '400') +
        '; letter-spacing:-0.01em;">' +
        row[0] +
        '</span>' +
        '<div style="position:relative; flex:1; height:' +
        h +
        'px; background:var(--surface); border:1px solid var(--border);">' +
        '<div style="position:absolute; top:0; bottom:0; left:0; width:' +
        row[1] +
        '%; background:' +
        c +
        ';"></div>' +
        '<div style="position:absolute; top:-4px; bottom:-4px; left:' +
        CUT +
        '%; width:2px; background:var(--ink);"></div>' +
        '</div>' +
        '<span class="mono" style="width:' +
        valW +
        'px; text-align:right; font-size:' +
        (big ? 15 : 13) +
        'px; color:' +
        fg +
        '; font-weight:' +
        (over ? '700' : '400') +
        ';">' +
        row[1] +
        '%</span>' +
        '</div>'
    })
    return out
  }
  function arcs(list, color) {
    var W = 142,
      H = 86,
      CX = 71,
      CY = 72,
      R = 53,
      SW = 12
    var LEN = Math.PI * R
    var d =
      'M ' +
      (CX - R) +
      ' ' +
      CY +
      ' A ' +
      R +
      ' ' +
      R +
      ' 0 0 1 ' +
      (CX + R) +
      ' ' +
      CY
    var out = '<div class="probability-gauges">'
    list.forEach(function (row) {
      var over = row[1] >= CUT
      var c = over ? color : 'var(--disabled)'
      var fg = over ? 'var(--ink)' : 'var(--muted)'
      var v = (LEN * row[1]) / 100
      var th = ((180 - CUT * 1.8) * Math.PI) / 180
      var r1 = R - SW / 2 - 3,
        r2 = R + SW / 2 + 3
      out +=
        '<div style="flex:1; display:flex; flex-direction:column; align-items:center; gap:4px;">' +
        '<svg width="' +
        W +
        '" height="' +
        H +
        '" viewBox="0 0 ' +
        W +
        ' ' +
        H +
        '" role="img" aria-label="' +
        row[0] +
        ' ' +
        row[1] +
        '퍼센트">' +
        '<path d="' +
        d +
        '" fill="none" stroke="#2b3746" stroke-width="' +
        SW +
        '" stroke-linecap="butt"/>' +
        '<path d="' +
        d +
        '" fill="none" stroke="' +
        c +
        '" stroke-width="' +
        SW +
        '" stroke-linecap="butt"' +
        ' stroke-dasharray="' +
        v.toFixed(1) +
        ' ' +
        (LEN - v + 1).toFixed(1) +
        '"/>' +
        '<line x1="' +
        (CX + r1 * Math.cos(th)).toFixed(1) +
        '" y1="' +
        (CY - r1 * Math.sin(th)).toFixed(1) +
        '"' +
        ' x2="' +
        (CX + r2 * Math.cos(th)).toFixed(1) +
        '" y2="' +
        (CY - r2 * Math.sin(th)).toFixed(1) +
        '"' +
        ' stroke="#e5e7eb" stroke-width="2"/>' +
        '<text x="' +
        CX +
        '" y="' +
        (CY - 6) +
        '" text-anchor="middle" font-family="IBM Plex Mono,monospace"' +
        ' font-size="23" font-weight="' +
        (over ? '700' : '400') +
        '" fill="' +
        fg +
        '">' +
        row[1] +
        '%</text>' +
        '</svg>' +
        '<span style="font-size:16px; font-weight:' +
        (over ? '700' : '400') +
        '; color:' +
        fg +
        ';">' +
        row[0] +
        '</span>' +
        '</div>'
    })
    return out + '</div>'
  }
  function renderCard() {
    var r = rec(cur),
      s = ST[r.st],
      top3 = sorted(r).slice(0, 3),
      n = overCount(r)
    var note = r.memo
      ? '<strong>사람이 ' +
        ro(r.memo.judge) +
        ' 확정</strong>' +
        ' &middot; ' +
        r.memo.at
      : r.st === 'ok'
        ? '알림 없이 이력 저장 &middot; 사람이 할 일 없음'
        : r.st === 'ng'
          ? '<strong>기준 초과 ' +
            n +
            '건</strong> &mdash; 결함으로 확정되었습니다'
          : '<strong>' +
            n +
            '건이 동시에 기준을 넘어</strong> 모델이 하나로 좁히지 못했습니다'
    var head =
      r.st === 'ok'
        ? '기준을 넘은 결함 0건 &mdash; 상위 3건'
        : r.st === 'ng'
          ? '기준 초과 ' + n + '건 &mdash; 상위 3건'
          : '기준 초과 ' + n + '건 &mdash; 상위 3건 모두 높음'
    $('card').style.border = '2px solid ' + s.line
    $('card').innerHTML =
      '<div style="padding:16px 18px; background:' +
      s.bg +
      '; border-bottom:1px solid ' +
      s.bd +
      '; display:flex; align-items:center; justify-content:space-between;">' +
      '<div style="display:flex; align-items:center; gap:9px;">' +
      '<span style="width:13px; height:13px; border-radius:50%; background:' +
      s.dot +
      ';"></span>' +
      '<span style="font-size:23px; font-weight:700; color:' +
      s.fg +
      '; letter-spacing:0.02em;">' +
      s.name +
      '</span>' +
      '</div>' +
      '<div style="display:flex; align-items:center; gap:14px;">' +
      '<span class="btn2 hit" data-act="detail"><svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#e5e7eb" stroke-width="1.8"><path d="M1.5 12s4-7 10.5-7 10.5 7 10.5 7-4 7-10.5 7S1.5 12 1.5 12z"></path><circle cx="12" cy="12" r="3"></circle></svg>상세 보기</span>' +
      '</div></div>' +
      '<div style="padding:16px 18px; display:flex; flex-direction:column; gap:12px;">' +
      '<div style="font-size:15px; font-weight:600;">' +
      head +
      '</div>' +
      bars(top3, s.dot, 'lg') +
      '<div style="text-align:right; font-size:15px; color:var(--muted);">막대 위 눈금 = 표시 기준 ' +
      CUT +
      '%</div>' +
      '<div class="hit" data-act="probs" style="border:1.5px solid var(--secondary); padding:8px 10px; display:flex; justify-content:space-between; align-items:center;">' +
      '<span style="font-size:15px;">전체 결함 9종 확률 보기</span><span style="font-size:15px; color:var(--secondary);">▾</span></div>' +
      '</div>' +
      '<div style="padding:12px 18px; border-top:1px solid ' +
      s.bd +
      '; background:' +
      s.soft +
      '; font-size:15px; color:' +
      s.fg +
      '; line-height:1.5;">' +
      note +
      '</div>'
  }
  function renderLog() {
    var out = ''
    SCOPED()
      .slice(0, 5)
      .forEach(function (r) {
        var s = ST[r.st],
          on = r.id === cur
        out +=
          '<div class="rowhit" data-go="' +
          r.id +
          '" style="display:flex; align-items:center; gap:7px; padding:12px 12px 12px ' +
          (on ? '11' : '14') +
          'px; border-bottom:1px solid var(--surface);' +
          ' background:' +
          s.bg +
          ';' +
          '">' +
          '<span style="width:11px; height:11px; border-radius:50%; background:' +
          s.dot +
          '; flex-shrink:0;"></span>' +
          '<span style="width:66px; flex-shrink:0; font-size:16px; color:' +
          s.fg +
          '; font-weight:' +
          (on ? '700' : '600') +
          ';">' +
          s.name +
          '</span>' +
          '<span class="mono" style="width:80px; flex-shrink:0; font-size:16px; font-weight:' +
          (on ? '700' : '500') +
          ';">' +
          r.id +
          '</span>' +
          '<span style="width:70px; flex-shrink:0; font-size:15px; white-space:nowrap; ' +
          actStyle(actOf(r)) +
          '">' +
          actOf(r) +
          '</span>' +
          '<span style="flex:1; min-width:8px;"></span>' +
          '<span class="mono" style="font-size:15px; color:var(--disabled); flex-shrink:0;">' +
          md(r.date) +
          '</span>' +
          '<span class="mono" style="font-size:16px; color:' +
          (on ? 'var(--secondary)' : 'var(--muted)') +
          '; flex-shrink:0;">' +
          r.time +
          '</span>' +
          (on
            ? '<span style="font-size:15px; color:#222d3b; background:var(--secondary); padding:2px 6px; flex-shrink:0;">현재</span>'
            : '<span style="width:26px; height:22px; border:1px solid var(--secondary); background:#222d3b; display:inline-flex; align-items:center; justify-content:center; flex-shrink:0;"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="#dfdfdf" stroke-width="1.7"><path d="M1.5 12s4-7 10.5-7 10.5 7 10.5 7-4 7-10.5 7S1.5 12 1.5 12z"></path><circle cx="12" cy="12" r="3"></circle></svg></span>') +
          '</div>'
      })
    $('log').innerHTML = out
    $('logCount').textContent = '최근 5건 · 최신순'
    var on = $('log').querySelector('[data-go="' + cur + '"]')
    if (on) on.scrollIntoView({ block: 'nearest' })
  }
  function renderBar() {
    var r = rec(cur)
    var auto = r.st === 'ok' && !r.memo
    if (auto) closeJudge()
    else $('judgePanel').hidden = false
    // 관리자 호출(FR-27): 요청됨 표시만 — 접수·완료 방식은 B-9 미정
    $('hCall').innerHTML = r.callAdmin
      ? '<span style="border:1px solid var(--disabled); color:var(--disabled); padding:5px 12px; font-size:15px; cursor:default;">관리자 호출 요청됨 · ' +
        r.callAdmin.at.slice(11) +
        '</span>'
      : '<span class="ghost hit" data-act="call" style="border:1px solid var(--secondary); padding:5px 12px; font-size:15px;">관리자 호출</span>'
    $('bar').innerHTML = ''
  }
  function renderNotify() {
    if (window.AUTH_USER?.role === 'admin') {
      if (window.renderAdminCallNotifications)
        window.renderAdminCallNotifications()
      return
    }
    var tasks = SCOPED().filter(function (r) {
      return r.model !== 'ok'
    })
    var byState = function (st) {
      return tasks.filter(function (r) {
        return taskState(r) === st
      })
    }
    var fresh = byState('새 알림')
    var open = fresh.length + byState('확인됨').length // 확인 필요 작업·판정 전과 같은 수
    $('badge').textContent = open
    $('badge').style.display = open ? 'flex' : 'none'
    $('nfCount').textContent = '미처리 ' + open + ' · 새 알림 ' + fresh.length
    var groups = [
      ['새 알림', fresh],
      ['확인됨', byState('확인됨')],
      ['조치 완료', byState('조치 완료')],
    ]
    var out = ''
    groups.forEach(function (g) {
      if (!g[1].length) return
      var head = g[0] === '새 알림' ? ST.ng.bg : '#2b3746'
      out +=
        '<div style="padding:7px 14px; background:' +
        head +
        '; font-size:15px; font-weight:600; color:var(--secondary); border-bottom:1px solid var(--divider);">' +
        g[0] +
        ' ' +
        g[1].length +
        '건</div>'
      g[1].forEach(function (r) {
        var s = ST[r.st],
          st = taskState(r),
          dim = st !== '새 알림'
        var top = sorted(r).slice(0, 3)
        var sub =
          where(r) +
          ' · ' +
          (r.st === 'hold'
            ? '기준 초과 ' + overCount(r) + '건'
            : DCODE[top[0][0]] + ' ' + top[0][0] + ' ' + top[0][1] + '%')
        var right =
          st === '새 알림'
            ? '<span class="hit" data-confirm="' +
              r.id +
              '" title="확인 처리 (되돌릴 수 없음)" style="border:1px solid var(--secondary); color:var(--secondary); padding:3px 9px; font-size:15px; flex-shrink:0;">확인</span>'
            : '<span style="font-size:15px; color:var(--muted); flex-shrink:0;">' +
              (r.memo
                ? '조치 완료'
                : '확인 ' + (r.confirmed.by || '').split(' ')[0]) +
              '</span>'
        out +=
          '<div class="rowhit" data-go="' +
          r.id +
          '" style="display:flex; align-items:center; gap:9px; padding:10px 14px; border-bottom:1px solid var(--surface);' +
          (dim ? ' opacity:0.6;' : ' border-left:3px solid ' + s.line + ';') +
          '">' +
          '<span style="width:9px; height:9px; border-radius:50%; background:' +
          s.dot +
          '; flex-shrink:0;"></span>' +
          '<div style="flex:1; min-width:0;">' +
          '<div style="font-size:15px;"><strong style="color:' +
          s.fg +
          ';">' +
          s.name +
          '</strong> <span class="mono" style="font-weight:600;">' +
          r.id +
          '</span></div>' +
          '<div style="font-size:15px; color:var(--muted); margin-top:2px;">' +
          sub +
          '</div>' +
          '</div>' +
          '<span class="mono" style="font-size:15px; color:var(--muted); flex-shrink:0;">' +
          md(r.date) +
          ' ' +
          r.time +
          '</span>' +
          right +
          '</div>'
      })
    })
    $('nfBody').innerHTML =
      out ||
      '<div style="padding:18px; text-align:center; font-size:15px; color:var(--disabled);">담당 공정에 TASK 없음</div>'
  }
  function renderNeedInline() {
    var need = queue()
    $('needInlineCount').textContent = need.length
    needInline.classList.toggle('clear', !need.length)
    $('needInlineList').innerHTML =
      need
        .map(function (r) {
          return (
            '<button class="need-row" data-go="' +
            r.id +
            '"><span class="dot ' +
            r.st +
            '"></span><span class="id">' +
            r.id +
            '</span><span class="st ' +
            r.st +
            '">' +
            ST[r.st].name +
            '</span><span class="wh">' +
            r.line +
            ' ' +
            r.proc +
            '공정 · ' +
            r.time +
            ' · ' +
            taskState(r) +
            '</span><span class="go" aria-hidden="true">결과 보기 &rarr;</span></button>'
          )
        })
        .join('') || '<p class="empty">확인 필요 작업 없음</p>'
  }
  function renderBanner() {
    var q = queue(),
      n = q.length
    if (!n) {
      qBanner.style.display = 'none'
      needInline.hidden = true
      needOpen = false
      return
    }
    needInline.hidden = !needOpen
    if (needOpen) renderNeedInline()
    var idx = q.findIndex(function (r) {
        return r.id === cur
      }),
      isFront = idx >= 0
    var prev = isFront && idx > 0 ? q[idx - 1].id : null
    var next = isFront ? q[idx + 1] && q[idx + 1].id : q[0].id
    qBanner.style.display = 'flex'
    qBanner.innerHTML =
      '<span>' +
      (isFront
        ? '지금 처리 중 · <b>' + cur + '</b>'
        : '담당 공정에 처리할 건이 있습니다') +
      '</span>' +
      '<span style="color:' +
      ST.ng.fg +
      ';">대기 <b>' +
      n +
      '</b>건</span>' +
      '<span style="flex:1;"></span>' +
      (prev
        ? '<span class="hit" data-go="' +
          prev +
          '" style="color:var(--link);">&larr; 이전</span>'
        : '<span style="color:var(--disabled); cursor:default;">&larr; 이전</span>') +
      '<span style="color:var(--divider);">|</span>' +
      (next
        ? '<span class="hit" data-go="' +
          next +
          '" style="color:var(--link);">다음 &rarr;</span>'
        : '<span style="color:var(--disabled); cursor:default;">다음 &rarr;</span>')
  }
  function renderPopups() {
    var r = rec(cur),
      s = ST[r.st],
      list = sorted(r),
      top3 = list.slice(0, 3)

    $('pId').textContent = r.id
    $('pRows').innerHTML = bars(list, s.dot, 'sm')

    $('dId').textContent = r.id
    $('dSub').textContent = where(r) + ' · ' + r.date + ' ' + r.time
    // ---- [v7] 요약 띠 ----
    var done = !!r.memo
    var noteBg = done ? ST.ok.bg : ST.hold.bg,
      noteBd = done ? ST.ok.bd : ST.hold.bd
    var noteFg = done ? ST.ok.fg : ST.hold.fg
    $('dHero').innerHTML =
      '<div style="border:1.5px solid ' +
      s.bd +
      '; background:' +
      s.bg +
      '; display:flex; align-items:stretch;">' +
      '<div style="display:flex; align-items:center; gap:11px; padding:14px 20px;">' +
      '<span style="width:14px; height:14px; border-radius:50%; background:' +
      s.dot +
      ';"></span>' +
      '<span style="font-size:28px; font-weight:700; color:' +
      s.fg +
      ';">' +
      s.name +
      '</span></div>' +
      '<div style="width:1px; background:' +
      s.bd +
      ';"></div>' +
      '<div style="flex:1; min-width:0; padding:11px 20px; display:flex; flex-direction:column; justify-content:center; gap:3px;">' +
      '<span style="font-size:15px; color:var(--secondary);">주요 감지 결함</span>' +
      '<span style="font-size:16px; font-weight:700; color:var(--ink);">' +
      top3
        .map(function (t) {
          return (
            t[0] +
            ' <span class="mono" style="color:' +
            (t[1] >= CUT ? s.fg : 'var(--muted)') +
            ';">' +
            t[1] +
            '%</span>'
          )
        })
        .join(
          ' <span style="color:var(--disabled); font-weight:400;">·</span> ',
        ) +
      '</span></div>' +
      '<div style="display:flex; align-items:center; gap:11px; padding:12px 20px; background:' +
      noteBg +
      '; border-left:1.5px solid ' +
      noteBd +
      ';">' +
      '<span style="width:22px; height:22px; border-radius:50%; background:' +
      noteFg +
      '; color:#222d3b; font-size:15px; font-weight:700; display:flex; align-items:center; justify-content:center; flex-shrink:0;">' +
      (done ? '&#10003;' : '!') +
      '</span>' +
      '<span style="display:flex; flex-direction:column; gap:2px;">' +
      '<span style="font-size:16px; font-weight:700; color:' +
      noteFg +
      ';">' +
      (done ? '작업자 판정 완료' : '작업자 판정 미완료') +
      '</span>' +
      '<span style="font-size:15px; color:var(--secondary);">' +
      (done
        ? r.memo.judge + ' 확정 · ' + r.memo.at
        : '최종 판단 후 조치해 주세요.') +
      '</span>' +
      '</span></div>' +
      '</div>'

    // ---- [v7] 주요 감지 결함 (상위 3건) ----
    $('dOver').textContent = '기준 초과 ' + overCount(r) + '건 / 전체 9종'
    $('dTop3').innerHTML =
      '<div style="position:relative; margin-bottom:10px; text-align:right; font-size:15px; color:var(--muted);">판단 기준 ' +
      CUT +
      '%</div>' +
      top3
        .map(function (t) {
          var over = t[1] >= CUT
          var c = over ? s.dot : 'var(--disabled)'
          var fg = over ? s.fg : 'var(--muted)'
          return (
            '<div style="display:flex; align-items:center; gap:12px; padding:9px 0;">' +
            '<span style="width:64px; flex-shrink:0; font-size:17px; font-weight:' +
            (over ? '700' : '400') +
            '; color:var(--ink);">' +
            t[0] +
            '</span>' +
            '<div style="position:relative; flex:1; height:14px; background:var(--surface); border:1px solid var(--border);">' +
            '<div style="position:absolute; top:0; bottom:0; left:0; width:' +
            t[1] +
            '%; background:' +
            c +
            ';"></div>' +
            '<div style="position:absolute; top:-5px; bottom:-5px; left:' +
            CUT +
            '%; width:0; border-left:2px dashed var(--ink);"></div>' +
            '</div>' +
            '<span class="mono" style="width:52px; text-align:right; font-size:22px; font-weight:' +
            (over ? '700' : '400') +
            '; color:' +
            fg +
            ';">' +
            t[1] +
            '%</span>' +
            '</div>'
          )
        })
        .join('')

    // ---- [v7] 채널 탭 ----
    renderTabs(r, s)

    $('dMeta').textContent =
      '이상 점수 ' +
      r.score.toFixed(2) +
      ' · 분석 시간 00:00:06 · 모델 v2.3.1 · 표시 기준 ' +
      CUT +
      '%'

    // 이전 조치 내용 — 상위 결함 이름으로 조회, 최대 3건
    var key = top3[0][0],
      past = PAST[key] || PAST['스패터']
    $('dPastHead').innerHTML =
      '<strong style="color:var(--ink);">' +
      top3
        .map(function (t) {
          return t[0] + ' ' + t[1] + '%'
        })
        .join(' &middot; ') +
      '</strong>와 비슷했던 과거 건에서 실제로 한 조치 &mdash; 가까운 순 <strong style="color:var(--ink);">' +
      past.length +
      '건</strong>'
    // [시도3차] 라벨·값 표 형식 — 내용은 그대로, 배치만 바꿈
    function pastRow(label, value, chip) {
      return (
        '<div style="display:flex; gap:12px; padding:2px 0;">' +
        '<span style="width:64px; flex-shrink:0; font-size:15px; color:var(--rag-muted);">' +
        label +
        '</span>' +
        '<span style="flex:1; min-width:0; font-size:16px; color:var(--ink);' +
        (chip ? ' font-weight:600;' : '') +
        '">' +
        value +
        '</span>' +
        '</div>'
      )
    }
    $('dMore').innerHTML = '과거 기록 &middot; 참고용'
    $('dPast').innerHTML = past
      .map(function (x, i) {
        var head = x.t,
          result = ''
        var sp = x.t.split(' — ')
        if (sp.length > 1) {
          head = sp[0]
          result = sp.slice(1).join(' — ')
        }
        var side = [],
          rows = ''
        x.tags.forEach(function (g) {
          if (/^W-\d+/.test(g))
            rows += pastRow('사례 ID', '<span class="mono">' + g + '</span>')
          else if (/^\d{2}-\d{2}/.test(g))
            rows += pastRow('발생 일시', '<span class="mono">' + g + '</span>')
          else side.push(g)
        })
        if (result)
          rows += pastRow(
            '결과',
            '<span style="background:' +
              ST.ok.bg +
              '; border:1px solid ' +
              ST.ok.bd +
              '; color:' +
              ST.ok.fg +
              '; font-weight:600; padding:2px 8px;">' +
              result +
              '</span>',
          )
        return (
          '<div style="background:#222d3b; border:1px solid var(--divider); display:flex; gap:12px; padding:10px 12px;' +
          (i ? ' margin-top:7px;' : '') +
          '">' +
          '<span class="mono" style="font-size:16px; color:var(--rag-border); font-weight:700; flex-shrink:0;">0' +
          (i + 1) +
          '</span>' +
          '<div style="flex:1; min-width:0;">' +
          '<div style="font-size:17px; font-weight:700; color:var(--ink); line-height:1.45; margin-bottom:5px;">' +
          head +
          '</div>' +
          rows +
          '</div>' +
          (side.length
            ? '<div style="display:flex; flex-direction:column; gap:6px; flex-shrink:0; justify-content:flex-start;">' +
              side
                .map(function (g) {
                  return (
                    '<span class="hit" style="font-size:15px; color:var(--ink-2); background:#222d3b; border:1px solid var(--border); padding:5px 10px; white-space:nowrap; text-align:center;">' +
                    g +
                    '</span>'
                  )
                })
                .join('') +
              '</div>'
            : '') +
          '</div>'
        )
      })
      .join('')

    // 조치 메모
    if (r.memo) {
      var ms =
        r.memo.judge === '결함'
          ? ST.ng
          : r.memo.judge === '정상'
            ? ST.ok
            : ST.hold
      $('dMemo').innerHTML =
        '<div style="width:196px; border-right:1px solid var(--divider); padding:10px 12px; display:flex; flex-direction:column; gap:6px; flex-shrink:0;">' +
        '<div style="display:flex; align-items:center; gap:7px;"><span style="width:9px; height:9px; border-radius:50%; background:' +
        ms.dot +
        ';"></span>' +
        '<span style="font-size:17px; font-weight:700; color:' +
        ms.fg +
        ';">' +
        r.memo.judge +
        '</span>' +
        '</div>' +
        '<div class="mono" style="font-size:15px; color:var(--secondary);">' +
        r.memo.at +
        (r.memo.by ? ' · 작성 ' + r.memo.by : '') +
        '</div>' +
        '<div style="font-size:15px; color:var(--disabled); margin-top:auto;">' +
        confirmLine(r) +
        '</div>' +
        '</div>' +
        '<div style="flex:1; padding:10px 14px; min-width:0; display:flex; flex-direction:column;">' +
        '<div style="font-size:17px; line-height:1.75;">' +
        r.memo.text +
        '</div>' +
        '<div style="display:flex; align-items:center; gap:10px; margin-top:auto; padding-top:8px; border-top:1px dashed var(--divider);">' +
        '<span class="mono" style="font-size:15px; color:var(--disabled);">' +
        r.memo.text.length +
        ' / 200자</span>' +
        '<span class="hit" data-act="dedit" style="font-size:15px; color:var(--ink-2); border-bottom:1px solid var(--disabled);">메모 수정</span></div>' +
        '</div>'
    } else if (r.st === 'ok') {
      $('dMemo').innerHTML =
        '<div style="width:196px; border-right:1px solid var(--divider); padding:10px 12px; display:flex; flex-direction:column; gap:6px; flex-shrink:0;">' +
        '<div style="display:flex; align-items:center; gap:7px;"><span style="width:9px; height:9px; border-radius:50%; background:' +
        ST.ok.dot +
        ';"></span>' +
        '<span style="font-size:17px; font-weight:700; color:' +
        ST.ok.fg +
        ';">정상</span>' +
        '<span style="font-size:15px; color:var(--muted);">· 자동 확정</span></div>' +
        '<div class="mono" style="font-size:15px; color:var(--secondary);">' +
        r.date +
        ' ' +
        r.time +
        '</div>' +
        '<div style="font-size:15px; color:var(--disabled); margin-top:auto;">모델 판정 그대로 확정</div>' +
        '</div>' +
        '<div style="flex:1; padding:10px 14px; min-width:0; display:flex; flex-direction:column;">' +
        '<div style="font-size:17px; line-height:1.75;">기준을 넘은 결함 0건. 사람 조치 없이 이력만 저장했습니다.</div>' +
        '<div style="display:flex; align-items:center; gap:10px; margin-top:auto; padding-top:8px; border-top:1px dashed var(--divider);">' +
        '<span class="mono" style="font-size:15px; color:var(--disabled);">시스템 자동 기록</span>' +
        '</div>' +
        '</div>'
    } else {
      $('dMemo').innerHTML =
        '<div style="width:196px; border-right:1px solid var(--divider); padding:10px 12px; display:flex; flex-direction:column; gap:6px; flex-shrink:0;">' +
        '<div style="display:flex; align-items:center; gap:7px;"><span style="width:9px; height:9px; border-radius:50%; background:var(--border);"></span>' +
        '<span style="font-size:17px; font-weight:700; color:var(--disabled);">판정 전</span></div>' +
        '<div class="mono" style="font-size:15px; color:var(--disabled);">' +
        r.date +
        ' ' +
        r.time +
        '</div>' +
        '<div style="font-size:15px; color:var(--disabled-soft); margin-top:auto;">' +
        (r.st === 'ok' ? '정상 &mdash; 조치 불필요' : '사람 판정 대기') +
        '</div>' +
        '</div>' +
        '<div style="flex:1; padding:10px 14px; min-width:0; display:flex; flex-direction:column;">' +
        '<div style="font-size:17px; line-height:1.75; color:var(--disabled);">남긴 메모 없음</div>' +
        '<div style="display:flex; align-items:center; gap:10px; margin-top:auto; padding-top:8px; border-top:1px dashed var(--divider);">' +
        '<span class="mono" style="font-size:15px; color:var(--disabled);">0 / 200자</span>' +
        (r.st === 'ok'
          ? ''
          : '<span class="hit" data-act="dedit" style="font-size:15px; color:var(--ink-2); border-bottom:1px solid var(--disabled);">메모 남기기</span>') +
        '</div>' +
        '</div>'
    }
    // v83: 상세 보기에서 판정 결과·조치 메모 바로 수정 (「조치 기록 수정」 → 편집, 「저장하기」 → 저장)
    var autoOk = r.st === 'ok' && !r.memo
    $('dToJudge').style.display = autoOk ? 'none' : ''
    $('dToJudge').innerHTML = dEdit
      ? '저장하기'
      : r.memo
        ? '조치 기록 수정'
        : '조치 기록하기'
    pick(
      $('dVerdict'),
      ['정상', '결함', '추가 검사 필요'],
      r.memo ? r.memo.judge : autoOk ? '정상' : null,
    )
    $('dVerdict').classList.toggle('ro', autoOk)
    if (dEdit) {
      var dv = r.memo && r.memo.text !== '(메모 없음)' ? r.memo.text : ''
      $('dMemo').lastElementChild.innerHTML =
        '<textarea id="dMemoTa" maxlength="200" placeholder="예) 기공 2건 확인. 가스 유량 18 → 20L/min 조정 후 재용접, 재검사 통과. (정식 명칭 사용)"' +
        ' style="flex:1; width:100%; min-height:120px; border:1.5px solid var(--secondary); padding:10px 14px; font-size:15px; line-height:1.6; resize:none; outline:none;"></textarea>' +
        '<div style="display:flex; align-items:center; gap:10px; margin-top:8px;">' +
        '<span id="dMemoCount" class="mono" style="font-size:15px; color:var(--disabled);">' +
        dv.length +
        ' / 200자</span>' +
        '<span style="font-size:15px; color:var(--muted); margin-left:auto;">작성자 ' +
        who() +
        ' · 저장 시각 자동 기록</span></div>'
      $('dMemoTa').value = dv
      $('dMemoTa').addEventListener('input', function () {
        $('dMemoCount').textContent = this.value.length + ' / 200자'
      })
    }

    // 조치 기록 인라인 패널 — 조치 완료 건은 읽기 전용(「조치 기록 수정」으로 편집)
    $('judgePanel').classList.toggle('ro', !!r.memo)
    pick(
      $('jVerdict'),
      ['정상', '결함', '추가 검사 필요'],
      r.memo ? r.memo.judge : null,
    )
    $('jMemo').value =
      r.memo && r.memo.text !== '(메모 없음)' ? r.memo.text : ''
    $('jCount').textContent = $('jMemo').value.length + ' / 200'
    $('jStamp').innerHTML =
      '<span>대상 ' +
      r.id +
      ' · ' +
      where(r) +
      '</span><span style="color:var(--muted);">작성자 ' +
      who() +
      ' · ' +
      stampNow() +
      ' 자동 기록</span>'
    jSnap = jVals()
  }
  function ro(w) {
    var c = w.charCodeAt(w.length - 1)
    var jong = c >= 0xac00 && c <= 0xd7a3 ? (c - 0xac00) % 28 : 0
    return w + (jong ? '으로' : '로')
  }
  function confirmLine(r) {
    var from = ST[r.model].name,
      to = r.memo.judge
    return from === to
      ? '모델 판정 그대로 확정'
      : from + ' &rarr; ' + ro(to) + ' 확정'
  }
  function renderThumbs() {
    var main = '',
      view = ''
    for (var i = 1; i <= NIMG; i++) {
      var on = i === img
      main +=
        '<div class="hit" data-img="' +
        i +
        '" title="용접부 이미지 ' +
        i +
        '" style="width:52px; height:40px; border:' +
        (on ? '2px solid var(--ink)' : '1px solid var(--border)') +
        '; background-image:repeating-linear-gradient(45deg,' +
        (on
          ? '#e0e0e4 0 5px,#eeeef0 5px 10px'
          : '#e9e9ec 0 5px,var(--surface) 5px 10px') +
        ');"></div>'
      view +=
        '<div class="hit" data-img="' +
        i +
        '" title="용접부 이미지 ' +
        i +
        '" style="width:96px; height:70px; border:' +
        (on ? '2px solid #222d3b' : '1px solid var(--muted)') +
        '; background-image:repeating-linear-gradient(45deg,' +
        (on
          ? '#5a5a62 0 6px,#6a6a72 6px 12px'
          : '#4f4f57 0 6px,#5c5c64 6px 12px') +
        '); display:flex; align-items:flex-end; justify-content:flex-end;">' +
        '<span class="mono" style="font-size:15px; color:' +
        (on ? '#222d3b' : '#a0a0a0') +
        '; padding:2px 4px;">' +
        i +
        '</span></div>'
    }
    $('thumbs').innerHTML = main
    $('vThumbs').innerHTML = view
    $('mainLabel').textContent = '용접부 이미지'
    var r = rec(cur)
    $('iLabel').textContent =
      r.id + ' · ' + r.line + ' · ' + r.date + ' ' + r.time
    $('iBig').textContent = '용접부 이미지'
  }
  function row2(a, b) {
    return (
      '<div style="display:flex; justify-content:space-between; font-size:15px; padding-top:6px; border-top:1px solid var(--surface);">' +
      '<span style="color:var(--muted);">' +
      a +
      '</span><span class="mono">' +
      b +
      '</span></div>'
    )
  }
  function pick(el, labels, sel) {
    el.innerHTML = labels
      .map(function (t) {
        var on = t === sel
        var c = t === '정상' ? ST.ok : t === '결함' ? ST.ng : null
        var bg = on ? (c ? c.bg : '#2b3444') : '#222d3b'
        var fg = on ? (c ? c.fg : '#f3f4f6') : '#e5e7eb'
        var bd = on ? (c ? c.line : '#dfdfdf') : '#5a6372'
        return (
          '<span class="hit pickbtn" data-selected="' +
          on +
          '" style="--pb:' +
          bd +
          '; flex:1 1 0; min-width:0; text-align:center; border:1.5px solid ' +
          bd +
          '; background:' +
          bg +
          '; color:' +
          fg +
          '; padding:11px 0; font-size:15px; font-weight:' +
          (on ? '700' : '400') +
          '; position:relative; z-index:' +
          (on ? '1' : '0') +
          '; margin-left:-1.5px;">' +
          t +
          '</span>'
        )
      })
      .join('')
    ;[].forEach.call(el.querySelectorAll('.pickbtn'), function (b, i) {
      b.addEventListener('click', function (e) {
        e.stopPropagation()
        pick(el, labels, labels[i])
      })
    })
  }
  function renderTabs(r, s) {
    var TABS = [
      ['img', '이미지', ''],
      ['audio', '오디오', '2차'],
      ['sensor', '센서', '2차'],
    ]
    $('dTabs').innerHTML = TABS.map(function (t) {
      var on = t[0] === dTab
      return (
        '<div class="hit" data-dtab="' +
        t[0] +
        '" style="flex:1; min-height:42px; display:flex; align-items:center; justify-content:center; gap:7px;' +
        ' font-size:16px; font-weight:' +
        (on ? '700' : '400') +
        ';' +
        ' background:' +
        (on ? 'var(--ink)' : 'var(--surface-soft)') +
        '; color:' +
        (on ? '#222d3b' : 'var(--disabled)') +
        ';' +
        ' border-right:1px solid var(--border);">' +
        t[1] +
        (on ? ' <span style="font-size:15px;">&#10003;</span>' : '') +
        (t[2]
          ? ' <span style="font-size:15px; color:var(--secondary); border:1px solid var(--border); background:#222d3b; padding:1px 6px;">' +
            t[2] +
            '</span>'
          : '') +
        '</div>'
      )
    }).join('')

    if (dTab === 'img') {
      $('dTabBody').innerHTML =
        '<div style="flex:1; position:relative; min-height:128px; background-image:repeating-linear-gradient(45deg,#e9e9ec 0 6px,#f6f6f7 6px 12px);">' +
        '<span id="dZoom" class="hit" style="position:absolute; top:10px; right:10px; width:30px; height:30px; border:1px solid var(--secondary); background:#222d3b; display:flex; align-items:center; justify-content:center;">' +
        '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#bcbcbb" stroke-width="1.9"><circle cx="11" cy="11" r="7"></circle><path d="M16 16l5 5"></path></svg>' +
        '</span></div>'
    } else {
      var nm = dTab === 'audio' ? '오디오 분석' : '센서 분석 · 실시간 그래프'
      $('dTabBody').innerHTML =
        '<div style="flex:1; min-height:128px; display:flex; flex-direction:column; align-items:center; justify-content:center; gap:8px; background:var(--surface-soft);">' +
        '<span style="font-size:17px; font-weight:600; color:var(--muted);">' +
        nm +
        '</span>' +
        '<span style="font-size:15px; color:var(--disabled);">2차 개발 예정 &mdash; 1차는 이미지 단일 채널로 판정</span></div>'
    }
  }
  function picked(id) {
    var v = null
    ;[].forEach.call($(id).querySelectorAll('.pickbtn'), function (b) {
      if (b.dataset.selected === 'true') v = b.textContent.trim()
    })
    return v
  }
  function jVals() {
    return JSON.stringify([picked('jVerdict'), $('jMemo').value])
  }
  function top3(r) {
    return Object.keys(r.p)
      .map(function (k) {
        return [k, r.p[k]]
      })
      .sort(function (a, b) {
        return b[1] - a[1]
      })
      .slice(0, 3)
  }
  function judgeOf(r) {
    return r.memo ? r.memo.judge : null
  }
  function actOf(r) {
    if (!r.memo) return r.model === 'ok' ? '자동 완료' : '판정 대기'
    if (r.memo.judge === '추가 검사 필요') return '추가 검사'
    return '조치 완료'
  }
  function actStyle(a) {
    if (a === '판정 대기') return 'color:var(--ng-text); font-weight:600;'
    if (a === '추가 검사') return 'color:var(--hold-text); font-weight:600;'
    if (a === '조치 완료') return 'color:var(--ok-text);'
    return 'color:var(--disabled);'
  }
  function judgeChip(j, auto) {
    if (!j && auto)
      return (
        '<span class="pill" style="color:' +
        ST.ok.fg +
        ';"><span class="dot" style="background:' +
        ST.ok.dot +
        ';"></span>정상' +
        '<span style="font-size:15px; color:var(--disabled); font-weight:400;">자동</span></span>'
      )
    if (!j)
      return '<span style="font-size:15px; color:var(--disabled);">판정 전</span>'
    var s = j === '정상' ? ST.ok : j === '결함' ? ST.ng : ST.hold
    var label = j === '추가 검사 필요' ? '추가 검사' : j
    return (
      '<span class="pill" style="color:' +
      s.fg +
      ';"><span class="dot" style="background:' +
      s.dot +
      ';"></span>' +
      label +
      '</span>'
    )
  }
  function filtered() {
    var from = $('fFrom').value,
      to = $('fTo').value
    var fl = $('fLine'),
      opts = ['전체']
    SCOPED().forEach(function (r) {
      var w = r.line + ' ' + r.proc + '공정'
      if (opts.indexOf(w) < 0) opts.push(w)
    })
    opts = [opts[0]].concat(opts.slice(1).sort())
    if (
      fl.options.length !== opts.length ||
      opts.some(function (o, i) {
        return fl.options[i].value !== o
      })
    ) {
      var keep = fl.value
      fl.innerHTML = opts
        .map(function (o) {
          return '<option>' + o + '</option>'
        })
        .join('')
      fl.value = opts.indexOf(keep) >= 0 ? keep : '전체'
    }
    var line = fl.value,
      mo = $('fModel').value,
      ju = $('fJudge').value
    var df = $('fDefect').value,
      ac = $('fAct').value
    var q = $('fId').value.trim().toUpperCase()
    return RECORDS.filter(function (r) {
      if (!inScope(r)) return false
      if (from && r.date < from) return false
      if (to && r.date > to) return false
      if (line !== '전체' && r.line + ' ' + r.proc + '공정' !== line)
        return false
      if (mo !== '전체' && ST[r.model].name !== mo) return false
      if (ju !== '전체') {
        var j = judgeOf(r)
        if (j === null && r.model === 'ok') j = '정상' // 정상 자동 건 = 확정 정상
        if (ju === '판정 전' ? j !== null : j !== ju) return false
      }
      if (df !== '전체' && !(r.p[df] >= CUT)) return false
      if (ac !== '전체' && actOf(r) !== ac) return false
      if (q && r.id.toUpperCase().indexOf(q) < 0) return false
      return true
    })
  }

  if (kind === 'analysis' || kind === 'notify') {
    if (!rec(cur)) return ''
    $('hId').textContent = cur
    $('hSub').textContent =
      where(rec(cur)) + ' · ' + rec(cur).date + ' ' + rec(cur).time
    renderCard()
    renderLog()
    renderBar()
    renderBanner()
    renderPopups()
    renderThumbs()
    renderNotify()
    if (state.probs) {
      const trigger = $('card').querySelector('[data-act="probs"]')
      trigger.setAttribute('aria-expanded', 'true')
      const panel = globalThis.document.createElement('div')
      panel.className = 'all-defects'
      panel.innerHTML =
        '<p class="probability-note">결함별 독립 확률 · 표시 기준 80%</p>' +
        bars(sorted(rec(cur)).slice(3), ST[rec(cur).st].dot, 'lg')
      trigger.after(panel)
    }
    if (state.judge !== undefined) {
      pick($('jVerdict'), ['정상', '결함', '추가 검사 필요'], state.judge)
      pick($('dVerdict'), ['정상', '결함', '추가 검사 필요'], state.judge)
    }
    if (state.memo !== undefined) {
      $('jMemo').value = state.memo
      if ($('dMemoTa')) $('dMemoTa').value = state.memo
      $('jCount').textContent = state.memo.length + ' / 200'
      if ($('dMemoCount'))
        $('dMemoCount').textContent = state.memo.length + ' / 200자'
    }
    if (state.edit) $('judgePanel').classList.remove('ro')
    $('viewResult').style.display = 'flex'
    for (const id of ['ovDetail', 'ovProbs', 'ovImage', 'ovArrive']) {
      $(id).classList.toggle('on', (state.modals || []).includes(id))
      $(id).style.zIndex = String(50 + (state.modals || []).indexOf(id))
    }
  }

  if (kind === 'history') {
    let sel = state.selection || {}
    function render() {
      var list = filtered()
      var c = { ok: 0, ng: 0, hold: 0 }
      list.forEach(function (r) {
        c[r.model]++
      })

      $('summary').innerHTML =
        '검색 결과 <strong>' +
        list.length +
        '건</strong>' +
        '<span style="color:var(--border); margin:0 9px;">|</span>' +
        '<span class="pill" style="color:' +
        ST.ok.fg +
        '; margin-right:10px;"><span class="dot" style="background:' +
        ST.ok.dot +
        ';"></span>정상 ' +
        c.ok +
        '</span>' +
        '<span class="pill" style="color:' +
        ST.ng.fg +
        '; margin-right:10px;"><span class="dot" style="background:' +
        ST.ng.dot +
        ';"></span>결함 ' +
        c.ng +
        '</span>' +
        '<span class="pill" style="color:' +
        ST.hold.fg +
        ';"><span class="dot" style="background:' +
        ST.hold.dot +
        ';"></span>판단 보류 ' +
        c.hold +
        '</span>' +
        '<span style="color:var(--disabled); font-size:15px; margin-left:12px;">판정 대기 ' +
        list.filter(function (r) {
          return actOf(r) === '판정 대기'
        }).length +
        '건</span>'

      $('rows').innerHTML = list
        .map(function (r) {
          var m = ST[r.model],
            a = actOf(r)
          // 칩 폭 고정 — 칸 폭에 맞춰 균등 분배
          var chips =
            '<div style="display:flex; align-items:center; gap:5px;">' +
            top3(r)
              .map(function (t) {
                var over = t[1] >= CUT
                return (
                  '<span class="chip" style="flex:1 1 82px; text-align:center; margin-right:0; ' +
                  (over
                    ? 'color:' +
                      m.fg +
                      '; border-color:' +
                      m.dot +
                      '; background:' +
                      m.bg +
                      '; font-weight:600;'
                    : 'color:var(--disabled);') +
                  '">' +
                  t[0] +
                  ' ' +
                  t[1] +
                  '%</span>'
                )
              })
              .join('') +
            '</div>'
          return (
            '<tr class="rowhit" data-id="' +
            r.id +
            '">' +
            '<td style="text-align:center;"><input type="checkbox" class="chk" data-id="' +
            r.id +
            '"' +
            (sel[r.id] ? ' checked' : '') +
            ' style="width:13px; height:13px;"></td>' +
            '<td class="mono" style="font-weight:600;">' +
            r.id +
            '</td>' +
            '<td class="mono" style="color:var(--secondary);">' +
            r.date.slice(5) +
            ' ' +
            r.time +
            '</td>' +
            '<td style="color:var(--secondary);">' +
            where(r) +
            '</td>' +
            '<td>' +
            judgeChip(m.name === '판단 보류' ? '판단 보류' : m.name) +
            '</td>' +
            '<td>' +
            judgeChip(judgeOf(r), r.model === 'ok') +
            '</td>' +
            '<td>' +
            chips +
            '</td>' +
            '<td style="' +
            actStyle(a) +
            '">' +
            a +
            '</td>' +
            '<td><span class="hit" style="width:26px; height:22px; border:1px solid var(--secondary); background:#222d3b; display:inline-flex; align-items:center; justify-content:center;">' +
            '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="#dfdfdf" stroke-width="1.7"><path d="M1.5 12s4-7 10.5-7 10.5 7 10.5 7-4 7-10.5 7S1.5 12 1.5 12z"></path><circle cx="12" cy="12" r="3"></circle></svg></span></td>' +
            '</tr>'
          )
        })
        .join('')

      $('empty').style.display = list.length ? 'none' : 'block'
      $('chkAll').checked =
        list.length > 0 &&
        list.every(function (r) {
          return sel[r.id]
        })
    }
    for (const [key, val] of Object.entries(state.filters || {}))
      $(key).value = val
    render()
    $('viewHistory').style.display = 'flex'
  }

  if (kind === 'dashboard') {
    const statScope = 'all',
      SC = () => RECORDS.filter(inScope),
      cnt = (rows) => ({
        ok: rows.filter((r) => r.st === 'ok').length,
        ng: rows.filter((r) => r.st === 'ng').length,
        hold: rows.filter((r) => r.st === 'hold').length,
        total: rows.length,
      })
    const allDates = RECORDS.map((r) => r.date).sort(),
      spanFrom = allDates[0],
      demoDate = allDates.at(-1),
      demoDay = new Date(demoDate + 'T12:00:00'),
      shift = state.shift || 'all',
      from = state.from || spanFrom,
      to = state.to || demoDate
    const iso = (d) =>
        d.getFullYear() +
        '-' +
        String(d.getMonth() + 1).padStart(2, '0') +
        '-' +
        String(d.getDate()).padStart(2, '0'),
      shiftDate = (d, n) => {
        const copy = new Date(d)
        copy.setDate(d.getDate() + n)
        return copy
      }
    const dayList = (a, b) => {
      const out = []
      let d = new Date(a + 'T12:00:00')
      const z = new Date(b + 'T12:00:00')
      while (d <= z && out.length < 400) {
        out.push(iso(d))
        d = shiftDate(d, 1)
      }
      return out
    }
    const shiftOK = (r) =>
      shift === 'all' ||
      (+r.time.slice(0, 2) >= 6 && +r.time.slice(0, 2) < 18) ===
        (shift === 'day')
    const colors = {
        ok: '#65d69a',
        ng: '#ff8077',
        hold: '#efb858',
        total: '#c5c0ff',
      },
      names = { ok: '정상', ng: '결함', hold: '판단 보류', total: '전체 판정' }
    function drawToday() {
      const dashU = window.AUTH_USER,
        dashAdmin = !(dashU && dashU.role !== 'admin')
      const d = cnt(SC().filter((r) => r.date === demoDate && shiftOK(r)))
      const waiting = SC().filter((r) => !r.memo && r.st !== 'ok').length,
        recorded = SC().filter((r) => r.memo).length,
        extra = SC().filter(
          (r) => r.memo && r.memo.judge === '추가 검사 필요',
        ).length
      $('summaryRail').innerHTML = [
        ['오늘 작업', d.total, '건', '', 'ok'],
        [
          '오늘 불량률',
          d.total ? ((d.ng / d.total) * 100).toFixed(1) : '0.0',
          '%',
          '결함 ' + d.ng + '건 / 전체 ' + d.total + '건',
          'ng',
        ],
        ['확인 필요', waiting, '건', '판정 미완료', 'hold'],
        ['조치 기록', recorded, '건', '기록 보유', 'purple'],
        ['생성된 보고서', 3, '건', '', 'blue'],
      ]
        .map(
          ([label, value, unit, note, tone]) =>
            '<section class="summary-item tone-' +
            tone +
            '"><h2>' +
            label +
            '</h2><strong>' +
            value +
            '<small>' +
            unit +
            '</small></strong><p>' +
            note +
            '</p></section>',
        )
        .join('')
      $('todayDate').textContent = demoDay.toLocaleDateString('ko-KR', {
        year: 'numeric',
        month: 'long',
        day: 'numeric',
        weekday: 'long',
      })
      $('todayTotal').innerHTML = d.total + '<small>건</small>'
      $('shiftLabel').textContent = {
        all: '전체 작업 기준',
        day: '주간작업 기준',
        night: '야간작업 기준',
      }[shift]

      $('todayLegend').innerHTML = window.statusPie(d)
      const prevDays = Math.max(1, dayList(spanFrom, demoDate).length - 1)
      const avg =
          SC().filter((r) => r.date < demoDate && r.st === 'ng').length /
          prevDays,
        diff = d.ng - avg
      const defectCounts = {}
      SC().forEach((r) =>
        Object.entries(r.p).forEach(([k, v]) => {
          if (v >= CUT) defectCounts[k] = (defectCounts[k] || 0) + 1
        }),
      )
      const topDefect = Object.entries(defectCounts).sort(
        (a, b) => b[1] - a[1],
      )[0]
      $('lineDesc').textContent = dashAdmin
        ? '라인별 전체 작업 대비 불량률 · 라인 아래 공정별 불량률'
        : '내 담당 공정 · 공정별 전체 작업 대비 불량률'
      const lines = {}
      SC()
        .filter((r) => r.st === 'ng')
        .forEach((r) => (lines[r.line] = (lines[r.line] || 0) + 1))
      const ranked = Object.entries(lines).sort((a, b) => b[1] - a[1])
      $('briefText').innerHTML =
        '<p>오늘 결함은 <strong>' +
        d.ng +
        '건</strong> 탐지되었습니다. 이전 기간 일평균 ' +
        avg.toFixed(1) +
        '건 대비 <strong>' +
        Math.abs(diff).toFixed(1) +
        '건 ' +
        (diff >= 0 ? '더 많이' : '더 적게') +
        '</strong> 발생했습니다.</p><p>가장 많이 탐지된 유형은 <strong>' +
        (topDefect ? topDefect[0] : '없음') +
        '</strong>입니다. ' +
        (ranked.length
          ? '<strong>' +
            ranked[0][0] +
            '</strong>의 결함 작업을 우선 확인하고 설비·용접 조건을 점검해 주세요.'
          : '현재 점검 권고 대상이 없습니다.') +
        '</p><p class="brief-foot">원인은 추가 확인 필요<br>비교 기준: 기준일 이전 일평균 [확인 필요]</p>'
      const lineTotals = {}
      SC().forEach((r) => (lineTotals[r.line] = (lineTotals[r.line] || 0) + 1))
      if (!dashAdmin) {
        const rows = []
        Object.keys(dashU.scope).forEach((l) =>
          dashU.scope[l].forEach((p) => {
            const all = SC().filter(
                (r) => r.line === l + '라인' && r.proc === p,
              ),
              ng = all.filter((r) => r.st === 'ng').length,
              rate = all.length ? ((ng / all.length) * 100).toFixed(1) : '0.0'
            rows.push(
              '<div class="line-row"><div><strong>' +
                l +
                '라인 ' +
                p +
                '공정</strong><span>불량 ' +
                ng +
                '건 / 전체 ' +
                all.length +
                '건 · 불량률 ' +
                rate +
                '%</span></div><div class="line-track"><i style="width:' +
                rate +
                '%"></i></div></div>',
            )
          }),
        )
        $('lineRanking').innerHTML = rows.join('')
      } else
        $('lineRanking').innerHTML = ranked.length
          ? ranked
              .map(([name, count], i) => {
                const rate = ((count / lineTotals[name]) * 100).toFixed(1)
                const procs = ['1', '2', '3']
                  .map((p) => {
                    const all = SC().filter(
                        (r) => r.line === name && r.proc === p,
                      ),
                      ng = all.filter((r) => r.st === 'ng').length
                    return (
                      '<div class="line-row proc"><div><strong>' +
                      p +
                      '공정</strong><span>불량 ' +
                      ng +
                      '건 / 전체 ' +
                      all.length +
                      '건 · 불량률 ' +
                      (all.length
                        ? ((ng / all.length) * 100).toFixed(1)
                        : '0.0') +
                      '%</span></div><div class="line-track"><i style="width:' +
                      (all.length ? (ng / all.length) * 100 : 0) +
                      '%"></i></div></div>'
                    )
                  })
                  .join('')
                return (
                  '<div class="line-row hit ro"><div><strong>' +
                  (i + 1) +
                  '. ' +
                  name +
                  '</strong><span>불량 ' +
                  count +
                  '건 / 전체 ' +
                  lineTotals[name] +
                  '건 · 불량률 ' +
                  ((count / lineTotals[name]) * 100).toFixed(1) +
                  '%</span></div><div class="line-track"><i style="width:' +
                  (count / lineTotals[name]) * 100 +
                  '%"></i></div></div><div class="line-procs">' +
                  procs +
                  '</div>'
                )
              })
              .join('')
          : '<p>결함이 탐지된 라인이 없습니다.</p>'
    }
    function drawTrend() {
      const base = SC().filter(
        (r) => shiftOK(r) && r.date >= from && r.date <= to,
      )
      const rows = base.length
        ? dayList(from, to).map((date) => {
            const v = cnt(base.filter((r) => r.date === date))
            return { date, ...v, rate: v.total ? (v.ng / v.total) * 100 : 0 }
          })
        : []
      const total = rows.reduce((sum, r) => sum + r.total, 0),
        ng = rows.reduce((sum, r) => sum + r.ng, 0)
      $('rangeLabel').textContent =
        from +
        ' — ' +
        to +
        ' · ' +
        { all: '전체 작업', day: '주간작업', night: '야간작업' }[shift]
      $('rangeTotal').innerHTML =
        total.toLocaleString('ko-KR') + '<small>건</small>'
      $('seriesLabel').innerHTML = rows.length
        ? '<span>기간 전체 불량률</span><strong class="period-rate">' +
          (total ? (ng / total) * 100 : 0).toFixed(1) +
          '%</strong><small>결함 ' +
          ng +
          '건 / 전체 ' +
          total +
          '건</small>'
        : '기간 전체 불량률 —'
      if (!rows.length) {
        $('trendChart').innerHTML =
          '<div class="empty-dashboard">선택한 기간에 데이터가 없습니다.<br>' +
          spanFrom +
          ' — ' +
          demoDate +
          ' 사이로 기간을 선택해 주세요.</div>'
        return
      }

      const max = Math.max(
          5,
          Math.ceil(
            Math.max(...rows.flatMap((r) => [r.ng, r.hold, r.ok])) / 10,
          ) * 10,
        ),
        x = (i) => 60 + ((i + 0.5) * 940) / rows.length
      $('trendChart').innerHTML =
        '<div id="dateReadout" aria-live="polite">날짜별 탐지 건수</div>' +
        ['ng', 'hold', 'ok']
          .map((k) => {
            const max = Math.max(
              2,
              Math.ceil(Math.max(...rows.map((r) => r[k])) / 2) * 2,
            )
            const total = rows.reduce((n, r) => n + r[k], 0),
              pts = rows.map((r, i) => [x(i), 130 - (r[k] / max) * 100])
            return (
              '<section class="result-series"><div class="series-title" style="color:' +
              colors[k] +
              '"><strong>' +
              names[k] +
              '</strong><span>기간 합계 <b>' +
              total +
              '건</b></span></div><svg viewBox="0 0 1040 166" role="group" aria-label="' +
              names[k] +
              ' 일별 탐지 건수">' +
              [0, max / 2, max]
                .map(
                  (n) =>
                    '<text x="44" y="' +
                    (135 - (n / max) * 100) +
                    '" text-anchor="end" fill="#b8c5d6" font-size="13">' +
                    n +
                    '</text><path d="M60 ' +
                    (130 - (n / max) * 100) +
                    ' H1000" stroke="#354455" stroke-dasharray="3 7"/>',
                )
                .join('') +
              '<defs><linearGradient id="area-' +
              k +
              '" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="' +
              colors[k] +
              '" stop-opacity="0.3"/><stop offset="100%" stop-color="' +
              colors[k] +
              '" stop-opacity="0"/></linearGradient></defs><path class="series-area" d="M ' +
              pts[0][0] +
              ' 130 L ' +
              pts.map((p) => p.join(' ')).join(' L ') +
              ' L ' +
              pts[pts.length - 1][0] +
              ' 130 Z" fill="url(#area-' +
              k +
              ')"/><polyline points="' +
              pts.map((p) => p.join(',')).join(' ') +
              '" fill="none" stroke="' +
              colors[k] +
              '" stroke-width="2"/>' +
              pts
                .map(
                  (p, i) =>
                    '<rect class="date-zone" tabindex="0" data-index="' +
                    i +
                    '" data-x="' +
                    p[0] +
                    '" data-y="' +
                    p[1] +
                    '" x="' +
                    (60 + (i * 940) / rows.length) +
                    '" y="15" width="' +
                    940 / rows.length +
                    '" height="120" fill="transparent" aria-label="' +
                    rows[i].date +
                    ' ' +
                    names[k] +
                    ' ' +
                    rows[i][k] +
                    '건"><title>' +
                    rows[i].date +
                    ' ' +
                    rows[i][k] +
                    '건</title></rect>',
                )
                .join('') +
              rows
                .map((r, i) =>
                  rows.length <= 7 ||
                  i === 0 ||
                  i === rows.length - 1 ||
                  i === Math.floor(rows.length / 2)
                    ? '<text x="' +
                      x(i) +
                      '" y="159" text-anchor="middle" fill="#b8c5d6" font-size="13">' +
                      r.date.slice(5) +
                      '</text>'
                    : '',
                )
                .join('') +
              '<line class="trend-guide" y1="15" y2="130" stroke="' +
              colors[k] +
              '" stroke-dasharray="2 3" visibility="hidden" pointer-events="none"/><circle class="trend-dot" r="4" fill="' +
              colors[k] +
              '" stroke="var(--surface-soft)" stroke-width="2" visibility="hidden" pointer-events="none"/></svg><div class="trend-tooltip" role="status" hidden></div></section>'
            )
          })
          .join('')
    }
    function drawDefects() {
      const begin = $('defectFrom').value,
        end = $('defectTo').value
      if (begin > end) {
        $('defectError').textContent = '시작일이 종료일보다 늦습니다.'
        return
      }
      $('defectError').textContent = ''
      const rows = SC().filter((r) => r.date >= begin && r.date <= end),
        counts = {}
      const KEYS = typeof DEFECTS !== 'undefined' ? DEFECTS.slice() : []
      KEYS.forEach((d) => (counts[d] = 0))
      rows.forEach((r) =>
        Object.entries(r.p).forEach(([k, v]) => {
          if (v >= CUT) {
            if (counts[k] === undefined) {
              counts[k] = 0
              KEYS.push(k)
            }
            counts[k]++
          }
        }),
      )
      $('defectRange').textContent =
        begin + ' — ' + end + ' · 작업 ' + rows.length + '건'
      $('defectWrap').style.width = '100%'
      if (!rows.length || !KEYS.length) {
        $('defectRanking').innerHTML =
          '<div class="empty-dashboard">해당 기간에 데이터가 없습니다.</div>'
        return
      }
      const ranked = KEYS.map((d) => [d, counts[d]]).sort((a, b) => b[1] - a[1])
      const max = Math.max(1, ...ranked.map((r) => r[1])),
        W = 1000,
        step = (W - 72) / ranked.length
      $('defectRanking').innerHTML =
        '<svg viewBox="0 0 ' +
        W +
        ' 300" role="img" aria-label="선택 기간 결함 유형별 기준 초과 건수">' +
        [0, 0.5, 1]
          .map(
            (n) =>
              '<text x="46" y="' +
              (225 - n * 180) +
              '" text-anchor="end" fill="#b8c3d1" font-size="13">' +
              (max * n).toFixed(1) +
              '</text><path d="M56 ' +
              (220 - n * 180) +
              ' H' +
              (W - 12) +
              '" stroke="#394657" stroke-dasharray="3 6"/>',
          )
          .join('') +
        ranked
          .map(([name, n], i) => {
            const x = (56 + (i + 0.5) * step).toFixed(1),
              h = (n / max) * 180,
              y = (220 - h).toFixed(1),
              parts = String(name)
                .split(' ')
                .flatMap((w) => w.match(/.{1,4}/g) || [])
            return (
              '<g class="defect-lollipop" tabindex="0" role="img" aria-label="' +
              name +
              ' ' +
              n +
              '건 강조" style="transform-origin:' +
              x +
              'px ' +
              y +
              'px" opacity="' +
              (n ? 1 : 0.34) +
              '"><path d="M' +
              x +
              ' 220 V' +
              y +
              '" stroke="#39465b" stroke-width="3" stroke-linecap="round"/>' +
              '<circle cx="' +
              x +
              '" cy="' +
              y +
              '" r="7" fill="#ff8077"/><title>' +
              name +
              ' ' +
              n +
              '건</title></g>' +
              '<text x="' +
              x +
              '" y="' +
              (220 - h - 17).toFixed(1) +
              '" text-anchor="middle" fill="' +
              (n ? '#fff' : '#7d8797') +
              '" font-size="16" font-weight="600">' +
              n +
              '</text>' +
              '<text text-anchor="middle" fill="#e5e7eb" font-size="14">' +
              parts
                .map(
                  (part, j) =>
                    '<tspan x="' +
                    x +
                    '" y="' +
                    (247 + j * 19) +
                    '">' +
                    part +
                    '</tspan>',
                )
                .join('') +
              '</text>'
            )
          })
          .join('') +
        '</svg>'
    }
    $('statScopePick').style.display = 'none'
    $('statScopeName').textContent =
      '· 내 담당 ' +
      Object.keys(state.user.scope)
        .map((l) => l + '라인 ' + state.user.scope[l].join('·') + '공정')
        .join(' / ')
    $('defectFrom').value = state.defectFrom || spanFrom
    $('defectTo').value = state.defectTo || demoDate
    drawToday()
    drawTrend()
    drawDefects()
    $('viewDashboard').style.display = 'block'
    document
      .querySelectorAll('[data-shift]')
      .forEach((e) => e.setAttribute('aria-pressed', e.dataset.shift === shift))
    if (state.hover) {
      const el =
        $('trendChart').querySelectorAll('.date-zone')[state.hover.index]
      if (el) {
        const section = el.closest('.result-series'),
          svg = el.closest('svg')
        svg.querySelector('.trend-guide').setAttribute('x1', el.dataset.x)
        svg.querySelector('.trend-guide').setAttribute('x2', el.dataset.x)
        svg.querySelector('.trend-dot').setAttribute('cx', el.dataset.x)
        svg.querySelector('.trend-dot').setAttribute('cy', el.dataset.y)
        svg.querySelector('.trend-guide').setAttribute('visibility', 'visible')
        svg.querySelector('.trend-dot').setAttribute('visibility', 'visible')
        const tip = section.querySelector('.trend-tooltip')
        tip.hidden = false
        tip.textContent = el.getAttribute('aria-label')
        $('dateReadout').textContent = el.getAttribute('aria-label')
      }
    }
  }

  if (kind === 'workers') {
    const AUTH_SEED = state.users,
      selected = state.selected,
      day = state.day,
      month = state.month,
      shifts = state.shifts
    const esc = (v) =>
      String(v ?? '').replace(
        /[&<>"']/g,
        (c) =>
          ({
            '&': '&amp;',
            '<': '&lt;',
            '>': '&gt;',
            '"': '&quot;',
            "'": '&#39;',
          })[c],
      )
    const today = () => state.today,
      offset = (s, n) => {
        const d = new Date(s + 'T12:00:00Z')
        d.setUTCDate(d.getUTCDate() + n)
        return d.toISOString().slice(0, 10)
      }
    const workers = () => AUTH_SEED.filter((u) => u.role === 'worker'),
      scope = (u) =>
        u.role === 'admin'
          ? '전체'
          : Object.entries(u.scope)
              .map(([l, ps]) => l + '라인 ' + ps.join('·') + '공정')
              .join(' / '),
      pending = (u) =>
        u.role === 'admin'
          ? []
          : RECORDS.filter(
              (r) =>
                r.model !== 'ok' &&
                !r.memo &&
                u.scope[r.line[0]]?.includes(r.proc),
            )
    function accountRows() {
      $('wmAccountCount').textContent =
        '등록 계정 ' +
        AUTH_SEED.length +
        '개 · 작업자 ' +
        workers().length +
        '명'
      $('wkBody').innerHTML = AUTH_SEED.map(
        (u) =>
          '<tr class="' +
          (u.no === selected ? 'wm-selected' : '') +
          '"><td>' +
          esc(u.no) +
          '</td><td><strong>' +
          esc(u.name) +
          '</strong></td><td>' +
          (u.role === 'admin' ? '관리자' : '작업자') +
          '</td><td>' +
          esc(scope(u)) +
          '</td><td>' +
          (u.role === 'admin'
            ? '—'
            : '<button type="button" data-wm-tasks="' +
              u.no +
              '">' +
              pending(u).length +
              '건 보기</button>') +
          '</td><td><button type="button" data-wm-user="' +
          u.no +
          '" aria-pressed="' +
          (u.no === selected) +
          '">' +
          (u.no === selected ? '선택됨' : '선택') +
          '</button></td></tr>',
      ).join('')
    }
    function shiftRow(s) {
      const u = AUTH_SEED.find((u) => u.no === s.no)
      return (
        '<div class="wm-shift-row"><strong>' +
        esc(u?.name || s.no) +
        '</strong> · ' +
        s.start +
        '–' +
        (s.overnight ? '다음 날 ' : '') +
        s.end +
        '<small>' +
        esc(scope({ role: 'worker', scope: s.scope })) +
        ' · ' +
        esc(s.task) +
        (s.example ? ' · 시연 예시' : '') +
        '</small></div>'
      )
    }
    function profile() {
      const u = AUTH_SEED.find((u) => u.no === selected)
      $('wmRole').textContent = u.role === 'admin' ? '관리자' : '작업자'
      $('wmProfile').innerHTML =
        '<div class="wm-profile-name">' +
        esc(u.name) +
        '</div><div class="wm-profile-no">사번 ' +
        esc(u.no) +
        '</div><dl><dt>담당 라인</dt><dd>' +
        esc(
          u.role === 'admin'
            ? '전체'
            : Object.keys(u.scope)
                .map((l) => l + '라인')
                .join(' / '),
        ) +
        '</dd><dt>담당 공정</dt><dd>' +
        esc(
          u.role === 'admin'
            ? '전체'
            : Object.values(u.scope)
                .map((ps) => ps.join('·') + '공정')
                .join(' / '),
        ) +
        '</dd></dl>'
      $('wmSelectedDate').textContent = day.replaceAll('-', '.')
      $('wmAddShift').hidden = u.role !== 'worker'
      if (u.role !== 'worker') $('wmShiftForm').hidden = true
      const own = shifts
        .filter((s) => s.no === selected && s.date === day)
        .sort((a, b) => a.start.localeCompare(b.start))
      $('wmWorkerShifts').innerHTML = own.length
        ? own.map(shiftRow).join('')
        : '<p>등록된 근무 예정이 없습니다.</p>'
      const tasks = pending(u)
      $('wmTaskCount').textContent =
        u.role === 'admin' ? '' : tasks.length + '건'
      $('wmTasks').innerHTML =
        u.role === 'admin'
          ? '<p>관리자 계정은 담당 공정이 없습니다.</p>'
          : tasks.length
            ? tasks
                .map(
                  (r) =>
                    '<button type="button" class="wm-task" data-wm-go="' +
                    esc(r.id) +
                    '"><strong>' +
                    esc(r.id) +
                    '</strong> · ' +
                    esc(r.line) +
                    ' ' +
                    esc(r.proc) +
                    '공정<br>' +
                    esc(r.date + ' ' + r.time) +
                    ' · 분석 결과 →</button>',
                )
                .join('')
            : '<p>미처리 TASK가 없습니다.</p>'
    }
    function calendar() {
      const [year, mon] = month.split('-').map(Number),
        first = month + '-01',
        weekday = new Date(first + 'T12:00:00Z').getUTCDay(),
        days = new Date(Date.UTC(year, mon, 0)).getUTCDate(),
        count = Math.ceil((weekday + days) / 7) * 7
      $('wmMonthTitle').textContent = year + '년 ' + mon + '월'
      let out =
        '<div class="wm-weekdays">' +
        ['일', '월', '화', '수', '목', '금', '토']
          .map((d) => '<span>' + d + '</span>')
          .join('') +
        '</div><div class="wm-grid">'
      for (let i = 0; i < count; i++) {
        const date = offset(first, i - weekday),
          items = shifts
            .filter((s) => s.date === date)
            .sort((a, b) => a.start.localeCompare(b.start))
        out +=
          '<div class="wm-day ' +
          (date.slice(0, 7) !== month ? 'is-outside ' : '') +
          (date === today() ? 'is-today ' : '') +
          (date === day ? 'is-selected' : '') +
          '"><button type="button" class="wm-date" data-wm-date="' +
          date +
          '" aria-label="' +
          date +
          (date === today() ? ' 오늘' : '') +
          '" ' +
          (date === today() ? 'aria-current="date"' : '') +
          '>' +
          Number(date.slice(8)) +
          '</button>' +
          items
            .slice(0, 2)
            .map((s) => {
              const u = AUTH_SEED.find((u) => u.no === s.no)
              return (
                '<button type="button" class="wm-event ' +
                (s.scope.B ? 'line-b' : '') +
                '" data-wm-event="' +
                s.id +
                '" title="' +
                esc(
                  (s.example ? '시연 예시 · ' : '') +
                    u?.name +
                    ' · ' +
                    s.start +
                    '–' +
                    s.end +
                    ' · ' +
                    s.task,
                ) +
                '">' +
                s.start +
                ' ' +
                esc(u?.name || s.no) +
                '</button>'
              )
            })
            .join('') +
          (items.length > 2
            ? '<button type="button" class="wm-event" data-wm-date="' +
              date +
              '">+' +
              (items.length - 2) +
              '명 더 보기</button>'
            : '') +
          '</div>'
      }
      $('wmCalendarGrid').innerHTML = out + '</div>'
      const list = shifts
        .filter((s) => s.date === day)
        .sort((a, b) => a.start.localeCompare(b.start))
      $('wmDayTitle').textContent =
        day.replaceAll('-', '.') + ' · 근무 예정 ' + list.length + '건'
      $('wmDayList').innerHTML = list.length
        ? list.map(shiftRow).join('')
        : '<p>등록된 근무 예정이 없습니다.</p>'
    }
    var calls = RECORDS.filter(function (r) {
      return r.callAdmin
    })
    $('wkCalls').innerHTML = calls.length
      ? calls
          .map(function (r) {
            return (
              '<div class="rowhit" data-wkgo="' +
              r.id +
              '" style="display:flex; gap:12px; align-items:center; padding:8px 10px; border:1px solid var(--border); font-size:15px;"><span class="mono" style="font-weight:600;">' +
              r.id +
              '</span><span>' +
              where(r) +
              '</span><span style="color:var(--muted);">요청 ' +
              r.callAdmin.by +
              ' · ' +
              r.callAdmin.at.slice(11) +
              '</span><span style="flex:1;"></span><span style="color:var(--link);">결과 보기 &rarr;</span></div>'
            )
          })
          .join('')
      : '<div style="font-size:15px; color:var(--disabled);">요청 없음</div>'

    accountRows()
    profile()
    calendar()
    $('ovWorkers').style.display = 'block'
    $('wmAccountForm').hidden = !state.accountOpen
    $('wmShiftForm').hidden = !state.shiftOpen
    $('wmShiftWorker').innerHTML = workers()
      .map(
        (u) =>
          '<option value="' +
          u.no +
          '">' +
          esc(u.name) +
          ' · ' +
          u.no +
          '</option>',
      )
      .join('')
    $('wmClock').textContent = state.clock
  }

  for (const el of host.querySelectorAll('textarea')) el.textContent = el.value
  for (const el of host.querySelectorAll('input')) {
    el.setAttribute('value', el.value)
    if (el.checked) el.setAttribute('checked', '')
    else el.removeAttribute('checked')
  }
  for (const el of host.querySelectorAll('option')) {
    if (el.selected) el.setAttribute('selected', '')
    else el.removeAttribute('selected')
  }
  for (const el of host.querySelectorAll('.hit:not(.ro),.rowhit,.navitem')) {
    el.tabIndex = 0
    el.setAttribute('role', 'button')
    if (el.hasAttribute('data-close')) el.setAttribute('aria-label', '닫기')
  }
  const ids = {
    analysis: ['viewResult', 'ovDetail', 'ovProbs', 'ovImage'],
    history: ['viewHistory'],
    dashboard: ['viewDashboard'],
    workers: ['ovWorkers'],
    notify: ['notify'],
  }
  return ids[kind].map((id) => $(id).outerHTML).join('')
}
