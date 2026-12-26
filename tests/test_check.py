# For agents: run after any change to check.py or a schema: python -B -m unittest discover -s tests
"""check.py: the clone passes, and the ledger and gate rules reject what they must.

Every fixture is built here, in a temporary folder outside the clone, with its own made-up node ids,
so the tests keep passing after the coordinator renames the machines in the shipped files.
"""
import copy
import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "validate"))
import check  # noqa: E402

NOW = datetime(2030, 1, 1, 12, 0, tzinfo=timezone.utc)
A, B = "alpha", "beta"  # made-up node ids, used only inside these tests
ENGINE_A, ENGINE_B = f"T0-05-{A}", f"T0-05-{B}"
PLAN = f"iterations/000/plans/{ENGINE_A}.md"
WORK = f"inventory/nodes/{A}/20300101T0900Z-protected-work.md"
IN_USE = (ROOT / "owner.md").exists()  # once owner.md is in, the copy is in use and may hold releases


def scratch():
    """A temporary folder in the system's temp folder, never in the clone."""
    return tempfile.TemporaryDirectory(prefix="ai-lab-test-")


def task(tid, owner, node, depends_on=(), gate="none", status="proposed"):
    return {"id": tid, "title": tid, "owner": owner, "node": node, "depends_on": list(depends_on),
            "status": status, "gate": gate, "acceptance": "made up for a test", "evidence": [], "blockers": []}


def ledger(nodes=(A, B)):
    """A small ledger shaped like the shipped one: set-up, inventory, roles, an engine per machine, a package."""
    tasks = [task("T0-01", "coordinator", None, status="assigned")]
    tasks += [task(f"T0-02-{n}", n, n, ["T0-01"]) for n in nodes]
    tasks.append(task("T0-04", "coordinator", None, [f"T0-02-{n}" for n in nodes], gate="owner"))
    tasks += [task(f"T0-05-{n}", n, n, ["T0-04"], gate="lease") for n in nodes]
    tasks.append(task("T0-06", "coordinator", None, ["T0-04"], gate="lease"))
    tasks.append(task("T0-10", "owner", None, [f"T0-05-{n}" for n in nodes] + ["T0-06"], gate="owner"))
    return {"schema_version": 1, "iteration": "000", "tasks": tasks}


def empty_row(node):
    return {"node": node, "release": None, "protected_work": None, "plan_approvals": [], "leases": []}


def write(root, name, text):
    path = Path(root) / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


class ThisClone(unittest.TestCase):
    def test_this_clone_passes(self):
        self.assertEqual(check.run_checks(ROOT).problems, [])

    @unittest.skipIf(IN_USE, "owner.md exists: this copy is in use")
    def test_shipped_template_has_no_warnings_and_every_machine_held(self):
        self.assertEqual(check.run_checks(ROOT).warnings, [])
        for row in check.read_json(ROOT / "iterations/000/release-gates.json")["nodes"]:
            self.assertEqual(row, empty_row(row["node"]))

    def test_shipped_ledger_matches_its_schema(self):
        schema = check.validator(ROOT / "iterations/000/tasks.schema.json")
        self.assertTrue(schema.is_valid(ledger()))
        self.assertTrue(schema.is_valid(check.read_json(ROOT / "iterations/000/tasks.json")))


