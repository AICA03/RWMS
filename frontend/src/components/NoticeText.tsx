// 전체 공지 본문. 작업자 언어(설정)에 맞는 서버 번역이 있으면 번역문을 크게, 한국어 원문을 작게 함께 보인다.
// 공지 내용은 사람이 쓴 글이라 사전 번역(domI18n)은 건너뛴다(translate="no").
import type { NoticeOut } from '../api/inspections'
import { useSettings } from '../settings/settings'
import './NoticeText.css'

export function NoticeText({ notice }: { notice: NoticeOut }) {
  const { language } = useSettings()
  const tr = language !== 'ko' ? notice.translations?.[language]?.trim() : ''
  if (!tr) return <p translate="no">{notice.content}</p>
  return (
    <div className="nt">
      <p className="nt-tr" lang={language} translate="no">
        {tr}
      </p>
      <p className="nt-orig">
        <span className="nt-orig-label">원문</span>{' '}
        <span lang="ko" translate="no">
          {notice.content}
        </span>
      </p>
    </div>
  )
}
