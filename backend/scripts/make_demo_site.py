"""시연용으로 사이트를 채운다 — 판정 이력(최근 N일) · 조치 기록 · 관리자 호출 · 현장 지식 · 보고서 (11-12).

  SEED_PASSWORD=... python scripts/make_demo_site.py            # 최근 14일
  SEED_PASSWORD=... python scripts/make_demo_site.py --days 21
  python scripts/make_demo_site.py --clear                       # 이 스크립트가 만든 것만 지운다

`make_demo_inspections.py`(09월, Intel 샘플 · 사진 1장 · 지어낸 확률)의 현장판이다. 다른 점:

- **판정은 실제 모델이 낸다.** 적재된 현장 샘플(`field/…`, Drive 로 올라온 것은 제외)을 `judge_sample` 로 세트 판정하고,
  같은 샘플이 다른 날에 또 나오면 그 결과를 복사한다. 지어낸 확률이 아니다.
- **지어낸 것은 "언제·누가·무슨 조치를 했는가"다.** 판정 시각을 최근 N일의 근무 시간에 흩어 놓고, 지난 날의 결함·보류에는
  조치 메모·재검사 결과·TASK 처리를 붙인다. 현장 지식 글과 관리자 호출도 예시다. **실제 현장 기록이 아니다.**
- 보고서는 그 이력으로 API 를 그대로 불러 만든다(LLM 키가 있으면 LLM 이 다듬은 글). 수치는 위 이력의 집계다.

성능 수치의 근거로 쓰지 않는다 — 판정 사진이 줄인 사본일 수 있고(`load_field.py --allow-resized`) 이력은 연출이다 (BR-13).
만든 판정은 `inspection.env_note = DEMO_TAG`, 현장 지식은 `conditions._demo`, 보고서는 `params.demo` 로 표시해 `--clear` 가
정확히 그것만 지운다. 시드·적재 샘플·Drive 로 들어온 판정은 건드리지 않는다.
"""

from __future__ import annotations

import argparse
import datetime as dt
import os
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import delete, select, text, update  # noqa: E402

from app.db.models import (  # noqa: E402
    ActionRecord,
    AppUser,
    Inspection,
    InspectionDefect,
    Knowhow,
    Report,
    SupervisorCall,
    Task,
    WeldSample,
)
from app.db.session import SessionLocal  # noqa: E402
from app.main import create_app  # noqa: E402
from app.services import part_side  # noqa: E402
from app.services.drive_inbox import UPLOAD_SPLIT  # noqa: E402
from app.services.inspections import judge_sample  # noqa: E402

DEMO_TAG = "DEMO_SITE"
SEED = 42  # BR-09
KST = dt.timezone(dt.timedelta(hours=9))
MANAGER = "20150031"
AUTHOR = "20240001"  # 현장 지식 작성자 — 한국어 계정(글이 한국어라 계정 언어와 맞춘다)

# 조치 메모 — 결함 코드별 예시. 판정 표시([판정:…])는 화면이 쓰는 형식 그대로다
MEMOS = {
    "C01": [
        "노즐 안쪽 스패터 제거 후 재용접, 기공 없음 확인",
        "보호 가스 유량이 낮아 18L/min 으로 맞춘 뒤 재용접",
        "모재 표면 유분 닦아내고 재용접, 외관 양호",
    ],
    "C08": [
        "전류 10A 낮춰 재용접, 뚫린 부위 덧살 보수",
        "이음부 틈이 벌어져 지그 다시 체결한 뒤 재용접",
        "끝단에서 토치 머무는 시간 줄여 재용접",
    ],
    "C09": [
        "비드 끝단 되돌리기 용접으로 크레이터 메움",
        "종단 크레이터 처리 시간 0.3초 늘린 뒤 재용접",
        "크랙 부위 그라인딩 후 수정 용접, 침투 확인",
    ],
    "C05": [
        "용접 속도 올려 재용접, 비드 높이 정상 범위",
        "덧살 그라인더로 다듬고 외관 재확인",
    ],
}
MEMOS_DEFAULT = ["비드 외관 재확인 후 수정 용접", "토치 각도 조정 후 재용접, 재검사 통과"]
MEMOS_NORMAL = [
    "육안으로 다시 확인한 결과 이상 없음, 조명 반사로 판단",
    "표면 얼룩으로 확인, 비드 형상 정상",
    "확대 확인 결과 결함 아님, 스패터 부착 자국",
]

