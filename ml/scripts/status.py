"""실험 큐가 어디까지 왔는지 한눈에 보여준다.

사용(서버): python3 /data/fp_output/scripts/status.py
사용(노트북): ssh -p 32302 root@203.0.113.30 "python3 /data/fp_output/scripts/status.py"
"""

from __future__ import annotations

import datetime as dt
import glob
import json
import os
import re
import sys

RUNS = "/data/runs/fp_output"
CONFIGS = "/data/fp_output/experiments/configs"


def seeds_of(exp):
    import yaml

    with open(os.path.join(CONFIGS, exp + ".yaml"), encoding="utf-8") as f:
        return yaml.safe_load(f).get("seed") or []


def queue_state():
    path = os.path.join(RUNS, "queue.log")
    if not os.path.exists(path):
        return [], {}, None
    text = open(path, encoding="utf-8", errors="replace").read()
    # queue.log는 큐를 돌릴 때마다 덧붙는다. 맨 앞을 읽으면 옛 큐가 현재 상태로 보인다.
    starts = list(re.finditer(r"===== 큐 시작 ([\d\-: ]+) =====", text))
    if starts:
        text = text[starts[-1].start():]
    order = re.search(r"대상: (.+)", text)
    order = order.group(1).split() if order else []
    started = dict(re.findall(r"----- (exp-\d+) 시작 ([\d\-: ]+) -----", text))
    done = dict(re.findall(r"----- (exp-\d+) 완료 ([\d\-: ]+) ", text))
    return order, {"started": started, "done": done}, starts[-1].group(1) if starts else None


def current_epoch(exp):
    path = os.path.join(RUNS, exp + ".train.log")
    if not os.path.exists(path):
        return ""
    tail = open(path, encoding="utf-8", errors="replace").read()[-4000:].replace("\r", "\n")
    hits = re.findall(r"(\d+)/(\d+)\s+[\d.]+G", tail)
    return "에폭 %s/%s" % hits[-1] if hits else ""


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    order, state, queue_start = queue_state()
    if not order:
        print("큐 로그가 없다. 아직 시작하지 않았거나 경로가 다르다:", RUNS)
        return

    total_runs, done_runs, durations = 0, 0, []
    rows = []
    for exp in order:
        seeds = seeds_of(exp)
        total_runs += len(seeds)
        runs_file = os.path.join(RUNS, exp, "train_runs.json")
        finished = json.load(open(runs_file, encoding="utf-8")) if os.path.exists(runs_file) else []
        done_runs += len(finished)
        durations += [r["train_seconds"] for r in finished]
        if exp in state["done"]:
            mark, note = "완료", ""
        elif exp in state["started"]:
            mark, note = "진행중", current_epoch(exp)
        else:
            mark, note = "대기", ""
        rows.append((exp, mark, "%d/%d" % (len(finished), len(seeds)), note))

    print("큐 시작: %s" % queue_start)
    print("학습 진행: %d / %d 회 완료" % (done_runs, total_runs))
    if durations:
        avg = sum(durations) / len(durations)
        left = (total_runs - done_runs) * avg
        if done_runs >= total_runs:
            print("1회 평균 %.1f분 · 큐 종료" % (avg / 60))
        else:
            eta = dt.datetime.now() + dt.timedelta(seconds=left)
            print("1회 평균 %.1f분 · 남은 예상 %.1f시간 · 종료 예상 %s" % (avg / 60, left / 3600, eta.strftime("%m-%d %H:%M")))
    print()
    print("%-10s %-7s %-7s %s" % ("실험", "상태", "학습", "비고"))
    for exp, mark, ratio, note in rows:
        print("%-10s %-7s %-7s %s" % (exp, mark, ratio, note))

    results = sorted(glob.glob(os.path.join(RUNS, "exp-*", "seed*", "metrics.json")))
    if results:
        print()
        print("%-10s %-6s %-8s %-10s %-8s" % ("실험", "시드", "mAP", "macroF1@.8", "이상AUC"))
        for path in results:
            data = json.load(open(path, encoding="utf-8"))
            if data["exp"]["id"] == "exp-0001":
                continue  # 파이프라인 점검용은 제외
            m = data["metrics"]
            print(
                "%-10s %-6s %-8.4f %-10.4f %-8.4f"
                % (data["exp"]["id"], data["seed"], m["map"], m["macro"].get("f1@0.80", 0), m["roc_auc_binary"])
            )


if __name__ == "__main__":
    main()
