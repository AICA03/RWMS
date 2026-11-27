# -*- coding: utf-8 -*-
"""현장 사진 폴더 → 팀 공유용 라벨링 패키지 생성.

사용법:
    python make_labeling_package.py <원본_사진_폴더> <패키지이름>

예 (DSLR 데이터가 C:\\data\\field_20261015\\dslr_canon100d 에 풀려 있을 때):
    python make_labeling_package.py "C:\\data\\field_20261015\\dslr_canon100d" dslr_canon100d

하는 일:
- EXIF 회전을 픽셀에 구워 넣는다 (브라우저/로더별 해석 차이 제거)
- large/  : 최대 1800px (판독·박스 작업용)
- thumbs/ : 최대 480px (그리드용)
- items.js: const SHEET(저장 키)·ITEMS(사진 목록, w·h는 회전 적용 후 원본 크기)
- label.html 템플릿 복사, 마지막에 공유용 zip 생성

출력 위치: 원본 폴더와 같은 곳에 labeling_<패키지이름>\\ 과 labeling_<패키지이름>_v1.zip
라벨 목록을 바꾸려면 label_template.html 의 LABELS 배열을 고친 뒤 다시 돌린다.
"""
import json
import os
import shutil
import sys

from PIL import Image, ImageOps

TEMPLATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "label_template.html")


def main():
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(1)
    src = os.path.abspath(sys.argv[1])
    name = sys.argv[2]
    if not os.path.isdir(src):
        sys.exit("원본 폴더가 없습니다: " + src)
    if not os.path.isfile(TEMPLATE):
        sys.exit("템플릿이 없습니다: " + TEMPLATE)

    root = os.path.dirname(src)
    sheet = os.path.basename(root) + "_" + name
    dst = os.path.join(root, "labeling_" + name)
    os.makedirs(os.path.join(dst, "large"), exist_ok=True)
    os.makedirs(os.path.join(dst, "thumbs"), exist_ok=True)

    all_files = sorted(os.listdir(src))
    names = [n for n in all_files if n.lower().endswith((".jpg", ".jpeg", ".png"))]
    skipped = [n for n in all_files if n not in names and os.path.isfile(os.path.join(src, n))]
    if skipped:
        print("건너뜀 (jpg/jpeg/png 아님):", len(skipped), "개 —", ", ".join(skipped[:5]), "...")
    if not names:
        sys.exit("사진이 없습니다.")

    items = []
    for i, fname in enumerate(names, 1):
        im = Image.open(os.path.join(src, fname))
        im = ImageOps.exif_transpose(im)
        if im.mode != "RGB":
            im = im.convert("RGB")
        w, h = im.size

        large = im.copy()
        large.thumbnail((1800, 1800), Image.LANCZOS)
        large.save(os.path.join(dst, "large", "%04d.jpg" % i), quality=85)

        thumb = large
        thumb.thumbnail((480, 480), Image.LANCZOS)
        thumb.save(os.path.join(dst, "thumbs", "%04d.jpg" % i), quality=80)

        items.append({"id": i, "file": fname, "w": w, "h": h})
        if i % 50 == 0:
            print(i, "/", len(names), flush=True)

    with open(os.path.join(dst, "items.js"), "w", encoding="utf-8") as f:
        f.write("const SHEET = %s;\n" % json.dumps(sheet))
        f.write("const ITEMS = " + json.dumps(items, ensure_ascii=False) + ";\n")
    shutil.copy(TEMPLATE, os.path.join(dst, "label.html"))

    zip_path = os.path.join(root, "labeling_%s_v1" % name)
    shutil.make_archive(zip_path, "zip", root, "labeling_" + name)
    print("완료: %d장" % len(items))
    print("패키지:", dst)
    print("공유용 zip:", zip_path + ".zip")


if __name__ == "__main__":
    main()
