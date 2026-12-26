# For agents: run after any change to private_scan.py: python -B -m unittest discover -s tests
"""private_scan.py finds private values, lets placeholders through, and passes on the template itself.

The private-looking values below are made up, and built from pieces so that this file itself stays clean.
"""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "validate"))
import private_scan as scan  # noqa: E402


def scratch():
    """A temporary folder in the system's temp folder, never in the clone."""
    return tempfile.TemporaryDirectory(prefix="ai-lab-test-")


def kinds(text, terms=()):
    return [kind for kind, _ in scan.scan_text(text, terms)]


class Finds(unittest.TestCase):
    def assertFinds(self, kind, samples):
        for text in samples:
            self.assertIn(kind, kinds(text), text)

    def assertClean(self, samples):
        for text in samples:
            self.assertEqual(kinds(text), [], text)

    def test_home_paths(self):
        name = "jdoe"
        self.assertFinds("home path", ["C:" + "\\Users\\" + name + "\\work", "D:/" + "Users/" + name,
                                       "/" + "home/" + name + "/.ssh", "/" + "Users/" + name + "/Library",
                                       "/c/" + "Users/" + name, "C:" + "\\\\Users\\\\" + name])
        self.assertClean(["C:\\Users\\<user>\\models", "/home/<user>/models", "%USERPROFILE%\\models",
                          "C:\\Users\\Public", "~/models", "$HOME/.config", "/Users/someone"])

    def test_ip_addresses(self):
        self.assertFinds("ip address", ["10." + "1.2.3", "192.168." + "1.20:8080", "100.101." + "2.3",
                                        "8.8." + "4.4", "fd12:3456" + ":789a::1", "fe80::" + "1ff:fe23:4567"])
        self.assertClean(["127.0.0.1:8080", "0.0.0.0", "192.0.2.10", "198.51.100.7", "203.0.113.5",
                          "2001:db8::1", "::1", "10.0.0.0/8", "172.16.0.0/12", "fd00::/8", "255.255.255.0",
                          "version 1.2.300.4", "1.2.3.4.5", "at 12:30:45", "a[::2]"])

    def test_mac_addresses(self):
        self.assertFinds("mac address", ["aa:bb:cc:" + "dd:ee:ff", "00-1A-2B-" + "3C-4D-5E"])
        self.assertClean(["00:00:00:00:00:00", "00:00:5e:00:53:01"])

    def test_email_addresses(self):
        self.assertFinds("e-mail address", ["jdoe" + "@" + "mail.example-isp.net", "a.b" + "@" + "corp.co.uk"])
        self.assertClean(["someone@example.com", "git@github.com:<owner>/<repo>.git", "x@lab.test",
                          "@decorator", "npm @scope/package"])

    def test_private_host_names(self):
        self.assertFinds("private host name", ["desk" + ".corp.internal", "nas" + ".local", "router" + ".lan",
                                               "box" + ".home.arpa"])
        self.assertClean(["gateway.example.lan", ".local/private-terms.txt", "kept in .local/",
                          "<gateway-host>.<overlay-domain>"])

    def test_tokens_and_keys(self):
        self.assertFinds("token", ["sk-" + "a" * 32, "ghp_" + "A" * 36, "hf_" + "b" * 34, "tskey-" + "auth-" + "c" * 20,
                                   "AKIA" + "ABCDEFGHIJKLMNOP", "api_key = " + "Z" * 30,
                                   "eyJ" + "a" * 12 + ".eyJ" + "b" * 12 + "." + "c" * 12])
        self.assertFinds("private key", ["-----BEGIN " + "OPENSSH PRIVATE KEY-----"])
        self.assertClean(["api_key = <your key>", "token: ${TOKEN}", "the key file stays in .local/keys/"])

    def test_marker_exempts_a_line(self):
        self.assertEqual(kinds("10." + "1.2.3 # " + scan.MARKER), [])

    def test_mask_hides_the_value(self):
        self.assertNotIn("cdefgh", scan.mask("abcdefgh"))


class Terms(unittest.TestCase):
    def test_user_terms_literal_and_regex(self):
        with scratch() as tmp:
            path = Path(tmp) / "private-terms.txt"
            path.write_text("# my private words\nproject-falcon\nre:acme[0-9]+\n\n", encoding="utf-8")
            terms = scan.load_terms(path)
            self.assertEqual(len(terms), 2)
            self.assertEqual(len(kinds("the Project-Falcon plan", terms)), 1)
            self.assertEqual(len(kinds("ACME42 invoice", terms)), 1)
            self.assertEqual(kinds("project-falcons", terms), [])

    def test_bad_regex_stops(self):
        with scratch() as tmp:
            path = Path(tmp) / "private-terms.txt"
            path.write_text("re:([\n", encoding="utf-8")
            with self.assertRaises(SystemExit):
                scan.load_terms(path)

    def test_file_names_are_scanned(self):
        with scratch() as tmp:
            terms_file = Path(tmp) / "terms.txt"
            terms_file.write_text("project-falcon\n", encoding="utf-8")
            folder = Path(tmp) / "tree"
            folder.mkdir()
            (folder / "project-falcon-notes.md").write_text("nothing here\n", encoding="utf-8")
            findings = scan.scan_files([folder], scan.load_terms(terms_file), root=folder)
            self.assertEqual([(f[0], f[1]) for f in findings], [("project-falcon-notes.md", 0)])


class Diff(unittest.TestCase):
    def test_only_added_lines_and_names_count(self):
        diff = ("diff --git a/x.md b/x.md\n--- a/x.md\n+++ b/x.md\n@@ -1,0 +2,2 @@\n+a clean line\n"
                "+at " + "10.1." + "2.3\n-removed " + "10.9." + "9.9\n"
                "diff --git a/gone.md b/gone.md\n--- a/gone.md\n+++ /dev/null\n@@ -1 +0,0 @@\n-old\n")
        findings = scan.scan_diff(diff)
        self.assertEqual([(f[0], f[1], f[2]) for f in findings], [("x.md", 3, "ip address")])


class Template(unittest.TestCase):
    def test_template_tree_is_clean(self):
        findings = scan.scan_files([ROOT], terms=())
        self.assertEqual(findings, [], "\n".join(f"{p}:{n}: {k}" for p, n, k, _ in findings))


if __name__ == "__main__":
    unittest.main()
