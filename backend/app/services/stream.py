"""스트림 시뮬레이션 (FR-05) — 샘플이 현장에서 순서대로 들어오는 것처럼 흉내 낸다.

백엔드 안의 스레드 하나가 N초마다 다음 샘플을 골라 `judge_sample` 로 판정한다.
화면은 `GET /api/inspections?since_id=` 로 새 판정을 받아 간다 (FR-11 알림의 재료).

- 러너는 프로세스에 하나다. 시작하면 돌고, 정지하거나 `limit` 만큼 판정하면 멈춘다.
- 샘플 순서는 시드 42 로 섞은 `weld_sample` 전체다. 알파벳순이면 한 결함이 몰려 나온다.
- 공정은 6공정에 라운드로빈이다 (설계서 8장 — Intel 데이터에 공정 개념이 없다).
- 입력 소스 어댑터(FR-12)는 MVP 이후다 (노션 9/17 Q5). 실카메라로 바꿀 때 이 파일을 어댑터로 교체한다.
"""

from __future__ import annotations

import datetime as dt
import random
import threading
from dataclasses import dataclass, field

from sqlalchemy import select

from app.db.models import Process, WeldSample
from app.db.session import SessionLocal
from app.services.inspections import judge_sample

SHUFFLE_SEED = 42


@dataclass
class StreamStatus:
    running: bool = False
    interval_sec: float = 0.0
    limit: int | None = None
    judged: int = 0
    last_inspection_id: int | None = None
    started_at: dt.datetime | None = None
    stopped_at: dt.datetime | None = None
    error: str | None = None
    created_ids: list[int] = field(default_factory=list, repr=False)


class StreamRunner:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.status = StreamStatus()

    # ── 조작 ──────────────────────────────────────────────────────
    def start(self, interval_sec: float, limit: int | None) -> StreamStatus:
        with self._lock:
            if self.status.running:
                raise RuntimeError("이미 돌고 있다")
            self._stop.clear()
            self.status = StreamStatus(
                running=True,
                interval_sec=interval_sec,
                limit=limit,
                started_at=dt.datetime.now(dt.timezone.utc),
            )
            self._thread = threading.Thread(target=self._run, name="stream-sim", daemon=True)
            self._thread.start()
            return self.status

    def stop(self) -> StreamStatus:
        self._stop.set()
        thread = self._thread
        if thread is not None:
            thread.join(timeout=10)
        return self.status

    # ── 본체 ──────────────────────────────────────────────────────
    def _run(self) -> None:
        try:
            with SessionLocal() as db:
                sample_ids = list(
                    db.scalars(select(WeldSample.sample_id).order_by(WeldSample.sample_id))
                )
                procs = list(db.scalars(select(Process.process_id).order_by(Process.process_id)))
            if not sample_ids or not procs:
                raise RuntimeError("샘플이나 공정이 없다. seed.py · load_intel.py 를 먼저 돌린다")
            random.Random(SHUFFLE_SEED).shuffle(sample_ids)

            i = 0
            while not self._stop.is_set():
                if self.status.limit is not None and self.status.judged >= self.status.limit:
                    break
                sample_id = sample_ids[i % len(sample_ids)]
                process_id = procs[i % len(procs)]
                i += 1
                with SessionLocal() as db:
                    sample = db.get(WeldSample, sample_id)
                    judged = judge_sample(db, sample, process_id)
                    with self._lock:
                        self.status.judged += 1
                        self.status.last_inspection_id = judged.inspection.inspection_id
                        self.status.created_ids.append(judged.inspection.inspection_id)
                # 정지 요청이 오면 바로 깬다
                if self._stop.wait(self.status.interval_sec):
                    break
        except Exception as e:  # noqa: BLE001 — 스레드라 여기서 안 잡으면 조용히 죽는다
            self.status.error = f"{type(e).__name__}: {e}"
        finally:
            with self._lock:
                self.status.running = False
                self.status.stopped_at = dt.datetime.now(dt.timezone.utc)


runner = StreamRunner()