class Ledger(unittest.TestCase):
    def setUp(self):
        self.schema = check.validator(ROOT / "iterations/000/tasks.schema.json")
        self.data = ledger()
        self.nodes = {A, B}

    def problems(self, tasks):
        report = check.Report()
        with scratch() as tmp:
            check.check_ledger(tasks, self.nodes, tmp, "tasks", report)
        return report.problems

    def find(self, tasks, tid):
        return next(t for t in tasks if t["id"] == tid)

    def test_fixture_is_clean(self):
        self.assertEqual(self.problems(self.data["tasks"]), [])

    def test_task_without_owner_is_rejected(self):
        data = copy.deepcopy(self.data)
        del data["tasks"][0]["owner"]
        self.assertFalse(self.schema.is_valid(data))
        data["tasks"][0]["owner"] = ""
        self.assertFalse(self.schema.is_valid(data))

    def test_owner_must_be_a_role_or_a_machine(self):
        tasks = copy.deepcopy(self.data["tasks"])
        tasks[0]["owner"] = "somebody"
        self.assertTrue(any("owner 'somebody'" in p for p in self.problems(tasks)))

    def test_dependencies_must_exist_and_not_loop(self):
        tasks = copy.deepcopy(self.data["tasks"])
        tasks[0]["depends_on"] = ["T0-10"]
        self.assertTrue(any("dependency cycle" in p for p in self.problems(tasks)))
        tasks[0]["depends_on"] = ["T0-99"]
        self.assertTrue(any("unknown task T0-99" in p for p in self.problems(tasks)))

    def test_accepted_needs_evidence_that_exists(self):
        data = copy.deepcopy(self.data)
        data["tasks"][0]["status"] = "accepted"
        self.assertFalse(self.schema.is_valid(data))
        data["tasks"][0]["evidence"] = [f"inventory/nodes/{A}/missing.md"]
        self.assertTrue(self.schema.is_valid(data))
        self.assertTrue(any("is not a file" in p for p in self.problems(data["tasks"])))

    def test_package_is_split_before_assignment(self):
        tasks = copy.deepcopy(self.data["tasks"])
        self.find(tasks, "T0-06")["status"] = "assigned"
        self.assertTrue(any("split it" in p for p in self.problems(tasks)))

    def test_lease_task_belongs_to_its_machine(self):
        tasks = copy.deepcopy(self.data["tasks"])
        self.find(tasks, ENGINE_A)["owner"] = "coordinator"
        self.assertTrue(any("own machine's agent" in p for p in self.problems(tasks)))

    def test_unknown_node_is_rejected(self):
        tasks = copy.deepcopy(self.data["tasks"])
        self.find(tasks, f"T0-02-{B}")["node"] = "gamma"
        self.assertTrue(any("node 'gamma' has no row" in p for p in self.problems(tasks)))

    def test_duplicate_json_keys_are_rejected(self):
        with scratch() as tmp:
            path = write(tmp, "dup.json", '{"a": 1, "a": 2}')
            with self.assertRaises(ValueError):
                check.read_json(path)


