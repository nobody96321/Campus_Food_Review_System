"""Measure NFR-01 HTTP response times using the Python standard library."""

import argparse
import json
import math
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import urlopen


def request(url: str, timeout: float, expected_field: str) -> tuple[float, str | None]:
    started = time.perf_counter()
    failure = None
    try:
        with urlopen(url, timeout=timeout) as response:
            if response.status != 200:
                failure = f"HTTP {response.status}"
            else:
                payload = json.load(response)
                if not isinstance(payload, dict) or expected_field not in payload:
                    failure = "unexpected response"
    except HTTPError as error:
        failure = f"HTTP {error.code}"
        error.close()
    except URLError as error:
        failure = type(error.reason).__name__
    except (OSError, ValueError) as error:
        failure = type(error).__name__

    return time.perf_counter() - started, failure


def run_case(
    url: str,
    expected_field: str,
    sample_count: int,
    concurrency: int,
    timeout: float,
) -> dict:
    timings = []
    failures: Counter[str] = Counter()

    with ThreadPoolExecutor(max_workers=concurrency) as executor:
        samples = [executor.submit(request, url, timeout, expected_field) for _ in range(sample_count)]
        for sample in samples:
            elapsed, failure = sample.result()
            if failure is None:
                timings.append(elapsed)
            else:
                failures[failure] += 1

    timings.sort()
    p95 = timings[math.ceil(0.95 * len(timings)) - 1] if timings else None
    return {
        "requests": sample_count,
        "successes": len(timings),
        "failures": sum(failures.values()),
        "failure_types": dict(failures),
        "p95_ms": round(p95 * 1000, 3) if p95 is not None else None,
        "passes": p95 is not None and p95 < 3 and not failures,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://localhost:8080")
    parser.add_argument("--network", required=True, help="Client location and network used in this run")
    parser.add_argument("--shop-id", type=int, required=True)
    parser.add_argument("--query", default="压测样本")
    parser.add_argument("--requests", type=int, default=100)
    parser.add_argument("--concurrency", type=int, default=10)
    parser.add_argument("--timeout", type=float, default=10)
    args = parser.parse_args()

    site = urlsplit(args.base_url)
    if site.scheme not in {"http", "https"} or not site.hostname or site.path not in {"", "/"}:
        parser.error("--base-url must be an HTTP(S) site origin")
    if site.username or site.password or site.query or site.fragment:
        parser.error("--base-url must not contain credentials, query or fragment")
    if not args.query.strip() or not args.network.strip() or args.shop_id < 1:
        parser.error("provide a shop ID greater than zero and nonempty query and network labels")
    if args.requests < 100 or not 1 <= args.concurrency <= args.requests or not args.timeout > 0:
        parser.error("use at least 100 requests, valid concurrency and a timeout greater than zero")

    api = args.base_url.rstrip("/") + "/api/v1/shops"
    paths = {
        "list": (api + "?view=list&page=1&page_size=20", "items"),
        "search": (api + "?" + urlencode({"view": "list", "q": args.query, "page": 1, "page_size": 20}), "items"),
        "detail": (f"{api}/{args.shop_id}", "review_count"),
    }
    report = {
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "site": args.base_url,
        "network": args.network,
        "query": args.query,
        "shop_id": args.shop_id,
        "concurrency": args.concurrency,
        "timeout_s": args.timeout,
        "cases": {},
    }
    for name, (url, expected_field) in paths.items():
        report["cases"][name] = run_case(url, expected_field, args.requests, args.concurrency, args.timeout)

    print(json.dumps(report, ensure_ascii=False, indent=2))
    if not all(case["passes"] for case in report["cases"].values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
