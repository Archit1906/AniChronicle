"""Heuristic secret scan. Reports category/path only, never matched values."""

import argparse
import re
import subprocess
from pathlib import Path

PATTERNS = {
    "private key": re.compile(rb"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----"),
    "GitHub token": re.compile(rb"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{30,})\b"),
    "AWS access key": re.compile(rb"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"),
    "Supabase secret": re.compile(rb"\b(?:sb_secret_|sbp_)[A-Za-z0-9_-]{20,}\b"),
    "API secret": re.compile(rb"\bsk-(?:proj-)?[A-Za-z0-9_-]{24,}\b"),
    "signed JWT": re.compile(
        rb"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{16,}\b"
    ),
}
DATABASE = re.compile(rb"postgres(?:ql)?(?:\+psycopg)?://[^:/\s]+:([^@/\s]+)@")
LOCAL_PASSWORDS = {b"local_admin_password", b"local_app_password", b"local_migration_password"}
# Template interpolation is permitted; actual generated secrets are kept outside Git.


def scan(path: str, data: bytes) -> set[str]:
    name = Path(path).name
    findings = set()
    if (
        name == ".env"
        or (name.startswith(".env.") and name != ".env.example")
        or Path(name).suffix.lower() in {".pem", ".key", ".dump", ".p12", ".pfx"}
    ):
        findings.add("sensitive file type")
    if b"\x00" in data[:4096]:
        return findings
    for label, pattern in PATTERNS.items():
        if pattern.search(data):
            findings.add(label)
    for match in DATABASE.finditer(data):
        password = match.group(1)
        if password not in LOCAL_PASSWORDS and not password.startswith((b"%", b"$", b"{", b"<")):
            findings.add("database credential")
    return findings


def git(root: Path, *args: str) -> bytes:
    return subprocess.check_output(["git", *args], cwd=root)


def report(root: Path, history: bool) -> int:
    findings: set[tuple[str, str]] = set()
    tracked = git(root, "ls-files", "-z").decode().split("\x00")
    checked = 0
    for name in filter(None, tracked):
        path = root / name
        if not path.is_file():
            continue
        checked += 1
        findings.update((name, label) for label in scan(name, path.read_bytes()))
    history_count = 0
    if history:
        objects = git(root, "rev-list", "--objects", "--all").splitlines()
        with subprocess.Popen(
            ["git", "cat-file", "--batch"], cwd=root, stdin=subprocess.PIPE, stdout=subprocess.PIPE
        ) as process:
            assert process.stdin and process.stdout
            for line in objects:
                parts = line.split(b" ", 1)
                if len(parts) != 2:
                    continue
                oid, object_name = parts
                process.stdin.write(oid + b"\n")
                process.stdin.flush()
                header = process.stdout.readline().split()
                if len(header) != 3:
                    raise RuntimeError("Unable to inspect Git object")
                content = process.stdout.read(int(header[2]))
                process.stdout.read(1)
                if header[1] != b"blob":
                    continue
                history_count += 1
                blob_path = object_name.decode(errors="replace")
                findings.update((blob_path, label) for label in scan(blob_path, content))
            process.stdin.close()
            if process.wait() != 0:
                raise RuntimeError("Git object scan failed")
    print(f"Scanned {checked} tracked files and {history_count} historical blobs.")
    for finding_path, label in sorted(findings):
        print(f"{label}: {finding_path}")
    print(f"Potential findings: {len(findings)} (matched values redacted).")
    return int(bool(findings))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--history", action="store_true")
    args = parser.parse_args()
    root = Path(git(Path.cwd(), "rev-parse", "--show-toplevel").decode().strip())
    raise SystemExit(report(root, args.history))


if __name__ == "__main__":
    main()
