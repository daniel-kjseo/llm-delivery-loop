#!/usr/bin/env python3
"""LDL v1.0 conformance scenarios (stdlib only).

Every scenario drives the real command line tools against a temporary
workspace. A tool may answer PASS or FAIL, but never with a traceback.
Run: python3 tests/test_v100.py
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools")
PROJECT = os.path.join("projects", "2026-01-01_wc")
V070 = "v0.7.0"

INTENT = """# Intent v1: Word counter

- Purpose: Count the words in a text file without opening an editor.
- Deliverable: A command line tool named wc-lite.
- Users: The owner, at a terminal, on plain text files.
- How it is run: python3 product/wc_lite.py FILE and a wrong path prints one error line.
- Acceptance mode: human
- Limits: 2 hours and no paid services.

## Acceptance scenes

### S-01 Count a normal file
- Situation: A file with 12 words exists.
- Action: Run the tool on the file.
- Expected: It prints 12.
- Check: both
- Source: IV-01

### S-02 Missing file
- Situation: The path does not exist.
- Action: Run the tool on the path.
- Expected: It prints one error line and exits with code 2.
- Check: hands-on
- Source: IV-02

### S-03 Empty file
- Situation: An empty file exists.
- Action: Run the tool on the file.
- Expected: It prints 0.
- Check: verifier-record
- Source: IV-03, FB-1-02

### S-04 Large file
- Situation: A file of 50000 words exists.
- Action: Run the tool on the file.
- Expected: It prints 50000 within 2 seconds on the wall clock.
- Check: both
- Source: [assumed]

## Failure scenes
1. The count is off by one when the file has no final newline.
2. A missing file produces a stack trace.
3. The tool changes the input file.

## Invisible conditions

### N-01 Input untouched
- Condition: The input file bytes are the same after a run.
- Check: Compare the sha256 of the file before and after.
- Source: IV-04

## Permission scope
Changes inside the project folder only. No network. No irreversible actions.

## Agent discretion
Implementation details and the wording of messages.
"""

SCENE_5 = """### S-05 Two files
- Situation: Two files with 3 and 4 words exist.
- Action: Run the tool on both files.
- Expected: It prints 3 and 4 on separate lines.
- Check: both
- Source: FB-1-01

"""

SHOWCASE = """# Showcase: wc

## 1. How to run
python3 product/wc_lite.py FILE

## 2. Scene results
Scene 1: works. Run the tool on notes.txt and look for the number 12.
Scene 2: works. Run the tool on nothing.txt and look for one error line.
Scene 3: works. Run the tool on empty.txt and look for 0.
Scene 4: works. Run the tool on big.txt and look for 50000.

## 3. Checked by the AI because you cannot see it
Condition 1: holds. The file hash was the same before and after.

## 4. Defects found outside the scenes
None found.

## 5. Decisions you should know about
None. 3 decisions in total, recorded in work/DECISIONS.md.

## 6. Not done and known limits
Nothing was left out.

## 7. Answers to your feedback
This is the first showing.