class Gates(unittest.TestCase):
    def setUp(self):
        self.tmp = scratch()
        self.root = Path(self.tmp.name)
        write(self.root, PLAN, f"# Plan for {ENGINE_A}\n")
        write(self.root, WORK, "No protected work is running.\n")
        self.index = {t["id"]: t for t in ledger()["tasks"]}
        self.row = empty_row(A)
        self.rows = [self.row, empty_row(B)]
        self.schema = check.validator(ROOT / "iterations/000/gates.schema.json")

    def tearDown(self):
        self.tmp.cleanup()

    def release(self, state="none", until=None, next_window=None):
        self.row["release"] = {"at": "2030-01-01T08:00:00Z", "quote": f"Release {A} for its engine trial.",
                               "source": "owner, in the coordinator session"}
        if until:
            self.row["release"]["until"] = until
        self.row["protected_work"] = {"at": "2030-01-01T09:00:00Z", "state": state, "checked_by": A,
                                      "evidence": WORK}
        if next_window:
            self.row["protected_work"]["next_window"] = next_window

    def approve(self, at="2030-01-01T10:00:00Z"):
        self.row["plan_approvals"].append({
            "plan": PLAN, "sha256": check.plan_sha256(self.root / PLAN), "tasks": [ENGINE_A],
            "approval": {"at": at, "quote": "Approved as written.", "source": "owner, in the coordinator session"}})

    def lease(self, granted="2030-01-01T11:00:00Z", expires="2030-01-01T13:00:00Z", **end):
        self.row["leases"].append({"task": ENGINE_A, "holder": A, "granted_at": granted,
                                   "expires_at": expires, "granted_by": "coordinator", **end})

    def start_task(self):
        for dep in self.index[ENGINE_A]["depends_on"]:
            self.index[dep]["status"] = "accepted"
        self.index[ENGINE_A]["status"] = "running"

    def ready_to_run(self, **release):
        self.release(**release)
        self.approve()
        self.lease()
        self.start_task()

    def report(self):
        report = check.Report()
        gates = check.check_gates(self.rows, self.index, self.root, NOW, "gates", report)
        check.check_running(self.index, gates, NOW, "tasks", report)
        return report

    def has(self, text):
        return any(text in p for p in self.report().problems)

    def warns(self, text):
        return any(text in w for w in self.report().warnings)

    def valid(self):
        return self.schema.is_valid({"schema_version": 1, "nodes": self.rows})

    def test_release_approval_lease_and_run_pass(self):
        self.ready_to_run()
        report = self.report()
        self.assertEqual((report.problems, report.warnings), ([], []))
        self.assertTrue(self.valid())

    def test_unapproved_lease_is_rejected(self):
        self.release()
        self.lease()
        self.assertTrue(self.has("unapproved lease"))
        self.assertFalse(self.valid())

    def test_lease_before_its_approval_is_rejected(self):
        self.release()
        self.approve(at="2030-01-01T11:30:00Z")
        self.lease()
        self.assertTrue(self.has("unapproved lease"))

    def test_overlapping_leases_are_rejected(self):
        self.release()
        self.approve()
        self.lease()
        self.lease(granted="2030-01-01T11:30:00Z", expires="2030-01-01T11:45:00Z")
        self.assertTrue(self.has("overlapping leases"))

    def test_expired_lease_without_an_end_still_holds_the_machine(self):
        self.release()
        self.approve()
        self.lease(granted="2030-01-01T10:30:00Z", expires="2030-01-01T10:45:00Z")
        self.lease()
        report = self.report()
        self.assertTrue(any("overlapping leases" in p for p in report.problems))
        self.assertTrue(any("expired" in w for w in report.warnings))
        self.row["leases"][0].update(ended_at="2030-01-01T10:44:00Z", end_evidence=WORK)
        self.assertEqual(self.report().problems, [])

    def test_open_or_dropped_dependencies(self):
        self.ready_to_run()
        self.index["T0-04"]["status"] = "review"
        self.assertTrue(self.has("running while T0-04 is review"))
        self.index["T0-04"]["status"] = "dropped"
        self.assertEqual(self.report().problems, [])

    def test_held_machine_cannot_run_work(self):
        self.start_task()
        self.assertTrue(self.has("which is held"))
        self.assertTrue(self.has("without a live lease"))

    def test_running_protected_work_blocks_a_lease(self):
        self.release(state="running")
        self.approve()
        self.lease()
        self.assertTrue(self.has("protected-work check"))

    def test_lease_past_the_release_end_warns_and_work_after_it_fails(self):
        self.ready_to_run(until="2030-01-01T12:30:00Z")
        report = self.report()
        self.assertEqual(report.problems, [])
        self.assertTrue(any("after the release ends" in w for w in report.warnings))
        self.assertTrue(self.valid())
        self.row["release"]["until"] = "2030-01-01T11:30:00Z"
        self.assertTrue(self.has("after its release ended"))

    def test_lease_granted_after_the_release_ended_fails(self):
        self.ready_to_run(until="2030-01-01T10:30:00Z")
        self.assertTrue(self.has("granted after the release ended"))
        self.row["release"]["until"] = "2030-01-01T07:00:00Z"
        self.assertTrue(self.has("before it was given"))

    def test_protected_window_warns_and_blocks_work_once_open(self):
        self.ready_to_run(next_window="2030-01-01T12:30:00Z")
        report = self.report()
        self.assertEqual(report.problems, [])
        self.assertTrue(any("protected window opens" in w for w in report.warnings))
        self.assertTrue(self.valid())
        self.row["protected_work"]["next_window"] = "2030-01-01T11:30:00Z"
        self.assertTrue(self.has("protected window opened"))

    def test_lease_that_ended_in_time_does_not_warn(self):
        self.release(until="2030-01-01T12:30:00Z", next_window="2030-01-01T12:45:00Z")
        self.approve()
        self.lease(ended_at="2030-01-01T11:40:00Z", end_evidence=WORK)
        report = self.report()
        self.assertEqual((report.problems, report.warnings), ([], []))

    def test_edited_plan_needs_a_new_approval(self):
        self.release()
        self.approve()
        write(self.root, PLAN, f"# Plan for {ENGINE_A}, edited\n")
        self.assertTrue(self.has("changed after approval"))

    def test_plan_hash_ignores_line_endings(self):
        crlf, lf = self.root / "crlf.md", self.root / "lf.md"
        crlf.write_bytes(b"a\r\nb\r\n")
        lf.write_bytes(b"a\nb\n")
        self.assertEqual(check.plan_sha256(crlf), check.plan_sha256(lf))

    def test_approval_cannot_cover_another_machine(self):
        self.release()
        self.approve()
        self.row["plan_approvals"][0]["tasks"] = [ENGINE_B]
        self.assertTrue(self.has(f"not a task on {A}"))

    def test_one_row_per_machine(self):
        self.rows.append(empty_row(A))
        self.assertTrue(self.has("more than one row"))


