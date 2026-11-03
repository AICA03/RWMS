# /// script
# requires-python = ">=3.9"
# dependencies = [
#     "requests",
#     "python-dotenv",
# ]
# ///
"""weld-gpu(ncloud VPC 서버) 시작/정지/상태조회 CLI.

사용법 (scripts/ncloud/ 디렉터리에서):
    uv run ncloud_gpu.py list      # 계정의 전체 서버 목록·상태 조회 (instanceNo 확인용)
    uv run ncloud_gpu.py status    # .env의 NCLOUD_SERVER_INSTANCE_NO 상태 조회
    uv run ncloud_gpu.py start     # 서버 시작
    uv run ncloud_gpu.py stop      # 서버 정지

최초 1회는 NCLOUD_SERVER_INSTANCE_NO가 비어 있어도 `list`는 동작한다.
list 결과에서 weld-gpu의 serverInstanceNo를 확인해 .env에 채워 넣으면
status/start/stop을 쓸 수 있다.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import sys
import time
from pathlib import Path
from urllib.parse import urlencode

import requests
from dotenv import load_dotenv

BASE_URL = "https://ncloud.apigw.ntruss.com/vserver/v2"

load_dotenv(Path(__file__).parent / ".env")

ACCESS_KEY = os.environ["NCLOUD_ACCESS_KEY"]
SECRET_KEY = os.environ["NCLOUD_SECRET_KEY"]
INSTANCE_NO = os.environ.get("NCLOUD_SERVER_INSTANCE_NO", "").strip()


def _sign(method: str, path_with_query: str, timestamp: str) -> str:
    message = f"{method} {path_with_query}\n{timestamp}\n{ACCESS_KEY}"
    digest = hmac.new(SECRET_KEY.encode(), message.encode(), hashlib.sha256).digest()
    return base64.b64encode(digest).decode()


def call(action: str, params: dict) -> dict:
    query = urlencode({**params, "responseFormatType": "json"})
    path_with_query = f"/vserver/v2/{action}?{query}"
    timestamp = str(int(time.time() * 1000))
    headers = {
        "x-ncp-apigw-timestamp": timestamp,
        "x-ncp-iam-access-key": ACCESS_KEY,
        "x-ncp-apigw-signature-v2": _sign("GET", path_with_query, timestamp),
    }
    resp = requests.get(f"{BASE_URL}/{action}?{query}", headers=headers, timeout=15)
    resp.raise_for_status()
    return resp.json()


def _require_instance_no() -> str:
    if not INSTANCE_NO:
        print(
            "NCLOUD_SERVER_INSTANCE_NO가 .env에 없습니다. "
            "먼저 `uv run ncloud_gpu.py list`로 확인해 채워 넣으세요.",
            file=sys.stderr,
        )
        sys.exit(1)
    return INSTANCE_NO


def cmd_list() -> None:
    data = call("getServerInstanceList", {})
    servers = data["getServerInstanceListResponse"]["serverInstanceList"]
    if not servers:
        print("서버가 없습니다.")
        return
    for s in servers:
        status = s["serverInstanceStatus"]["codeName"]
        print(f"{s['serverInstanceNo']}\t{s['serverName']}\t{status}")


def cmd_status() -> None:
    instance_no = _require_instance_no()
    data = call("getServerInstanceList", {"serverInstanceNoList.1": instance_no})
    servers = data["getServerInstanceListResponse"]["serverInstanceList"]
    s = servers[0]
    operation = s["serverInstanceOperation"]["code"]
    print(f"{s['serverName']}: {s['serverInstanceStatusName']} (operation={operation})")


def cmd_start() -> None:
    instance_no = _require_instance_no()
    call("startServerInstances", {"serverInstanceNoList.1": instance_no})
    print("시작 요청을 보냈습니다. 상태 확인: uv run ncloud_gpu.py status")


def cmd_stop() -> None:
    instance_no = _require_instance_no()
    call("stopServerInstances", {"serverInstanceNoList.1": instance_no})
    print("정지 요청을 보냈습니다. 상태 확인: uv run ncloud_gpu.py status")


COMMANDS = {
    "list": cmd_list,
    "status": cmd_status,
    "start": cmd_start,
    "stop": cmd_stop,
}


def main() -> None:
    if len(sys.argv) != 2 or sys.argv[1] not in COMMANDS:
        print(f"사용법: uv run ncloud_gpu.py [{'|'.join(COMMANDS)}]", file=sys.stderr)
        sys.exit(1)
    COMMANDS[sys.argv[1]]()


if __name__ == "__main__":
    main()
