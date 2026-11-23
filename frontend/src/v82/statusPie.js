// v82 원본의 순수 SVG 생성 함수. 입력은 집계 건수이며 원본의 좌표·색상을 유지합니다.
// label(선택): 글자(건수·%)에 쓸 건수. 원그래프 펼침(design/SweepPie)이 각도는 펼치는 중인 소수 건수로,
// 글자는 실제 건수로 그리려고 따로 받는다 (11-19 QA 6번 — 펼치는 0.9초 동안 「결함 73.288…건」이 보이던 문제).
export const statusPie = function (c, admin = false, label = c) {
  const cx = 235,
    cy = admin ? 160 : 142,
    R = admin ? 104 : 84,
    EX = 12,
    fills = {
      ok: 'var(--chart-neutral)',
      ng: 'var(--chart-ng)',
      hold: 'var(--chart-hold)',
    },
    strong = { ok: 'var(--ink)', ng: 'var(--ng)', hold: 'var(--hold)' },
    weak = { ok: 'var(--muted)', ng: 'var(--ng)', hold: 'var(--hold)' },
    lead = { ok: 'var(--secondary)', ng: 'var(--ng)', hold: 'var(--hold)' },
    nm = { ok: '정상', ng: '결함', hold: '판단 보류' }
  const footY = admin ? 306 : 262,
    textY = admin ? 329 : 285,
    viewHeight = admin ? 340 : 296
  const foot =
    '<path d="M16 ' +
    footY +
    ' H544" stroke="var(--border)" stroke-opacity=".7"/><text x="16" y="' +
    textY +
    '" fill="var(--muted)" font-size="16">전체 작업</text><text x="544" y="' +
    textY +
    '" text-anchor="end" fill="var(--ink)" font-size="16" font-weight="600">' +
    label.total +
    '건</text>'
  if (!c.total)
    return (
      '<svg class="admin-pie" viewBox="0 0 560 ' +
      viewHeight +
      '" role="img" aria-label="선택 기간에 데이터가 없습니다"><desc>판정 현황 원그래프. 표시할 작업이 없습니다.</desc><circle cx="' +
      cx +
      '" cy="' +
      cy +
      '" r="' +
      R +
      '" fill="none" stroke="var(--surface)" stroke-width="2"/><text x="' +
      cx +
      '" y="' +
      (cy + 5) +
      '" text-anchor="middle" fill="var(--muted)" font-size="15">데이터 없음</text>' +
      foot +
      '</svg>'
    )
  const pct = (k) => ((label[k] / label.total) * 100).toFixed(1)
  const pt = (a, r, ox, oy) => [
    (cx + ox + r * Math.sin(a)).toFixed(1),
    (cy + oy - r * Math.cos(a)).toFixed(1),
  ]
  let acc = 0
  const slices = ['ng', 'hold', 'ok']
    .map((k) => {
      const fr = c[k] / c.total,
        s = {
          k: k,
          fr: fr,
          a0: acc * 2 * Math.PI,
          a1: (acc + fr) * 2 * Math.PI,
        }
      acc += fr
      s.mid = (s.a0 + s.a1) / 2
      return s
    })
    .filter((s) => s.fr > 0)
  const wedges = slices
    .map((s) => {
      const ox = s.k === 'ng' ? EX * Math.sin(s.mid) : 0,
        oy = s.k === 'ng' ? -EX * Math.cos(s.mid) : 0,
        attrs = `class="pie-sector pie-${s.k}" tabindex="0" role="img" aria-label="${nm[s.k]} ${label[s.k]}건 · ${pct(s.k)}%" style="transform-origin:${(cx + ox).toFixed(1)}px ${(cy + oy).toFixed(1)}px"`,
        t = `<title>${nm[s.k]} ${label[s.k]}건 · ${pct(s.k)}%</title>`
      if (s.fr >= 1)
        return `<circle ${attrs} cx="${(cx + ox).toFixed(1)}" cy="${(cy + oy).toFixed(1)}" r="${R}" fill="${fills[s.k]}">${t}</circle>`
      const p0 = pt(s.a0, R, ox, oy),
        p1 = pt(s.a1, R, ox, oy)
      return `<path ${attrs} d="M${(cx + ox).toFixed(1)} ${(cy + oy).toFixed(1)} L${p0[0]} ${p0[1]} A${R} ${R} 0 ${s.fr > 0.5 ? 1 : 0} 1 ${p1[0]} ${p1[1]} Z" fill="${fills[s.k]}">${t}</path>`
    })
    .join('')
  const marks = slices.map((s) => {
    const ox = s.k === 'ng' ? EX * Math.sin(s.mid) : 0,
      oy = s.k === 'ng' ? -EX * Math.cos(s.mid) : 0,
      a = pt(s.mid, R - 6, ox, oy),
      e = pt(s.mid, R + 24, ox, oy)
    return {
      k: s.k,
      fr: s.fr,
      side: Math.sin(s.mid) >= 0 ? 1 : -1,
      ax: +a[0],
      ay: +a[1],
      ex: +e[0],
      ey: Math.min(admin ? 286 : 242, Math.max(28, +e[1])),
    }
  })
  ;[1, -1].forEach((side) => {
    const g = marks.filter((m) => m.side === side).sort((a, b) => a.ey - b.ey)
    for (let i = 1; i < g.length; i++)
      if (g[i].ey - g[i - 1].ey < 44) g[i].ey = g[i - 1].ey + 44
  })
  const tags = marks
    .map((m) => {
      const hx =
          m.side > 0 ? Math.min(444, m.ex + 34) : Math.max(116, m.ex - 34),
        tx = hx + m.side * 8,
        anchor = m.side > 0 ? 'start' : 'end'
      // 11-09: 조각에 마우스를 올리면 같은 상태의 수치 글자도 커지도록 묶음(class pie-tag)
      return `<g class="pie-tag pie-${m.k}"><path d="M${m.ax} ${m.ay} L${m.ex} ${m.ey.toFixed(1)} H${hx.toFixed(1)}" fill="none" stroke="${lead[m.k]}" stroke-width="1.4"/><text x="${tx.toFixed(1)}" y="${(m.ey - 4).toFixed(1)}" text-anchor="${anchor}" fill="${strong[m.k]}" font-size="17" font-weight="700">${nm[m.k]} ${label[m.k]}건</text><text x="${tx.toFixed(1)}" y="${(m.ey + 14).toFixed(1)}" text-anchor="${anchor}" fill="${weak[m.k]}" font-size="16">${pct(m.k)}%</text></g>`
    })
    .join('')
  return `<svg class="admin-pie" viewBox="0 0 560 ${viewHeight}" role="img" aria-label="전체 ${label.total}건: 정상 ${label.ok}건, 결함 ${label.ng}건, 판단 보류 ${label.hold}건"><desc>판정 현황 원그래프. 결함 조각을 살짝 띄워 강조했습니다.</desc>${wedges}${tags}${foot}</svg>`
}
