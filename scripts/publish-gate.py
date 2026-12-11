#!/usr/bin/env python3
"""Publication gate: fails if the public docs contain anything environment-specific.

    python3 scripts/publish-gate.py [PRIVATE_REPO ...]

Two checks over every text file in this repository:

1. Generic patterns: IP addresses and CIDR ranges, host:port pairs, domain
   names, UUIDs, long hex IDs, e-mail addresses, environment-style variable
   names, and secret-store paths.
2. A deny list built at run time from the private repositories given as
   arguments: every domain, hostname and IP address that appears there. The
   deny list is never written to disk, so it cannot end up in this repository.

Exit code 1 if anything is found.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEXT = {".md", ".txt", ".yml", ".yaml", ".json", ".toml", ".mmd", ".html", ".ts", ".js", ""}
SKIP_DIRS = {".git", "node_modules", "dist", ".vitepress"}

IPV4 = r"\b(?:\d{1,3}\.){3}\d{1,3}(?:/\d{1,2})?\b"
PATTERNS = {
    "ipv4/cidr": re.compile(IPV4),
    "ipv6": re.compile(r"\b(?:[0-9a-f]{1,4}:){3,7}[0-9a-f]{1,4}\b", re.I),
    "host:port": re.compile(r"\b[\w.-]+:(?:\d{2,5})\b"),
    "port word": re.compile(r"\bport\s+\d{2,5}\b", re.I),
    "domain": re.compile(
        r"\b(?:[a-z0-9-]+\.)+(?:com|net|org|io|dev|hu|eu|cloud|app|site|blog|cv|lan|local|internal|home|arpa)\b",
        re.I,
    ),
    "uuid": re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I),
    "hex id": re.compile(r"\b[0-9a-f]{20,}\b", re.I),
    "email": re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"),
    "env var": re.compile(r"\b[A-Z][A-Z0-9]*_[A-Z0-9_]{2,}\b"),
    "secret path": re.compile(r"\b(?:secret|kv|kv-v2|pki|transit|auth)/[\w/-]+", re.I),
}
# Public references that are allowed by design.
ALLOW = {
    "domain": {"creativecommons.org", "modelcontextprotocol.io", "mermaid.js.org", "github.com", "gitlab.com", "readme.hu"},
    "env var": {"CC_BY", "README_HU"},
}
# Links to the Hungarian translations (X.hu.md) look like ".hu" domains.
ALLOW["domain"] |= {p.stem.lower() for p in ROOT.rglob("*.hu.md")}


def files() -> list[Path]:
    out = []
    for p in ROOT.rglob("*"):
        if p.is_file() and not (set(p.relative_to(ROOT).parts) & SKIP_DIRS) and p.suffix in TEXT:
            if p.name != "publish-gate.py":
                out.append(p)
    return out


def deny_list(private_roots: list[Path]) -> set[str]:
    """Domains, hostnames and IPs that occur in the private repositories."""
    found: set[str] = set()
    host_like = re.compile(r"\b(?:hostname|host|node|server_name|fqdn)\s*[:=]\s*[\"']?([a-z0-9][a-z0-9.-]{2,})", re.I)
    for root in private_roots:
        for p in root.rglob("*"):
            if not p.is_file() or set(p.relative_to(root).parts) & {".git", "node_modules", "dist", "build", ".turbo"}:
                continue
            if p.stat().st_size > 2_000_000:
                continue
            try:
                text = p.read_text(errors="ignore")
            except OSError:
                continue
            found.update(m.group(0).lower() for m in PATTERNS["domain"].finditer(text))
            found.update(m.group(0) for m in re.finditer(IPV4, text))
            found.update(m.group(1).lower() for m in host_like.finditer(text))
    generic = {"localhost", "example.com", "example.org", "127.0.0.1", "0.0.0.0"} | ALLOW["domain"]
    # Dotless names: keep only hyphenated, host-like ones (VM and service host
    # names); single words such as "host" or "postgres" are stack vocabulary.
    project = {"homelab-orchestrator", "homelab-architecture", "homelab-docs", "homelab-"}

    def keep(d: str) -> bool:
        if d in generic or len(d) <= 3:
            return False
        if "." in d:
            return True
        return "-" in d and d not in project and not re.fullmatch(r"[\d-]+[a-z]*|e2e-.*|db-.*|env-.*", d)

    return {d for d in found if keep(d)}


def main() -> int:
    private = [Path(a).expanduser() for a in sys.argv[1:]]
    deny = deny_list(private)
    hits = 0
    for f in files():
        rel = f.relative_to(ROOT)
        for n, line in enumerate(f.read_text(errors="ignore").splitlines(), 1):
            low = line.lower()
            for name, rx in PATTERNS.items():
                for m in rx.finditer(line):
                    if m.group(0) in ALLOW.get(name, set()) or m.group(0).lower() in ALLOW.get(name, set()):
                        continue
                    print(f"{rel}:{n}: [{name}] {m.group(0)}")
                    hits += 1
            for d in deny:
                if re.search(rf"(?<![\w.-]){re.escape(d.lower())}(?![\w-])", low):
                    # print only the location, never the private value itself
                    print(f"{rel}:{n}: [private deny list] match")
                    hits += 1
    print(f"\n{len(files())} files checked, {len(deny)} private deny-list entries, {hits} findings")
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())
