# For agents and people: run before every commit, and after any change to the ledger, gates, plans or records.
"""Offline checks: schemas, task ledger, release gates, plan approvals, machine records and Markdown links.

    python scripts/validate/check.py               # check everything; exit 1 and list every problem
    python scripts/validate/check.py --hash FILE   # the sha256 to record when the owner approves a plan

Needs jsonschema (requirements-validation.txt). It only reads files: no network, no Git, no writes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

VERSION = "check.py/1.1"
ROOT = Path(__file__).resolve().parents[2]
SKIP_DIRS = {".git", ".local", "__pycache__", ".venv", "venv", "node_modules", ".pytest_cache", ".idea", ".vscode"}
ROLES = {"owner", "coordinator"}
CLEAR = {"none", "finished"}  # protected-work states that allow runtime work
FOREVER = datetime.max.replace(tzinfo=timezone.utc)
UTC_RE = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?Z")
NAME_RE = re.compile(r"^[a-z][a-z0-9-]{0,39}$")


class Report:
    def __init__(self):
        self.problems, self.warnings, self.lines = [], [], []

    def problem(self, where, message):
        self.problems.append(f"{where}: {message}")

    def warn(self, where, message):
        self.warnings.append(f"{where}: {message}")


# ---- reading -------------------------------------------------------------------------------

def _strict_object(pairs):
    seen = {}
    for key, value in pairs:
        if key in seen:
            raise ValueError(f"duplicate key {key!r}")
        seen[key] = value
    return seen


def _reject_constant(value):
    raise ValueError(f"non-finite number {value}")


def read_json(path):
    """JSON that refuses duplicate keys and NaN, so a merge mistake cannot hide a value."""
    return json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=_strict_object,
                      parse_constant=_reject_constant)


def utc(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def optional_utc(record, key):
    """The UTC time in record[key], or None if the record or the key is absent."""
    return utc(record[key]) if record and record.get(key) else None


def plan_sha256(path):
    """sha256 of a file with CRLF made LF, so Windows and Linux clones give the same hash."""
    return hashlib.sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def validator(schema_path):
    try:
        from jsonschema import Draft202012Validator, FormatChecker
    except ImportError:
        sys.exit("check.py needs jsonschema: python -m pip install -r requirements-validation.txt")
    schema = read_json(schema_path)
    Draft202012Validator.check_schema(schema)
    formats = FormatChecker()

    @formats.checks("date-time", raises=ValueError)
    def _utc_time(value):
        if not isinstance(value, str):
            return True
        return bool(UTC_RE.fullmatch(value)) and utc(value) is not None

    return Draft202012Validator(schema, format_checker=formats)


def schema_errors(check, record, where, report):
    errors = sorted(check.iter_errors(record), key=lambda e: e.json_path)
    for error in errors:
        report.problem(where, f"{error.json_path}: {error.message}")
    return bool(errors)


def repo_file(root, name):
    """The file a repository-relative path names, or None if it is absent, outside, or in .git/ or .local/."""
    if not isinstance(name, str) or not name or "\\" in name or Path(name).is_absolute():
        return None
    base = Path(root).resolve()
    path = (base / name).resolve()
    try:
        rel = path.relative_to(base)
    except ValueError:
        return None
    if rel.parts and rel.parts[0] in {".git", ".local"}:
        return None
    return path if path.is_file() else None


# ---- ledger and gates ----------------------------------------------------------------------

def check_ledger(tasks, nodes, root, where, report):
    """Unique ids, known owners and nodes, existing evidence and no dependency cycles. Returns {id: task}."""
    index = {}
    for task in tasks:
        if task["id"] in index:
            report.problem(where, f"duplicate task id {task['id']}")
        index[task["id"]] = task
    for task in tasks:
        tid, node = task["id"], task["node"]
        if task["owner"] not in ROLES | nodes:
            report.problem(where, f"{tid}: owner {task['owner']!r} is not owner, coordinator or a node in "
                                  "release-gates.json; every task needs someone who carries it out")
        if node is not None and node not in nodes:
            report.problem(where, f"{tid}: node {node!r} has no row in release-gates.json")
        if task["gate"] == "lease" and node is not None and task["owner"] != node:
            report.problem(where, f"{tid}: a lease task is carried out by its own machine's agent; set owner to {node}")
        if task["status"] in {"assigned", "running"} and task["gate"] in {"release", "plan", "lease"} and node is None:
            report.problem(where, f"{tid}: split it into one task per machine before assigning it")
        for dep in task["depends_on"]:
            if dep not in index:
                report.problem(where, f"{tid}: depends on unknown task {dep}")
        for path in task["evidence"]:
            if not repo_file(root, path):
                report.problem(where, f"{tid}: evidence {path} is not a file in the repository")
    done = set()

    def visit(tid, trail):
        if tid in done:
            return
        if tid in trail:
            cycle = trail[trail.index(tid):] + [tid]
            report.problem(where, "dependency cycle: " + " -> ".join(cycle))
            return
        trail.append(tid)
        for dep in index[tid]["depends_on"]:
            if dep in index:
                visit(dep, trail)
        trail.pop()
        done.add(tid)

    for tid in index:
        visit(tid, [])
    return index


def _approved(approvals, tid, by):
    return any(tid in a["tasks"] and utc(a["approval"]["at"]) <= by for a in approvals)


def check_gates(rows, index, root, now, where, report):
    """Releases, protected-work checks, plan approvals by hash, and leases: approved, in order, never overlapping."""
    gates = {}
    for row in rows:
        node = row["node"]
        if node in gates:
            report.problem(where, f"{node}: more than one row; keep exactly one per machine")
        if node in ROLES:
            report.problem(where, f"{node}: 'owner' and 'coordinator' are roles, not node ids")
        gates[node] = row
    for node, row in gates.items():
        at = f"{where} {node}"
        release, work, approvals = row["release"], row["protected_work"], row["plan_approvals"]
        until, window = optional_utc(release, "until"), optional_utc(work, "next_window")
        for record, label in ((release, "release"), (work, "protected_work")):
            if record and utc(record["at"]) > now:
                report.problem(at, f"{label} is dated in the future: {record['at']}")
        if until and until <= utc(release["at"]):
            report.problem(at, f"the release ends ({release['until']}) before it was given")
        if window and window <= utc(work["at"]):
            report.problem(at, f"protected_work next_window {work['next_window']} is not after the check")
        if work and not repo_file(root, work["evidence"]):
            report.problem(at, f"protected_work evidence {work['evidence']} is not a file in the repository")
        for approval in approvals:
            name = approval["plan"]
            path = repo_file(root, name)
            if not path:
                report.problem(at, f"approved plan {name} is not a file in the repository")
            else:
                actual = plan_sha256(path)
                if actual != approval["sha256"]:
                    report.problem(at, f"{name} changed after approval (sha256 now {actual[:12]}...); "
                                       "an edited plan is a new plan and needs a new approval")
            if utc(approval["approval"]["at"]) > now:
                report.problem(at, f"approval of {name} is dated in the future")
            for tid in approval["tasks"]:
                task = index.get(tid)
                if task is None:
                    report.problem(at, f"approval of {name} names unknown task {tid}")
                elif task["node"] != node:
                    report.problem(at, f"approval of {name} names {tid}, which is not a task on {node}")
        leases = sorted(row["leases"], key=lambda lease: utc(lease["granted_at"]))
        latest = None  # (end, lease) of the lease that reaches furthest so far
        for lease in leases:
            tid = lease["task"]
            task = index.get(tid)
            granted, expires = utc(lease["granted_at"]), utc(lease["expires_at"])
            label = f"lease for {tid} granted {lease['granted_at']}"
            if task is None:
                report.problem(at, f"{label}: unknown task")
            else:
                if task["node"] != node:
                    report.problem(at, f"{label}: the task does not run on {node}")
                if lease["holder"] != task["owner"]:
                    report.problem(at, f"{label}: holder {lease['holder']} is not the task's owner {task['owner']}")
            if not _approved(approvals, tid, granted):
                report.problem(at, f"{label}: unapproved lease; no owner-approved plan names {tid} before the lease")
            if not granted < expires:
                report.problem(at, f"{label}: expires before it starts")
            if granted > now:
                report.problem(at, f"{label}: granted in the future")
            ended = lease.get("ended_at")
            stop = utc(ended) if ended else expires
            if until and utc(release["at"]) <= granted and stop > until:
                report.warn(at, f"{label} {'ended' if ended else 'expires'} after the release ends at "
                                f"{release['until']}; the node agent stops before the release ends")
            if window and utc(work["at"]) <= granted and stop > window:
                report.warn(at, f"{label} {'ended' if ended else 'expires'} after the owner's next protected "
                                f"window opens at {work['next_window']}; the node agent stops before it")
            if ended:
                end = utc(ended)
                if end < granted:
                    report.problem(at, f"{label}: ends before it starts")
                if not repo_file(root, lease["end_evidence"]):
                    report.problem(at, f"{label}: end_evidence {lease['end_evidence']} is not a file in the repository")
            else:
                end = FOREVER  # an unended lease holds the machine until its holder records the end
                if not (release and utc(release["at"]) <= granted):
                    report.problem(at, f"{label}: open lease on a held machine; the owner's release comes first")
                elif until and granted >= until:
                    report.problem(at, f"{label}: open lease granted after the release ended at {release['until']}")
                if not (work and work["state"] in CLEAR and utc(work["at"]) <= granted):
                    report.problem(at, f"{label}: open lease without a protected-work check showing none or finished")
                if expires <= now:
                    report.warn(at, f"{label} expired at {lease['expires_at']} with no end record. An expired lease "
                                    "does not mean the work stopped: the holder checks the machine and records the end "
                                    "before anyone gets a new lease")
            if latest and granted < latest[0]:
                report.problem(at, f"overlapping leases: {label} while the lease for {latest[1]['task']} granted "
                                   f"{latest[1]['granted_at']} had not ended")
            if latest is None or end > latest[0]:
                latest = (end, lease)
    return gates


def check_running(index, gates, now, where, report):
    """A running task has its dependencies done and every gate its level needs."""
    for task in index.values():
        if task["status"] != "running":
            continue
        tid, gate, node = task["id"], task["gate"], task["node"]
        # Work may build on results still in review; a lease task changes a machine, so it waits for acceptance.
        # A dropped task no longer blocks the tasks that depended on it.
        ready = {"accepted", "dropped"} if gate == "lease" else {"accepted", "review", "dropped"}
        for dep in task["depends_on"]:
            if dep in index and index[dep]["status"] not in ready:
                report.problem(where, f"{tid}: running while {dep} is {index[dep]['status']}")
        if gate == "none":
            continue
        if gate == "owner":
            report.problem(where, f"{tid}: an owner task is decided, not run; set it to review for the owner")
            continue
        row = gates.get(node) if node else None
        if row is None:
            continue  # already reported by the ledger check
        release, work = row["release"], row["protected_work"]
        until, window = optional_utc(release, "until"), optional_utc(work, "next_window")
        if not release or utc(release["at"]) > now:
            report.problem(where, f"{tid}: running on {node}, which is held (no owner release)")
        elif until and now >= until:
            report.problem(where, f"{tid}: running on {node} after its release ended at {release['until']}")
        if not work or work["state"] not in CLEAR or utc(work["at"]) > now:
            report.problem(where, f"{tid}: running on {node} without a protected-work check showing none or finished")
        elif window and now >= window:
            report.problem(where, f"{tid}: running on {node} after the owner's protected window opened at "
                                  f"{work['next_window']}; stop, then record a new protected-work check")
        if gate in {"plan", "lease"} and not _approved(row["plan_approvals"], tid, now):
            report.problem(where, f"{tid}: running without an owner-approved plan that names it")
        if gate == "lease":
            live = [lease for lease in row["leases"] if lease["task"] == tid and not lease.get("ended_at")
                    and utc(lease["granted_at"]) <= now < utc(lease["expires_at"])]
            if not live:
                report.problem(where, f"{tid}: running without a live lease on {node}")


def iteration_folders(root):
    base = Path(root) / "iterations"
    if not base.is_dir():
        return []
    return sorted(p for p in base.iterdir() if p.is_dir() and re.fullmatch(r"[0-9]{3}", p.name))


def check_iteration(folder, root, now, report):
    """Returns (node ids, summary line) for one iteration folder."""
    name = folder.relative_to(root).as_posix()
    data = {}
    for file, schema in (("tasks.json", "tasks.schema.json"), ("release-gates.json", "gates.schema.json")):
        try:
            record = read_json(folder / file)
            bad = schema_errors(validator(folder / schema), record, f"{name}/{file}", report)
        except (OSError, ValueError) as exc:
            report.problem(f"{name}/{file}", f"cannot read: {exc}")
            bad = True
        if bad:
            return set(), f"{name}: not checked further until its schema errors are fixed"
        data[file] = record
    tasks, gates = data["tasks.json"], data["release-gates.json"]
    if tasks["iteration"] != folder.name:
        report.problem(f"{name}/tasks.json", f"iteration is {tasks['iteration']!r} but the folder is {folder.name}")
    nodes = {row["node"] for row in gates["nodes"]}
    index = check_ledger(tasks["tasks"], nodes, root, f"{name}/tasks.json", report)
    rows = check_gates(gates["nodes"], index, root, now, f"{name}/release-gates.json", report)
    check_running(index, rows, now, f"{name}/tasks.json", report)
    released = sum(1 for row in gates["nodes"] if row["release"])
    approvals = sum(len(row["plan_approvals"]) for row in gates["nodes"])
    leases = [lease for row in gates["nodes"] for lease in row["leases"]]
    open_leases = sum(1 for lease in leases if not lease.get("ended_at"))
    return nodes, (f"{name}: {len(index)} tasks, {len(nodes)} machines ({released} released), "
                   f"{approvals} plan approvals, {len(leases)} leases ({open_leases} open)")


# ---- owner.md ------------------------------------------------------------------------------

def owner_nodes(root):
    """The node ids in the first column of owner.md's Machines table, or None if there is no owner.md."""
    path = Path(root) / "owner.md"
    if not path.is_file():
        return None
    ids, in_table, rows = set(), False, 0
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith("#"):
            in_table, rows = line.lstrip("#").strip().lower() == "machines", 0
        elif in_table and line.startswith("|"):
            rows += 1  # row 1 is the header, row 2 the separator
            cell = line.strip("|").split("|")[0].strip().strip("`").strip()
            if rows > 2 and cell and not cell.startswith("<"):
                ids.add(cell)
    return ids


