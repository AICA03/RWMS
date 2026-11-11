"""스트림 시뮬레이션 (FR-05) — 샘플이 현장에서 순서대로 들어오는 것처럼 흉내 낸다.

백엔드 안의 스레드 하나가 N초마다 다음 **사진 1장**을 골라 `judge_sample` 로 판정한다
(판정 단위는 사진 1장 — 2026-09-29. Intel 샘플의 5장은 각각 별개 건으로 흘린다).
화면은 `GET /api/inspections?since_id=` 로 새 판정을 받아 간다 (FR-11 알림의 재료).

- 러너는 프로세스에 하나다. 시작하면 돌고, 정지하거나 `limit` 만큼 판정하면 멈춘다.
- 사진 순서는 시드 42 로 섞되 **3건에 1건은 정상(Good)** 이 오게 끼운다. 원본은 정상이 20%뿐이라
  그대로 흘리면 결함만 이어져 시연이 단조롭다. 이 비율은 시연용이지 현장 비율이 아니다.
- 공정은 시드 고정 무작위다. 라운드로빈(6)과 정상 간격(3)이 맞물리면 정상이 A3·B3에만
  떨어져 다른 공정 담당자는 정상을 한 번도 못 본다 (2026-09-29에 실제로 겪음).
- 샘플 풀은 모델 계열을 따른다 (10-30 "현장 사진 추가"): `MODEL_CHAIN=field` 면 현장 샘플(`field/…`)만,
  아니면 Intel 샘플만 흘린다. 현장 모델에 Intel 사진을, Intel 모델에 현장 사진을 넣지 않기 위해서다.
- 입력 소스 어댑터(FR-12)는 MVP 이후다 (노션 9/17 Q5). 실카메라로 바꿀 때 이 파일을 어댑터로 교체한다.
"""

from __future__ import annotations

import datetime as dt
import random
import threading
from dataclasses import dataclass, field
from typing import TypeVar

from sqlalchemy import select

from app.config import is_field_sample
from app.db.models import Process, WeldSample
from app.db.session import SessionLocal
from app.services import ml_bridge, part_side
from app.services.inspections import judge_sample

K = TypeVar("K")
SHUFFLE_SEED = 42
GOOD_EVERY = 3  # 시연 순서: 3건마다 정상 1건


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
    process_ids: list[int] = field(default_factory=list)  # 비면 전 공정
    created_ids: list[int] = field(default_factory=list, repr=False)


def pool_for_chain(sample_ids: list[str], chain: str) -> list[str]:
    """모델 계열에 맞는 샘플만. `field` 면 현장 샘플, 그 밖(intel)이면 Intel 샘플."""
    want_field = chain == "field"
    return [sid for sid in sample_ids if is_field_sample(sid) == want_field]


def demo_order(rows: list[tuple[K, str | None]]) -> list[K]:
    """시연 순서. 정상과 결함을 따로 섞은 뒤 GOOD_EVERY 건마다 정상 1건을 끼운다.
    `rows` 는 (키, 원본 CATEGORY). 키는 무엇이든 된다 — 스트림은 (sample_id, image_no) 를 쓴다.

    정상이 먼저 바닥나면 나머지는 결함만, 결함이 먼저 바닥나면 정상만 이어진다.
    """
    rng = random.Random(SHUFFLE_SEED)
    good = [sid for sid, cat in rows if cat == "Good"]
    bad = [sid for sid, cat in rows if cat != "Good"]
    rng.shuffle(good)
    rng.shuffle(bad)
    out: list[K] = []
    gi = bi = 0
    while gi < len(good) or bi < len(bad):
        take_good = (len(out) % GOOD_EVERY == GOOD_EVERY - 1 and gi < len(good)) or bi >= len(bad)
        if take_good:
            out.append(good[gi])
            gi += 1
        else:
            out.append(bad[bi])
            bi += 1
    return out


class StreamRunner:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.status = StreamStatus()

    # ── 조작 ──────────────────────────────────────────────────────
    def start(
        self, interval_sec: float, limit: int | None, process_ids: list[int] | None = None
    ) -> StreamStatus:
        with self._lock:
            if self.status.running:
                raise RuntimeError("이미 돌고 있다")
            self._stop.clear()
            self.status = StreamStatus(
                running=True,
                interval_sec=interval_sec,
                limit=limit,
                process_ids=list(process_ids or []),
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
                rows = db.execute(
                    select(WeldSample.sample_id, WeldSample.category, WeldSample.image_paths)
                    # Drive 수신함으로 들어온 샘플은 흘리지 않는다 — 시연 순서(시드 고정)가 바뀐다
                    .where(WeldSample.split.is_distinct_from("UPLOAD"))
                    .order_by(WeldSample.sample_id)
                ).all()
                procs = list(db.scalars(select(Process.process_id).order_by(Process.process_id)))
            if self.status.process_ids:
                procs = [p for p in procs if p in self.status.process_ids]
            keep = set(pool_for_chain([sid for sid, _, _ in rows], ml_bridge.MODEL_CHAIN))
            rows = [r for r in rows if r[0] in keep]
            if not rows or not procs:
                raise RuntimeError(
                    "샘플이나 공정이 없다. seed.py 와 load_intel.py(또는 MODEL_CHAIN=field 면 "
                    "load_field.py) 를 먼저 돌린다"
                )
            # Intel 은 샘플 하나의 사진 5장이 각각 한 건(09-29). 현장은 제품 1개 = 비드 5장이 한 세트라
            # 샘플이 한 건이고 image_no 없이 judge_sample 이 세트 판정한다(10-28). 사진 없는 샘플은 흘리지 않는다
            if ml_bridge.MODEL_CHAIN == "field":
                units = demo_order([((sid, None), cat) for sid, cat, paths in rows if paths])
            else:
                units = demo_order(
                    [((sid, n), cat) for sid, cat, paths in rows for n in range(len(paths or []))]
                )
            if not units:
                raise RuntimeError("사진이 있는 샘플이 없다")
            # 공정은 부품 side(RH·LH)로 정한다 (11-10, 소민 14절 R2). side 가 없는 샘플(Intel)만 무작위 배정.
            # `process_ids` 를 주면 그 공정(=좌우)의 부품만 흘린다. 표에 없는 현장 부품은 흘리지 않는다
            with SessionLocal() as db:
                by_side = {code: pid for pid, code in part_side.process_codes(db).items()}

            def process_of(sample_id: str, rng: random.Random) -> int | None:
                side = part_side.side_of(sample_id)
                if side is not None:
                    pid = by_side.get(side)
                elif part_side.part_no_of(sample_id) is not None:
                    pid = None
                else:
                    pid = rng.choice(procs)
                return pid if pid in procs else None

            proc_rng = random.Random(SHUFFLE_SEED + 1)
            assigned = [(u, process_of(u[0], proc_rng)) for u in units]
            units = [(u, pid) for u, pid in assigned if pid is not None]
            if not units:
                raise RuntimeError("흘릴 샘플이 없다 — 고른 공정(RH·LH)에 해당하는 부품이 없다")

            i = 0
            while not self._stop.is_set():
                if self.status.limit is not None and self.status.judged >= self.status.limit:
                    break
                (sample_id, image_no), process_id = units[i % len(units)]
                i += 1
                with SessionLocal() as db:
                    sample = db.get(WeldSample, sample_id)
                    judged = judge_sample(db, sample, process_id, image_no)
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
