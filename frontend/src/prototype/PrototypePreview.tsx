import source from './reference-v43.html?raw'

/** 원본과 React 이관 화면을 비교하기 위한 독립 실행 미리보기. */
export default function PrototypePreview() {
  return (
    <iframe
      title="용접 품질 관리 v4-3 프로토타입"
      srcDoc={source}
      style={{
        position: 'fixed',
        inset: 0,
        width: '100%',
        height: '100%',
        border: 0,
        background: '#19212c',
      }}
    />
  )
}