## Records
- S-01: PASS | evidence/S-01.log
- S-02: PASS | evidence/S-02.log
- S-03: PASS | evidence/S-03.log
- S-04: PASS | evidence/S-04.log
- N-01: PASS | evidence/N-01.log
"""

IDS = ["S-01", "S-02", "S-03", "S-04", "N-01"]
SCENES = ["S-01", "S-02", "S-03", "S-04"]


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def run(tool, *args, cwd=None):
    """Run one tool through its command line. Returns (exit code, output)."""
    path = tool if os.path.isabs(tool) else os.path.join(TOOLS, tool)
    done = subprocess.run([sys.executable, path] + list(args), capture_output=True, text=True, cwd=cwd)
    output = done.stdout + done.stderr
    if "Traceback" in output or "E0 internal error" in output:
        raise AssertionError("crash in %s %s\n%s" % (tool, " ".join(args), output))
    return done.returncode, output


def read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


def edit(path, old, new, count=1):
    text = read(path)
    if old not in text:
        raise AssertionError("fixture text not found in %s: %r" % (path, old))
    write(path, text.replace(old, new, count))


def sha(path):
    with open(path, "rb") as handle:
        return hashlib.sha256(handle.read()).hexdigest()


def tree(root):
    """Every path under root with its bytes hash, for read-only assertions."""
    seen = {}
    for current, dirs, files in os.walk(root):
        for name in dirs:
            seen[os.path.relpath(os.path.join(current, name), root)] = "dir"
        for name in files:
            path = os.path.join(current, name)
            seen[os.path.relpath(path, root)] = sha(path) if os.path.isfile(path) else "special"
    return seen


def write_verdicts(proj, overrides=None, ids=None, **top):
    """Play the verifier: one evidence file and one verdict per id."""
    overrides = overrides or {}
    items = []
    for item_id in ids or IDS:
        rel = "evidence/%s.log" % item_id
        write(os.path.join(proj, rel), "observed run for %s\n" % item_id)
        items.append({"id": item_id, "verdict": overrides.get(item_id, "PASS"), "evidence": [rel], "note": ""})
    record = {"schema": "ldl-verdicts-v1", "intent_sha256": sha(os.path.join(proj, "INTENT.md")),
              "verifier": "verifier-fresh-context", "verified_at": now(),
              "items": items, "out_of_scene": [], "method_substitutions": []}
    record.update(top)
    write(os.path.join(proj, "evidence", "verdicts.json"), json.dumps(record, indent=1))
    return record


def acceptance_input(tmp, judged_by="human", overrides=None, feedback=None, scenes=None, name="acceptance.json"):
    overrides = overrides or {}
    record = {"judged_by": judged_by,
              "verdicts": [{"id": s, "verdict": overrides.get(s, "ACCEPT")} for s in scenes or SCENES],
              "feedback": feedback or []}
    path = os.path.join(tmp, name)
    write(path, json.dumps(record))
    return path


_STAGES = {}
_STAGE_ROOT = None
STAGE_ORDER = ["fresh", "intent", "confirmed", "verified", "shown", "delivered"]


def setUpModule():
    global _STAGE_ROOT
    _STAGE_ROOT = tempfile.mkdtemp(prefix="ldl-v100-stages-")


def tearDownModule():
    shutil.rmtree(_STAGE_ROOT, ignore_errors=True)


def stage(mode, name):
    """Build a workspace up to a stage through the real CLI, once per mode."""
    if (mode, name) in _STAGES:
        return _STAGES[(mode, name)]
    target = os.path.join(_STAGE_ROOT, "%s-%s" % (mode, name))
    index = STAGE_ORDER.index(name)
    if index == 0:
        code, out = run("scaffold.py", "init", target)
        assert code == 0, out
        code, out = run("scaffold.py", "new", "wc", "--root", target, "--date", "2026-01-01")
        assert code == 0, out
    else:
        shutil.copytree(stage(mode, STAGE_ORDER[index - 1]), target, symlinks=True)
        proj = os.path.join(target, PROJECT)
        said = os.path.join(_STAGE_ROOT, "said-%s.txt" % mode)
        write(said, "Yes, this is what I want. Go ahead.\n")
        if name == "intent":
            write(os.path.join(proj, "INTENT.md"), INTENT.replace("mode: human", "mode: " + mode))
        elif name == "confirmed":
            code, out = run("intent.py", "confirm", proj, "--utterance", said, "--by", "human")
            assert code == 0, out
        elif name == "verified":
            write_verdicts(proj)
        elif name == "shown":
            write(os.path.join(proj, "SHOWCASE.md"), SHOWCASE)
        elif name == "delivered":
            record = acceptance_input(_STAGE_ROOT, judged_by=mode, name="accept-%s.json" % mode)
            code, out = run("delivery.py", "accept", proj, "--record", record, "--utterance", said)
            assert code == 0, out
    _STAGES[(mode, name)] = target
    return target


class Case(unittest.TestCase):
    STAGE = "fresh"
    MODE = "human"

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="ldl-v100-")
        self.addCleanup(self.remove_tmp)
        self.ws = os.path.join(self.tmp, "ws")
        shutil.copytree(stage(self.MODE, self.STAGE), self.ws, symlinks=True)
        self.proj = os.path.join(self.ws, PROJECT)
        self.intent = os.path.join(self.proj, "INTENT.md")
        self.showcase = os.path.join(self.proj, "SHOWCASE.md")
        self.said = os.path.join(self.tmp, "said.txt")
        write(self.said, "I looked at it myself. Here is what I think.\n")

    def remove_tmp(self):
        for current, dirs, files in os.walk(self.tmp):
            for name in dirs + files:
                path = os.path.join(current, name)
                if not os.path.islink(path):
                    os.chmod(path, 0o755 if os.path.isdir(path) else 0o644)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def passes(self, tool, *args):
        code, out = run(tool, *args)
        self.assertEqual(0, code, out)
        return out

    def fails(self, rule, needle, tool, *args):
        """The tool must exit 1 with a finding line that starts with the rule code."""
        code, out = run(tool, *args)
        self.assertEqual(1, code, out)
        hits = [line for line in out.splitlines() if line.startswith(rule + " ") and needle in line]
        self.assertTrue(hits, "no %s finding containing %r in:\n%s" % (rule, needle, out))
        return out

    def lint_passes(self):
        return self.passes("lint.py", self.ws)

    def lint_fails(self, rule, needle=""):
        return self.fails(rule, needle, "lint.py", self.ws)

    def state(self):
        code, out = run("delivery.py", "status", self.proj, "--format", "json")
        report = json.loads(out)
        return report["state"], report

    def confirm_v2(self, by, scene_change=True):
        """Raise INTENT.md to version 2 (adding a scene) and confirm it."""
        edit(self.intent, "# Intent v1:", "# Intent v2:")
        if scene_change:
            edit(self.intent, "## Failure scenes", SCENE_5 + "## Failure scenes")
        return run("intent.py", "confirm", self.proj, "--utterance", self.said, "--by", by)


# ---------------------------------------------------------------- scaffold
class ScaffoldTests(Case):
    def test_init_creates_the_fixed_tree(self):
        expected = [".ldl-version", "CLAUDE.md", "RULES.md", "index.md", "raw", "wiki/questions.md",
                    "wiki/taste.md", "wiki/standing.md", "templates/INTENT.md", "templates/SHOWCASE.md",
                    "templates/FEEDBACK.md", "templates/PROJECT_CLAUDE.md", "templates/verdicts.json",
                    "templates/acceptance.json", "logs/log.md", "projects/CLAUDE.md", "tools/scaffold.py",
                    "tools/lint.py", "tools/intent.py", "tools/delivery.py", "tools/workflow.py"]
        for rel in expected:
            self.assertTrue(os.path.exists(os.path.join(self.ws, rel)), rel)
        self.assertEqual("1.0.0", read(os.path.join(self.ws, ".ldl-version")).strip())
        json.loads(read(os.path.join(self.ws, "templates", "verdicts.json")))
        json.loads(read(os.path.join(self.ws, "templates", "acceptance.json")))

    def test_shared_protocol_starts_with_reading_the_intent(self):
        rules = [line for line in read(os.path.join(self.ws, "projects", "CLAUDE.md")).splitlines()
                 if re.match(r"^1\. ", line)]
        self.assertIn("Read INTENT.md before any work", rules[0])

    def test_new_creates_project_and_registers_three_files(self):
        for rel in ["CLAUDE.md", "INTENT.md", "SHOWCASE.md", "FEEDBACK.md"]:
            self.assertTrue(os.path.isfile(os.path.join(self.proj, rel)), rel)
        for rel in ["raw", "product", "work", "evidence"]:
            self.assertEqual([], os.listdir(os.path.join(self.proj, rel)), rel)
        index = read(os.path.join(self.ws, "index.md"))
        for rel in ["INTENT.md", "SHOWCASE.md", "FEEDBACK.md"]:
            self.assertIn("(projects/2026-01-01_wc/%s)" % rel, index)

    def test_fresh_workspace_with_fresh_project_passes_lint(self):
        self.lint_passes()

    def test_workspace_copy_of_the_tools_works(self):
        self.passes(os.path.join(self.ws, "tools", "lint.py"), self.ws)
        self.passes(os.path.join(self.ws, "tools", "scaffold.py"), "new", "second", "--root", self.ws,
                    "--date", "2026-02-02")
        self.lint_passes()

    def test_init_refuses_marker_free_non_empty_folder(self):
        legacy = os.path.join(self.tmp, "legacy")
        write(os.path.join(legacy, "index.md"), "# old\n")
        out = self.fails("W7", V070, "scaffold.py", "init", legacy)
        self.assertFalse(os.path.exists(os.path.join(legacy, ".ldl-version")), out)

    def test_init_refuses_v0_workspace(self):
        legacy = os.path.join(self.tmp, "legacy")
        write(os.path.join(legacy, ".ldl-version"), "0.7.0\n")
        self.fails("W7", V070, "scaffold.py", "init", legacy)
        self.assertEqual("0.7.0\n", read(os.path.join(legacy, ".ldl-version")))
        self.assertFalse(os.path.exists(os.path.join(legacy, "index.md")))

    def test_init_twice_keeps_existing_content(self):
        write(os.path.join(self.ws, "RULES.md"), "# Rules\n\nMine.\n")
        self.passes("scaffold.py", "init", self.ws)
        self.assertEqual("# Rules\n\nMine.\n", read(os.path.join(self.ws, "RULES.md")))

    def test_new_refuses_v0_workspace(self):
        write(os.path.join(self.ws, ".ldl-version"), "0.7.0\n")
        self.fails("W7", V070, "scaffold.py", "new", "later", "--root", self.ws)

    def test_new_refuses_name_traversal_bad_date_and_duplicate(self):
        self.fails("W3", "name", "scaffold.py", "new", "../escape", "--root", self.ws, "--date", "2026-01-03")
        self.assertFalse(os.path.exists(os.path.join(self.ws, "escape")))
        self.fails("W3", "date", "scaffold.py", "new", "ok", "--root", self.ws, "--date", "2026-13-45")
        self.fails("W3", "exists", "scaffold.py", "new", "wc", "--root", self.ws, "--date", "2026-01-01")

    def test_every_shipped_and_scaffolded_text_is_plain_ascii(self):
        paths = [os.path.join(TOOLS, name) for name in sorted(os.listdir(TOOLS)) if name.endswith(".py")]
        paths += [os.path.abspath(__file__)]
        for current, _, files in os.walk(self.ws):
            paths += [os.path.join(current, name) for name in files]
        for path in paths:
            with open(path, "rb") as handle:
                data = handle.read()
            try:
                data.decode("ascii")
            except UnicodeDecodeError as exc:
                self.fail("non-ASCII byte in %s at offset %d" % (path, exc.start))


    def test_ci_workflow_runs_the_v1_checks(self):
        path = os.path.join(ROOT, ".github", "workflows", "conformance.yml")
        if not os.path.isfile(path):
            self.skipTest("no CI workflow file in this checkout")
        with open(path, "rb") as handle:
            text = handle.read().decode("ascii")
        for needle in ["tools/intent.py", "tools/delivery.py", "lint.py --selftest", "tests/test_v100.py"]:
            self.assertIn(needle, text)

    def test_h_scaffold_refusals_are_coded_not_crashes(self):
        with open(os.path.join(self.ws, "index.md"), "wb") as handle:
            handle.write(b"# Index\n\xff\xfe\n## Projects\n")
        self.fails("W1", "index.md", "scaffold.py", "new", "later", "--root", self.ws, "--date", "2026-03-03")
        self.assertFalse(os.path.exists(os.path.join(self.ws, "projects", "2026-03-03_later")))
        blocker = os.path.join(self.tmp, "file.txt")
        write(blocker, "a regular file")
        self.fails("W7", "", "scaffold.py", "init", os.path.join(blocker, "ws"))
        self.fails("W7", "", "scaffold.py", "init", blocker)

    def test_i_project_names_with_control_characters_are_refused(self):
        for name in ["ok\n", "a\tb", "a b", "x\r", ""]:
            self.fails("W3", "name", "scaffold.py", "new", name, "--root", self.ws, "--date", "2026-03-03")
        self.assertEqual(["2026-01-01_wc", "CLAUDE.md"], sorted(os.listdir(os.path.join(self.ws, "projects"))))
        os.makedirs(os.path.join(self.ws, "projects", "2026-03-03_x\n"))
        self.lint_fails("W3", "2026-03-03_x")


# ------------------------------------------------------------ workspace lint
class WorkspaceLintTests(Case):
    def index(self, extra):
        with open(os.path.join(self.ws, "index.md"), "a", encoding="utf-8") as handle:
            handle.write(extra)

    def test_w1_broken_link(self):
        self.index("- [gone](wiki/gone.md)\n")
        self.lint_fails("W1", "wiki/gone.md")

    def test_w1_index_missing(self):
        os.remove(os.path.join(self.ws, "index.md"))
        self.lint_fails("W1", "index.md")

    def test_w1_link_edge_cases_pass(self):
        self.index('- [titled](RULES.md "the rules")\n- [anchor](#projects)\n- [web](https://example.com/x.md)\n'
                   "- [mail](mailto:someone@example.com)\n- [section](RULES.md#top)\n"
                   "<!-- [hidden](missing-in-comment.md) -->\n\n```\n[example](missing-in-fence.md)\n```\n")
        self.lint_passes()

    def test_w1_broken_link_one_hop_away(self):
        write(os.path.join(self.ws, "wiki", "taste.md"),
              read(os.path.join(self.ws, "wiki", "taste.md")) + "\n[gone](nowhere.md)\n")
        self.lint_fails("W1", "nowhere.md")

    def test_project_work_area_is_not_crawled_or_orphan_checked(self):
        write(os.path.join(self.proj, "work", "notes.md"), "[draft](not-yet.md)\n")
        write(os.path.join(self.proj, "work", "linked.md"), "[draft](not-yet.md)\n")
        write(os.path.join(self.ws, "templates", "extra.md"), "[x](nope.md)\n")
        write(os.path.join(self.ws, "raw", "capture.md"), "[x](nope.md)\n")
        self.index("- [work note](projects/2026-01-01_wc/work/linked.md)\n")
        self.lint_passes()

    def test_w2_orphan_wiki_page_and_root_document(self):
        write(os.path.join(self.ws, "wiki", "orphan.md"), "# orphan\n")
        self.lint_fails("W2", "wiki/orphan.md")
        os.remove(os.path.join(self.ws, "wiki", "orphan.md"))
        self.lint_passes()
        write(os.path.join(self.ws, "NOTES.md"), "# notes\n")
        self.lint_fails("W2", "NOTES.md")

    def test_w2_project_document_must_be_reachable(self):
        edit(os.path.join(self.ws, "index.md"), "(projects/2026-01-01_wc/SHOWCASE.md)", "(RULES.md)")
        self.lint_fails("W2", "projects/2026-01-01_wc/SHOWCASE.md")

    def test_w3_project_folder_naming(self):
        os.makedirs(os.path.join(self.ws, "projects", "Bad Project"))
        self.lint_fails("W3", "projects/Bad Project")

    def test_w3_project_folder_symlink(self):
        real = os.path.join(self.tmp, "real-project")
        os.makedirs(real)
        try:
            os.symlink(real, os.path.join(self.ws, "projects", "2026-01-02_linked"), target_is_directory=True)
        except OSError:
            self.skipTest("symlinks unavailable")
        self.lint_fails("W3", "symlink")

    def test_w4_raw_is_recursive_and_skip_names_do_not_escape(self):
        nested = os.path.join(self.proj, "raw", "tools", "deep", "source.txt")
        write(nested, "original")
        self.lint_passes()
        write(nested, "changed")
        self.lint_fails("W4", "changed")
        self.lint_fails("W4", "changed")
        write(nested, "original")
        self.lint_passes()

    def test_w4_new_raw_files_are_fine_and_then_frozen(self):
        self.lint_passes()
        write(os.path.join(self.ws, "raw", "capture.txt"), "first")
        self.lint_passes()
        write(os.path.join(self.ws, "raw", "capture.txt"), "second")
        self.lint_fails("W4", "raw/capture.txt")

    def test_w4_raw_deletion(self):
        target = os.path.join(self.proj, "raw", "interview.md")
        write(target, "IV-01 I want a word counter.\n")
        self.lint_passes()
        os.remove(target)
        self.lint_fails("W4", "deleted")

    def test_w4_raw_baseline_is_recorded_even_when_another_rule_fails(self):
        target = os.path.join(self.proj, "raw", "interview.md")
        write(target, "IV-01 I want a word counter.\n")
        write(os.path.join(self.ws, "wiki", "orphan.md"), "# orphan\n")
        self.lint_fails("W2", "orphan")
        write(target, "IV-01 I want something else.\n")
        self.lint_fails("W4", "changed")

    def test_w4_raw_directory_symlink(self):
        outside = os.path.join(self.tmp, "external")
        write(os.path.join(outside, "x.txt"), "x")
        try:
            os.symlink(outside, os.path.join(self.proj, "raw", "linked"), target_is_directory=True)
        except OSError:
            self.skipTest("symlinks unavailable")
        self.lint_fails("W4", "symlink")

    def test_w4_unreadable_raw_file_is_a_verdict(self):
        try:
            os.symlink("nonexistent-target", os.path.join(self.proj, "raw", "dangling"))
        except OSError:
            self.skipTest("symlinks unavailable")
        self.lint_fails("W4", "dangling")

    def test_product_folder_named_raw_is_not_frozen(self):
        write(os.path.join(self.ws, "wiki", "raw", "note.txt"), "one")
        self.lint_passes()
        write(os.path.join(self.ws, "wiki", "raw", "note.txt"), "two")
        self.lint_passes()

    def test_w5_log_may_only_grow(self):
        log = os.path.join(self.ws, "logs", "log.md")
        self.lint_passes()
        with open(log, "a", encoding="utf-8") as handle:
            handle.write("2026-01-01 ingest: kept one source, purpose: pricing research\n")
        self.lint_passes()
        write(log, "# rewritten history\n")
        self.lint_fails("W5", "logs/log.md")

    def test_w5_same_length_rewrite_and_nested_log(self):
        nested = os.path.join(self.ws, "logs", "2026", "cost.csv")
        write(nested, "a,b\n1,2\n")
        self.lint_passes()
        write(nested, "a,b\n9,9\n")
        self.lint_fails("W5", "cost.csv")

    def test_w5_log_deletion(self):
        self.lint_passes()
        os.remove(os.path.join(self.ws, "logs", "log.md"))
        self.lint_fails("W5", "deleted")

    def test_w5_feedback_file_may_only_grow(self):
        feedback = os.path.join(self.proj, "FEEDBACK.md")
        self.lint_passes()
        with open(feedback, "a", encoding="utf-8") as handle:
            handle.write("\nFB-1-01: the error line is too long.\n")
        self.lint_passes()
        edit(feedback, "too long", "just right")
        self.lint_fails("W5", "FEEDBACK.md")

    def test_w6_installation_sentinel(self):
        template = read(os.path.join(self.ws, "templates", "PROJECT_CLAUDE.md"))
        for rel in ["CLAUDE.md", os.path.join("projects", "CLAUDE.md")]:
            original = read(os.path.join(self.ws, rel))
            write(os.path.join(self.ws, rel), template)
            self.lint_fails("W6", rel)
            write(os.path.join(self.ws, rel), original)
        self.lint_passes()

    def test_w7_version_marker(self):
        marker = os.path.join(self.ws, ".ldl-version")
        for content in ["0.7.0\n", "0.9.9\n"]:
            write(marker, content)
            self.lint_fails("W7", V070)
        for content in ["latest\n", "", "2.0.0\n"]:
            write(marker, content)
            self.lint_fails("W7", "version")
        os.remove(marker)
        self.lint_fails("W7", V070)

    def test_non_utf8_file_is_a_verdict(self):
        with open(os.path.join(self.ws, "wiki", "binary.md"), "wb") as handle:
            handle.write(b"# ok\n\xff\xfe garbage\n")
        self.index("- [b](wiki/binary.md)\n")
        self.lint_fails("W1", "wiki/binary.md")

    def test_unreadable_file_is_a_verdict(self):
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            self.skipTest("root reads everything")
        os.chmod(os.path.join(self.ws, "wiki", "taste.md"), 0)
        self.lint_fails("W1", "wiki/taste.md")

    def test_malformed_lint_state_is_a_verdict(self):
        state = os.path.join(self.ws, "logs", ".lint-state.json")
        for content in ["{broken", "[1, 2]", '{"raw": 5, "grow": []}']:
            write(state, content)
            self.lint_fails("W4", "lint-state")
            self.assertEqual(content, read(state))

    def test_missing_workspace_is_a_verdict(self):
        self.fails("W7", "", "lint.py", os.path.join(self.tmp, "nowhere"))

    def test_k_lint_on_a_project_folder_points_at_the_workspace_root(self):
        out = self.fails("W7", "workspace root", "lint.py", self.proj)
        self.assertNotIn(V070, out)

    def test_e_projects_as_a_symlink_is_a_finding_and_skips_no_rule(self):
        real = os.path.join(self.tmp, "real-projects")
        shutil.move(os.path.join(self.ws, "projects"), real)
        try:
            os.symlink(real, os.path.join(self.ws, "projects"), target_is_directory=True)
        except OSError:
            self.skipTest("symlinks unavailable")
        self.lint_fails("W3", "symlink")
        write(os.path.join(self.proj, "product", "app.py"), "print(1)\n")
        os.makedirs(os.path.join(self.ws, "projects", "Bad Name"))
        out = self.lint_fails("P1", "product")
        self.assertIn("W3 projects/Bad Name", out)

    def test_lint_help_explains_the_baseline(self):
        out = self.passes("lint.py", "--help")
        self.assertIn("--rebaseline", out)
        self.assertIn("inside the workspace", out)

    def test_selftest_passes_and_refuses_mixed_arguments(self):
        out = self.passes("lint.py", "--selftest")
        self.assertIn("SELFTEST PASS", out)
        code, _ = run("lint.py", "--selftest", self.ws)
        self.assertNotEqual(0, code)

    def test_raw_put_is_create_only_and_cannot_escape(self):
        source = os.path.join(self.tmp, "source.txt")
        write(source, "immutable")
        self.passes("workflow.py", "raw-put", self.proj, "captures/source.txt", source)
        target = os.path.join(self.proj, "raw", "captures", "source.txt")
        self.assertEqual("immutable", read(target))
        write(source, "second attempt")
        self.fails("R1", "exists", "workflow.py", "raw-put", self.proj, "captures/source.txt", source)
        self.assertEqual("immutable", read(target))
        self.fails("R1", "escapes", "workflow.py", "raw-put", self.proj, "../escape.txt", source)
        self.assertFalse(os.path.exists(os.path.join(self.proj, "escape.txt")))
        self.fails("R1", "relative", "workflow.py", "raw-put", self.proj, os.path.join(self.tmp, "abs.txt"), source)
        self.fails("R1", "source", "workflow.py", "raw-put", self.proj, "x.txt", os.path.join(self.tmp, "none"))
        self.fails("R1", "project", "workflow.py", "raw-put", os.path.join(self.tmp, "none"), "x.txt", source)
        for rel in ["acceptance/round-1.json", "confirmations/intent-v1.json", "utterances/x.txt",
                    "./intent-versions/INTENT-v1.md"]:
            self.fails("R1", "record folder", "workflow.py", "raw-put", self.proj, rel, source)
        self.assertEqual(["captures"], os.listdir(os.path.join(self.proj, "raw")))

    def test_raw_put_does_not_traverse_symlinks(self):
        outside = os.path.join(self.tmp, "outside")
        os.makedirs(outside)
        source = os.path.join(self.tmp, "source.txt")
        write(source, "immutable")
        try:
            os.symlink(outside, os.path.join(self.proj, "raw", "link"), target_is_directory=True)
        except OSError:
            self.skipTest("symlinks unavailable")
        code, out = run("workflow.py", "raw-put", self.proj, "link/x.txt", source)
        self.assertEqual(1, code, out)
        self.assertEqual([], os.listdir(outside))


# ------------------------------------------------------------- P1 grammar
class IntentGrammarTests(Case):
    STAGE = "intent"

    def check_fails(self, needle=""):
        return self.fails("P1", needle, "intent.py", "check", self.proj)

    def test_valid_intent_passes_check(self):
        self.passes("intent.py", "check", self.proj)

    def test_skeleton_fails_check_but_unconfirmed_project_passes_lint(self):
        fresh = os.path.join(stage("human", "fresh"), PROJECT)
        self.fails("P1", "Purpose", "intent.py", "check", fresh)
        self.lint_passes()

    def test_building_before_confirmation_fails(self):
        write(os.path.join(self.proj, "product", "wc_lite.py"), "print(0)\n")
        self.lint_fails("P1", "product")
        os.remove(os.path.join(self.proj, "product", "wc_lite.py"))
        write(os.path.join(self.proj, "evidence", "S-01.log"), "ran\n")
        self.lint_fails("P1", "evidence")

    def test_f_only_two_housekeeping_files_count_as_empty(self):
        for folder in ["product", "evidence"]:
            write(os.path.join(self.proj, folder, ".DS_Store"), "x")
            write(os.path.join(self.proj, folder, ".gitkeep"), "")
        self.lint_passes()
        for rel in ["product/.hidden.py", "product/.cache/app.py", "evidence/.verdicts.json", "product/.gitkeep2"]:
            write(os.path.join(self.proj, rel), "x")
            self.lint_fails("P1", rel.split("/")[0])
            shutil.rmtree(os.path.join(self.proj, "product", ".cache"), ignore_errors=True)
            if os.path.isfile(os.path.join(self.proj, rel)):
                os.remove(os.path.join(self.proj, rel))
        self.lint_passes()
        os.remove(os.path.join(self.proj, "evidence", ".gitkeep"))
        os.makedirs(os.path.join(self.proj, "evidence", ".gitkeep"))
        self.lint_fails("P1", "evidence")
        os.rmdir(os.path.join(self.proj, "evidence", ".gitkeep"))
        try:
            os.symlink(self.tmp, os.path.join(self.proj, "evidence", ".gitkeep"))
        except OSError:
            self.skipTest("symlinks unavailable")
        self.lint_fails("P1", "evidence")

    def test_missing_intent_file(self):
        os.remove(self.intent)
        self.check_fails("INTENT.md")

    def test_header_field_missing_duplicated_or_placeholder(self):
        original = read(self.intent)
        purpose = "- Purpose: Count the words in a text file without opening an editor.\n"
        for replacement in ["", purpose + purpose, "- Purpose:\n", "- Purpose: <text>\n", "- Purpose: TODO\n",
                            "- Purpose: <!-- later -->\n", "- Purpose: &nbsp;\n", "- Purpose: ___\n",
                            "- Purpose: <br>\n", "```\n" + purpose + "```\n", "- Purpose: <text\n",
                            '- Purpose: <span title="x>y"></span>\n', "- Purpose: <b c\n",
                            "- Purpose: <a b='\n", "- Purpose: **`TBD`**\n"]:
            write(self.intent, original.replace(purpose, replacement))
            self.check_fails("Purpose")
        for replacement in ["- Purpose: &#49;&#50;&#51;\n", "- Purpose: fewer than <5 seconds, a < b\n",
                            "- Purpose: fill in the form faster, nothing pending\n"]:
            write(self.intent, original.replace(purpose, replacement))
            self.passes("intent.py", "check", self.proj)

    def test_every_header_field_is_required(self):
        original = read(self.intent)
        for field in ["Deliverable", "Users", "How it is run", "Acceptance mode", "Limits"]:
            write(self.intent, re.sub(r"(?m)^- %s:.*\n" % field, "", original))
            self.check_fails(field)

    def test_title_needs_a_version(self):
        edit(self.intent, "# Intent v1: Word counter", "# Intent: Word counter")
        self.check_fails("Intent v")

    def test_acceptance_mode_token(self):
        for token in ["robot", "human | stand-in", "Human or stand-in"]:
            write(self.intent, INTENT.replace("mode: human", "mode: " + token))
            self.check_fails("Acceptance mode")
        write(self.intent, INTENT.replace("mode: human", "mode: stand-in"))
        self.passes("intent.py", "check", self.proj)

    def test_scene_count_bounds(self):
        two = re.sub(r"(?s)### S-03.*?(?=## Failure scenes)", "", INTENT)
        write(self.intent, two)
        self.check_fails("at least 3")
        extra = "".join(SCENE_5.replace("S-05", "S-%02d" % n) for n in range(5, 9))
        write(self.intent, INTENT.replace("## Failure scenes", extra + "## Failure scenes"))
        self.check_fails("at most 7")
        edit(self.intent, "# Intent v1:", "# Intent v2:")
        self.passes("intent.py", "check", self.proj)

    def test_scene_ids_unique_and_well_formed(self):
        write(self.intent, INTENT.replace("### S-02 Missing file", "### S-01 Missing file"))
        self.check_fails("S-01")
        write(self.intent, INTENT.replace("### S-02 Missing file", "### S-2 Missing file"))
        self.check_fails("S-nn")
        write(self.intent, INTENT.replace("### S-02 Missing file", "### Scene two"))
        self.check_fails("S-nn")

    def test_scene_fields(self):
        expected = "- Expected: It prints 12.\n"
        write(self.intent, INTENT.replace(expected, ""))
        self.check_fails("S-01: field Expected")
        write(self.intent, INTENT.replace(expected, expected + expected))
        self.check_fails("S-01: field Expected")
        write(self.intent, INTENT.replace(expected, "- Expected: <text>\n"))
        self.check_fails("S-01: field Expected")
        write(self.intent, INTENT.replace("- Check: hands-on", "- Check: by eye"))
        self.check_fails("S-02: field Check")
        write(self.intent, INTENT.replace("- Source: IV-02", "- Source: the owner said so"))
        self.check_fails("S-02: field Source")

    def test_scene_inside_a_code_fence_is_not_a_scene(self):
        fenced = re.sub(r"(?s)(### S-03.*?)(?=## Failure scenes)", r"```\n\1```\n\n", INTENT)
        fenced = re.sub(r"(?s)(### S-04.*?)(?=```\n\n## Failure scenes)", "", fenced)
        write(self.intent, fenced)
        self.check_fails("at least 3")

    def test_multi_line_field_values_are_content(self):
        write(self.intent, INTENT.replace("- Expected: It prints 12.\n",
                                          "- Expected:\n  It prints 12\n  - and nothing else.\n"))
        self.passes("intent.py", "check", self.proj)

    def test_failure_scenes_need_three_with_content(self):
        write(self.intent, INTENT.replace("3. The tool changes the input file.\n", ""))
        self.check_fails("Failure scenes")
        write(self.intent, INTENT.replace("3. The tool changes the input file.\n", "3.\n"))
        self.check_fails("Failure scenes")
        write(self.intent, INTENT.replace("3. The tool changes the input file.\n", "3. <text>\n"))
        self.check_fails("Failure scenes")
        write(self.intent, INTENT.replace("3. The tool changes the input file.\n", "   A run takes longer than\n2.5 seconds.\n"))
        self.check_fails("Failure scenes")

    def test_invisible_conditions(self):
        block = re.search(r"(?s)### N-01.*?(?=## Permission scope)", INTENT).group(0)
        write(self.intent, INTENT.replace(block, "None.\n\n"))
        self.passes("intent.py", "check", self.proj)
        write(self.intent, INTENT.replace(block, "\n"))
        self.check_fails("Invisible conditions")
        write(self.intent, INTENT.replace(block, "None.\n\n" + block))
        self.check_fails("Invisible conditions")
        write(self.intent, INTENT.replace("## Invisible conditions\n\n" + block, ""))
        self.check_fails("Invisible conditions")
        write(self.intent, INTENT.replace("- Check: Compare the sha256 of the file before and after.\n", ""))
        self.check_fails("N-01: field Check")
        write(self.intent, INTENT.replace("### N-01 Input untouched", "### N-1 Input untouched"))
        self.check_fails("N-nn")
        write(self.intent, INTENT.replace("- Source: IV-04\n", "- Source: IV-04\n- Accepted unverified: maybe\n"))
        self.check_fails("Accepted unverified")
        write(self.intent, INTENT.replace("- Source: IV-04\n", "- Source: IV-04\n- Accepted unverified: no\n"))
        self.passes("intent.py", "check", self.proj)

    def test_assumed_sources_are_capped_at_30_percent(self):
        write(self.intent, INTENT.replace("- Source: IV-02", "- Source: [assumed]"))
        self.check_fails("30 percent")
        write(self.intent, INTENT.replace("- Source: [assumed]", "- Source: [assumed] but see IV-05"))
        self.passes("intent.py", "check", self.proj)

    def test_permission_scope_and_agent_discretion_need_content(self):
        write(self.intent, INTENT.replace(
            "Changes inside the project folder only. No network. No irreversible actions.\n", "<text>\n"))
        self.check_fails("Permission scope")
        write(self.intent, INTENT.replace("Implementation details and the wording of messages.\n", ""))
        self.check_fails("Agent discretion")
        write(self.intent, INTENT.replace("## Agent discretion\n", ""))
        self.check_fails("Agent discretion")

    def test_broken_markup_inside_a_value_is_judged_not_crashed_on(self):
        write(self.intent, INTENT.replace("12 words exists.", "12 words <![ x [ exists."))
        self.passes("intent.py", "check", self.proj)
        write(self.intent, INTENT.replace("A file with 12 words exists.", "<![ x ["))
        self.check_fails("S-01: field Situation")

    def test_malformed_markdown_is_a_coded_verdict(self):
        samples = [b"", b"\xff\xfe\x00\x00binary", b"### S-01\n- Check\n- : :\n## \n#\n1.\n",
                   b"# Intent v1: x\n## Acceptance scenes\n### S-01 a\n- Expected: <unclosed\n```\nnever closed\n",
                   b"<!-- never closed\n# Intent v1: x\n", b"# Intent v99999999999999999999999999: x\n",
                   b"# Intent v1: x\n- Purpose: <![ x [\n- Limits: &#99999999999; <![CDATA[ <!DOCTYPE a [ <\n"]
        for sample in samples:
            with open(self.intent, "wb") as handle:
                handle.write(sample)
            for command in (["intent.py", "check"], ["intent.py", "verify"], ["delivery.py", "reconcile"],
                            ["delivery.py", "status"]):
                code, out = run(command[0], command[1], self.proj)
                self.assertIn(code, (0, 1), out)
            code, out = run("intent.py", "confirm", self.proj, "--utterance", self.said, "--by", "human")
            self.assertEqual(1, code, out)
            self.assertRegex(out, r"(?m)^P1 ")
            code, out = run("lint.py", self.ws)
            self.assertIn(code, (0, 1), out)


# -------------------------------------------------------------- P2 freeze
class FreezeTests(Case):
    STAGE = "intent"

    def confirm(self, by="human"):
        return run("intent.py", "confirm", self.proj, "--utterance", self.said, "--by", by)

    def confirm_refused(self, rule, needle, by="human"):
        return self.fails(rule, needle, "intent.py", "confirm", self.proj, "--utterance", self.said, "--by", by)

    def record(self, version=1):
        return os.path.join(self.proj, "raw", "confirmations", "intent-v%d.json" % version)

    def test_confirm_writes_record_snapshot_and_utterance(self):
        code, out = self.confirm()
        self.assertEqual(0, code, out)
        record = json.loads(read(self.record()))
        self.assertEqual("ldl-intent-confirmation-v1", record["schema"])
        self.assertEqual(1, record["version"])
        self.assertEqual("human", record["confirmed_by"])
        self.assertEqual(sha(self.intent), record["intent_sha256"])
        self.assertEqual(sha(self.said), record["utterance_sha256"])
        self.assertTrue(record["utterance_file"].startswith("raw/utterances/"))
        self.assertEqual(read(self.said), read(os.path.join(self.proj, record["utterance_file"])))
        self.assertEqual(read(self.intent), read(os.path.join(self.proj, "raw", "intent-versions", "INTENT-v1.md")))
        self.assertRegex(record["confirmed_at"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
        self.assertEqual({"schema", "version", "intent_sha256", "confirmed_by", "utterance_file",
                          "utterance_sha256", "confirmed_at"}, set(record))
        self.passes("intent.py", "verify", self.proj)
        self.lint_passes()

    def test_confirm_never_overwrites(self):
        self.assertEqual(0, self.confirm()[0])
        before = read(self.record())
        self.confirm_refused("P2", "already")
        self.assertEqual(before, read(self.record()))

    def test_confirm_refuses_invalid_intent(self):
        edit(self.intent, "- Check: both", "- Check: later")
        self.confirm_refused("P1", "Check")
        self.assertFalse(os.path.exists(os.path.join(self.proj, "raw", "confirmations")))
        self.assertFalse(os.path.exists(os.path.join(self.proj, "raw", "utterances")))

    def test_version_one_must_be_confirmed_by_a_human(self):
        self.confirm_refused("P2", "human", by="stand-in")
        self.assertFalse(os.path.exists(self.record()))

    def test_confirm_needs_a_real_utterance(self):
        self.fails("P2", "utterance", "intent.py", "confirm", self.proj, "--utterance",
                   os.path.join(self.tmp, "none.txt"), "--by", "human")
        write(self.said, "")
        self.confirm_refused("P2", "utterance")

    def test_verify_before_confirmation_fails(self):
        self.fails("P2", "no confirmation", "intent.py", "verify", self.proj)

    def test_editing_intent_after_confirmation_fails(self):
        self.assertEqual(0, self.confirm()[0])
        edit(self.intent, "It prints 12.", "It prints about 12.")
        self.fails("P2", "changed", "intent.py", "verify", self.proj)
        self.lint_fails("P2", "changed")

    def test_raising_the_version_without_confirmation_fails(self):
        self.assertEqual(0, self.confirm()[0])
        edit(self.intent, "# Intent v1:", "# Intent v2:")
        self.lint_fails("P2", "version")

    def test_tampered_or_forged_records_fail(self):
        self.assertEqual(0, self.confirm()[0])
        original = read(self.record())
        record = json.loads(original)
        forged = [dict(record, intent_sha256="0" * 64), dict(record, utterance_sha256="0" * 64),
                  dict(record, confirmed_at="2999-01-01T00:00:00Z"), dict(record, confirmed_at="yesterday"),
                  dict(record, confirmed_at="2026-01-01T10:00:00+09:00"), dict(record, schema="other"),
                  dict(record, version=2), dict(record, confirmed_by="stand-in"),
                  dict(record, confirmed_by="owner"), dict(record, utterance_file="../../../said.txt"),
                  dict(record, utterance_file=7), dict(record, version="1")]
        for item in forged:
            write(self.record(), json.dumps(item))
            self.fails("P2", "", "intent.py", "verify", self.proj)
        for text in ["{not json", "[]", "null", '"text"', ""]:
            write(self.record(), text)
            self.fails("P2", "", "intent.py", "verify", self.proj)
            self.fails("P2", "", "lint.py", self.ws)
        write(self.record(), original)
        self.passes("intent.py", "verify", self.proj)
        write(os.path.join(self.proj, "raw", "intent-versions", "INTENT-v1.md"), "tampered")
        self.fails("P2", "snapshot", "intent.py", "verify", self.proj)

    def test_a_confirm_registers_its_files_in_the_lint_baseline(self):
        self.assertEqual(0, self.confirm()[0])
        state = json.loads(read(os.path.join(self.ws, "logs", ".lint-state.json")))
        for rel in ["confirmations/intent-v1.json", "intent-versions/INTENT-v1.md", "utterances/intent-v1.txt"]:
            key = "projects/2026-01-01_wc/raw/" + rel
            self.assertEqual(sha(os.path.join(self.ws, key)), state["raw"].get(key), key)

    def test_a_confirm_needs_a_workspace_to_register_in(self):
        loose = os.path.join(self.tmp, "loose")
        shutil.copytree(self.proj, loose)
        self.fails("W4", "workspace", "intent.py", "confirm", loose, "--utterance", self.said, "--by", "human")
        self.assertFalse(os.path.exists(os.path.join(loose, "raw", "confirmations")))

    def test_b1_a_confirmation_cannot_borrow_another_utterance(self):
        self.assertEqual(0, self.confirm()[0])
        edit(self.intent, "# Intent v1:", "# Intent v2:")
        self.assertEqual(0, self.confirm()[0])
        path = self.record(2)
        record = json.loads(read(path))
        first = json.loads(read(self.record(1)))
        write(path, json.dumps(dict(record, utterance_file=first["utterance_file"],
                                    utterance_sha256=first["utterance_sha256"])))
        self.fails("P2", "intent-v2", "intent.py", "verify", self.proj)
        other = os.path.join(self.proj, "raw", "utterances", "note.txt")
        shutil.copy(os.path.join(self.proj, record["utterance_file"]), other)
        write(path, json.dumps(dict(record, utterance_file="raw/utterances/note.txt")))
        self.fails("P2", "intent-v2", "intent.py", "verify", self.proj)

    def test_b2_confirmations_cannot_go_back_in_time(self):
        self.assertEqual(0, self.confirm()[0])
        edit(self.intent, "# Intent v1:", "# Intent v2:")
        self.assertEqual(0, self.confirm()[0])
        self.passes("intent.py", "verify", self.proj)
        record = json.loads(read(self.record(2)))
        write(self.record(2), json.dumps(dict(record, confirmed_at="2020-01-01T00:00:00Z")))
        self.fails("P2", "earlier", "intent.py", "verify", self.proj)

    def test_verify_sees_a_consistently_rewritten_confirmation(self):
        self.assertEqual(0, self.confirm()[0])
        self.passes("intent.py", "verify", self.proj)
        edit(self.intent, "It prints 12.", "It prints something.")
        shutil.copy(self.intent, os.path.join(self.proj, "raw", "intent-versions", "INTENT-v1.md"))
        record = json.loads(read(self.record()))
        write(self.record(), json.dumps(dict(record, intent_sha256=sha(self.intent))))
        before = tree(self.ws)
        self.fails("W4", "intent-v1.json", "intent.py", "verify", self.proj)
        self.fails("W4", "INTENT-v1.md", "intent.py", "verify", self.proj)
        self.assertEqual(before, tree(self.ws))

    def test_confirm_stores_nothing_when_the_baseline_cannot_be_updated(self):
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            self.skipTest("root writes everywhere")
        os.chmod(os.path.join(self.ws, "logs"), 0o555)
        out = self.confirm_refused("P2", "nothing confirmed")
        self.assertIn("lint-state", out)
        os.chmod(os.path.join(self.ws, "logs"), 0o755)
        kept = [name for _, _, files in os.walk(os.path.join(self.proj, "raw")) for name in files]
        self.assertEqual([], kept)
        self.assertEqual("NOT_CONFIRMED", self.state()[0])
        self.assertEqual(0, self.confirm()[0])
        self.lint_passes()

    def test_human_may_confirm_a_version_that_removes_a_scene(self):
        self.assertEqual(0, self.confirm()[0])
        write(self.intent, re.sub(r"(?s)### S-04.*?(?=## Failure scenes)", "", INTENT).replace("v1:", "v2:"))
        code, out = self.confirm()
        self.assertEqual(0, code, out)
        self.passes("intent.py", "verify", self.proj)
        self.lint_passes()

    def test_version_gap_is_refused(self):
        self.assertEqual(0, self.confirm()[0])
        edit(self.intent, "# Intent v1:", "# Intent v3:")
        self.confirm_refused("P2", "version")

    def test_confirm_with_unchanged_version_is_refused(self):
        self.assertEqual(0, self.confirm()[0])
        edit(self.intent, "It prints 12.", "It prints 12 and a newline.")
        self.confirm_refused("P2", "already")


class StandInConfirmationTests(Case):
    STAGE = "confirmed"
    MODE = "stand-in"

    def refused(self, needle, version=2):
        code, out = run("intent.py", "confirm", self.proj, "--utterance", self.said, "--by", "stand-in")
        self.assertEqual(1, code, out)
        self.assertTrue([line for line in out.splitlines() if line.startswith("P2 ") and needle in line], out)
        self.assertFalse(os.path.exists(os.path.join(self.proj, "raw", "confirmations",
                                                     "intent-v%d.json" % version)))

    def test_stand_in_may_add_a_scene(self):
        code, out = self.confirm_v2("stand-in")
        self.assertEqual(0, code, out)
        record = json.loads(read(os.path.join(self.proj, "raw", "confirmations", "intent-v2.json")))
        self.assertEqual("stand-in", record["confirmed_by"])
        self.passes("intent.py", "verify", self.proj)
        self.lint_passes()

    def test_stand_in_cannot_remove_a_scene(self):
        write(self.intent, re.sub(r"(?s)### S-04.*?(?=## Failure scenes)", "", read(self.intent)))
        edit(self.intent, "# Intent v1:", "# Intent v2:")
        self.refused("S-04")

    def test_stand_in_cannot_remove_an_invisible_condition(self):
        block = re.search(r"(?s)### N-01.*?(?=## Permission scope)", read(self.intent)).group(0)
        edit(self.intent, block, "None.\n\n")
        edit(self.intent, "# Intent v1:", "# Intent v2:")
        self.refused("N-01")

    def test_stand_in_cannot_reduce_failure_scenes(self):
        edit(self.intent, "## Failure scenes\n", "## Failure scenes\n4. The tool prints nothing at all.\n")
        edit(self.intent, "# Intent v1:", "# Intent v2:")
        self.assertEqual(0, run("intent.py", "confirm", self.proj, "--utterance", self.said, "--by", "human")[0])
        edit(self.intent, "4. The tool prints nothing at all.\n", "")
        edit(self.intent, "# Intent v2:", "# Intent v3:")
        self.refused("failure scenes", version=3)

    def test_stand_in_cannot_touch_limits_mode_or_permission_scope(self):
        original = read(self.intent).replace("# Intent v1:", "# Intent v2:")
        cases = [("Limits: 2 hours", "Limits: 20 hours", "header"),
                 ("mode: stand-in", "mode: human", "header"),
                 ("No network.", "Network allowed.", "Permission scope")]
        for old, new, needle in cases:
            write(self.intent, original.replace(old, new))
            self.refused(needle)

    def test_c_stand_in_may_make_exactly_the_allowed_changes(self):
        edit(self.intent, "# Intent v1:", "# Intent v2:")
        edit(self.intent, "- Expected: It prints 12.", "- Expected: It prints 12 and then a newline.")
        edit(self.intent, "- Source: IV-02", "- Source: IV-02, FB-1-01")
        edit(self.intent, "## Failure scenes", SCENE_5 + "## Failure scenes")
        edit(self.intent, "3. The tool changes the input file.\n",
             "3. The tool changes the input file.\n4. Two files print one number.\n")
        edit(self.intent, "## Permission scope", "### N-02 No temp files\n- Condition: No file is left in /tmp.\n"
             "- Check: List /tmp before and after.\n- Source: FB-1-01\n\n## Permission scope")
        code, out = run("intent.py", "confirm", self.proj, "--utterance", self.said, "--by", "stand-in")
        self.assertEqual(0, code, out)
        self.lint_passes()

    def test_c_added_text_cannot_render_as_a_heading(self):
        v2 = read(self.intent).replace("# Intent v1:", "# Intent v2:")
        expected = "- Expected: It prints 12."
        scene = SCENE_5.replace("- Source: FB-1-01\n", "- Source: FB-1-01\n%s\n")
        refused = [
            v2.replace(expected, expected + "\n ## Permission scope\n Also production deploys and payments."),
            v2.replace(expected, expected + "\n\t# Limits"),
            v2.replace(expected, expected + "\n   ######"),
            v2.replace(expected, expected + "\n  ### S-09 Hidden scene"),
            v2.replace("## Failure scenes", scene % "Limits\n------" + "## Failure scenes"),
            v2.replace("## Failure scenes", scene % "Permission scope\n  ===" + "## Failure scenes"),
            v2.replace("## Failure scenes", scene % "Agent discretion\n -" + "## Failure scenes"),
            v2.replace(expected, expected + "\n Limits\n ="),
        ]
        for number, text in enumerate(refused):
            write(self.intent, text)
            code, out = run("intent.py", "confirm", self.proj, "--utterance", self.said, "--by", "stand-in")
            self.assertEqual(1, code, "case %d was confirmed:\n%s" % (number, out))
            self.assertRegex(out, r"(?m)^P2 .*heading")
        write(self.intent, v2.replace(expected, "- Expected: It prints 12.\n  #1 ranked name first, a-b = c - d.")
              .replace("## Failure scenes", scene % "#hashtag and 3 - 2 = 1" + "## Failure scenes"))
        code, out = run("intent.py", "confirm", self.proj, "--utterance", self.said, "--by", "stand-in")
        self.assertEqual(0, code, out)
        text = self.passes("intent.py", "confirm", "--help").replace("\n", " ")
        self.assertIn("only from their own sections", " ".join(text.split()))

    def test_c_stand_in_cannot_change_anything_else(self):
        v2 = read(self.intent).replace("# Intent v1:", "# Intent v2:")
        s2 = re.search(r"(?s)### S-02.*?(?=### S-03)", v2).group(0)
        s3 = re.search(r"(?s)### S-03.*?(?=### S-04)", v2).group(0)
        loosened = [
            v2.replace("- Limits: 2 hours and no paid services.\n",
                       "- Limits: 2 hours and no paid services.\n- Note: limits are advisory.\n"),
            v2.replace("- Limits: 2 hours", "- Limits: 2 hours\n  or as long as it takes"),
            v2.replace("- Purpose:", "<!-- hide -->\n- Purpose:"),
            v2.replace("\n- Purpose:", "\n```\nexample\n```\n- Purpose:"),
            v2.replace("# Intent v2: Word counter", "# Intent v2: Word counter, more or less"),
            v2.replace("# Intent v2: Word counter\n", "# Intent v2: Word counter\n# Intent v2: Word counter\n"),
            v2.replace("### S-02 Missing file", "### S-02 Missing file, maybe"),
            v2.replace("- Situation: The path does not exist.", "- Situation: Any path."),
            v2.replace("- Action: Run the tool on the path.", "- Action: Do nothing."),
            v2.replace("- Check: hands-on", "- Check: verifier-record"),
            v2.replace(s2 + s3, s3 + s2),
            v2.replace("Implementation details and the wording of messages.", "Everything."),
            v2.replace("## Agent discretion", "## Notes\nScenes are optional.\n\n## Agent discretion"),
            v2.replace("## Acceptance scenes\n", "## Acceptance scenes\n\nScenes below are only examples.\n"),
            v2.replace("1. The count is off by one", "1. The count is off by ten"),
            v2.replace("3. The tool changes the input file.\n", "3. The tool changes the input file.\nNever mind 2.\n"),
            v2.replace("- Condition: The input file bytes are the same after a run.", "- Condition: Any."),
            v2.replace("## Permission scope", "### N-02 Extra\n- Condition: C.\n- Check: K.\n- Source: IV-09\n"
                       "- Accepted unverified: yes\n\n## Permission scope"),
            v2.replace("- Expected: It prints 12.", "- Expected: It prints 12. <!--").replace(
                "- Source: IV-01", "- Source: IV-01 -->"),
            v2.replace("- Expected: It prints 12.", "- Expected: It prints 12.\n```\n- Check: hands-on\n```"),
            v2.replace("- Expected: It prints 12.", "- Expected: It prints 12.\n# Intent v9: other"),
            v2.replace("## Failure scenes", SCENE_5.replace("- Source: FB-1-01", "- Source: FB-1-01\n<!--")
                       + "## Failure scenes"),
            v2.replace("## Failure scenes", SCENE_5.replace("### S-05", "### S-01") + "## Failure scenes"),
            v2.replace("## Failure scenes", SCENE_5.replace("### S-05 Two files", "#### deeper") + "## Failure scenes"),
            v2.replace("- Source: IV-02", "- Source: IV-02\n- Check: both"),
            v2.replace("- Expected: It prints 12.", "- Expected: It prints 12.\r## Permission scope\rAnything goes."),
            v2.replace("- Expected: It prints 12.", "- Expected: It prints 12." + chr(0x2028) + "## Agent discretion"),
            v2.replace("- Expected: It prints 12.", "- Expected: It prints 12.\x0c## Limits\x0bnone"),
        ]
        for number, text in enumerate(loosened):
            write(self.intent, text)
            code, out = run("intent.py", "confirm", self.proj, "--utterance", self.said, "--by", "stand-in")
            self.assertEqual(1, code, "case %d was confirmed:\n%s" % (number, out))
            self.assertFalse(os.path.exists(os.path.join(self.proj, "raw", "confirmations", "intent-v2.json")))
        self.assertIn("not machine-checkable", self.passes("intent.py", "confirm", "--help").replace("\n", " "))

    def test_stand_in_cannot_accept_a_condition_unverified(self):
        edit(self.intent, "- Source: IV-04\n", "- Source: IV-04\n- Accepted unverified: yes\n")
        edit(self.intent, "# Intent v1:", "# Intent v2:")
        self.refused("Accepted unverified")
        code, out = run("intent.py", "confirm", self.proj, "--utterance", self.said, "--by", "human")
        self.assertEqual(0, code, out)

    def test_hand_forged_stand_in_confirmation_is_caught(self):
        write(self.intent, re.sub(r"(?s)### S-04.*?(?=## Failure scenes)", "", read(self.intent)))
        edit(self.intent, "# Intent v1:", "# Intent v2:")
        shutil.copy(self.said, os.path.join(self.proj, "raw", "utterances", "intent-v2.txt"))
        shutil.copy(self.intent, os.path.join(self.proj, "raw", "intent-versions", "INTENT-v2.md"))
        write(os.path.join(self.proj, "raw", "confirmations", "intent-v2.json"), json.dumps({
            "schema": "ldl-intent-confirmation-v1", "version": 2, "intent_sha256": sha(self.intent),
            "confirmed_by": "stand-in", "utterance_file": "raw/utterances/intent-v2.txt",
            "utterance_sha256": sha(self.said), "confirmed_at": "2026-01-03T00:00:00Z"}))
        self.fails("P2", "S-04", "intent.py", "verify", self.proj)
        self.lint_fails("P2", "S-04")


class StandInOnHumanModeTests(Case):
    STAGE = "confirmed"

    def test_stand_in_cannot_confirm_when_the_previous_mode_is_human(self):
        code, out = self.confirm_v2("stand-in")
        self.assertEqual(1, code, out)
        self.assertRegex(out, r"(?m)^P2 .*Acceptance mode")


# ------------------------------------------------- P3 verdict reconciliation
class VerdictTests(Case):
    STAGE = "verified"

    def setUp(self):
        super().setUp()
        self.path = os.path.join(self.proj, "evidence", "verdicts.json")

    def change(self, mutate):
        record = json.loads(read(self.path))
        mutate(record)
        write(self.path, json.dumps(record))

    def test_valid_verdicts_pass(self):
        self.lint_passes()

    def test_confirmed_project_without_verdicts_passes(self):
        shutil.rmtree(os.path.join(self.proj, "evidence"))
        os.makedirs(os.path.join(self.proj, "evidence"))
        self.lint_passes()

    def test_stale_verdicts_after_a_new_intent_version(self):
        code, out = self.confirm_v2("human")
        self.assertEqual(0, code, out)
        self.lint_fails("P3", "stale")
        self.assertEqual("BUILDING", self.state()[0])

    def test_item_coverage(self):
        self.change(lambda r: r["items"].pop(1))
        self.lint_fails("P3", "S-02")
        write_verdicts(self.proj)
        self.change(lambda r: r["items"].append(dict(r["items"][0])))
        self.lint_fails("P3", "S-01")
        write_verdicts(self.proj)
        self.change(lambda r: r["items"].append(dict(r["items"][0], id="S-09")))
        self.lint_fails("P3", "S-09")
        write_verdicts(self.proj)
        self.change(lambda r: r["items"].pop())
        self.lint_fails("P3", "N-01")

    def test_verdict_tokens(self):
        for token in ["pass", "OK", "PARTIAL", "", None, 1]:
            self.change(lambda r: r["items"][0].update(verdict=token))
            self.lint_fails("P3", "S-01")

    def test_pass_needs_evidence(self):
        self.change(lambda r: r["items"][0].update(evidence=[]))
        self.lint_fails("P3", "S-01")
        self.change(lambda r: r["items"][0].update(verdict="UNVERIFIED"))
        self.lint_passes()

    def test_evidence_must_be_a_real_non_empty_file_inside_evidence(self):
        write(os.path.join(self.proj, "work", "maker-report.md"), "all good\n")
        write(os.path.join(self.proj, "product", "wc_lite.py"), "print(12)\n")
        write(os.path.join(self.proj, "evidence", "empty.log"), "")
        os.makedirs(os.path.join(self.proj, "evidence", "folder"))
        outside = os.path.join(self.tmp, "outside.log")
        write(outside, "from elsewhere\n")
        bad = ["evidence/missing.log", "evidence/empty.log", "evidence/folder", "work/maker-report.md",
               "evidence/../product/wc_lite.py", "../../../outside.log", outside, "evidence/verdicts.json",
               "", 7, None, "evidence/\x00S-01.log", "evidence/" + "a" * 5000]
        for value in bad:
            self.change(lambda r: r["items"][0].update(evidence=[value]))
            self.lint_fails("P3", "S-01")

    def test_evidence_symlink_cannot_escape_the_project(self):
        outside = os.path.join(self.tmp, "outside.log")
        write(outside, "from elsewhere\n")
        try:
            os.symlink(outside, os.path.join(self.proj, "evidence", "link.log"))
            os.symlink(self.tmp, os.path.join(self.proj, "evidence", "dir"), target_is_directory=True)
        except OSError:
            self.skipTest("symlinks unavailable")
        for value in ["evidence/link.log", "evidence/dir/outside.log"]:
            self.change(lambda r: r["items"][0].update(evidence=[value]))
            self.lint_fails("P3", "S-01")

    def test_verifier_must_not_be_the_maker_or_the_facilitator(self):
        for name in ["maker", "Maker-2", "the-MAKER-session", "facilitator", "Facilitator", "", None, 3,
                     "m-a-k-e-r", "ma_ker-1", "co-facilitator", "faci_litator2", "Verifier", "verifier one",
                     "verifier" + chr(233), "v" * 65, "-verifier", "verifier\n"]:
            self.change(lambda r: r.update(verifier=name))
            self.lint_fails("P3", "verifier")
        for name in ["verifier-2", "v", "fresh_context_01"]:
            self.change(lambda r: r.update(verifier=name))
            self.lint_passes()

    def test_g_unknown_keys_and_duplicate_evidence_are_refused(self):
        original = read(self.path)
        for mutate in [lambda r: r.update(maker_note="all scenes pass"),
                       lambda r: r["items"][0].update(confidence="high"),
                       lambda r: r["items"][0].update(evidence=["evidence/S-01.log", "evidence/S-01.log"]),
                       lambda r: r["items"][0].update(evidence=["evidence/S-01.log", "evidence/./S-01.log"]),
                       lambda r: r.update(out_of_scene=[{"summary": "x", "evidence": [], "breaks": "", "more": 1}]),
                       lambda r: r.update(method_substitutions=[{"id": "N-01", "note": "x", "more": 1}])]:
            write(self.path, original)
            self.change(mutate)
            self.lint_fails("P3", "verdicts.json")
        write(self.path, original)
        self.lint_passes()

    def test_g_the_verdict_file_is_never_its_own_evidence_even_through_a_hard_link(self):
        try:
            os.link(self.path, os.path.join(self.proj, "evidence", "proof.json"))
        except OSError:
            self.skipTest("hard links unavailable")
        self.change(lambda r: r["items"][0].update(evidence=["evidence/proof.json"]))
        self.lint_fails("P3", "own evidence")

    def test_b2_verdicts_cannot_predate_the_confirmation(self):
        self.change(lambda r: r.update(verified_at="2026-01-02T03:04:05Z"))
        self.lint_fails("P3", "earlier")

    def test_schema_and_shape(self):
        original = read(self.path)
        for mutate in [lambda r: r.update(schema="ldl-verdicts-v0"), lambda r: r.update(items={}),
                       lambda r: r.update(items=["S-01"]), lambda r: r.pop("items"),
                       lambda r: r.update(verified_at="2999-01-01T00:00:00Z"),
                       lambda r: r.update(out_of_scene="none"), lambda r: r.update(out_of_scene=[{"summary": 1}]),
                       lambda r: r.update(out_of_scene=[{"summary": "x", "evidence": ["work/x"], "breaks": ""}]),
                       lambda r: r.update(method_substitutions=[{"id": "S-77", "note": "x"}]),
                       lambda r: r.pop("intent_sha256")]:
            write(self.path, original)
            self.change(mutate)
            self.lint_fails("P3", "verdicts.json")
        for text in ["{not json", "[]", "null", "7", ""]:
            write(self.path, text)
            self.lint_fails("P3", "verdicts.json")
            self.assertEqual("UNKNOWN", self.state()[0])
        with open(self.path, "wb") as handle:
            handle.write(b"\xff\xfe\x00")
        self.lint_fails("P3", "verdicts.json")

    def test_out_of_scene_and_substitutions_pass_when_well_formed(self):
        self.change(lambda r: r.update(
            out_of_scene=[{"summary": "crash on a 2 GB file", "evidence": ["evidence/S-04.log"], "breaks": "2"}],
            method_substitutions=[{"id": "N-01", "note": "used a byte compare instead of sha256"}]))
        self.lint_passes()


# ------------------------------------------------- P4 showcase consistency
class ShowcaseTests(Case):
    STAGE = "shown"

    def test_valid_showcase_passes(self):
        self.lint_passes()
        self.passes("delivery.py", "reconcile", self.proj)

    def test_reconcile_needs_verdicts_and_a_written_showcase(self):
        fresh = os.path.join(stage("human", "confirmed"), PROJECT)
        self.fails("P3", "verdicts.json", "delivery.py", "reconcile", fresh)
        verified = os.path.join(stage("human", "verified"), PROJECT)
        self.fails("P4", "skeleton", "delivery.py", "reconcile", verified)
        unconfirmed = os.path.join(stage("human", "intent"), PROJECT)
        self.fails("P2", "no confirmation", "delivery.py", "reconcile", unconfirmed)

    def test_numbered_sections_and_records_are_required(self):
        for number in range(1, 8):
            write(self.showcase, re.sub(r"(?m)^## %d\..*\n" % number, "", SHOWCASE))
            self.lint_fails("P4", "## %d." % number)
        write(self.showcase, SHOWCASE.replace("## Records\n", "### Records\n"))
        self.lint_fails("P4", "Records")
        write(self.showcase, SHOWCASE + "\n## 8. Afterword\nThanks.\n")
        self.lint_fails("P4", "Records")
        write(self.showcase, SHOWCASE.replace("## 3. Checked", "## 2. Checked"))
        self.lint_fails("P4", "## 2.")

    def test_records_cover_every_id_exactly_once(self):
        write(self.showcase, SHOWCASE.replace("- S-02: PASS | evidence/S-02.log\n", ""))
        self.lint_fails("P4", "S-02")
        write(self.showcase, SHOWCASE + "- S-02: PASS | evidence/S-02.log\n")
        self.lint_fails("P4", "S-02")
        write(self.showcase, SHOWCASE + "- S-09: PASS | evidence/S-09.log\n")
        self.lint_fails("P4", "S-09")
        write(self.showcase, SHOWCASE.replace("- N-01: PASS | evidence/N-01.log\n", ""))
        self.lint_fails("P4", "N-01")
        write(self.showcase, SHOWCASE + "- everything else: fine\n")
        self.lint_fails("P4", "Records")

    def test_unverified_can_never_be_shown_as_pass(self):
        write_verdicts(self.proj, {"S-03": "UNVERIFIED"})
        self.lint_fails("P4", "S-03")
        self.fails("P4", "S-03", "delivery.py", "reconcile", self.proj)
        edit(self.showcase, "- S-03: PASS", "- S-03: UNVERIFIED")
        self.lint_passes()

    def test_fail_can_never_be_shown_as_pass(self):
        write_verdicts(self.proj, {"N-01": "FAIL"})
        self.lint_fails("P4", "N-01")

    def test_records_in_a_code_fence_or_comment_do_not_count(self):
        write(self.showcase, SHOWCASE.replace("- S-02: PASS | evidence/S-02.log\n",
                                              "<!--\n- S-02: PASS | evidence/S-02.log\n-->\n"))
        self.lint_fails("P4", "S-02")
        write(self.showcase, SHOWCASE.replace("- S-02: PASS | evidence/S-02.log\n",
                                              "```\n- S-02: PASS | evidence/S-02.log\n```\n"))
        self.lint_fails("P4", "Records")

    def test_d_every_line_in_records_follows_the_grammar(self):
        write_verdicts(self.proj, {"N-01": "FAIL"})
        honest = SHOWCASE.replace("- N-01: PASS", "- N-01: FAIL")
        write(self.showcase, honest)
        self.lint_passes()
        for decoy in ["* N-01: PASS | evidence/N-01.log", "+ N-01: PASS", "1. N-01: PASS", "| N-01 | PASS |",
                      "  - N-01: PASS | evidence/N-01.log", "-N-01: PASS", "- N-01 : PASS", "N-01: PASS",
                      "Everything passed.", "- N-01: PASS|x", "- S-01: OK", "> - N-01: PASS", "\t- N-01: PASS"]:
            write(self.showcase, honest + decoy + "\n")
            self.lint_fails("P4", "Records")
        write(self.showcase, honest + "\n\n")
        self.lint_passes()

    def test_records_free_text_cannot_carry_another_verdict(self):
        write_verdicts(self.proj, {"N-01": "UNVERIFIED"})
        line = "- N-01: UNVERIFIED | evidence/N-01.log"
        base = SHOWCASE.replace("- N-01: PASS | evidence/N-01.log", line)
        for text in ["PASS", "evidence/N-01.log PASS", "checked, PASS.", "(PASS)", "FAIL then PASS", "now ACCEPT",
                     "NOT_CHECKED"]:
            write(self.showcase, base.replace(line, "- N-01: UNVERIFIED | " + text))
            self.lint_fails("P4", "N-01")
        for text in ["evidence/PASS.log", "evidence/N-01.log, still UNVERIFIED", "did not pass or fail a check",
                     "evidence/FAIL-cases/N-01.log and PASS.txt"]:
            write(self.showcase, base.replace(line, "- N-01: UNVERIFIED | " + text))
            self.lint_passes()
        write(self.showcase, SHOWCASE.replace("This is the first showing.", "This is the first showing.\n```"))
        self.lint_fails("P4", "Records")

    def test_internal_ids_stay_out_of_the_people_facing_part(self):
        write(self.showcase, SHOWCASE.replace("Scene 1: works.", "Scene 1 (S-01): works."))
        self.lint_fails("P4", "S-01")
        write(self.showcase, SHOWCASE.replace("Condition 1: holds.", "N-01 holds."))
        self.lint_fails("P4", "N-01")
        write(self.showcase, SHOWCASE.replace("python3 product/wc_lite.py FILE",
                                              "```\npython3 product/wc_lite.py S-02.txt\n```"))
        self.lint_fails("P4", "S-02")

    def test_written_showcase_without_verdicts_fails(self):
        os.remove(os.path.join(self.proj, "evidence", "verdicts.json"))
        self.lint_fails("P4", "verdicts.json")

    def test_missing_showcase_file(self):
        os.remove(self.showcase)
        self.fails("P4", "SHOWCASE.md", "delivery.py", "reconcile", self.proj)


# ------------------------------------------------------- P5 and acceptance
class AcceptanceTests(Case):
    STAGE = "shown"

    def accept(self, **kwargs):
        record = acceptance_input(self.tmp, **kwargs)
        return run("delivery.py", "accept", self.proj, "--record", record, "--utterance", self.said)

    def refused(self, rule, needle, **kwargs):
        record = acceptance_input(self.tmp, **kwargs)
        out = self.fails(rule, needle, "delivery.py", "accept", self.proj, "--record", record,
                         "--utterance", self.said)
        self.assertFalse(os.path.exists(os.path.join(self.proj, "raw", "acceptance")), out)
        return out

    def stored(self, number=1):
        return os.path.join(self.proj, "raw", "acceptance", "round-%d.json" % number)

    def test_accept_stores_a_bound_record(self):
        code, out = self.accept(feedback=[{"id": "FB-1-01", "class": "limit-accepted", "text": "Slow is fine."}])
        self.assertEqual(0, code, out)
        record = json.loads(read(self.stored()))
        self.assertEqual({"schema", "round", "judged_by", "intent_sha256", "showcase_sha256", "verdicts",
                          "feedback", "utterance_file", "utterance_sha256", "judged_at"}, set(record))
        self.assertEqual("ldl-acceptance-v1", record["schema"])
        self.assertEqual(1, record["round"])
        self.assertEqual(sha(self.intent), record["intent_sha256"])
        self.assertEqual(sha(self.showcase), record["showcase_sha256"])
        self.assertEqual(sha(self.said), record["utterance_sha256"])
        self.assertEqual(read(self.said), read(os.path.join(self.proj, record["utterance_file"])))
        self.assertEqual("DELIVERED", self.state()[0])
        self.lint_passes()

    def test_accept_refuses_when_reconcile_fails(self):
        write_verdicts(self.proj, {"S-03": "UNVERIFIED"})
        self.refused("P4", "S-03")

    def test_accept_refuses_a_stand_in_on_a_human_mode_intent(self):
        self.refused("P5", "stand-in", judged_by="stand-in")

    def test_accept_validates_the_judgement(self):
        self.refused("P5", "S-04", scenes=SCENES[:3])
        self.refused("P5", "S-09", scenes=SCENES + ["S-09"])
        self.refused("P5", "S-01", scenes=SCENES + ["S-01"])
        self.refused("P5", "N-01", scenes=SCENES + ["N-01"])
        self.refused("P5", "S-02", overrides={"S-02": "OK"})
        self.refused("P5", "judged_by", judged_by="owner")
        self.refused("P5", "FB-1-01", feedback=[{"id": "FB-1-01", "class": "bug", "text": "x"}])
        self.refused("P5", "FB-2-01", feedback=[{"id": "FB-2-01", "class": "defect", "text": "x"}])
        self.refused("P5", "FB-1-01", feedback=[{"id": "FB-1-01", "class": "defect", "text": ""}])
        self.refused("P5", "FB-1-01", feedback=[{"id": "FB-1-01", "class": "defect", "text": "a"},
                                                {"id": "FB-1-01", "class": "taste", "text": "b"}])
        self.refused("P5", "feedback", feedback=["FB-1-01"])

    def test_accept_refuses_caller_supplied_bindings_and_malformed_input(self):
        path = acceptance_input(self.tmp)
        record = json.loads(read(path))
        record["showcase_sha256"] = "0" * 64
        write(path, json.dumps(record))
        self.fails("P5", "showcase_sha256", "delivery.py", "accept", self.proj, "--record", path,
                   "--utterance", self.said)
        for text in ["{not json", "[]", "null", ""]:
            write(path, text)
            self.fails("P5", "", "delivery.py", "accept", self.proj, "--record", path, "--utterance", self.said)
        self.fails("P5", "", "delivery.py", "accept", self.proj, "--record", os.path.join(self.tmp, "none"),
                   "--utterance", self.said)
        self.assertFalse(os.path.exists(os.path.join(self.proj, "raw", "acceptance")))

    def test_accept_needs_a_real_utterance(self):
        write(self.said, "")
        self.refused("P5", "utterance")

    def test_accept_stores_nothing_when_the_baseline_cannot_be_updated(self):
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            self.skipTest("root writes everywhere")
        before = tree(self.proj)
        os.chmod(os.path.join(self.ws, "logs"), 0o555)
        code, out = self.accept()
        os.chmod(os.path.join(self.ws, "logs"), 0o755)
        self.assertEqual(1, code, out)
        self.assertRegex(out, r"(?m)^P5 .*nothing stored.*lint-state")
        self.assertEqual(before, tree(self.proj))
        self.assertEqual("READY_TO_SHOW", self.state()[0])
        self.assertEqual(0, self.accept()[0])
        self.assertEqual("DELIVERED", self.state()[0])
        self.lint_passes()

    def test_rounds_are_numbered_and_never_overwritten(self):
        self.assertEqual(0, self.accept(overrides={"S-02": "REVISE"}, feedback=[
            {"id": "FB-1-01", "class": "defect", "text": "The error line is missing."}])[0])
        first = read(self.stored(1))
        self.assertEqual("IN_FEEDBACK", self.state()[0])
        edit(self.showcase, "This is the first showing.", "The error line is back.")
        edit(self.showcase, "- N-01: PASS | evidence/N-01.log\n",
             "- N-01: PASS | evidence/N-01.log\n- FB-1-01: applied\n")
        code, out = self.accept()
        self.assertEqual(0, code, out)
        self.assertEqual(first, read(self.stored(1)))
        self.assertEqual(2, json.loads(read(self.stored(2)))["round"])
        self.assertEqual("DELIVERED", self.state()[0])
        self.lint_passes()

    def test_feedback_items_need_answers_in_the_next_showcase(self):
        feedback = [{"id": "FB-1-01", "class": "defect", "text": "The error line is missing."},
                    {"id": "FB-1-02", "class": "scope", "text": "Also count lines."}]
        self.assertEqual(0, self.accept(overrides={"S-02": "REVISE"}, feedback=feedback)[0])
        self.lint_passes()
        edit(self.showcase, "This is the first showing.", "Both points are answered below.")
        self.lint_fails("P4", "FB-1-01")
        self.lint_fails("P4", "FB-1-02")
        answered = read(self.showcase) + "- FB-1-01: applied\n"
        write(self.showcase, answered)
        self.lint_fails("P4", "FB-1-02")
        self.fails("P4", "FB-1-02", "delivery.py", "accept", self.proj, "--record",
                   acceptance_input(self.tmp), "--utterance", self.said)
        write(self.showcase, answered + "- FB-1-02: not applied\n")
        self.lint_fails("P4", "FB-1-02")
        write(self.showcase, answered + "- FB-1-02: not applied | line counts wait for the next project\n")
        self.lint_passes()
        write(self.showcase, read(self.showcase) + "- FB-1-01: applied\n")
        self.lint_fails("P4", "FB-1-01")
        for second in ["not applied | applied", "not applied | applied after all", "not applied | PASS"]:
            write(self.showcase, answered.replace("- FB-1-01: applied", "- FB-1-01: applied | not applied")
                  + "- FB-1-02: %s\n" % second)
            self.lint_fails("P4", "FB-1-01")
            self.lint_fails("P4", "FB-1-02")
        write(self.showcase, answered.replace("- FB-1-01: applied", "- FB-1-01: applied | see scene 2")
              + "- FB-1-02: not applied | it cannot be applied within the limit\n")
        self.lint_passes()
        write(self.showcase, answered + "- FB-1-02: applied\n- FB-1-03: applied\n")
        self.lint_fails("P4", "FB-1-03")

    def test_a1_deleting_a_later_round_does_not_restore_delivery(self):
        self.assertEqual(0, self.accept()[0])
        self.assertEqual("DELIVERED", self.state()[0])
        self.assertEqual(0, self.accept(overrides={"S-02": "REVISE"})[0])
        self.assertEqual("IN_FEEDBACK", self.state()[0])
        second = json.loads(read(self.stored(2)))
        os.remove(self.stored(2))
        os.remove(os.path.join(self.proj, second["utterance_file"]))
        state, report = self.state()
        self.assertEqual("UNKNOWN", state)
        self.assertTrue(any(item.startswith("W4 ") and "round-2.json" in item for item in report["findings"]), report)
        self.lint_fails("W4", "round-2.json")
        self.fails("W4", "round-2.json", "delivery.py", "reconcile", self.proj)
        code, out = self.accept()
        self.assertEqual(1, code, out)

    def test_a2_status_and_reconcile_see_raw_tampering_without_writing(self):
        write(os.path.join(self.proj, "raw", "interview.md"), "IV-01 count words\n")
        self.assertEqual(0, self.accept()[0])
        self.lint_passes()
        write(os.path.join(self.proj, "raw", "interview.md"), "IV-01 count lines\n")
        before = tree(self.ws)
        state, report = self.state()
        self.assertEqual("UNKNOWN", state)
        self.assertTrue(any(item.startswith("W4 ") and "interview.md" in item for item in report["findings"]), report)
        self.fails("W4", "interview.md", "delivery.py", "reconcile", self.proj)
        self.assertEqual(before, tree(self.ws))
        write(os.path.join(self.proj, "raw", "interview.md"), "IV-01 count words\n")
        self.assertEqual("DELIVERED", self.state()[0])
        os.remove(os.path.join(self.proj, "raw", "confirmations", "intent-v1.json"))
        self.assertEqual("UNKNOWN", self.state()[0])

    def test_a3_missing_baseline_needs_an_explicit_rebaseline(self):
        self.assertEqual(0, self.accept()[0])
        state_file = os.path.join(self.ws, "logs", ".lint-state.json")
        log = os.path.join(self.ws, "logs", "log.md")
        for wipe in [lambda: os.remove(state_file), lambda: write(state_file, '{"raw": {}, "grow": {}}')]:
            wipe()
            self.assertEqual("UNKNOWN", self.state()[0])
            self.fails("W4", "baseline", "delivery.py", "reconcile", self.proj)
            self.lint_fails("W4", "round-1.json")
            self.lint_fails("W4", "intent-v1.json")
            lines = len(read(log).splitlines())
            out = self.passes("lint.py", self.ws, "--rebaseline")
            self.assertIn("LINT PASS", out)
            added = read(log).splitlines()[lines:]
            self.assertEqual(1, len(added), added)
            self.assertRegex(added[0], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z .*rebaseline")
            self.lint_passes()
            self.assertEqual("DELIVERED", self.state()[0])

    def test_a3_a_hand_made_record_is_not_in_the_baseline(self):
        self.assertEqual(0, self.accept(overrides={"S-02": "REVISE"})[0])
        first = json.loads(read(self.stored(1)))
        shutil.copy(os.path.join(self.proj, first["utterance_file"]),
                    os.path.join(self.proj, "raw", "utterances", "acceptance-round-2.txt"))
        forged = dict(first, round=2, verdicts=[{"id": s, "verdict": "ACCEPT"} for s in SCENES],
                      utterance_file="raw/utterances/acceptance-round-2.txt")
        write(self.stored(2), json.dumps(forged))
        self.assertEqual("UNKNOWN", self.state()[0])
        self.lint_fails("W4", "round-2.json")

    def test_rebaseline_names_the_log_when_the_log_is_the_problem(self):
        log = os.path.join(self.ws, "logs", "log.md")
        state = read(os.path.join(self.ws, "logs", ".lint-state.json"))
        os.remove(log)
        os.makedirs(log)
        out = self.fails("W5", "logs/log.md", "lint.py", self.ws, "--rebaseline")
        self.assertNotIn("W4 logs/.lint-state.json", out)
        self.assertEqual(state, read(os.path.join(self.ws, "logs", ".lint-state.json")))

    def test_rebaseline_is_refused_outside_a_v1_workspace(self):
        write(os.path.join(self.ws, ".ldl-version"), "0.7.0\n")
        self.fails("W7", V070, "lint.py", self.ws, "--rebaseline")
        self.assertEqual(2, run("lint.py", self.ws, "--frobnicate")[0])

    def test_b1_a_round_cannot_replay_another_rounds_utterance(self):
        self.assertEqual(0, self.accept(overrides={"S-02": "REVISE"})[0])
        self.assertEqual(0, self.accept()[0])
        first, second = json.loads(read(self.stored(1))), json.loads(read(self.stored(2)))
        write(self.stored(2), json.dumps(dict(second, utterance_file=first["utterance_file"],
                                              utterance_sha256=first["utterance_sha256"])))
        self.lint_fails("P5", "acceptance-round-2")
        self.assertEqual("UNKNOWN", self.state()[0])

    def test_b2_rounds_cannot_go_back_in_time(self):
        self.assertEqual(0, self.accept(overrides={"S-02": "REVISE"})[0])
        self.assertEqual(0, self.accept()[0])
        confirmation = os.path.join(self.proj, "raw", "confirmations", "intent-v1.json")
        first, second = json.loads(read(self.stored(1))), json.loads(read(self.stored(2)))
        write(self.stored(1), json.dumps(dict(first, judged_at="2020-01-01T00:00:00Z")))
        self.lint_fails("P5", "earlier than the confirmation")
        write(confirmation, json.dumps(dict(json.loads(read(confirmation)), confirmed_at="2019-01-01T00:00:00Z")))
        write(self.stored(1), json.dumps(dict(first, judged_at="2021-01-01T00:00:00Z")))
        write(self.stored(2), json.dumps(dict(second, judged_at="2020-06-01T00:00:00Z")))
        self.lint_fails("P5", "earlier than round 1")

    def test_forged_acceptance_records_fail(self):
        self.assertEqual(0, self.accept()[0])
        self.lint_passes()
        original = read(self.stored())
        record = json.loads(original)
        forged = [dict(record, schema="x"), dict(record, round=2), dict(record, judged_by="stand-in"),
                  dict(record, judged_by="owner"), dict(record, intent_sha256="0" * 64),
                  dict(record, utterance_sha256="0" * 64), dict(record, judged_at="2999-01-01T00:00:00Z"),
                  dict(record, verdicts=record["verdicts"][:3]), dict(record, verdicts="all fine"),
                  dict(record, utterance_file="raw/utterances/none.txt"), dict(record, showcase_sha256=5),
                  dict(record, feedback=[{"id": "FB-9-01", "class": "defect", "text": "x"}])]
        for item in forged:
            write(self.stored(), json.dumps(item))
            self.lint_fails("P5", "round-1.json")
            self.assertNotIn(self.state()[0], ("DELIVERED", "STAND_IN_DELIVERED"))
        for text in ["{not json", "[]", "null", ""]:
            write(self.stored(), text)
            self.lint_fails("P5", "round-1.json")
            self.assertEqual("UNKNOWN", self.state()[0])
        write(self.stored(), original)
        self.lint_passes()
        shutil.copy(self.stored(), self.stored(3))
        self.lint_fails("P5", "round")


# ------------------------------------------------------------------ status
class StatusTests(Case):
    STAGE = "shown"

    def accept(self, **kwargs):
        record = acceptance_input(self.tmp, **kwargs)
        code, out = run("delivery.py", "accept", self.proj, "--record", record, "--utterance", self.said)
        self.assertEqual(0, code, out)

    def at(self, name):
        code, out = run("delivery.py", "status", os.path.join(stage("human", name), PROJECT), "--format", "json")
        return json.loads(out)["state"]

    def test_states_before_acceptance(self):
        self.assertEqual("NOT_CONFIRMED", self.at("fresh"))
        self.assertEqual("NOT_CONFIRMED", self.at("intent"))
        self.assertEqual("BUILDING", self.at("confirmed"))
        self.assertEqual("READY_TO_SHOW", self.at("verified"))
        self.assertEqual("READY_TO_SHOW", self.at("shown"))
        write_verdicts(self.proj, {"S-02": "FAIL"})
        self.assertEqual("VERIFYING", self.state()[0])
        write_verdicts(self.proj, {"S-02": "UNVERIFIED"})
        self.assertEqual("READY_TO_SHOW", self.state()[0])

    def test_edited_intent_is_unknown_not_a_guess(self):
        edit(self.intent, "It prints 12.", "It prints about 12.")
        state, report = self.state()
        self.assertEqual("UNKNOWN", state)
        self.assertTrue(any(item.startswith("P2 ") for item in report["findings"]), report)

    def test_revise_means_in_feedback(self):
        self.accept(overrides={"S-03": "REVISE"})
        self.assertEqual("IN_FEEDBACK", self.state()[0])

    def test_not_intended_means_in_feedback(self):
        self.accept(overrides={"S-03": "NOT_INTENDED", "S-01": "NOT_CHECKED"})
        state, report = self.state()
        self.assertEqual("IN_FEEDBACK", state)
        self.assertEqual(["S-01"], report["for_the_human_to_check"])

    def test_acceptance_bound_to_an_older_showcase_is_in_feedback(self):
        self.accept()
        self.assertEqual("DELIVERED", self.state()[0])
        edit(self.showcase, "Nothing was left out.", "Nothing was left out at all.")
        self.assertEqual("IN_FEEDBACK", self.state()[0])

    def test_acceptance_bound_to_an_older_intent_is_in_feedback(self):
        self.accept()
        code, out = self.confirm_v2("human")
        self.assertEqual(0, code, out)
        self.assertEqual("IN_FEEDBACK", self.state()[0])

    def test_not_checked_blocks_delivery_and_is_listed(self):
        self.accept(overrides={"S-02": "NOT_CHECKED"})
        state, report = self.state()
        self.assertEqual("READY_TO_SHOW", state)
        self.assertEqual(["S-02"], report["for_the_human_to_check"])
        code, out = run("delivery.py", "status", self.proj)
        self.assertIn("for the human to check: S-02", out)

    def test_invisible_condition_must_pass_or_be_accepted_unverified_by_a_human(self):
        write_verdicts(self.proj, {"N-01": "UNVERIFIED"})
        edit(self.showcase, "- N-01: PASS", "- N-01: UNVERIFIED")
        self.accept()
        state, report = self.state()
        self.assertEqual("READY_TO_SHOW", state)
        self.assertTrue(any("N-01" in item for item in report["blocked_by"]), report)
        edit(self.intent, "- Source: IV-04\n", "- Source: IV-04\n- Accepted unverified: yes\n")
        code, out = self.confirm_v2("human", scene_change=False)
        self.assertEqual(0, code, out)
        write_verdicts(self.proj, {"N-01": "UNVERIFIED"})
        edit(self.showcase, "Nothing was left out.", "One condition was accepted unchecked.")
        self.accept()
        self.assertEqual("DELIVERED", self.state()[0])
        self.lint_passes()

    def test_failed_invisible_condition_blocks_delivery(self):
        write_verdicts(self.proj, {"N-01": "FAIL"})
        edit(self.showcase, "- N-01: PASS", "- N-01: FAIL")
        self.accept()
        self.assertEqual("VERIFYING", self.state()[0])

    def test_j_human_accepting_a_verifier_fail_is_delivered_but_listed(self):
        write_verdicts(self.proj, {"S-02": "FAIL"})
        edit(self.showcase, "- S-02: PASS", "- S-02: FAIL")
        self.accept()
        state, report = self.state()
        self.assertEqual("DELIVERED", state)
        self.assertEqual(["S-02"], report["accepted_despite_verifier_fail"])
        code, out = run("delivery.py", "status", self.proj)
        self.assertIn("accepted despite verifier FAIL: S-02", out)

    def test_k_status_of_dot_names_the_project_folder(self):
        code, out = run("delivery.py", "status", ".", cwd=self.proj)
        self.assertEqual(0, code, out)
        self.assertIn("# Status: 2026-01-01_wc", out)
        code, out = run("delivery.py", "status", ".", "--format", "json", cwd=self.proj)
        self.assertEqual("2026-01-01_wc", json.loads(out)["project"])

    def test_verdict_file_without_a_binding_is_unknown_not_building(self):
        path = os.path.join(self.proj, "evidence", "verdicts.json")
        record = json.loads(read(path))
        del record["intent_sha256"]
        write(path, json.dumps(record))
        self.assertEqual("UNKNOWN", self.state()[0])

    def test_status_is_read_only(self):
        self.accept()
        tool = os.path.join(self.ws, "tools", "delivery.py")
        self.assertFalse(os.path.exists(os.path.join(self.ws, "tools", "__pycache__")))
        before = tree(self.ws)
        for fmt in ["md", "json"]:
            code, out = run(tool, "status", self.proj, "--format", fmt)
            self.assertEqual(0, code, out)
        self.assertEqual(before, tree(self.ws))

    def test_markdown_report_names_the_state_and_its_limits(self):
        self.accept()
        code, out = run("delivery.py", "status", self.proj)
        self.assertEqual(0, code, out)
        self.assertIn("state: DELIVERED", out)
        self.assertIn("human acceptance: ACCEPTED", out)
        self.assertIn("not identity authentication", out)

    def test_status_of_a_missing_project_is_unknown(self):
        code, out = run("delivery.py", "status", os.path.join(self.tmp, "none"), "--format", "json")
        self.assertEqual(1, code, out)
        self.assertEqual("UNKNOWN", json.loads(out)["state"])


class StandInDeliveryTests(Case):
    STAGE = "delivered"
    MODE = "stand-in"

    def test_stand_in_acceptance_is_never_a_human_delivery(self):
        state, report = self.state()
        self.assertEqual("STAND_IN_DELIVERED", state)
        self.assertEqual("NOT_RUN", report["human_acceptance"])
        code, out = run("delivery.py", "status", self.proj)
        self.assertEqual(0, code, out)
        self.assertIn("state: STAND_IN_DELIVERED", out)
        self.assertIn("human acceptance: NOT_RUN", out)
        self.assertNotIn("state: DELIVERED", out)
        self.lint_passes()

    def test_human_judgement_after_the_stand_in_takes_over(self):
        record = acceptance_input(self.tmp, judged_by="human")
        self.passes("delivery.py", "accept", self.proj, "--record", record, "--utterance", self.said)
        state, report = self.state()
        self.assertEqual("DELIVERED", state)
        self.assertEqual("ACCEPTED", report["human_acceptance"])
        self.lint_passes()



class StandInShownTests(Case):
    STAGE = "shown"
    MODE = "stand-in"

    def test_j_stand_in_accepting_what_the_verifier_did_not_pass_is_blocked(self):
        for verdict, fallback in [("UNVERIFIED", "READY_TO_SHOW"), ("FAIL", "VERIFYING")]:
            write_verdicts(self.proj, {"S-02": verdict})
            write(self.showcase, SHOWCASE.replace("- S-02: PASS", "- S-02: " + verdict)
                  + "\n" * (verdict == "FAIL"))
            record = acceptance_input(self.tmp, judged_by="stand-in")
            self.passes("delivery.py", "accept", self.proj, "--record", record, "--utterance", self.said)
            state, report = self.state()
            self.assertEqual(fallback, state)
            self.assertTrue(any("S-02" in item and verdict in item for item in report["blocked_by"]), report)
            self.assertEqual("NOT_RUN", report["human_acceptance"])

    def test_stand_in_not_checked_items_go_to_the_human(self):
        record = acceptance_input(self.tmp, judged_by="stand-in", overrides={"S-04": "NOT_CHECKED"})
        self.passes("delivery.py", "accept", self.proj, "--record", record, "--utterance", self.said)
        state, report = self.state()
        self.assertNotIn(state, ("DELIVERED", "STAND_IN_DELIVERED"))
        self.assertEqual(["S-04"], report["for_the_human_to_check"])


class HumanDeliveryTests(Case):
    STAGE = "delivered"

    def test_composed_human_path_is_delivered_and_lint_clean(self):
        self.assertEqual("DELIVERED", self.state()[0])
        self.lint_passes()
        self.passes("intent.py", "verify", self.proj)
        self.passes("delivery.py", "reconcile", self.proj)

    def test_missing_documents_are_unknown_never_delivered(self):
        for name in ["SHOWCASE.md", "INTENT.md"]:
            kept = read(os.path.join(self.proj, name))
            os.remove(os.path.join(self.proj, name))
            state, report = self.state()
            self.assertEqual("UNKNOWN", state)
            self.assertTrue(any(name in item for item in report["findings"]), report)
            write(os.path.join(self.proj, name), kept)
        self.assertEqual("DELIVERED", self.state()[0])

    def test_relabelling_the_judge_on_a_human_mode_intent_is_caught(self):
        path = os.path.join(self.proj, "raw", "acceptance", "round-1.json")
        record = json.loads(read(path))
        record["judged_by"] = "stand-in"
        write(path, json.dumps(record))
        self.lint_fails("P5", "stand-in")
        self.assertEqual("UNKNOWN", self.state()[0])


if __name__ == "__main__":
    unittest.main()