KNOWHOW = [
    {
        "title": "기공이 연달아 나오면 노즐부터 확인",
        "content": "같은 부품에서 기공이 두 번 이상 나오면 노즐 안쪽에 스패터가 쌓였는지 먼저 본다. "
        "스패터가 가스 흐름을 가려 보호가 깨진 경우가 대부분이었다. 노즐 청소 뒤 방지제를 얇게 바르고 재용접한다.",
        "defect_codes": ["C01"],
        "conditions": {
            "material": "아연도금 강판",
            "thickness": "2.0t",
            "current": "180A",
            "voltage": "22V",
            "gas": "Ar 80% + CO2 20%, 18L/min",
            "situation": "오전 작업 중 같은 비드 위치에서 기공이 연속 발생",
            "judgment": "가스 유량계는 정상인데 노즐 끝 스패터가 절반쯤 막고 있었음",
            "result": "노즐 청소 후 재용접 20개 연속 기공 없음",
            "caution": "용접 전 노즐 스패터를 눈으로 확인한다. 교대 직후 첫 부품은 반드시 본다",
        },
    },
    {
        "title": "가스 호스 연결부 누설로 생긴 기공",
        "content": "노즐이 깨끗한데도 기공이 흩어져 나오면 가스 호스 연결부를 비눗물로 확인한다. "
        "유량계 숫자는 정상이어도 토치 쪽으로 가는 양이 부족할 수 있다.",
        "defect_codes": ["C01"],
        "conditions": {
            "gas": "Ar 80% + CO2 20%",
            "situation": "비드 전체에 작은 기공이 흩어져 발생, 노즐 청소로 해결 안 됨",
            "judgment": "호스 연결부에서 가스가 새는 소리 확인",
            "result": "연결부 클램프 교체 후 정상",
            "caution": "유량계 숫자만 믿지 않는다. 주 1회 연결부 누설을 점검한다",
        },
    },
    {
        "title": "용락은 틈부터 — 지그 체결 확인",
        "content": "판이 뚫리는 용락은 전류보다 이음부 틈이 원인인 경우가 많다. 지그 클램프가 덜 잠겨 판이 뜨면 "
        "같은 전류에서도 뚫린다. 전류를 내리기 전에 지그 체결 상태를 먼저 본다.",
        "defect_codes": ["C08"],
        "conditions": {
            "thickness": "1.6t",
            "current": "170A",
            "situation": "특정 지그에서 나온 부품만 용락이 반복",
            "judgment": "해당 지그 클램프 한 곳이 마모돼 판이 0.5mm 가량 떠 있었음",
            "result": "클램프 교체 후 용락 없음",
            "caution": "용락이 한 지그에 몰리면 전류를 건드리지 말고 지그를 본다",
        },
    },
    {
        "title": "끝단 용락 — 종단에서 머무는 시간 줄이기",
        "content": "비드 끝에서만 뚫리면 종단에서 토치가 머무는 시간이 길어 열이 몰린 것이다. "
        "크레이터 처리 전류를 낮추거나 머무는 시간을 줄인다.",
        "defect_codes": ["C08"],
        "conditions": {
            "situation": "비드 시작·중간은 정상인데 끝단만 뚫림",
            "judgment": "종단 처리 구간의 입열 과다",
            "result": "종단 전류를 본 전류의 70% 로 낮춘 뒤 정상",
            "caution": "끝단을 메우려고 오래 머물면 오히려 뚫린다",
        },
    },
    {
        "title": "크레이터 크랙은 끝단을 되돌려 메운다",
        "content": "비드 끝이 움푹 꺼진 채 식으면 그 자리에 크랙이 생긴다. 끝에서 바로 멈추지 말고 "
        "5mm 정도 되돌아와 메운 뒤 아크를 끊는다.",
        "defect_codes": ["C09"],
        "conditions": {
            "current": "185A",
            "situation": "비드 끝 크레이터 가운데에 가는 크랙",
            "judgment": "종단에서 아크를 바로 끊어 크레이터가 채워지지 않음",
            "result": "되돌리기 용접 적용 후 크랙 없음",
            "caution": "크랙은 그라인딩으로 완전히 없앤 뒤 다시 용접한다. 위에 덧붙이기만 하면 남는다",
        },
    },
    {
        "title": "크랙과 스패터 자국 구분하기",
        "content": "끝단에 붙은 스패터나 슬래그 줄이 크랙처럼 보일 때가 있다. 손톱이나 솔로 긁어 떨어지면 크랙이 아니다. "
        "애매하면 판단 보류로 두고 관리자를 호출한다.",
        "defect_codes": ["C09"],
        "conditions": {
            "situation": "모델이 크랙으로 본 비드를 확인해 보니 스패터 자국",
            "judgment": "솔로 닦으니 줄이 사라짐",
            "result": "판정을 정상으로 바꾸고 사유 기록",
            "caution": "닦아 보지 않고 정상으로 넘기지 않는다",
        },
    },
    {
        "title": "과볼록은 속도와 와이어 송급을 같이 본다",
        "content": "비드가 지나치게 솟으면 용접 속도가 느리거나 와이어 송급이 많다. 속도를 먼저 올려 보고, "
        "그래도 솟으면 송급 속도를 낮춘다. 다듬기는 마지막 수단이다.",
        "defect_codes": ["C05"],
        "conditions": {
            "voltage": "21V",
            "situation": "비드 가운데가 높게 솟고 가장자리 융합이 약함",
            "judgment": "전압 대비 송급량 과다",
            "result": "송급 속도 5% 낮춘 뒤 비드 높이 정상",
            "caution": "그라인더로 깎아 맞추면 다음 부품에서 다시 나온다. 조건을 고친다",
        },
    },
    {
        "title": "교대 직후 첫 5개는 전수 확인",
        "content": "교대하고 처음 용접한 5개는 판정 결과와 상관없이 눈으로 한 번 더 본다. "
        "앞 근무에서 조건을 바꿨거나 소모품이 닳았을 때 가장 먼저 드러나는 구간이다.",
        "defect_codes": ["C01", "C08"],
        "conditions": {
            "situation": "교대 직후 결함이 몰려 나온 날이 여러 번 있었음",
            "judgment": "앞 근무의 조건 변경·팁 마모가 인수인계에서 빠짐",
            "result": "첫 5개 확인을 정해 둔 뒤 초반 결함을 바로 잡음",
            "caution": "인수인계 자료의 미처리 작업과 조건 변경을 먼저 읽는다",
        },
    },
]


