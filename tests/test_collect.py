# For agents: run after any change to collect.py: python -B -m unittest discover -s tests
"""collect.py redacts identifying values, writes a valid record without overwriting, and uses no network.

Every probe is mocked: no test runs a command, reads this machine's files or disks, or writes into the clone.
The identifying values below are made up, and built from pieces so that this file itself stays clean.
"""
import contextlib
import json
import socket
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "inventory"))
sys.path.insert(0, str(ROOT / "scripts" / "validate"))
import check  # noqa: E402
import collect  # noqa: E402

NOW = datetime(2030, 1, 1, 12, 0, tzinfo=timezone.utc)
NODE = "alpha"
USER, HOST = "jdoe", "jdoe-desk"
HOME = "C:" + "\\Users\\" + USER
LINUX_HOME = "/" + "home/" + USER
FILES = {  # what the fake Linux machine's files hold
    "/etc/os-release": 'NAME="Example"\nPRETTY_NAME="Example Linux 1.0"\n',
    "/proc/cpuinfo": "processor : 0\nmodel name : Example CPU 8-Core\n",
    "/proc/meminfo": "MemTotal:       16384000 kB\n",
}
GPUS = [{"vendor": "NVIDIA", "model": "Example GPU 16GB", "memory_mib": 16384, "driver": "1.2." + "3",
         "source": "nvidia-smi --query-gpu"}]
DISKS = [{"mount": "/", "filesystem": "ext4", "total_bytes": 10 ** 12, "free_bytes": 4 * 10 ** 11},
         {"mount": LINUX_HOME + "/models", "filesystem": "ext4", "total_bytes": 10 ** 12, "free_bytes": 10 ** 11}]
FOUND = [{"name": "example-engine", "path": LINUX_HOME + "/.local/bin/example-engine"}]


def scratch():
    """A temporary folder in the system's temp folder, never in the clone."""
    return tempfile.TemporaryDirectory(prefix="ai-lab-test-")


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from strings(item)


def refuse(what):
    def fail(*args, **kwargs):
        raise AssertionError(f"the collector tried to {what} during a test")
    return fail


@contextlib.contextmanager
def fake_machine():
    """A made-up Linux machine: every probe answers from the data above."""
    with contextlib.ExitStack() as stack:
        patch = lambda target, name, **kw: stack.enter_context(mock.patch.object(target, name, **kw))  # noqa: E731
        patch(socket, "socket", side_effect=refuse("use the network"))
        patch(socket, "create_connection", side_effect=refuse("use the network"))
        patch(collect, "run", side_effect=refuse("run a command"))
        patch(collect.platform, "system", return_value="Linux")
        patch(collect.platform, "release", return_value="6.8.0-example")
        patch(collect.platform, "machine", return_value="x86_64")
        patch(collect.os, "cpu_count", return_value=8)
        patch(collect, "read_text", side_effect=lambda path, limit=0: FILES.get(str(path).replace("\\", "/")))
        patch(collect, "gpu_list", return_value=[dict(g) for g in GPUS])
        patch(collect, "disk_list", return_value=[dict(d) for d in DISKS])
        patch(collect, "found_on_path", return_value=[dict(f) for f in FOUND])
        patch(collect.sys, "executable", new=LINUX_HOME + "/miniconda3/bin/python")
        patch(collect, "_current_users", return_value={USER})
        patch(collect, "_current_hosts", return_value={HOST})
        yield


def fake_record():
    with fake_machine():
        return collect.redact(collect.collect(NODE, "abc1234", NOW), collect.Redactor({USER}, {HOST}, {LINUX_HOME}))


class Redaction(unittest.TestCase):
    def setUp(self):
        self.r = collect.Redactor(users={USER}, hosts={HOST}, homes={HOME})

    def test_user_host_and_home(self):
        out = self.r.text(HOME + "\\models on " + HOST + ", run by " + USER)
        self.assertNotIn(USER, out.lower())
        for placeholder in ("<home>", "<host>", "<user>"):
            self.assertIn(placeholder, out)

    def test_other_and_shortened_home_paths(self):
        for raw in ("/" + "home/" + "alex/.cache", "/" + "Users/" + "alex/Library", "D:/" + "Users/" + "alex/x",
                    "C:" + "\\Users\\" + "ale\u2026", "/" + "media/" + "alex/usb"):
            out = self.r.text(raw)
            self.assertNotIn("alex", out, raw)
            self.assertNotIn("ale\u2026", out, raw)

    def test_serials_uuids_macs_and_ips(self):
        secrets = ["ABC123XYZ", "GPU-" + "12345678-1234-1234-1234-1234567890ab", "aa:bb:cc:" + "dd:ee:ff",
                   "192.168." + "1.20", "fd12:3456" + ":789a::1"]
        out = self.r.text("serial: {} uuid {} mac {} ip {} v6 {}".format(*secrets))
        for secret in secrets:
            self.assertNotIn(secret, out)
        self.assertEqual(self.r.count, 5)

    def test_versions_and_our_own_fields_are_kept(self):
        r = collect.Redactor(users=set(), hosts={"ubuntu", "desk"}, homes=set())
        record = {"node": "desk", "os": {"release": "Ubuntu 24.04 LTS", "version": "kernel 6.8.0"},
                  "gpus": [{"driver": "1.2." + "3.4"}]}
        self.assertEqual(r.record(record), record)


