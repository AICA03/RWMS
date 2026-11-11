"""김대호 그룹표(part_groups_vN.csv, 노션 아카이빙 📦 데이터셋 토글)에서 부품 → side 표를 다시 뽑는다.

  python scripts/update_part_side.py <part_groups_vN.csv>

출력은 `app/services/part_side.csv`(part_no, side). 새 차수가 그룹핑돼 그룹표가 갱신될 때마다 돌린다 —
표에 없는 부품은 판정이 422 로 거부된다 (services/part_side.py).
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.part_side import SIDES, TABLE  # noqa: E402


def main(src: Path) -> None:
    with open(src, encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    seen: dict[str, str] = {}
    for r in rows:
        part, side = r["part_no"].strip(), r["side"].strip()
        if side not in SIDES:
            raise SystemExit(f"side 가 RH/LH 가 아니다: {part} → {side!r}")
        if seen.get(part, side) != side:
            raise SystemExit(f"part_no {part} 의 side 가 행마다 다르다")
        seen[part] = side
    with open(TABLE, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["part_no", "side"])
        w.writerows(seen.items())
    print(f"{len(seen)} 부품 → {TABLE} (RH {sum(v == 'RH' for v in seen.values())})")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(Path(sys.argv[1]))
