"""Measure a running local shortener without following redirects."""

import argparse
import json
import math
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter

import httpx


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--requests", type=int, default=1000)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    if args.requests < 1 or args.workers < 1:
        parser.error("--requests and --workers must be positive")

    with httpx.Client(base_url=args.base_url, follow_redirects=False) as client:
        response = client.post("/shorten", json={"url": "https://example.com/"})
        response.raise_for_status()
        path = "/" + response.json()["short_code"]
        if client.get(path).status_code != 302:
            raise SystemExit("Warm-up redirect failed")

        def measure(_):
            start = perf_counter()
            try:
                status = client.get(path).status_code
            except httpx.RequestError:
                status = "request_error"
            return (perf_counter() - start) * 1000, status

        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            start = perf_counter()
            results = list(pool.map(measure, range(args.requests)))
            elapsed = perf_counter() - start

    latencies = sorted(latency for latency, _ in results)
    statuses = Counter(status for _, status in results)
    print(json.dumps({
        "requests": args.requests,
        "workers": args.workers,
        "requests_per_second": round(args.requests / elapsed, 1),
        "p50_ms": round(latencies[math.ceil(0.50 * len(latencies)) - 1], 2),
        "p95_ms": round(latencies[math.ceil(0.95 * len(latencies)) - 1], 2),
        "statuses": dict(statuses),
    }, indent=2))
    if statuses[302] != args.requests:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