class Owner(unittest.TestCase):
    def owner_md(self, rows):
        table = "\n".join(f"| {r} | desktop | Linux | a CPU | none | 16 | always | nothing |" for r in rows)
        return ("*For agents: read at the start of every session.*\n\n# Owner brief\n\n## Machines\n"
                "| Node id | What it is | OS | CPU | GPU | RAM | When it is on | Protected work |\n"
                "|---|---|---|---|---|---|---|---|\n" + table + "\n\n## Goals\n- | not-a-node | in a list |\n")

    def warnings(self, rows, nodes):
        with scratch() as tmp:
            write(tmp, "owner.md", self.owner_md(rows))
            report = check.Report()
            check.check_owner(tmp, nodes, report)
            return report.warnings

    def test_matching_machines_pass(self):
        self.assertEqual(self.warnings([A, f"`{B}`"], {A, B}), [])

    def test_a_typo_or_a_missing_machine_warns(self):
        self.assertTrue(any("make them match" in w for w in self.warnings([A, "betta"], {A, B})))
        self.assertTrue(any("make them match" in w for w in self.warnings([A], {A, B})))

    def test_bad_id_and_unfilled_rows(self):
        self.assertTrue(any("must start with a lowercase letter" in w for w in self.warnings(["1tower"], {"x"})))
        self.assertEqual(self.warnings(["<node-id>"], set()), [])

    def test_no_owner_md_is_fine(self):
        with scratch() as tmp:
            report = check.Report()
            check.check_owner(tmp, {A}, report)
            self.assertEqual(report.warnings, [])


class Records(unittest.TestCase):
    def setUp(self):
        self.schema = check.validator(ROOT / "inventory/schema.json")

    def models(self):
        return {"schema_version": 1, "kind": "models", "node": A, "updated_at": "2030-01-01T00:00:00Z",
                "models": [{"id": "example-7b-instruct", "source": "https://huggingface.co/<maker>/<model>",
                            "revision": None, "file": "example-7b-instruct-q4.gguf", "sha256": None,
                            "quantization": "4-bit", "licence": "Apache-2.0",
                            "licence_url": "https://www.apache.org/licenses/LICENSE-2.0",
                            "licence_allows": "personal-and-commercial", "use_policy": None, "served": False}]}

    def test_models_list_needs_a_licence(self):
        record = self.models()
        self.assertTrue(self.schema.is_valid(record))
        del record["models"][0]["licence"]
        self.assertFalse(self.schema.is_valid(record))

    def test_record_must_sit_in_its_machines_folder(self):
        with scratch() as tmp:
            root = Path(tmp)
            write(root, "inventory/schema.json", (ROOT / "inventory/schema.json").read_text(encoding="utf-8"))
            write(root, f"inventory/nodes/{B}/models.json", json.dumps(self.models()))
            (root / "inventory/nodes/gamma").mkdir()
            report = check.Report()
            check.check_records(root, {A, B}, report)
            self.assertTrue(any(f"but the folder is {B}" in p for p in report.problems))
            self.assertTrue(any("gamma" in p for p in report.problems))


class Links(unittest.TestCase):
    def test_broken_links_and_anchors_are_found(self):
        with scratch() as tmp:
            root = Path(tmp)
            write(root, "a.md", "# Title\n\n## Second part\n\n[ok](b.md) [ok](#second-part) [web](https://example.com)\n"
                                "[bad](missing.md) [bad](b.md#nope)\n\n```\n[ignored](nothing.md)\n```\n")
            write(root, "b.md", "# B\n")
            report = check.Report()
            files, links = check.check_links(root, report)
            self.assertEqual((files, links), (2, 4))
            self.assertEqual(len(report.problems), 2, report.problems)


if __name__ == "__main__":
    unittest.main()