def check_owner(root, nodes, report):
    """Warn when owner.md's machines and the gate rows differ, as they do until T0-01 renames the rows."""
    owners = owner_nodes(root)
    if owners is None:
        return
    for name in sorted(owners):
        if not NAME_RE.match(name):
            report.warn("owner.md", f"node id {name!r} must start with a lowercase letter and use only lowercase "
                                    "letters, digits and hyphens, at most 40 characters")
    if nodes and owners != nodes:
        report.warn("owner.md", f"the Machines table lists {', '.join(sorted(owners)) or 'no machines'}, but "
                                f"release-gates.json has {', '.join(sorted(nodes))}; make them match (T0-01)")


# ---- machine records -----------------------------------------------------------------------

def check_records(root, nodes, report):
    folder = Path(root) / "inventory" / "nodes"
    if not folder.is_dir():
        report.problem("inventory/nodes", "missing folder")
        return 0
    check = validator(Path(root) / "inventory" / "schema.json")
    count = 0
    for child in sorted(p for p in folder.iterdir() if p.is_dir()):
        if child.name not in nodes:
            report.problem(f"inventory/nodes/{child.name}", "no row for this node in the current release-gates.json")
        for path in sorted(child.rglob("*.json")):
            rel = path.relative_to(root).as_posix()
            try:
                record = read_json(path)
            except (OSError, ValueError) as exc:
                report.problem(rel, f"not valid JSON: {exc}")
                continue
            if schema_errors(check, record, rel, report) or not isinstance(record, dict):
                continue
            if record["node"] != child.name:
                report.problem(rel, f"node is {record['node']!r} but the folder is {child.name}")
            if record["kind"] == "models" and path.name != "models.json":
                report.problem(rel, "a models list is named models.json")
            count += 1
    return count


