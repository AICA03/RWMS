"""시연용 판정 데이터를 만든다.

  python scripts/make_demo_inspections.py --limit 600
  python scripts/make_demo_inspections.py --clear      # 만든 것 전부 삭제

**이것은 모델 추론 결과가 아니다.** `manifest.csv`의 정답 라벨(CATEGORY)에서
그럴듯한 확률을 역으로 지어낸 것이다. 화면과 질의를 붙여 보려고 만든 것이고,
**모델이 붙으면 통째로 지우고 진짜 추론 결과로 바꾼다.**

성능 수치의 근거로 쓰면 안 된다. 여기서 나온 숫자를 보고서나 실험 기록에
옮기지 않는다 (BR-13).

만든 행은 `inspection.env_note`에 `DEMO_TAG`를 달아 두어 `--clear`로 정확히
지울 수 있게 했다. 시드와 `weld_sample` 적재분은 건드리지 않는다.
"""

from __future__ import annotations

import argparse
import datetime as dt
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import delete, func, select

from app.db.models import (
    ActionRecord,
    AppUser,
    Inspection,
    InspectionDefect,
    Process,
    SupervisorCall,
    Task,
    WeldSample,
)
from app.db.session import SessionLocal

DEMO_TAG = "DEMO_GENERATED"
KST = dt.timezone(dt.timedelta(hours=9))
DEMO_MEMOS = [
    "전류 5A 낮춰 재용접, 비드 정상 확인",
    "토치 각도 조정 후 재검사 통과",
    "와이어 송급 속도 조정, 재발 없음",
    "가스 유량 점검 후 재작업",
    "모재 표면 청소 후 재용접",
]
SEED = 42  # BR-09 — 시드를 고정하고 코드에 명시한다

# 원본 CATEGORY -> 결함 코드. 복합은 두 개다 (A-1-1).
CATEGORY_TO_CODES = {
    "Good": [],
    "Porosity": ["C01"],
    "Spatter": ["C02"],
    "Undercut": ["C03"],
    "Overlap": ["C04"],
    "Excessive_Convexity": ["C05"],
    "Excessive_Penetration": ["C06"],
    "Lack_of_Fusion": ["C07"],
    "Burnthrough": ["C08"],
    # 변형은 09-23 제거. 출력 헤드가 없으므로 정상과 같이 흘러간다
    "Warping": [],
    "Crater_Cracks": ["C09"],
    # 별도 클래스를 두지 않고 두 라벨을 동시에 1로 둔다 (A-1-1)
    "Porosity_w_Excessive_Penetration": ["C01", "C06"],
}
ALL_CODES = [f"C{i:02d}" for i in range(1, 10)]
THRESHOLD = 0.800
HOLD_RATE = 0.06  # 채널 불일치로 판단 보류가 되는 비율


def _probs(rng: random.Random, codes: list[str]) -> dict[str, float]:
    """정답 라벨에서 클래스별 확률을 지어낸다. 실제 모델 출력이 아니다."""
    out = {}
    for c in ALL_CODES:
        if c in codes:
            out[c] = round(rng.uniform(0.82, 0.985), 4)
        else:
            out[c] = round(rng.uniform(0.005, 0.22), 4)
    return out


def _channels(rng: random.Random, defective: bool, hold: bool):
    """(image, audio, sensor) 이상 점수. hold면 채널끼리 어긋나게 만든다."""
    if hold:
        # 이미지는 이상, 오디오는 정상 — S-04 채널 불일치 화면의 재료
        return (
            round(rng.uniform(0.70, 0.95), 4),
            round(rng.uniform(0.05, 0.25), 4),
            round(rng.uniform(0.30, 0.60), 4),
        )
    if defective:
        return tuple(round(rng.uniform(0.65, 0.97), 4) for _ in range(3))
    return tuple(round(rng.uniform(0.02, 0.30), 4) for _ in range(3))


def clear() -> None:
    with SessionLocal() as s:
        ids = [
            r
            for r in s.scalars(
                select(Inspection.inspection_id).where(Inspection.env_note == DEMO_TAG)
            )
        ]
        if not ids:
            print("지울 시연 데이터가 없다.")
            return
        s.execute(delete(ActionRecord).where(ActionRecord.inspection_id.in_(ids)))
        s.execute(delete(SupervisorCall).where(SupervisorCall.inspection_id.in_(ids)))
        s.execute(delete(Task).where(Task.inspection_id.in_(ids)))
        s.execute(delete(InspectionDefect).where(InspectionDefect.inspection_id.in_(ids)))
        s.execute(delete(Inspection).where(Inspection.inspection_id.in_(ids)))
        s.commit()
        print(f"시연 판정 {len(ids)}건과 딸린 TASK·결함 확률을 지웠다.")


