"""실험 config를 읽는다. base 상속과 ${환경변수} 치환을 처리한다."""

from __future__ import annotations

import copy
import os
import re
from pathlib import Path

import yaml

_ENV = re.compile(r"\$\{(\w+)\}")


def _merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for key, value in over.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _merge(out[key], value)
        else:
            out[key] = copy.deepcopy(value)
    return out


def _expand(obj):
    if isinstance(obj, dict):
        return {k: _expand(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_expand(v) for v in obj]
    if isinstance(obj, str):

        def repl(match):
            name = match.group(1)
            if name not in os.environ:
                raise KeyError(f"환경변수 {name}가 없어 config를 채울 수 없다")
            return os.environ[name]

        return _ENV.sub(repl, obj)
    return obj


def _load_raw(path: Path) -> dict:
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    base = (raw.get("exp") or {}).get("base")
    return _merge(_load_raw(path.parent / f"{base}.yaml"), raw) if base else raw


def load_config(path) -> dict:
    """config 파일을 읽어 base를 합치고 환경변수를 채운 dict를 돌려준다."""
    return _expand(_load_raw(Path(path)))


def prepared_dir(cfg: dict) -> Path:
    """학습 폴더 경로. 분할 파일 이름에 제외 클래스를 덧붙인다.

    제외 클래스가 다르면 같은 분할 파일이라도 다른 폴더여야 한다. 이름이 같으면
    prepare_cls가 표시 파일을 보고 "이미 준비됨"으로 넘어가 10클래스 폴더로 9클래스
    학습을 돌리게 된다 — 오류 없이 조용히 틀린다.
    """
    data = cfg["data"]
    stem = Path(data["split"]["file"]).stem
    dropped = sorted((data.get("exclude") or {}).get("classes") or [])
    if dropped:
        stem += "-no" + "-".join(dropped)
    return Path(cfg["paths"]["prepared_root"]) / stem
