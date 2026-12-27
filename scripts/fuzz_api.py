from __future__ import annotations

import collections
import json
import random
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app

REQUESTS = 3000
SEED = 2026

_EXTRA = [0x200C, 0x200B, 0x2028, 0x2029, 0xD800, 0xDFFF, 0x1F600, 0x0301, 0x06CC, 0xFEFF]
POOL = [chr(c) for c in [*range(0x80), *_EXTRA]]
IDS = ["1", "2", "0", "-1", str(2**63 - 1), str(2**63), str(10**20), "abc", "1.5"]


def main() -> None:
    rnd = random.Random(SEED)

    def text(max_len: int) -> str:
        return "".join(rnd.choice(POOL) for _ in range(rnd.randint(0, max_len)))

    def value() -> object:
        if rnd.random() < 0.6:
            return text(rnd.choice([5, 120, 1100]))
        return rnd.choice([None, 0, -1, True, 1.5, [], {}, "todo", "done", "x" * 101])

    def task_id() -> str:
        return rnd.choice([*IDS, str(rnd.randint(1, 50))])

    by_status: collections.Counter[int] = collections.Counter()
    errors_5xx: collections.Counter[str] = collections.Counter()
    headers = {"Content-Type": "application/json"}
    with tempfile.TemporaryDirectory() as tmp:
        app = create_app(Path(tmp) / "fuzz.db")
        with TestClient(app, raise_server_exceptions=False) as client:
            for _ in range(REQUESTS):
                method = rnd.choice(["POST", "PATCH", "DELETE", "GET"])
                fields = rnd.sample(["title", "description", "status", "id"], rnd.randint(0, 3))
                body = json.dumps({name: value() for name in fields})
                if method == "POST":
                    res = client.post("/api/tasks", content=body, headers=headers)
                elif method == "PATCH":
                    res = client.patch(f"/api/tasks/{task_id()}", content=body, headers=headers)
                else:
                    res = client.request(method, f"/api/tasks/{task_id()}")
                by_status[res.status_code] += 1
                if res.status_code >= 500:
                    errors_5xx[method] += 1

    print(f"Requests sent: {REQUESTS} (seed {SEED})")
    print("Answers by HTTP status:", dict(sorted(by_status.items())))
    print("HTTP 5xx answers by method:", dict(errors_5xx) or "none")


if __name__ == "__main__":
    main()