def generate(limit: int, days: int) -> None:
    rng = random.Random(SEED)

    with SessionLocal() as s:
        if s.scalar(
            select(func.count()).select_from(Inspection).where(Inspection.env_note == DEMO_TAG)
        ):
            sys.exit("이미 시연 데이터가 있다. --clear 로 지우고 다시 만든다.")

        procs = [p.process_id for p in s.scalars(select(Process).order_by(Process.process_id))]
        workers = [
            u
            for u in s.scalars(
                select(AppUser).where(AppUser.role == "WORKER").order_by(AppUser.user_id)
            )
        ]
        if not procs or not workers:
            sys.exit("시드가 없다. scripts/seed.py 를 먼저 돌린다.")

        # sample_id 순으로 앞에서 자르면 클래스가 치우친다. 알파벳순이라
        # burnthrough_* 같은 결함이 앞에 몰려 정상이 거의 안 뽑힌다.
        # 전체에서 무작위로 뽑되 시드를 고정한다 (BR-09).
        all_samples = list(s.scalars(select(WeldSample).order_by(WeldSample.sample_id)))
        samples = rng.sample(all_samples, min(limit, len(all_samples)))
        if not samples:
            sys.exit("샘플이 없다. scripts/load_intel.py 를 먼저 돌린다.")

        # 공정별 담당자 (배열 안에 그 공정이 있는 사람)
        owner = {}
        for p in procs:
            cand = [w for w in workers if p in (w.process_ids or [])]
            owner[p] = cand[0] if cand else None

        now = dt.datetime.now(dt.timezone.utc)
        n_def = n_hold = n_norm = n_task = 0

        for idx, smp in enumerate(samples):
            codes = CATEGORY_TO_CODES.get(smp.category or "Good", [])
            hold = rng.random() < HOLD_RATE
            probs = _probs(rng, codes)
            over = [c for c, p in probs.items() if p >= THRESHOLD]

            if hold:
                status = "HOLD"
                n_hold += 1
            elif over:
                status = "DEFECT"
                n_def += 1
            else:
                status = "NORMAL"
                n_norm += 1

            img, aud, sen = _channels(rng, bool(over), hold)
            # 배치를 6공정에 라운드로빈으로 배정한다 (설계서 8장)
            pid = procs[idx % len(procs)]

            # 판정 단위는 사진 1장 — 샘플의 5장 중 하나를 고른다 (사진 없는 샘플은 HOLD 재료)
            image_no = rng.randrange(len(smp.image_paths)) if smp.image_paths else None
            insp = Inspection(
                sample_id=smp.sample_id,
                process_id=pid,
                status=status,
                threshold=THRESHOLD,
                is_conflict=hold,
                inspected_at=now
                - dt.timedelta(days=rng.uniform(0, days), hours=rng.uniform(0, 24)),
                image_no=image_no,
                image_score=img,
                image_missing=image_no is None,
                audio_score=aud,
                audio_missing=smp.audio_path is None,
                sensor_score=sen,
                sensor_missing=smp.sensor_path is None,
                env_note=DEMO_TAG,
            )
            s.add(insp)
            s.flush()

            for c, p in probs.items():
                s.add(
                    InspectionDefect(
                        inspection_id=insp.inspection_id,
                        defect_code=c,
                        probability=p,
                        is_over_threshold=p >= THRESHOLD,
                    )
                )

            # 결함·보류만 TASK 를 만든다. 정상은 만들지 않는다 (FR-24)
            if status in ("DEFECT", "HOLD"):
                n_task += 1
                t = Task(
                    inspection_id=insp.inspection_id,
                    status="NEW",
                    created_at=insp.inspected_at,
                )
                # 지난 날짜 건은 대부분 처리된 이력이고, 오늘 건만 세 단계가 섞여 있다.
                # (09-29: 전부 미처리로 두면 알림 종이 700건 가까이 찍혀 시연이 안 된다)
                w = owner.get(pid)
                r = rng.random()
                today = insp.inspected_at.astimezone(KST).date() == now.astimezone(KST).date()
                ack_p, done_p = (0.45, 0.20) if today else (0.98, 0.95)
                if w and r < ack_p:
                    t.status = "ACKNOWLEDGED"
                    t.acknowledged_by = w.user_id
                    t.acknowledged_at = insp.inspected_at + dt.timedelta(minutes=rng.uniform(1, 90))
                    t.ack_source = "EXPLICIT" if rng.random() < 0.5 else "ACTION_SAVED"
                    if r < done_p:  # 완료는 조치 기록 저장으로만 생긴다 — 기록도 같이 남긴다
                        t.completed_by = w.user_id
                        t.completed_at = t.acknowledged_at + dt.timedelta(hours=rng.uniform(0.2, 8))
                        s.add(
                            ActionRecord(
                                inspection_id=insp.inspection_id,
                                content=f"[판정:{'정상' if status == 'HOLD' and rng.random() < 0.5 else '결함'}] "
                                + rng.choice(DEMO_MEMOS),
                                result_status=rng.choice(["NORMAL", "PARTIAL_IMPROVED", "SAME"]),
                                performed_by=w.user_id,
                                performed_at=t.completed_at,
                            )
                        )
                s.add(t)

        s.commit()

        pending = s.scalar(
            select(func.count()).select_from(Task).where(Task.completed_at.is_(None))
        )

    print(f"시연 판정 {len(samples)}건 생성")
    print(f"  정상 {n_norm} · 결함 {n_def} · 판단 보류 {n_hold}")
    print(f"  TASK {n_task}건 (미처리 {pending}건)")
    print(f"  기간: 최근 {days}일에 흩어 놓음")
    print()
    print("  " + "=" * 56)
    print("  이 숫자는 모델 추론 결과가 아니라 정답 라벨에서 지어낸 것이다.")
    print("  모델이 붙으면 --clear 로 지우고 진짜 결과로 바꾼다.")
    print("  " + "=" * 56)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=600, help="만들 판정 건수")
    ap.add_argument("--days", type=int, default=30, help="며칠에 걸쳐 흩어 놓을지")
    ap.add_argument("--clear", action="store_true", help="시연 데이터만 지운다")
    a = ap.parse_args()
    clear() if a.clear else generate(a.limit, a.days)
