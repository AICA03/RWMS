// 미리보기(v82) 상태 컨텍스트와 훅. 컴포넌트(PreviewProvider)는 PreviewContext.tsx 에 있고,
// Fast Refresh 가 컴포넌트 파일에 다른 export 를 싫어해서 여기로 뗐다 (10-29).
import { createContext, useContext } from 'react'
import type { Row, Worker, Snapshot } from './data'

export type PreviewState = {
  addRecord: (record: Row) => void
  updateRecord: (id: string, patch: Partial<Row>) => void
  addUser: (user: Worker) => void
  data: Snapshot | null
  error: string
  ack: string[]
  acknowledge: (id: string) => void
  complete: (id: string, by: string) => void
}
export const Context = createContext<PreviewState>({
  addRecord: () => {},
  updateRecord: () => {},
  addUser: () => {},
  data: null,
  error: '',
  ack: [],
  acknowledge: () => {},
  complete: () => {},
})
export const usePreview = () => useContext(Context)
