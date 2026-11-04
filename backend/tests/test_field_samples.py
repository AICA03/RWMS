"""현장 사진 샘플(10-30 "현장 사진 추가") — 경로 해석 · 스트림 풀 · 적재 행 만들기. DB 없이 본다."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from app import config
from app.services.stream import pool_for_chain

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import load_field  # noqa: E402


def test_media_file_routes_field_prefix_to_field_root(monkeypatch, tmp_path):
    intel, field = tmp_path / "intel", tmp_path / "field"
    monkeypatch.setattr(config, "WELD_DATA_ROOT", str(intel))
    monkeypatch.setattr(config, "FIELD_DATA_ROOT", str(field))
    root, path = config.media_file("batch/s1/images/0.jpg")
    assert root == intel.resolve() and path == (intel / "batch/s1/images/0.jpg").resolve()
    root, path = config.media_file("field/val/images/dh5_0001.jpg")
    assert root == field.resolve() and path == (field / "val/images/dh5_0001.jpg").resolve()
    monkeypatch.setattr(config, "FIELD_DATA_ROOT", None)
    assert config.media_file("field/val/images/dh5_0001.jpg") is None
    assert config.media_file("batch/s1/images/0.jpg") is not None


def test_pool_for_chain_separates_field_and_intel_samples():
    ids = ["13_good_weld_butt/12-31-22-0018-00", "field/dh5_0001", "7_spatter/x", "field/gx5_0003"]
    assert pool_for_chain(ids, "field") == ["field/dh5_0001", "field/gx5_0003"]
    assert pool_for_chain(ids, "intel") == ["13_good_weld_butt/12-31-22-0018-00", "7_spatter/x"]


def test_rows_from_manifest_maps_labels_and_paths(tmp_path):
    m = tmp_path / "val_manifest.csv"
    m.write_text(
        "﻿file,split,source,package,id,orig_file,part_no,label,label2,memo,crop_used,crop\n"
        'dh5_0001.jpg,val,dh5,pkg,1,IMG_1.JPG,iphone5-1,정상,,,1,"[0.3,0.2,0.4,0.4]"\n'
        'dh5_0002.jpg,val,dh5,pkg,2,IMG_2.JPG,iphone5-1,작업 누락,기공,,1,"[0.3,0.2,0.4,0.4]"\n'
        'gx5_0003.jpg,val,gx5,pkg,3,IMG_3.JPG,,편용접,,,1,"[0.3,0.2,0.4,0.4]"\n',
        encoding="utf-8",
    )
    rows = load_field.rows_from_manifest(m, "val")
    # 제품(part_no) 1개 = 비드 사진 묶음 (10-28 결정). 같은 부품의 행이 파일 순서대로 비드가 된다
    assert [r["sample_id"] for r in rows] == ["field/iphone5-1", "field/gx5_0003"]
    assert rows[0]["image_paths"] == [
        "field/val/images/dh5_0001.jpg",
        "field/val/images/dh5_0002.jpg",
    ]
    assert rows[0]["category"] == "Missing_Weld", "비드 하나라도 결함이면 세트 라벨은 그 결함"
    assert rows[0]["batch_id"] == "iphone5-1", "부품이 분할 단위 (BR-02)"
    assert rows[1]["batch_id"] == "gx5_0003" and rows[1]["category"] == "Off_Weld", (
        "부품 번호가 없으면 낱장이 한 세트"
    )
    assert all(r["split"] == "VAL" for r in rows)


def test_set_status_rule():
    from app.services.inspections import set_status

    assert set_status(["NORMAL"] * 5) == "NORMAL"
    assert set_status(["NORMAL", "HOLD", "NORMAL"]) == "HOLD"
    assert set_status(["HOLD", "DEFECT", "NORMAL"]) == "DEFECT", "하나라도 DEFECT 면 DEFECT"
    assert set_status([]) == "HOLD", "사진이 없으면 보류"


def test_check_image_sizes_refuses_resized_copies(tmp_path):
    """긴 변을 줄인 학습용 사본(ds_v5/crop 같은)은 거부한다 — 800² 왜곡 전 리샘플이 한 번 더 들어가 판정이 달라진다."""
    from PIL import Image

    m = tmp_path / "val_manifest.csv"
    m.write_text(
        "file,part_no,label,out_w,out_h\ndh5_0001.jpg,iphone5-1,정상,1681,1261\n",
        encoding="utf-8",
    )
    img = tmp_path / "val" / "images" / "dh5_0001.jpg"
    img.parent.mkdir(parents=True)
    Image.new("RGB", (1681, 1261)).save(img)
    load_field.check_image_sizes(tmp_path, m, "val")  # 규격 크기면 통과
    Image.new("RGB", (800, 600)).save(img)
    with pytest.raises(SystemExit, match="크기가 매니페스트와 다른"):
        load_field.check_image_sizes(tmp_path, m, "val")
    # 크기 열이 없는 옛 매니페스트는 검사하지 않는다
    m.write_text("file,part_no,label\ndh5_0001.jpg,iphone5-1,정상\n", encoding="utf-8")
    load_field.check_image_sizes(tmp_path, m, "val")


def test_rows_from_manifest_refuses_test_split_and_unknown_label(tmp_path):
    m = tmp_path / "test_manifest.csv"
    m.write_text("file,part_no,label\na.jpg,p1,정상\n", encoding="utf-8")
    with pytest.raises(SystemExit):
        load_field.rows_from_manifest(m, "test")
    m2 = tmp_path / "val_manifest.csv"
    m2.write_text("file,part_no,label\na.jpg,p1,스패터\n", encoding="utf-8")
    with pytest.raises(SystemExit):
        load_field.rows_from_manifest(m2, "val")
