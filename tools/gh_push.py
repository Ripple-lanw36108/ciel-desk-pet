"""Push this folder into an existing (possibly empty) GitHub repo via the REST API.

No git required. Creates blobs -> tree -> root commit -> refs/heads/main, then
optionally dispatches the build workflow.

    python tools/gh_push.py --token ghp_xxx --repo Ripple-lanw36108/ciel-desk-pet
    python tools/gh_push.py --token ghp_xxx --repo ... --dispatch
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import time
import urllib.error
import urllib.request

API = "https://api.github.com"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_DIRS = {".git", "__pycache__", "upstream", ".idea", ".vscode"}
SKIP_EXT = {".pyc", ".zip"}


def api(method: str, path: str, token: str, payload=None, raw=False):
    import socket
    url = API + path
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", f"Bearer {token}")
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("X-GitHub-Api-Version", "2022-11-28")
    req.add_header("User-Agent", "ciel-pusher")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                body = r.read()
                return body if raw else (json.loads(body) if body else None)
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="replace")[:500]
            if e.code in (500, 502, 503, 504) and attempt < 5:
                time.sleep(2 + attempt * 2)
                continue
            raise SystemExit(f"[x] {method} {path} -> {e.code}\n{detail}") from None
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            if isinstance(e, SystemExit):
                raise
            if attempt < 5:
                wait = 2 + attempt * 3
                print(f"    [retry {attempt + 1}] {type(e).__name__}, sleep {wait}s", flush=True)
                time.sleep(wait)
                continue
            raise
    return None


def collect() -> dict[str, bytes]:
    files: dict[str, bytes] = {}
    for dirpath, dirs, names in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for n in names:
            if os.path.splitext(n)[1] in SKIP_EXT:
                continue
            full = os.path.join(dirpath, n)
            rel = os.path.relpath(full, ROOT).replace(os.sep, "/")
            if rel.startswith("tools/gh_push.py"):
                continue
            files[rel] = open(full, "rb").read()
    return files


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--token", required=True)
    ap.add_argument("--repo", required=True, help="owner/name")
    ap.add_argument("--branch", default="main")
    ap.add_argument("--message", default="feat: 啵酱 (Ciel) 桌宠资源包与编译流水线")
    ap.add_argument("--dispatch", action="store_true")
    args = ap.parse_args()

    info = api("GET", f"/repos/{args.repo}", args.token)
    try:
        api("GET", f"/repos/{args.repo}/git/ref/heads/{args.branch}", args.token)
        empty = False
    except SystemExit:
        empty = True
    print(f"[i] repo {info['full_name']} default={info.get('default_branch')} empty={empty}")

    # The Git Data API refuses to create blobs in a repository with no commits,
    # so bootstrap one small commit through the Contents API first.
    if empty:
        readme = open(os.path.join(ROOT, "README.md"), "rb").read()
        api("PUT", f"/repos/{args.repo}/contents/README.md", args.token, {
            "message": "init: 啵酱桌宠",
            "content": base64.b64encode(readme).decode(),
        })
        print("[i] bootstrapped first commit")
        time.sleep(2)

    files = collect()
    print(f"[i] {len(files)} files, {sum(len(v) for v in files.values()) // 1024} KB")
    entries = []
    for i, (rel, blob) in enumerate(sorted(files.items()), 1):
        b = api("POST", f"/repos/{args.repo}/git/blobs", args.token,
                {"content": base64.b64encode(blob).decode(), "encoding": "base64"})
        entries.append({"path": rel, "mode": "100644", "type": "blob", "sha": b["sha"]})
        print(f"    [{i}/{len(files)}] {rel} ({len(blob) // 1024} KB)", flush=True)

    ref = api("GET", f"/repos/{args.repo}/git/ref/heads/{args.branch}", args.token)
    head_sha = ref["object"]["sha"]
    base = api("GET", f"/repos/{args.repo}/git/commits/{head_sha}", args.token)
    tree = api("POST", f"/repos/{args.repo}/git/trees", args.token,
               {"base_tree": base["tree"]["sha"], "tree": entries})
    commit = api("POST", f"/repos/{args.repo}/git/commits", args.token,
                 {"message": args.message, "tree": tree["sha"], "parents": [head_sha]})
    api("PATCH", f"/repos/{args.repo}/git/refs/heads/{args.branch}", args.token,
        {"sha": commit["sha"]})
    print(f"[ok] pushed {commit['sha'][:8]} -> {args.repo}@{args.branch}")
    print(f"     https://github.com/{args.repo}")

    if args.dispatch:
        time.sleep(5)
        api("POST", f"/repos/{args.repo}/actions/workflows/build.yml/dispatches", args.token,
            {"ref": args.branch})
        print("[i] workflow dispatched")


if __name__ == "__main__":
    main()
