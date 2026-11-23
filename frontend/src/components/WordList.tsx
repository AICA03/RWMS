import { Fragment } from 'react'

// 낱말 목록(결함 이름 등)을 구분자로 이어 보여 준다.
// join() 으로 「기공, 용락」 한 덩어리를 만들면 화면 번역(i18n/domI18n)이 사전에서 그 덩어리를 못 찾아
// 한국어가 그대로 남는다. 낱말마다 따로 그려 하나씩 번역되게 한다 (11-20 QA 4-2).
export function WordList({
  words,
  sep,
  empty,
}: {
  words: string[]
  sep: string
  empty: string
}) {
  if (!words.length) return <>{empty}</>
  return (
    <>
      {words.map((w, i) => (
        <Fragment key={`${i}-${w}`}>
          {i > 0 && sep}
          {w}
        </Fragment>
      ))}
    </>
  )
}
