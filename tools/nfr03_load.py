"""NFR-03 压测执行脚本（口径见 docs/development/NFR03-压测方案.md）。

对演示栈做候选预测与风险队列查询压测：≥100 次请求，记录 P95/P99/失败数，
冷热启动与并发档位分开登记。结果写 runtime/acceptance/stage32/nfr03-results.json。
"""
import argparse
import io
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

BASE = "http://127.0.0.1:18080"
ROOT = Path(__file__).resolve().parent.parent / "runtime"


def login(session, username, password):
    response = session.post(
        f"{BASE}/api/v1/auth/login",
        json={"username": username, "password": password},
        timeout=10,
    )
    response.raise_for_status()
    data = response.json()
    token = data.get("token") or data.get("access_token")
    if not token:
        raise RuntimeError("login response has no token")
    session.headers["Authorization"] = f"Bearer {token}"


def list_registered(session):
    response = session.get(f"{BASE}/api/v1/models?page=1&page_size=100", timeout=10)
    response.raise_for_status()
    return [r for r in response.json()["items"] if r.get("registered")]


def list_repos(session):
    response = session.get(
        f"{BASE}/api/v1/repositories?page=1&page_size=100", timeout=10
    )
    response.raise_for_status()
    return response.json()["items"]


def measure(worker, *, requests_total=100, concurrency=1, name=""):
    started = time.perf_counter()
    if concurrency == 1:
        samples = [worker() for _ in range(requests_total)]
    else:
        with ThreadPoolExecutor(max_workers=concurrency) as pool:
            samples = list(pool.map(lambda _: worker(), range(requests_total)))
    elapsed = time.perf_counter() - started
    latencies = sorted(s for s in samples if s is not None)
    failures = len(samples) - len(latencies)
    p95 = latencies[int(len(latencies) * 0.95) - 1] if latencies else None
    p99 = latencies[int(len(latencies) * 0.99) - 1] if latencies else None
    return {
        "name": name,
        "requests": len(samples),
        "failures": failures,
        "p50_ms": round(latencies[len(latencies) // 2]) if latencies else None,
        "p95_ms": round(p95) if p95 else None,
        "p99_ms": round(p99) if p99 else None,
        "max_ms": round(latencies[-1]) if latencies else None,
        "wall_seconds": round(elapsed, 2),
        "concurrency": concurrency,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--requests", type=int, default=100)
    parser.add_argument("--username", required=True)
    parser.add_argument("--password", required=True)
    args = parser.parse_args()

    session = requests.Session()
    login(session, args.username, args.password)
    runs = list_registered(session)
    repos = list_repos(session)
    print(f"registered runs: {len(runs)}, repos: {len(repos)}")

    def risk_worker():
        try:
            begin = time.perf_counter()
            response = session.get(
                f"{BASE}/api/v1/model-runs/{runs[0]['id']}/risk-items?page=1&page_size=20",
                timeout=10,
            )
            response.raise_for_status()
            return (time.perf_counter() - begin) * 1000
        except requests.RequestException:
            return None

    results = []
    started_at = time.perf_counter()
    # 热启动：先预热一次
    risk_worker()
    results.append(
        measure(
            risk_worker,
            requests_total=args.requests,
            concurrency=1,
            name="risk_queue_hot_1",
        )
    )
    results.append(
        measure(
            risk_worker,
            requests_total=args.requests,
            concurrency=5,
            name="risk_queue_hot_5",
        )
    )

    def candidate_worker():
        if not repos:
            return None
        try:
            begin = time.perf_counter()
            response = session.post(
                f"{BASE}/api/v1/predictions/candidate",
                headers={"Idempotency-Key": f"nfr03-{time.time_ns()}"},
                json={
                    "repository_id": repos[0]["id"],
                    "model_run_id": runs[0]["id"],
                    "base_ref": repos[0]["default_branch"] or "main",
                    "candidate_ref": None,
                    "candidate_diff": (
                        "diff --git a/README.md b/README.md\n"
                        "--- a/README.md\n+++ b/README.md\n"
                        "@@ -1 +1 @@\n-# title\n+# title v2\n"
                    ),
                },
                timeout=10,
            )
            response.raise_for_status()
            return (time.perf_counter() - begin) * 1000
        except requests.RequestException:
            return None

    if repos:
        candidate_worker()  # 预热（含首次工件加载之后的路径）
        results.append(
            measure(
                candidate_worker,
                requests_total=args.requests,
                concurrency=1,
                name="candidate_hot_1",
            )
        )

    summary = {
        "machine": "windows-local",
        "registered_runs": len(runs),
        "repos": len(repos),
        "note": "NFR-03 口径：P95 ≤ 1000ms 且失败为 0 达标；转任务响应不算失败（本脚本候选请求均同步返回）",
        "results": results,
    }
    out_dir = ROOT / "acceptance" / "stage32"
    out_dir.mkdir(parents=True, exist_ok=True)
    with io.open(out_dir / "nfr03-results.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
