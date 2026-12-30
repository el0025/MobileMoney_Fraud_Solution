"""Latency benchmark for POST /predict in in-process or HTTP mode."""

from __future__ import annotations

import argparse
import atexit
import concurrent.futures
import importlib.util
import json
import logging
import os
import shutil
import ssl
import statistics
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path


BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent

API_KEY = "benchmark-api-key"


def build_payload(index, replay_payload=None):
    if replay_payload is not None:
        return dict(replay_payload)

    roll = index % 100
    if roll < 40:
        operation_type = "PAYIN"
    elif roll < 70:
        operation_type = "P2P"
    elif roll < 85:
        operation_type = "CASHOUT"
    else:
        operation_type = "PAYOUT"

    payload = {
        "transaction_id": f"bench_{index}",
        "operation_type": operation_type,
        "sender_id": f"sender_{index % 200}",
        "receiver_id": None,
        "agent_id": None,
        "amount": 1000.0 + (index % 50) * 100,
        "balance_before": 50000.0,
        "sim_age_hours": 100,
        "device_id": f"device_{index % 20}",
        "account_profile": "PARTICULIER",
        "is_new_beneficiary": index % 5 == 0,
        "currency": "XOF",
    }

    if operation_type in {"P2P", "PAYOUT"}:
        payload["receiver_id"] = f"receiver_{index % 100}"
    if operation_type in {"CASHOUT", "PAYOUT"}:
        payload["agent_id"] = f"agent_{index % 10}"

    return payload


def load_app_in_process():
    if BACKEND_DIR.as_posix() not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR))

    runtime_dir = Path(tempfile.mkdtemp(prefix="benchmark-runtime-"))
    atexit.register(shutil.rmtree, runtime_dir, ignore_errors=True)
    transactions_db = runtime_dir / "transactions.db"

    os.environ.update(
        {
            "API_KEY": API_KEY,
            "DATABASE_URL": f"sqlite:///{transactions_db.as_posix()}",
            "FRONTEND_URL": "http://localhost",
            "JWT_SECRET": "benchmark-secret-with-at-least-32-bytes",
            "PYTHONIOENCODING": "utf-8",
            "COOKIE_SECURE": "false",
            "REDIS_URL": "",
            "TENANT_API_KEYS": "{}",
        }
    )

    spec = importlib.util.spec_from_file_location(
        "benchmark_app",
        BACKEND_DIR / "app.py",
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    module.app.config.update(TESTING=True)
    module.limiter.enabled = False
    logging.getLogger("fraud.access").setLevel(logging.WARNING)
    with module.app.app_context():
        module.db.create_all()

    import fakeredis

    module.redis_velocity_service.redis_client = fakeredis.FakeStrictRedis(
        decode_responses=True
    )
    return module


def in_process_call(app_module, payload):
    client = app_module.app.test_client()
    response = client.post(
        "/predict",
        headers={"x-api-key": API_KEY},
        json=payload,
    )
    return response.status_code


def http_call(url, api_key, payload, ssl_context=None):
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-api-key": api_key,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(
            request,
            timeout=10,
            context=ssl_context,
        ) as response:
            response.read()
            return response.status
    except urllib.error.HTTPError as error:
        error.read()
        return error.code


def run_benchmark(args):
    replay_payload = build_payload(999_999)
    replay_payload["transaction_id"] = "benchmark_replay"

    latencies = []
    statuses = []
    start = time.perf_counter()

    if args.mode == "in-process":
        app_module = load_app_in_process()
        callable_fn = lambda payload: in_process_call(app_module, payload)
        tls_verified = None
    else:
        api_key = os.getenv(args.api_key_env)
        if not args.url or not api_key:
            raise SystemExit(
                f"--url et la variable {args.api_key_env} sont requis "
                "en mode http"
            )
        ssl_context = None
        tls_verified = None
        if args.url.lower().startswith("https://"):
            tls_verified = not args.insecure
            ssl_context = (
                ssl._create_unverified_context()
                if args.insecure
                else ssl.create_default_context()
            )
        callable_fn = lambda payload: http_call(
            args.url,
            api_key,
            payload,
            ssl_context=ssl_context,
        )

    def execute(index):
        payload = (
            dict(replay_payload)
            if index % 10 == 0
            else build_payload(index)
        )
        request_start = time.perf_counter()
        status = callable_fn(payload)
        latency_ms = (time.perf_counter() - request_start) * 1000
        return latency_ms, status

    with concurrent.futures.ThreadPoolExecutor(
        max_workers=args.concurrency
    ) as executor:
        futures = [
            executor.submit(execute, index)
            for index in range(args.requests)
        ]
        for future in concurrent.futures.as_completed(futures):
            latency_ms, status = future.result()
            latencies.append(latency_ms)
            statuses.append(status)

    elapsed = time.perf_counter() - start
    latencies.sort()

    def percentile(percent):
        if not latencies:
            return 0.0
        rank = max(0, int(round(percent / 100 * (len(latencies) - 1))))
        return latencies[rank]

    success_count = sum(1 for status in statuses if status == 200)
    report = {
        "mode": args.mode,
        "tls_verified": tls_verified,
        "requests": args.requests,
        "concurrency": args.concurrency,
        "success_count": success_count,
        "success_rate": success_count / args.requests,
        "throughput_rps": args.requests / elapsed if elapsed else 0.0,
        "latency_ms": {
            "min": min(latencies) if latencies else 0.0,
            "p50": statistics.median(latencies) if latencies else 0.0,
            "p95": percentile(95),
            "p99": percentile(99),
            "max": max(latencies) if latencies else 0.0,
        },
    }

    print(json.dumps(report, indent=2))
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--mode",
        choices=["in-process", "http"],
        default="in-process",
    )
    parser.add_argument("--url", default=None)
    parser.add_argument(
        "--api-key-env",
        default="FRAUD_API_KEY",
        help="Nom de la variable d'environnement contenant la clé API.",
    )
    parser.add_argument(
        "--insecure",
        action="store_true",
        help="Désactiver la vérification TLS (certificat local uniquement).",
    )
    parser.add_argument("--requests", type=int, default=500)
    parser.add_argument("--concurrency", type=int, default=10)
    parser.add_argument("--p95-target-ms", type=float, default=80.0)
    args = parser.parse_args()

    report = run_benchmark(args)
    p95 = report["latency_ms"]["p95"]
    if p95 <= args.p95_target_ms and report["success_rate"] == 1.0:
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