class Record(unittest.TestCase):
    def test_record_is_valid_redacted_and_offline(self):
        record = fake_record()
        errors = [e.message for e in check.validator(ROOT / "inventory/schema.json").iter_errors(record)]
        self.assertEqual(errors, [])
        self.assertEqual(collect.leftovers(record, {USER, HOST}), [])
        for text in strings(record):
            self.assertNotIn(USER, text.lower())
        self.assertEqual(record["os"]["release"], "Example Linux 1.0")
        self.assertEqual(record["cpu"]["model"], "Example CPU 8-Core")
        self.assertGreater(record["redactions"], 0)

    def test_written_once_as_json_and_markdown(self):
        record = fake_record()
        with scratch() as tmp:
            json_path, md_path = collect.write_record(record, tmp)
            self.assertEqual(json.loads(json_path.read_text(encoding="utf-8"))["node"], NODE)
            self.assertTrue(md_path.read_text(encoding="utf-8").startswith("*For agents"))
            with self.assertRaises(FileExistsError):
                collect.write_record(record, tmp)

    def test_command_line(self):
        with scratch() as tmp, fake_machine():
            with mock.patch("sys.stdout"):
                self.assertEqual(collect.main(["--node", NODE, "--out", tmp, "--baseline", "abc1234"]), 0)
            self.assertEqual(len(list(Path(tmp).iterdir())), 2)
            with self.assertRaises(SystemExit), mock.patch("sys.stderr"):
                collect.main(["--node", "Not_A_Node", "--out", tmp])


class Probes(unittest.TestCase):
    def test_linux_parsing(self):
        with mock.patch.object(collect, "read_text", side_effect=lambda p, limit=0: FILES.get(str(p).replace("\\", "/"))):
            self.assertEqual(collect.os_facts("Linux")["release"], "Example Linux 1.0")
            self.assertEqual(collect.cpu_model("Linux"), "Example CPU 8-Core")
            self.assertEqual(collect.memory_bytes("Linux"), 16384000 * 1024)

    def test_windows_11_is_named_by_its_build(self):
        for release, version, expected in (("10", "10.0.22631", "Windows 11"), ("10", "10.0.19045", "Windows 10"),
                                           ("11", "10.0.26100", "Windows 11")):
            with mock.patch.object(collect.platform, "release", return_value=release), \
                    mock.patch.object(collect.platform, "version", return_value=version):
                self.assertEqual(collect.os_facts("Windows")["release"], expected, version)

    def test_nvidia_smi_parsing(self):
        with mock.patch.object(collect.shutil, "which", return_value="nvidia-smi"), \
                mock.patch.object(collect, "run", return_value="Example GPU 16GB, 16384, 1.2." + "3\n"):
            gpus = collect.nvidia_gpus()
        self.assertEqual([(g["model"], g["memory_mib"]) for g in gpus], [("Example GPU 16GB", 16384)])

    def test_macos_disks_skip_network_shares(self):
        mount = ("/dev/disk3s1 on / (apfs, local, journaled)\n"
                 "/dev/disk4s1 on /Volumes/Models SSD (apfs, local, nodev, nosuid, journaled)\n"
                 "//someone@nas/share on /Volumes/share (smbfs, nodev, nosuid, mounted by someone)\n")
        usage = mock.Mock(total=100, free=60)
        with mock.patch.object(collect, "run", return_value=mount), \
                mock.patch.object(collect.shutil, "disk_usage", return_value=usage):
            disks = collect.disk_list("Darwin")
        self.assertEqual([(d["mount"], d["filesystem"]) for d in disks], [("/", None), ("/Volumes/Models SSD", "apfs")])

    def test_linux_gpu_names_from_sysfs(self):
        with scratch() as tmp:
            drm = Path(tmp)
            for card, files in (("card0", {"vendor": "0x1002\n", "device": "0x1111\n", "product_name": "Example GPU\n",
                                           "mem_info_vram_total": str(16 << 30)}),
                                ("card1", {"vendor": "0x1002\n", "device": "0x2222\n"})):
                (drm / card / "device").mkdir(parents=True)
                for name, text in files.items():
                    (drm / card / "device" / name).write_text(text, encoding="utf-8")
            (drm / "card0-HDMI-A-1").mkdir()
            real = Path
            with mock.patch.object(collect, "Path", side_effect=lambda p: drm if p == "/sys/class/drm" else real(p)):
                gpus = collect.linux_gpus(skip_nvidia=False)
        self.assertEqual([(g["vendor"], g["model"], g["memory_mib"]) for g in gpus],
                         [("AMD", "Example GPU", 16384),
                          ("AMD", "PCI device 0x2222; look the name up with lspci -nn", None)])


if __name__ == "__main__":
    unittest.main()
