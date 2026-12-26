# For agents and people: the pre-push hook runs this; run it yourself on new records before you commit them.
"""Find private data before it goes into Git.

    python scripts/validate/private_scan.py                   # every file in the working tree, except .git/ and .local/
    python scripts/validate/private_scan.py PATH ...          # only these files or folders
    python scripts/validate/private_scan.py --git BASE HEAD   # lines and file names added between two commits

Exit 1 on any finding. A finding shows the file, the line, the kind and a masked value, never the value itself.
Built in: home paths with a real user name, IP addresses outside the documentation ranges, MAC addresses, e-mail
addresses outside example domains, private host names, API tokens and private keys. Your own terms go in
.local/private-terms.txt (format in README.md). A line that holds a made-up value on purpose, such as a test
fixture, may carry the marker "private-scan: ok". Standard library only; no network.
"""
from __future__ import annotations

import ipaddress
import os
import re
import subprocess
import sys
from pathlib import Path

VERSION = "private_scan.py/1.0"
ROOT = Path(__file__).resolve().parents[2]
TERMS_FILE = ROOT / ".local" / "private-terms.txt"
SKIP_DIRS = {".git", ".local", "__pycache__", ".venv", "venv", "node_modules", ".pytest_cache", ".idea", ".vscode"}
MARKER = "private-scan: " + "ok"  # split so that this line does not exempt itself
MAX_BYTES = 5 << 20

# Names that are placeholders, not people.
PLACEHOLDER_USERS = {"public", "default", "default user", "all users", "user", "username", "someone", "example",
                     "name", "x", "runner", "you", "me", "..."}
NAME = r"(?P<name>[^\\/\s\"'`<>|:*?()\[\],;]+)"
SEP = r"(?:\\\\|\\|/)+"
HOME_PATTERNS = [
    re.compile(r"[A-Za-z]:" + SEP + r"Users" + SEP + NAME, re.I),         # Windows
    re.compile(r"(?<![\w.~-])/[A-Za-z]/Users/" + NAME),                    # Git Bash
    re.compile(r"(?<![\w.~-])/(?:home|Users)/" + NAME),                    # Linux, macOS
]
IPV4_RE = re.compile(r"(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?![\w.]*\w)(?P<range>/\d{1,2})?")
IPV6_RE = re.compile(r"(?<![\w:.])(?:[0-9A-Fa-f]{0,4}:){2,7}[0-9A-Fa-f]{0,4}(?![\w:])(?P<range>/\d{1,3})?")
MAC_RE = re.compile(r"(?<![\w:-])[0-9A-Fa-f]{2}([:-])(?:[0-9A-Fa-f]{2}\1){4}[0-9A-Fa-f]{2}(?![\w:-])")
EMAIL_RE = re.compile(r"(?<![\w.%+-])(?P<local>[A-Za-z0-9._%+-]+)@(?P<domain>[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,})\b")
HOST_RE = re.compile(r"(?<![\w.-])(?P<host>[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*)\.(?:ts\.net|home\.arpa|local|lan|"
                     r"internal|localdomain)\b(?![\w-]|\.\w)", re.I)  # not settings.local.json