def clear() -> None:
    with SessionLocal() as s:
        ids = list(
            s.scalars(select(Inspection.inspection_id).where(Inspection.env_note == DEMO_TAG))
        )
        s.execute(delete(ActionRecord).where(ActionRecord.inspection_id.in_(ids)))
        s.execute(delete(SupervisorCall).where(SupervisorCall.inspection_id.in_(ids)))
        s.execute(delete(Task).where(Task.inspection_id.in_(ids)))
        s.execute(delete(InspectionDefect).where(InspectionDefect.inspection_id.in_(ids)))
        s.execute(delete(Inspection).where(Inspection.inspection_id.in_(ids)))
        k = s.execute(delete(Knowhow).where(Knowhow.conditions["_demo"].astext == "1")).rowcount
        r = s.execute(delete(Report).where(Report.params["demo"].astext == "true")).rowcount
        s.commit()
    print(f"시연 판정 {len(ids)}건 · 현장 지식 {k}건 · 보고서 {r}건을 지웠다.")


def _slots(rng: random.Random, days: int, per_day: int, now: dt.datetime) -> list[dt.datetime]:
    """최근 `days` 일의 근무 시간(08:30~17:30, 일요일 제외)에 하루 `per_day` ±25% 건. 오늘은 지금까지만."""
    today = now.astimezone(KST).date()
    out: list[dt.datetime] = []
    for back in range(days - 1, -1, -1):
        day = today - dt.timedelta(days=back)
        if day.weekday() == 6:
            continue
        start = dt.datetime.combine(day, dt.time(8, 30), KST)
        for _ in range(rng.randint(round(per_day * 0.75), round(per_day * 1.25))):
            at = start + dt.timedelta(minutes=rng.uniform(0, 9 * 60))
            if at < now - dt.timedelta(minutes=10):
                out.append(at)
    return sorted(out)