# ---- Markdown links ------------------------------------------------------------------------

FENCE_RE = re.compile(r"(?ms)^[ \t]*(`{3,}|~{3,})[^\n]*\n.*?^[ \t]*\1[ \t]*$")
INLINE_CODE_RE = re.compile(r"`[^`\n]*`")
LINK_RE = re.compile(r"\[[^\]\n]*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
HEADING_RE = re.compile(r"(?m)^#{1,6}[ \t]+(.+?)[ \t]*#*[ \t]*$")
ANCHOR_RE = re.compile(r"<a\s+(?:id|name)=\"([^\"]+)\"")
SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")


def strip_code(text):
    """Blank out fenced and inline code, keeping line numbers."""
    text = FENCE_RE.sub(lambda m: "\n" * m.group(0).count("\n"), text)
    return INLINE_CODE_RE.sub("", text)


def slug(heading):
    """The anchor GitHub gives a heading."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading).strip().lower()
    return re.sub(r"[^\w\- ]", "", text).replace(" ", "-")


def anchors(path, cache):
    if path not in cache:
        text = strip_code(path.read_text(encoding="utf-8"))
        found, seen = set(ANCHOR_RE.findall(text)), {}
        for heading in HEADING_RE.findall(text):
            base = slug(heading)
            n = seen.get(base, 0)
            found.add(base if n == 0 else f"{base}-{n}")
            seen[base] = n + 1
        cache[path] = found
    return cache[path]


def markdown_files(root):
    root = Path(root)
    found = []
    for path in sorted(root.rglob("*.md")):
        if not any(part in SKIP_DIRS for part in path.relative_to(root).parts[:-1]):
            found.append(path)
    return found


def check_links(root, report):
    root = Path(root).resolve()
    files, links, cache = markdown_files(root), 0, {}
    for source in files:
        rel = source.relative_to(root).as_posix()
        text = strip_code(source.read_text(encoding="utf-8"))
        for match in LINK_RE.finditer(text):
            url = match.group(1)
            line = text.count("\n", 0, match.start()) + 1
            if SCHEME_RE.match(url):
                continue
            links += 1
            target_part, _, fragment = url.partition("#")
            target = (source.parent / target_part).resolve() if target_part else source
            try:
                target.relative_to(root)
            except ValueError:
                report.problem(f"{rel}:{line}", f"link {url} leaves the repository")
                continue
            if not target.exists():
                report.problem(f"{rel}:{line}", f"broken link {url}")
            elif fragment and target.suffix == ".md" and fragment not in anchors(target, cache):
                report.problem(f"{rel}:{line}", f"link {url}: no heading #{fragment} in {target.name}")
    return len(files), links


# ---- main ----------------------------------------------------------------------------------

def run_checks(root=ROOT, now=None):
    root = Path(root).resolve()
    now = now or datetime.now(timezone.utc)
    report = Report()
    folders = iteration_folders(root)
    if not folders:
        report.problem("iterations", "no iteration folder such as iterations/000")
    nodes = set()
    for folder in folders:
        nodes, line = check_iteration(folder, root, now, report)  # the last folder is the current iteration
        report.lines.append(line)
    check_owner(root, nodes, report)
    records = check_records(root, nodes, report)
    files, links = check_links(root, report)
    report.lines.append(f"inventory: {records} machine records; Markdown: {files} files, {links} relative links")
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--hash", metavar="FILE", help="print the sha256 to record for an approved plan")
    parser.add_argument("--now", metavar="UTC", help="check as if it were this time, e.g. 2030-01-01T00:00:00Z")
    args = parser.parse_args(argv)
    if args.hash:
        print(plan_sha256(args.hash))
        return 0
    now = utc(args.now) if args.now else None
    report = run_checks(ROOT, now)
    for line in report.lines:
        print("  " + line)
    for warning in report.warnings:
        print("warning: " + warning)
    for problem in report.problems:
        print("problem: " + problem, file=sys.stderr)
    print(f"{VERSION}: {len(report.problems)} problems, {len(report.warnings)} warnings")
    return 1 if report.problems else 0


if __name__ == "__main__":
    sys.exit(main())
