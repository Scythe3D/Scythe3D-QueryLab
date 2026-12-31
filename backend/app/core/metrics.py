"""Lightweight in-process metrics for the /api/metrics endpoint."""

from __future__ import annotations

import threading
import time
from collections import defaultdict

_STARTED_AT = time.time()

_lock = threading.Lock()
_requests: dict[tuple[str, str, int], int] = defaultdict(int)
_duration_sum: dict[tuple[str, str], float] = defaultdict(float)
_duration_count: dict[tuple[str, str], int] = defaultdict(int)


def uptime_seconds() -> float:
    return time.time() - _STARTED_AT


def observe_request(method: str, route_path: str, status_code: int, duration_seconds: float) -> None:
    with _lock:
        _requests[(method, route_path, status_code)] += 1
        _duration_sum[(method, route_path)] += duration_seconds
        _duration_count[(method, route_path)] += 1


def reset() -> None:
    with _lock:
        _requests.clear()
        _duration_sum.clear()
        _duration_count.clear()


def render_prometheus(gauges: dict[str, float] | None = None) -> str:
    lines = [
        "# HELP querylab_uptime_seconds Process uptime in seconds.",
        "# TYPE querylab_uptime_seconds gauge",
        f"querylab_uptime_seconds {time.time() - _STARTED_AT:.3f}",
        "# HELP http_requests_total HTTP requests by method, route, and status.",
        "# TYPE http_requests_total counter",
    ]
    with _lock:
        for (method, route, status), count in sorted(_requests.items()):
            lines.append(
                'http_requests_total{method="%s",route="%s",status="%d"} %d'
                % (method, route, status, count)
            )
        lines.append("# HELP http_request_duration_seconds_total Total request duration in seconds.")
        lines.append("# TYPE http_request_duration_seconds_total counter")
        for (method, route), total in sorted(_duration_sum.items()):
            lines.append(
                'http_request_duration_seconds_total{method="%s",route="%s"} %.6f'
                % (method, route, total)
            )
        lines.append("# HELP http_request_duration_seconds_count Request count for duration metric.")
        lines.append("# TYPE http_request_duration_seconds_count counter")
        for (method, route), count in sorted(_duration_count.items()):
            lines.append(
                'http_request_duration_seconds_count{method="%s",route="%s"} %d'
                % (method, route, count)
            )
    for name, value in sorted((gauges or {}).items()):
        lines.append(f"# TYPE {name} gauge")
        lines.append(f"{name} {value}")
    return "\n".join(lines) + "\n"