def _clone(s, src: Inspection, defects: list[InspectionDefect], at: dt.datetime) -> Inspection:
    insp = Inspection(
        sample_id=src.sample_id,
        process_id=src.process_id,
        status=src.status,
        threshold=src.threshold,
        is_conflict=src.is_conflict,
        inspected_at=at,
        image_no=src.image_no,
        image_score=src.image_score,
        image_missing=src.image_missing,
        beads=src.beads,
        audio_missing=True,
        sensor_missing=True,
        env_note=DEMO_TAG,
    )
    s.add(insp)
    s.flush()
    for d in defects:
        s.add(
            InspectionDefect(
                inspection_id=insp.inspection_id,
                defect_code=d.defect_code,
                probability=d.probability,
                is_over_threshold=d.is_over_threshold,
            )
        )
    if insp.status != "NORMAL":
        s.add(Task(inspection_id=insp.inspection_id, status="NEW", created_at=at))
    return insp


def make_history(days: int, per_day: int, add: bool = False) -> list[int]:
    """`add` — 이미 만든 이력은 두고, 아직 판정이 없는 샘플만 한 번씩 판정해 같은 기간에 끼워 넣는다."""
    rng = random.Random(SEED + 1 if add else SEED)
    now = dt.datetime.now(dt.timezone.utc)
    made: list[int] = []
    with SessionLocal() as s:
        if not add and s.scalar(
            select(Inspection.inspection_id).where(Inspection.env_note == DEMO_TAG)
        ):
            sys.exit(
                "이미 시연 이력이 있다. --clear 로 지우고 다시 만들거나 --add 로 새 샘플만 더한다."
            )
        judged = set(s.scalars(select(Inspection.sample_id))) if add else set()
        samples = [
            x
            for x in s.scalars(select(WeldSample).order_by(WeldSample.sample_id))
            if x.sample_id.startswith("field/")
            and x.split != UPLOAD_SPLIT
            and part_side.side_of(x.sample_id)
            and len(x.image_paths or []) == 5  # 그룹핑된 부품(비드 5장)만
            and x.sample_id not in judged
        ]
        if not samples:
            sys.exit(
                "더할 샘플이 없다 — 전부 판정돼 있다."
                if add
                else "현장 샘플이 없다. scripts/load_field.py 를 먼저 돌린다."
            )
        workers: dict[int, list[AppUser]] = {}
        for u in s.scalars(select(AppUser).where(AppUser.role == "WORKER")):
            for pid in u.process_ids or []:
                workers.setdefault(pid, []).append(u)

        if add:  # 샘플마다 한 건 — 넉넉히 뽑아 샘플 수만큼만 쓴다
            slots = _slots(rng, days, max(per_day, -(-len(samples) // 8)), now)
            slots = sorted(rng.sample(slots, min(len(slots), len(samples))))
        else:
            slots = _slots(rng, days, per_day, now)
        order = rng.sample(samples, len(samples))
        template: dict[str, tuple[Inspection, list[InspectionDefect]]] = {}
        today = now.astimezone(KST).date()
        print(
            f"현장 샘플 {len(samples)}개 · 판정 {len(slots)}건을 최근 {days}일에 만든다 (모델 추론 포함)"
        )
        for n, at in enumerate(slots):
            smp = order[n % len(order)]
            if smp.sample_id in template:
                insp = _clone(s, *template[smp.sample_id], at)
            else:
                pid = part_side.process_id_for(s, smp.sample_id, None)
                insp = judge_sample(s, smp, pid).inspection  # 실제 모델. 커밋한다
                insp.inspected_at, insp.env_note = at, DEMO_TAG
                s.execute(
                    update(Task)
                    .where(Task.inspection_id == insp.inspection_id)
                    .values(created_at=at)
                )
                defects = list(
                    s.scalars(
                        select(InspectionDefect).where(
                            InspectionDefect.inspection_id == insp.inspection_id
                        )
                    )
                )
                template[smp.sample_id] = (insp, defects)
            made.append(insp.inspection_id)

            # 결함·보류의 처리 이력 — 지난 날은 대부분 조치 완료, 오늘 건은 일부만
            task = s.scalar(select(Task).where(Task.inspection_id == insp.inspection_id))
            crew = workers.get(insp.process_id) or []
            if task is None or not crew:
                continue
            is_today = at.astimezone(KST).date() == today
            ack_p, done_p = (0.45, 0.25) if is_today else (0.98, 0.94)
            r = rng.random()
            if r >= ack_p:
                continue
            w = rng.choice(crew)
            task.status = "ACKNOWLEDGED"
            task.acknowledged_by = w.user_id
            task.acknowledged_at = min(now, at + dt.timedelta(minutes=rng.uniform(1, 40)))
            task.ack_source = "ACTION_SAVED" if r < done_p else "EXPLICIT"
            if r >= done_p:
                continue
            done_at = min(now, task.acknowledged_at + dt.timedelta(minutes=rng.uniform(5, 120)))
            over = sorted(
                (d for d in template[smp.sample_id][1] if d.is_over_threshold),
                key=lambda d: -float(d.probability),
            )
            if insp.status == "HOLD" or (not over) or rng.random() < 0.12:
                content, result = f"[판정:정상] {rng.choice(MEMOS_NORMAL)}", None
            else:
                memo = rng.choice(MEMOS.get(over[0].defect_code, MEMOS_DEFAULT))
                content = f"[판정:결함] {memo}"
                result = rng.choices(
                    ["NORMAL", "PARTIAL_IMPROVED", "SAME", "OTHER_DEFECT"], [62, 20, 12, 6]
                )[0]
            s.add(
                ActionRecord(
                    inspection_id=insp.inspection_id,
                    content=content,
                    source_language="ko",
                    content_language="ko",
                    result_status=result,
                    performed_by=w.user_id,
                    performed_at=done_at,
                )
            )
            task.completed_by, task.completed_at = w.user_id, done_at
        s.commit()

        # 관리자 호출 — 최근 결함 3건. 가장 최근 것은 아직 확인 전
        recent = (
            []  # 호출은 처음 만들 때 넣은 3건으로 둔다
            if add
            else list(
                s.scalars(
                    select(Inspection)
                    .where(Inspection.env_note == DEMO_TAG, Inspection.status == "DEFECT")
                    .order_by(Inspection.inspected_at.desc())
                    .limit(3)
                )
            )
        )
        manager = s.scalar(select(AppUser).where(AppUser.login_id == MANAGER))
        for i, insp in enumerate(recent):
            crew = workers.get(insp.process_id) or []
            if not crew:
                continue
            at = min(now, insp.inspected_at + dt.timedelta(minutes=6))
            call = SupervisorCall(
                requested_by=crew[0].user_id,
                inspection_id=insp.inspection_id,
                process_id=insp.process_id,
                requested_at=at,
            )
            if i > 0 and manager:
                call.seen_at = min(now, at + dt.timedelta(minutes=4))
                call.completed_by = manager.user_id
                call.completed_at = min(now, at + dt.timedelta(minutes=25))
            s.add(call)
        s.commit()
        by = dict(
            s.execute(
                text("select status, count(*) from inspection where env_note = :t group by 1"),
                {"t": DEMO_TAG},
            ).all()
        )
        open_tasks = s.scalar(
            text(
                "select count(*) from task t join inspection i using (inspection_id) "
                "where i.env_note = :t and t.completed_at is null"
            ),
            {"t": DEMO_TAG},
        )
    print(
        f"  판정 {len(made)}건 {by} · 미처리 TASK {open_tasks}건 · 모델로 직접 판정한 샘플 {len(template)}개"
    )
    return made


def _login(login_id: str, password: str) -> TestClient:
    # https — 서버는 세션 쿠키가 Secure 라 http 기본 주소로는 로그인 뒤 요청에 쿠키가 안 실린다
    c = TestClient(create_app(), base_url="https://testserver")
    r = c.post("/api/auth/login", json={"login_id": login_id, "password": password})
    if r.status_code != 200:
        sys.exit(f"{login_id} 로그인 실패 ({r.status_code}). SEED_PASSWORD 를 확인한다")
    return c


def make_knowhow(password: str) -> None:
    c = _login(AUTHOR, password)
    ids = []
    for k in KNOWHOW:
        body = {**k, "conditions": {**k["conditions"], "_demo": "1"}}
        r = c.post("/api/knowhow", json=body)
        if r.status_code != 201:
            sys.exit(f"현장 지식 등록 실패 ({r.status_code}): {r.text[:200]}")
        ids.append(r.json()["knowhow_id"])
    # 한날에 몰려 쓴 것처럼 보이지 않게 지난 3주에 흩어 놓는다
    rng = random.Random(SEED)
    now = dt.datetime.now(dt.timezone.utc)
    with SessionLocal() as s:
        for kid in ids:
            s.execute(
                update(Knowhow)
                .where(Knowhow.knowhow_id == kid)
                .values(created_at=now - dt.timedelta(days=rng.uniform(1, 21)))
            )
        s.commit()
    print(f"  현장 지식 {len(ids)}건 (작성자 {AUTHOR})")


def make_reports(password: str, days: int) -> None:
    c = _login(MANAGER, password)
    today = dt.datetime.now(KST).date()
    week = {"period_from": str(today - dt.timedelta(days=6)), "period_to": str(today)}
    with SessionLocal() as s:
        defects = list(
            s.scalars(
                select(Inspection.inspection_id)
                .where(Inspection.env_note == DEMO_TAG, Inspection.status == "DEFECT")
                .order_by(Inspection.inspected_at.desc())
                .limit(3)
            )
        )
    change_at = dt.datetime.combine(today - dt.timedelta(days=min(4, days - 1)), dt.time(13, 0))
    jobs = [
        ("quality", {**week, "inspection_ids": defects[:2]}),
        ("performance", {**week, "params": {"target_rate": 12.0}}),
        (
            "change",
            {
                "params": {
                    "change_at": change_at.isoformat(),
                    "change_note": "용접 와이어 로트 교체",
                }
            },
        ),
        ("nonconformance", {"inspection_ids": defects[:2]}),
        ("notice", {"inspection_ids": defects[:1]}),
        ("handover", {"period_from": str(today - dt.timedelta(days=1)), "period_to": str(today)}),
    ]
    made = []
    for kind, body in jobs:
        if "inspection_ids" in body and not body["inspection_ids"]:
            continue
        r = c.post(f"/api/reports/{kind}", json=body)
        if r.status_code != 201:
            print(f"  ⚠ {kind} 보고서 실패 ({r.status_code}): {r.text[:160]}")
            continue
        rep = r.json()
        made.append((kind, rep["report_id"], rep["params"].get("draft_source")))
        if kind in ("quality", "nonconformance"):  # 두 건은 확정본으로 — 초안·확정이 다 보이게
            c.patch(
                f"/api/reports/{rep['report_id']}/confirm",
                json={"final_content": rep["draft_content"]},
            )
    with SessionLocal() as s:
        for _, rid, _ in made:
            s.execute(
                text(
                    "update report set params = coalesce(params, '{}'::jsonb) || :p where report_id = :i"
                ),
                {"p": '{"demo": true}', "i": rid},
            )
        s.commit()
    print("  보고서 " + ", ".join(f"{k}#{i}({src})" for k, i, src in made))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=14, help="판정 이력을 흩어 놓을 기간(일)")
    ap.add_argument("--per-day", type=int, default=16, help="하루 판정 건수(±25%%)")
    ap.add_argument("--clear", action="store_true", help="이 스크립트가 만든 것만 지운다")
    ap.add_argument(
        "--add",
        action="store_true",
        help="이력을 지우지 않고, 아직 판정이 없는 샘플만 판정해 더한다 (현장 지식·보고서는 그대로)",
    )
    a = ap.parse_args()
    if a.clear:
        clear()
        sys.exit(0)
    if a.add:
        make_history(a.days, a.per_day, add=True)
        sys.exit(0)
    pw = os.getenv("SEED_PASSWORD")
    if not pw:
        sys.exit(
            "SEED_PASSWORD 가 필요하다 — 현장 지식·보고서를 API 로 만들 때 시드 계정으로 로그인한다."
        )
    make_history(a.days, a.per_day)
    make_knowhow(pw)
    make_reports(pw, a.days)
    print()
    print("  " + "=" * 60)
    print("  판정은 실제 모델 결과이고, 시각·조치·현장 지식·호출은 시연용 예시다.")
    print("  성능 근거로 쓰지 않는다. 지우려면 --clear.")
    print("  " + "=" * 60)
