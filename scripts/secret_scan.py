#!/usr/bin/env python3
"""Free, stdlib-only secret scanner for LedgerOps (zero-cost policy).

Scans the working tree (default) or git history (--history). Output is
redacted: file, line, pattern type only -- never the matched value.
Exit 1 if a likely real secret is found, 0 if clean (placeholders ok).

Word-boundary patterns avoid false positives such as 'risk-' containing
'sk-'. Placeholders (<...>, ${VAR}, $(VAR), change-me, example, sqlite://)
are allowed and reported separately as placeholders, not findings.
"""
from __future__ import annotations

import argparse
import pathlib
import re
import subprocess
import sys

PATTERNS = [
    ("aws_access_key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("github_token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{30,}\b|\bgithub_pat_[A-Za-z0-9_]{30,}\b")),
    ("openai_key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{20,}\b")),
    ("private_key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")),
    ("db_url_password", re.compile(
        r"\bpostgres(?:ql)?(?:\+\w+)?://[^:\s\"'/]+:(?P<pw>[^@\s\"'/]+)@")),
    ("password_assignment", re.compile(
        r"(?i)\b(?:POSTGRES_PASSWORD|DB_PASSWORD|DATABASE_PASSWORD)\s*[:=]\s*[\"']?(?P<pw>[^\s\"'#]+)")),
    ("api_key_assignment", re.compile(
        r"(?i)\b(?:LLM_API_KEY|OPENAI_API_KEY|API_KEY)\s*[:=]\s*[\"']?(?P<pw>[^\s\"'#]+)")),
]
PLACEHOLDER = re.compile(
    r"^(\$\{[^}]+\}|\$\([^)]+\)|\$[A-Z][A-Z0-9_]*|<[^>]+>|change[-_ ]?me.*|example.*|your[-_ ].*|"
    r"placeholder.*|redacted|\*+|x+)$", re.IGNORECASE)
SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", "node_modules", ".venv",
             "artifacts", "mlruns"}
SKIP_SUFFIX = {".pyc", ".pkl", ".joblib", ".onnx", ".pt", ".db", ".png",
               ".jpg", ".jpeg", ".gif", ".pdf", ".zip"}


def scan_text(name: str, text: str) -> tuple[list, int]:
    findings, placeholders = [], 0
    for lineno, line in enumerate(text.splitlines(), 1):
        for kind, pat in PATTERNS:
            for m in pat.finditer(line):
                pw = m.groupdict().get("pw")
                if pw is not None:
                    if PLACEHOLDER.match(pw.strip()):
                        placeholders += 1
                        continue
                    # env-composed urls like :$(VAR)@ or :${VAR}@ are safe
                    if pw.startswith(("$(", "${")):
                        placeholders += 1
                        continue
                findings.append((name, lineno, kind))
    return findings, placeholders


def scan_worktree(root: pathlib.Path):
    findings, placeholders, files = [], 0, 0
    for p in sorted(root.rglob("*")):
        if any(s in p.parts for s in SKIP_DIRS) or not p.is_file():
            continue
        if p.suffix.lower() in SKIP_SUFFIX or p.name == "secret_scan.py":
            continue
        try:
            text = p.read_text(errors="strict")
        except (UnicodeDecodeError, OSError):
            continue
        files += 1
        f, ph = scan_text(str(p.relative_to(root)), text)
        findings += f
        placeholders += ph
    return findings, placeholders, files


def scan_history(root: pathlib.Path):
    """Scan every blob reachable from all refs. Reports commit+path only."""
    out = subprocess.run(
        ["git", "rev-list", "--objects", "--all"],
        cwd=root, capture_output=True, text=True, check=True).stdout
    seen, findings, placeholders, blobs = set(), [], 0, 0
    for line in out.splitlines():
        parts = line.split(" ", 1)
        oid = parts[0]
        path = parts[1] if len(parts) > 1 else ""
        if oid in seen or not path:
            continue
        seen.add(oid)
        if pathlib.Path(path).suffix.lower() in SKIP_SUFFIX:
            continue
        cat = subprocess.run(["git", "cat-file", "-p", oid], cwd=root,
                             capture_output=True)
        if cat.returncode != 0:
            continue
        try:
            text = cat.stdout.decode()
        except UnicodeDecodeError:
            continue
        blobs += 1
        f, ph = scan_text(path, text)
        findings += [(oid[:12],) + x for x in f]
        placeholders += ph
    return findings, placeholders, blobs


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--history", action="store_true",
                    help="scan git history blobs instead of working tree")
    ap.add_argument("--root", default=".")
    args = ap.parse_args()
    root = pathlib.Path(args.root).resolve()
    if args.history:
        findings, placeholders, n = scan_history(root)
        print(f"history blobs scanned: {n}; placeholders ignored: {placeholders}")
        for oid, path, lineno, kind in findings:
            print(f"FINDING blob={oid} file={path} line={lineno} type={kind} value=<redacted>")
    else:
        findings, placeholders, n = scan_worktree(root)
        print(f"worktree files scanned: {n}; placeholders ignored: {placeholders}")
        for path, lineno, kind in findings:
            print(f"FINDING file={path} line={lineno} type={kind} value=<redacted>")
    print(f"findings: {len(findings)}")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
