import pytest

from run_seeds import aggregate, parse_seed_list


def test_시드_3개_미만이면_에러():
    with pytest.raises(SystemExit):
        parse_seed_list("42,1337")


def test_시드_중복이면_에러():
    with pytest.raises(SystemExit):
        parse_seed_list("42,42,7")


def test_정수가_아니면_에러():
    with pytest.raises(SystemExit):
        parse_seed_list("42,abc,7")


def test_시드_3개_이상은_파싱된_리스트를_돌려준다():
    assert parse_seed_list("42,1337,2026") == [42, 1337, 2026]


def test_평균_표준편차_계산(make_meta):
    metas = [
        make_meta(best_macro=0.90, map=0.80, view_macro=0.91, view_map=0.82),
        make_meta(best_macro=0.92, map=0.82, view_macro=0.93, view_map=0.84),
        make_meta(best_macro=0.88, map=0.78, view_macro=0.89, view_map=0.80),
    ]
    summary = aggregate(metas)
    assert summary["best_macro"]["mean"] == pytest.approx(0.9, abs=1e-6)
    assert summary["best_macro"]["n"] == 3
    assert summary["best_macro"]["std"] > 0
    assert summary["map"]["mean"] == pytest.approx(0.8, abs=1e-6)


def test_metric_version이_다르면_에러(make_meta):
    metas = [make_meta(metric_version=2), make_meta(metric_version=1), make_meta(metric_version=2)]
    with pytest.raises(SystemExit):
        aggregate(metas)


def test_구버전_체크포인트는_없는_지표만_빠지고_통과(make_meta):
    metas = [make_meta(), make_meta(), make_meta()]  # map/view_* 없음 (구버전)
    summary = aggregate(metas)
    assert summary["best_macro"]["n"] == 3
    assert "map" not in summary