TOKEN_RES = [re.compile(p) for p in (
    r"\bsk-(?:ant-|proj-)?[A-Za-z0-9_-]{20,}",
    r"\bgh[pousr]_[A-Za-z0-9]{30,}",
    r"\bgithub_pat_[A-Za-z0-9_]{30,}",
    r"\bglpat-[A-Za-z0-9_-]{20,}",
    r"\bhf_[A-Za-z0-9]{30,}",
    r"\btskey-[A-Za-z0-9-]{10,}",
    r"\bxox[abprs]-[A-Za-z0-9-]{10,}",
    r"\bAKIA[0-9A-Z]{16}\b",
    r"\bAIza[0-9A-Za-z_-]{35}\b",
    r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}",
    r"(?i)\b(?:api[_-]?key|secret|token|password|passwd)\b[\"']?\s*[:=]\s*[\"']?[A-Za-z0-9_+/=-]{24,}",
)]
KEY_RE = re.compile(r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----|PuTTY-User-" + r"Key-File")
DOC_NETS = [ipaddress.ip_network(n) for n in ("192.0.2.0/24", "198.51.100.0/24", "203.0.113.0/24", "2001:db8::/32")]
EXAMPLE_DOMAINS = re.compile(r"(?:^|\.)(?:example\.(?:com|net|org)|example|invalid|test|localhost)$", re.I)


def mask(value):
    return value[:2] + "..." + f"({len(value)} chars)" if len(value) > 4 else "*" * len(value)


def _ip_findings(text):
    for m in IPV4_RE.finditer(text):
        if m.group("range"):
            continue  # a network range such as 10.0.0.0/8 describes no machine
        try:
            ip = ipaddress.IPv4Address(m.group(0))
        except ValueError:
            continue  # a version number such as 1.2.300.4
        if ip.is_loopback or ip.is_unspecified or str(ip).startswith("255.") or any(ip in n for n in DOC_NETS[:3]):
            continue
        yield "ip address", m.group(0)
    for m in IPV6_RE.finditer(text):
        if m.group("range"):
            continue
        raw = m.group(0)
        if len([g for g in raw.split(":") if g]) < 3:
            continue  # too short to be an address, e.g. a[::2] or 12:30
        try:
            ip = ipaddress.IPv6Address(raw)
        except ValueError:
            continue  # a time such as 12:30:45
        if ip.is_loopback or ip.is_unspecified or ip in DOC_NETS[3]:
            continue
        yield "ip address", raw


def scan_text(text, terms=()):
    """Yield (kind, value) for each finding in one line or name."""
    if MARKER in text:
        return
    for rx in HOME_PATTERNS:
        for m in rx.finditer(text):
            name = m.group("name")
            if name.lower() not in PLACEHOLDER_USERS and not name.startswith(("%", "$", "{", "*", ".")):
                yield "home path", m.group(0)
    yield from _ip_findings(text)
    for m in MAC_RE.finditer(text):
        digits = re.sub(r"[:-]", "", m.group(0)).lower()
        if digits not in {"000000000000", "ffffffffffff"} and not digits.startswith("00005e0053"):
            yield "mac address", m.group(0)
    for m in EMAIL_RE.finditer(text):
        if not EXAMPLE_DOMAINS.search(m.group("domain")) and m.group("local").lower() != "git":
            yield "e-mail address", m.group(0)
    for m in HOST_RE.finditer(text):
        labels = m.group("host").lower().split(".")
        if "example" not in labels:
            yield "private host name", m.group(0)
    for rx in TOKEN_RES:
        for m in rx.finditer(text):
            yield "token", m.group(0)
    for m in KEY_RE.finditer(text):
        yield "private key", m.group(0)
    for kind, rx in terms:
        for m in rx.finditer(text):
            yield kind, m.group(0)


def load_terms(path=TERMS_FILE):
    """Your private terms: one per line; '#' starts a comment; 're:' starts a regular expression."""
    terms = []
    path = Path(path)
    if not path.is_file():
        return terms
    for n, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        try:
            if line.startswith("re:"):
                rx = re.compile(line[3:].strip(), re.I)
            else:
                rx = re.compile(r"(?<![A-Za-z0-9])" + re.escape(line) + r"(?![A-Za-z0-9])", re.I)
        except re.error as exc:
            raise SystemExit(f"{path.name} line {n}: not a valid regular expression ({exc})")
        terms.append((f"private term (line {n} of {path.name})", rx))
    return terms


def _text_of(path):
    try:
        data = path.read_bytes()[:MAX_BYTES]
    except OSError:
        return None
    if b"\x00" in data:
        return None  # binary
    return data.decode("utf-8", "replace")


def tree_files(paths):
    for start in paths:
        start = Path(start)
        if start.is_file():
            yield start
            continue
        for dirpath, dirnames, filenames in os.walk(start):
            dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
            for name in sorted(filenames):
                yield Path(dirpath) / name


def scan_files(paths, terms=(), root=ROOT):
    """(where, line, kind, value) for every finding in these files and their names."""
    findings = []
    root = Path(root).resolve()
    for path in tree_files(paths):
        try:
            shown = path.resolve().relative_to(root).as_posix()
        except ValueError:
            shown = path.as_posix()
        for kind, value in scan_text(shown, terms):
            findings.append((shown, 0, kind + " in the file name", value))
        text = _text_of(path)
        if text is None:
            continue
        for n, line in enumerate(text.splitlines(), 1):
            for kind, value in scan_text(line, terms):
                findings.append((shown, n, kind, value))
    return findings


def added_lines(diff_text):
    """(path, line number, text) for every added line in a unified diff; line 0 is a new file's name."""
    path, n = None, 0
    for line in diff_text.splitlines():
        if line.startswith("+++ "):
            name = line[4:].strip().strip('"')
            path = name[2:] if name.startswith("b/") else None
            if path:
                yield path, 0, path
        elif line.startswith("@@"):
            m = re.search(r"\+(\d+)", line)
            n = int(m.group(1)) if m else 0
        elif line.startswith("+") and path:
            yield path, n, line[1:]
            n += 1


def git_diff(base, head):
    def git(*args):
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", input="")
    if not base or set(base) == {"0"} or git("cat-file", "-e", base + "^{commit}").returncode != 0:
        base = git("hash-object", "-t", "tree", "--stdin").stdout.strip()  # nothing to compare with: scan it all
    done = git("-c", "core.quotepath=off", "diff", "--unified=0", "--no-color", "--no-ext-diff", "--no-renames",
               "--diff-filter=AM", base, head)
    if done.returncode != 0:
        raise SystemExit(f"{VERSION}: git diff failed: {done.stderr.strip()}")
    return done.stdout


def scan_diff(diff_text, terms=()):
    findings = []
    for path, n, text in added_lines(diff_text):
        for kind, value in scan_text(text, terms):
            findings.append((path, n, kind + (" in the file name" if n == 0 else ""), value))
    return findings


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    terms = load_terms()
    if argv[:1] == ["--git"]:
        if len(argv) != 3:
            print(__doc__.split("\n\n")[1], file=sys.stderr)
            return 2
        findings = scan_diff(git_diff(argv[1], argv[2]), terms)
        scope = "the lines being pushed"
    elif argv[:1] in (["-h"], ["--help"]):
        print(__doc__)
        return 0
    else:
        findings = scan_files(argv or [ROOT], terms)
        scope = "the files scanned"
    for where, n, kind, value in findings:
        print(f"{where}:{n}: {kind}: {mask(value)}", file=sys.stderr)
    print(f"{VERSION}: {len(findings)} finding(s) in {scope}; {len(terms)} private terms loaded")
    if findings:
        print("Replace each value with a placeholder such as <user>, <node> or 192.0.2.10, or move the file to "
              ".local/. If a commit already holds it, fix the commit before you push.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
