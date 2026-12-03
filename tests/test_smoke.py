"""Smoke tests for the skill scripts: each one starts, and the main commands work on a throwaway repo.

Run from the repo root:  python3 -m unittest discover -s tests -v
Standard library only, Python 3.9+. Nothing is written outside a temporary folder.
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable
SKILLS = sorted(p.parent for p in ROOT.glob("*/SKILL.md") if p.parent.name != "_template")


def run(args, cwd=None, check=True):
    result = subprocess.run([str(a) for a in args], cwd=cwd, capture_output=True, text=True)
    if check and result.returncode != 0:
        raise AssertionError(f"{' '.join(map(str, args))} exited {result.returncode}\n{result.stdout}\n{result.stderr}")
    return result


def script(skill, name):
    return ROOT / skill / "scripts" / name


class TempRepo(unittest.TestCase):
    """A git repo with one empty commit on main and one changed Swift file."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="skills-smoke-"))
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        run(["git", "init", "-q", "-b", "main"], cwd=self.repo)
        run(["git", "-c", "user.name=smoke", "-c", "user.email=smoke@example.com",
             "commit", "-q", "--allow-empty", "-m", "init"], cwd=self.repo)
        feature = self.repo / "App" / "Features" / "Orders"
        feature.mkdir(parents=True)
        (feature / "OrdersViewModel.swift").write_text(
            "import SwiftUI\nfinal class OrdersViewModel {\n"
            "  func load() { Task { await fetch() } }\n  func fetch() async {}\n}\n")
        (self.repo / ".swiftlint.yml").write_text("")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


class SkillFolders(unittest.TestCase):
    def test_frontmatter(self):
        self.assertEqual(len(SKILLS), 14)
        for skill in SKILLS:
            text = (skill / "SKILL.md").read_text(encoding="utf-8")
            front = text.split("---")[1]
            name = re.search(r"^name:\s*(\S+)", front, re.M)
            desc = re.search(r"^description:\s*(.+)$", front, re.M)
            self.assertTrue(name and desc, skill.name)
            self.assertEqual(name.group(1), skill.name)
            self.assertLessEqual(len(desc.group(1)), 1024, skill.name)

    def test_shell_scripts_parse(self):
        for sh in [ROOT / "install.sh", ROOT / "vendor.sh", *ROOT.glob("*/scripts/*.sh")]:
            run(["bash", "-n", sh])

    def test_python_scripts_start(self):
        for py in ROOT.glob("*/scripts/*.py"):
            run([PY, py, "--help"])

    def test_install_lists_every_skill(self):
        listed = {line.split()[0] for line in run([ROOT / "install.sh", "--list"]).stdout.splitlines() if line.strip()}
        self.assertEqual(listed, {s.name for s in SKILLS})


class TimeGuard(unittest.TestCase):
    def test_selftest(self):
        self.assertIn("selftest passed", run([PY, script("ios-time-guard", "timeguard.py"), "selftest"]).stdout)


class ReviewLoop(TempRepo):
    def test_complexity_sizes_the_change(self):
        out = json.loads(run([PY, script("ios-review-loop", "complexity.py"), "--base", "main", "--json"], cwd=self.repo).stdout)
        self.assertIn(out["tier"], {"S", "M", "L", "XL"})
        self.assertIn("Features/Orders", out["areas"])
        self.assertIn("concurrency", out["risks"])

    @unittest.skipUnless(shutil.which("swiftlint"), "swiftlint not installed (the gate only plans lint when it is)")
    def test_gate_detects_swiftlint(self):
        out = run([PY, script("ios-review-loop", "gate.py"), "detect"], cwd=self.repo).stdout
        self.assertRegex(out, r"(?m)^lint\s+swiftlint")

    def test_findings_loop_decisions(self):
        findings = script("ios-review-loop", "findings.py")
        run([PY, findings, "init", "--dir", "rv", "--max-loops", "3"], cwd=self.repo)
        report = self.repo / "r1.json"
        report.write_text(json.dumps({"area": "Features/Orders", "findings": [{
            "severity": "major", "category": "correctness", "file": "OrdersViewModel.swift", "line": 3,
            "title": "Unstructured task", "why": "leaks", "fix": "store it", "confidence": "high"}]}))
        run([PY, findings, "ingest", "--dir", "rv", "--loop", "1", report], cwd=self.repo)
        self.assertIn("DECISION: continue", run([PY, findings, "next", "--dir", "rv"], cwd=self.repo).stdout)
        finding_id = run([PY, findings, "status", "--dir", "rv"], cwd=self.repo).stdout.split()[0]
        run([PY, findings, "resolve", "--dir", "rv", finding_id, "--status", "fixed"], cwd=self.repo)
        self.assertIn("DECISION: stop-clean", run([PY, findings, "next", "--dir", "rv"], cwd=self.repo).stdout)


class Orchestrator(TempRepo):
    def test_setup_new_and_check(self):
        orchestrate = script("ios-orchestrator", "orchestrate.py")
        run([PY, orchestrate, "setup"], cwd=self.repo)
        agents = {p.name for p in (self.repo / ".claude" / "agents").glob("*.md")}
        self.assertEqual(agents, {"ios-implementer.md", "test-writer.md", "ios-reviewer.md", "ui-verifier.md"})
        run([PY, orchestrate, "new", "demo"], cwd=self.repo)
        runs = list((self.repo / ".agents" / "runs").glob("*-demo"))
        self.assertEqual(len(runs), 1)
        for name in ("feature.md", "context.md", "plan.json", "plan.md"):
            self.assertTrue((runs[0] / name).exists(), name)
        run([PY, orchestrate, "check", runs[0].name], cwd=self.repo)


class Architecture(unittest.TestCase):
    def test_scaffold_then_audit_is_clean(self):
        with tempfile.TemporaryDirectory(prefix="skills-smoke-") as tmp:
            src, tests = Path(tmp) / "MyApp", Path(tmp) / "MyAppTests"
            run([PY, script("ios-architecture", "scaffold.py"), "project", src, "--module", "MyApp",
                 "--feature", "Home", "--entity", "Note", "--tests", tests])
            out = run([PY, script("ios-architecture", "audit.py"), src]).stdout
            self.assertIn("0 errors", out)


class HeadlessCLI(unittest.TestCase):
    CORE = ROOT / "ios-headless-cli" / "templates" / "AppCore" / "Sources"

    def test_template_passes_check(self):
        out = run([PY, script("ios-headless-cli", "headless.py"), "check", self.CORE / "AppCore",
                   "--introspection", self.CORE / "AppCoreIntrospection"]).stdout
        self.assertIn("0 error(s)", out)

    def test_node_generation(self):
        with tempfile.TemporaryDirectory(prefix="skills-smoke-") as tmp:
            vm = self.CORE / "AppCore" / "Features" / "Settings" / "SettingsViewModel.swift"
            run([PY, script("ios-headless-cli", "headless.py"), "node", vm, "--out", tmp])
            self.assertTrue((Path(tmp) / "SettingsViewModel+Introspection.swift").exists())


if __name__ == "__main__":
    unittest.main()
