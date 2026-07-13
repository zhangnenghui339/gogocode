#!/usr/bin/env python3
"""Hit Lever production POST /parseResume for resume variants. Does not Submit applications."""

from __future__ import annotations

import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESUMES = ROOT / "resumes"
OUT = ROOT / "results"
OUT.mkdir(exist_ok=True)

BOARDS = {
    "palantir": "https://jobs.lever.co/palantir/00c2c97b-8514-4617-9883-e53e486b6dcd/apply",
    "spotify": "https://jobs.lever.co/spotify/003df472-fd5a-4988-8175-f185aa9b1298/apply",
}


def fetch_account_id(apply_url: str) -> str:
    with urllib.request.urlopen(apply_url, timeout=60) as resp:
        html = resp.read().decode("utf-8", "ignore")
    m = re.search(r'name="accountId"[^>]*value="([^"]+)"', html)
    if not m:
        raise RuntimeError(f"accountId not found for {apply_url}")
    return m.group(1)


def post_parse(account_id: str, resume_path: Path) -> tuple[int, str]:
    boundary = "----CursorLeverBoundary7d44"
    body = bytearray()
    filename = resume_path.name
    file_bytes = resume_path.read_bytes()

    def add_field(name: str, value: bytes, filename: str | None = None, content_type: str | None = None):
        body.extend(f"--{boundary}\r\n".encode())
        if filename is None:
            body.extend(f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode())
            body.extend(value)
            body.extend(b"\r\n")
        else:
            body.extend(
                f'Content-Disposition: form-data; name="{name}"; filename="{filename}"\r\n'.encode()
            )
            body.extend(f"Content-Type: {content_type or 'application/octet-stream'}\r\n\r\n".encode())
            body.extend(value)
            body.extend(b"\r\n")

    add_field("resume", file_bytes, filename=filename)
    add_field("accountId", account_id.encode())
    body.extend(f"--{boundary}--\r\n".encode())

    req = urllib.request.Request(
        "https://jobs.lever.co/parseResume",
        data=bytes(body),
        method="POST",
        headers={
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "Origin": "https://jobs.lever.co",
            "Referer": "https://jobs.lever.co/",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return resp.status, resp.read().decode("utf-8", "ignore")
    except urllib.error.HTTPError as e:  # type: ignore[attr-defined]
        return e.code, e.read().decode("utf-8", "ignore")


def main() -> int:
    files = sorted(RESUMES.glob("*.txt")) + sorted(RESUMES.glob("*.pdf"))
    if not files:
        print("No resumes found", file=sys.stderr)
        return 1

    accounts = {co: fetch_account_id(url) for co, url in BOARDS.items()}
    print("accounts:", accounts)

    summary = []
    for company, account_id in accounts.items():
        for path in files:
            if company == "spotify" and path.name.startswith(("B_", "C_")):
                continue
            status, raw = post_parse(account_id, path)
            out = OUT / f"{company}_{path.name}.json"
            out.write_text(raw)
            parsed = None
            try:
                parsed = json.loads(raw)
            except json.JSONDecodeError:
                pass
            row = {
                "company": company,
                "file": path.name,
                "http": status,
                "name": (parsed or {}).get("name"),
                "position": (parsed or {}).get("position"),
                "location": ((parsed or {}).get("location") or {}).get("name") if parsed else None,
            }
            summary.append(row)
            print(row)

    (OUT / "run_summary.json").write_text(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    # urllib.error is used above
    import urllib.error

    raise SystemExit(main())
