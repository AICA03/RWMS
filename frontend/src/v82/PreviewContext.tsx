import { useEffect, useState, type ReactNode } from 'react'
import { apiRequest } from '../api/client'
import { isPreview, type Snapshot } from './data'
import { Context } from './previewState'
export function PreviewProvider({ children }: { children: ReactNode }) {
  const [data, setData] = useState<Snapshot | null>(null),
    [error, setError] = useState(''),
    [ack, setAck] = useState<string[]>([])
  useEffect(() => {
    if (!isPreview()) return
    const c = new AbortController()
    void apiRequest<Snapshot>('/__preview/v82-data', { signal: c.signal })
      .then(setData)
      .catch((e) => {
        if (!c.signal.aborted) setError(e.message)
      })
    return () => c.abort()
  }, [])
  return (
    <Context.Provider
      value={{
        addRecord: (record) =>
          setData((d) => (d ? { ...d, records: [record, ...d.records] } : d)),
        updateRecord: (id, patch) =>
          setData((d) =>
            d
              ? {
                  ...d,
                  records: d.records.map((r) =>
                    r.id === id ? { ...r, ...patch } : r,
                  ),
                }
              : d,
          ),
        addUser: (user) =>
          setData((d) => (d ? { ...d, users: [...d.users, user] } : d)),
        data,
        error,
        ack,
        acknowledge: (id) => setAck((a) => (a.includes(id) ? a : [...a, id])),
        complete: (id, by) =>
          setData((d) =>
            d
              ? {
                  ...d,
                  records: d.records.map((r) =>
                    r.id === id && r.callAdmin
                      ? {
                          ...r,
                          callAdmin: {
                            ...r.callAdmin,
                            completed: {
                              by,
                              at: new Date().toLocaleString('ko-KR', {
                                timeZone: 'Asia/Seoul',
                              }),
                            },
                          },
                        }
                      : r,
                  ),
                }
              : d,
          ),
      }}
    >
      {children}
    </Context.Provider>
  )
}
