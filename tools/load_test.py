"""Run a gated, read-only 50-user API smoke against an isolated test environment."""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

USER_COUNT = 50
ALLOWED_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "host.docker.internal"}
READ_PATHS = (
    "/dashboard/student",
    "/problems/?skip=0&limit=10",
    "/submissions/?skip=0&limit=10",
)


@dataclass(frozen=True)
class TestUser:
    email: str
    password: str


def read_users(path: Path) -> list[TestUser]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    users = [
        TestUser((row.get("email") or "").strip(), row.get("password") or "")
        for row in rows
    ]
    if len(users) != USER_COUNT:
        raise ValueError(f"The CSV must contain exactly {USER_COUNT} test users.")
    if any(not user.email or not user.password for user in users):
        raise ValueError("Every CSV row must have a non-empty email and password.")
    if len({user.email.casefold() for user in users}) != USER_COUNT:
        raise ValueError("Test account emails must be distinct.")
    return users


def request_json(url: str, *, method: str, payload: dict | None = None, token: str | None = None) -> tuple[int, float, dict | None]:
    headers = {"Accept": "application/json"}
    body = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(payload).encode("utf-8")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = Request(url, data=body, headers=headers, method=method)
    started = time.perf_counter()
    try:
        with urlopen(request, timeout=15) as response:
            raw = response.read()
            status = response.status
    except HTTPError as error:
        status = error.code
        raw = b""
    except (TimeoutError, URLError, OSError):
        return 0, time.perf_counter() - started, None
    elapsed = time.perf_counter() - started
    try:
        data = json.loads(raw) if raw else None
    except (json.JSONDecodeError, UnicodeDecodeError):
        data = None
    return status, elapsed, data


def run_user(base_url: str, user: TestUser) -> list[tuple[str, int, float]]:
    results: list[tuple[str, int, float]] = []
    status, elapsed, data = request_json(
        f"{base_url}/auth/login",
        method="POST",
        payload={"email": user.email, "password": user.password},
    )
    results.append(("login", status, elapsed))
    if status != 200 or not isinstance(data, dict) or not data.get("access_token"):
        return results

    token = data["access_token"]
    for path in READ_PATHS:
        status, elapsed, _ = request_json(
            f"{base_url}{path}", method="GET", token=token
        )
        results.append((path.split("?")[0], status, elapsed))
    return results


def percentile(values: list[float], quantile: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, round((len(ordered) - 1) * quantile))
    return ordered[index]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", required=True, help="Isolated test API URL")
    parser.add_argument("--users-csv", required=True, type=Path, help="Private CSV with exactly 50 test accounts")
    parser.add_argument(
        "--confirm-isolated-test-environment",
        action="store_true",
        help="Acknowledge that the target has disposable test data and is not the demo/production stack",
    )
    parser.add_argument(
        "--allow-remote-nonproduction",
        action="store_true",
        help="Allow a non-loopback target after confirming it is an isolated test deployment",
    )
    args = parser.parse_args()

    if not args.confirm_isolated_test_environment:
        parser.error("refusing to run without --confirm-isolated-test-environment")
    parsed = urlparse(args.base_url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
        parser.error("--base-url must be an http(s) URL without embedded credentials")
    if parsed.query or parsed.fragment:
        parser.error("--base-url must not contain a query string or fragment")
    if parsed.hostname not in ALLOWED_LOCAL_HOSTS and not args.allow_remote_nonproduction:
        parser.error("remote target requires --allow-remote-nonproduction")
    base_url = args.base_url.rstrip("/")

    try:
        users = read_users(args.users_csv)
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))

    results: list[tuple[str, int, float]] = []
    with ThreadPoolExecutor(max_workers=USER_COUNT) as pool:
        futures = [pool.submit(run_user, base_url, user) for user in users]
        for future in as_completed(futures):
            results.extend(future.result())

    failures = 0
    for endpoint in ("login", *[path.split("?")[0] for path in READ_PATHS]):
        endpoint_results = [item for item in results if item[0] == endpoint]
        latencies = [item[2] for item in endpoint_results]
        successes = sum(item[1] == 200 for item in endpoint_results)
        failures += len(endpoint_results) - successes
        p50 = percentile(latencies, 0.50)
        p95 = percentile(latencies, 0.95)
        print(
            f"{endpoint}: {successes}/{len(endpoint_results)} HTTP 200; "
            f"p50={p50 * 1000:.0f}ms p95={p95 * 1000:.0f}ms"
        )
    print(f"virtual_users={USER_COUNT}; total_requests={len(results)}; failed_requests={failures}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
