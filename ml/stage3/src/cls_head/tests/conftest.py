"""테스트 공용 픽스처.

체크포인트 meta 빌더를 한 곳에 둔다 — 테스트마다 손으로 복제하면 RUN_CONFIG_DEFAULTS에
키가 추가될 때 한쪽만 따라가서, 빠뜨린 테스트가 본의 아니게 구버전 포맷을 검증하게 된다.
"""

import pytest

from metrics import METRIC_VERSION
from train import RUN_CONFIG_DEFAULTS


@pytest.fixture
def make_meta():
    """save_checkpoint에 넘길 meta dict를 만든다. 실행 설정은 RUN_CONFIG_DEFAULTS에서 파생."""

    def _make(**overrides):
        meta = {
            "epoch": 3,
            "threshold": 0.55,
            "f1_macro": 0.7,
            "best_macro": 0.7,
            "metric_version": METRIC_VERSION,
            **RUN_CONFIG_DEFAULTS,
        }
        meta.update(overrides)
        return meta

    return _make
