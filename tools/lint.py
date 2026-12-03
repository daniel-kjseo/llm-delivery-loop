#!/usr/bin/env python3
"""LDL v1.0 workspace lint (stdlib only). Exit 0 = pass, 1 = fail.

  lint.py [WORKSPACE]               whole-workspace verdict (default: current folder)
  lint.py [WORKSPACE] --rebaseline  record the files on disk as the new W4/W5
                                    baseline, note it in logs/log.md, then lint
  lint.py --selftest                plant hostile fixtures one at a time in a
                                    temporary workspace and fail unless each
                                    verdict is exact

One finding per line, prefixed with its rule code.

  W1 links        every relative link reachable from index.md resolves
  W2 orphans      root documents, wiki pages and each project's INTENT.md,
                  SHOWCASE.md and FEEDBACK.md are reachable from index.md
                  (project work/, evidence/, product/, raw/ and the root raw/,
                  templates/, tools/ are neither crawled nor required)
  W3 naming       projects/ and its project folders are real folders, named
                  YYYY-MM-DD_<name>
  W4 raw          files under raw/ (root and every project) never change or
                  disappear; symlinks are not allowed; a file in a project's
                  record folders (confirmations, acceptance, intent-versions,
                  utterances) must have been registered by the tool that wrote it
  W5 append-only  logs/ and every project's FEEDBACK.md only grow
  W6 sentinel     CLAUDE.md and projects/CLAUDE.md are not unwritten templates
  W7 version      .ldl-version is 1.x.y (no migration from v0.x)
  P1 to P5        per project: intent grammar, freeze, verdict reconciliation,
                  showcase consistency, acceptance (see intent.py, delivery.py)

W4 and W5 compare against logs/.lint-state.json. An ordinary raw file and an
append-only file get their baseline the first time lint sees them. Record
files are registered by intent.py confirm and delivery.py accept at the moment
they are written, and delivery.py status and reconcile read the same baseline
without writing. So a deleted or edited record, or a record nobody registered,
is a W4 finding. When the baseline itself is lost or damaged, --rebaseline is
the only way back: it accepts whatever is on disk and leaves a dated line in
logs/log.md.

The baseline file lives inside the workspace. It is tamper evidence against an
agent working inside a project, not protection against someone who rewrites
the workspace wholesale.
"""
import sys

sys.dont_write_bytecode = True

import os
import re

import delivery
import intent
from workflow import (LEGACY, SENTINEL, STATE, Refused, atomic_write, dump_json, guarded, live_lines, load_state,
                      raw_put, read_bytes, read_text, report, scan_raw, sha256_bytes, utcnow, version_problem,
                      workspace_of)

LINK = re.compile(r"\]\(([^)]+)\)")
NAME_RULE = re.compile(r"\d{4}-\d{2}-\d{2}_[^\x00-\x1f\x7f]+")


def link_targets(path, text):
    """Absolute targets of the live relative links in one document."""
    out = []
    for line in live_lines(text):
        for match in LINK.finditer(line):
            target = re.sub(r"""\s+("[^"]*"|'[^']*')$""", "", match.group(1).strip()).split("#")[0].strip()
            if target and not re.match(r"[A-Za-z][A-Za-z0-9+.-]*:", target):  # skip URLs with a scheme
                out.append(os.path.normpath(os.path.join(os.path.dirname(path), target)))
    return out


def crawled(root, path):
    parts = os.path.relpath(path, root).split(os.sep)
    if parts[0] in ("..", "raw", "templates", "tools"):
        return False
    return not (parts[0] == "projects" and len(parts) > 3 and parts[2] in ("work", "evidence", "product", "raw"))


def check_links(root, projects):
    """W1 and W2."""
    def rel(path):
        return os.path.relpath(path, root)

    index = os.path.join(root, "index.md")
    out, reachable, stack = [], set(), [index]
    while stack:
        path = stack.pop()
        if path in reachable:
            continue
        reachable.add(path)
        text, problem = read_text(path)
        if problem:
            out.append("W1 %s: %s" % (rel(path), problem))
            continue
        for target in link_targets(path, text):
            if not os.path.exists(target):
                out.append("W1 %s: broken link to %s" % (rel(path), rel(target)))
            elif target.endswith(".md") and os.path.isfile(target) and crawled(root, target):
                stack.append(target)
    if not os.path.lexists(index):
        return out
    candidates = [os.path.join(root, name) for name in os.listdir(root) if name.endswith(".md")]
    for current, _, files in os.walk(os.path.join(root, "wiki")):
        candidates += [os.path.join(current, name) for name in files if name.endswith(".md")]
    candidates += [os.path.join(project, name) for project in projects
                   for name in ("INTENT.md", "SHOWCASE.md", "FEEDBACK.md")]
    for path in sorted(candidates):
        if os.path.isfile(path) and path not in reachable:
            out.append("W2 %s: not reachable from index.md by links" % rel(path))
    return out


def check_state(root, projects):
    """W4 and W5 against logs/.lint-state.json; records first sightings of ordinary files."""
    def rel(path):
        return os.path.relpath(path, root)

    state, problem = load_state(root)
    if problem:
        return ["W4 %s: %s" % (STATE, problem)]
    out, seen = [], set()
    for folder in [root] + projects:
        findings, found = scan_raw(root, folder, state["raw"], learn=True)
        out += findings
        seen |= found
    for key in sorted(set(state["raw"]) - seen):
        out.append("W4 %s: raw file deleted; raw is immutable" % key)

    grow = [os.path.join(project, "FEEDBACK.md") for project in projects]
    for current, _, files in os.walk(os.path.join(root, "logs")):
        grow += [os.path.join(current, name) for name in files if not name.startswith(".")]
    seen = set()
    for path in sorted(grow):
        if not os.path.lexists(path):
            continue
        key = rel(path)
        seen.add(key)
        data, previous = read_bytes(path), state["grow"].get(key)
        if data is None:
            out.append("W5 %s: unreadable" % key)
        elif previous and (len(data) < previous["len"]
                           or sha256_bytes(data[:previous["len"]]) != previous["sha"]):
            out.append("W5 %s: earlier content was changed or removed; this file may only grow" % key)
        else:
            state["grow"][key] = {"len": len(data), "sha": sha256_bytes(data)}
    for key in sorted(set(state["grow"]) - seen):
        out.append("W5 %s: append-only file deleted" % key)
    try:
        atomic_write(os.path.join(root, STATE), dump_json(state))
    except OSError as exc:
        out.append("W4 %s: cannot record the baseline: %s" % (STATE, exc.strerror))
    return out


def project_folders(root, out):
    """Real project folders, with W3 findings appended to out."""
    base = os.path.join(root, "projects")
    found = []
    if os.path.islink(base):
        out.append("W3 projects: is a symlink; it must be a real folder")
    for name in sorted(os.listdir(base)) if os.path.isdir(base) else []:
        path = os.path.join(base, name)
        if os.path.islink(path):
            out.append("W3 projects/%s: project folder is a symlink; it must be a real folder" % name)
        elif os.path.isdir(path):
            if not NAME_RULE.fullmatch(name):
                out.append("W3 projects/%s: folder name must be YYYY-MM-DD_<name> without control characters"
                           % (name if name.isprintable() else repr(name)))
            found.append(path)
    return found


def lint(root):
    """Every W rule on the workspace and every P rule on each project. Returns findings."""
    root = os.path.abspath(root)
    problem = version_problem(root)
    if problem and workspace_of(root)[0]:
        return ["W7 %s: this is a project folder; run lint.py on the workspace root %s"
                % (os.path.basename(root), workspace_of(root)[0])]
    if problem:
        return ["W7 .ldl-version: " + problem]
    out = []
    projects = project_folders(root, out)
    for path in projects:
        name = os.path.basename(path)
        label = "projects/%s/" % (name if name.isprintable() else repr(name))
        findings, verdicts = delivery.check_verdicts(path, label)
        out += (intent.check_intent(path, label) + intent.check_freeze(path, label) + findings
                + delivery.check_showcase(path, verdicts, label) + delivery.check_acceptance(path, label)[0])
    out = check_links(root, projects) + out
    for rel in ("CLAUDE.md", "projects/CLAUDE.md"):
        text, _ = read_text(os.path.join(root, rel))
        if text and SENTINEL in text:
            out.append("W6 %s: installation sentinel still present; write this file for this workspace and "
                       "remove the sentinel line" % rel)
    return out + check_state(root, projects)


def rebaseline(root):
    """Record what is on disk as the W4 baseline and say so in logs/log.md. Returns findings."""
    root = os.path.abspath(root)
    problem = version_problem(root)
    if problem:
        return ["W7 .ldl-version: " + problem]
    raw = {}
    for folder in [root] + project_folders(root, []):
        scan_raw(root, folder, raw, learn_records=True)
    log = os.path.join(root, "logs", "log.md")
    before = read_bytes(log) or b""
    line = "%s lint.py --rebaseline: the raw and append-only baseline was re-established from the %d raw files " \
           "on disk; the earlier baseline is discarded\n" % (utcnow(), len(raw))
    try:
        atomic_write(log, before + (b"" if before.endswith(b"\n") or not before else b"\n") + line.encode("ascii"))
    except OSError as exc:
        return ["W5 logs/log.md: cannot append the rebaseline note, so nothing was rebaselined: %s" % exc.strerror]
    try:
        atomic_write(os.path.join(root, STATE), dump_json({"raw": raw, "grow": {}}))
    except OSError as exc:
        return ["W4 %s: cannot record the baseline: %s" % (STATE, exc.strerror)]
    print("REBASELINE DONE - %d raw file(s) recorded as they are now; noted in logs/log.md" % len(raw))
    return []


# ------------------------------------------------------------------- selftest
def selftest():
    """Build a delivered project, then plant one hostile fixture at a time and demand the exact verdict."""
    import json
    import shutil
    import tempfile
    import scaffold

    tmp = tempfile.mkdtemp(prefix="ldl-selftest-")
    ws = os.path.join(tmp, "ws")
    results, wrong, good = {}, [], [b""]
    here = "projects/2026-01-01_greeter/"
    ids = ["S-01", "S-02", "S-03", "N-01"]
    brief = ("# Intent v1: Greeter\n\n- Purpose: Greet a person by name from the terminal.\n"
             "- Deliverable: A command line tool named greet.\n- Users: The owner at a terminal.\n"
             "- How it is run: python3 product/greet.py NAME and a missing name prints one usage line.\n"
             "- Acceptance mode: human\n- Limits: 1 hour.\n\n## Acceptance scenes\n"
             + "".join("\n### S-0%d Scene %d\n- Situation: The tool is installed.\n- Action: Run it with name %d.\n"
                       "- Expected: It prints greeting %d.\n- Check: both\n- Source: IV-0%d\n" % (n, n, n, n, n)
                       for n in (1, 2, 3))
             + "\n## Failure scenes\n1. It prints nothing.\n2. It prints a stack trace.\n"
             "3. It greets the wrong name.\n\n## Invisible conditions\n\n### N-01 No network\n"
             "- Condition: The tool opens no network connection.\n- Check: Run it with the network disabled.\n"
             "- Source: IV-04\n\n## Permission scope\nChanges inside the project folder only.\n\n"
             "## Agent discretion\nWording of the usage line.\n")
    showcase = ("# Showcase: greeter\n\n" + "".join("## %d. Part %d\nPlain words for part %d.\n\n" % (n, n, n)
                                                     for n in range(1, 8))
                + "## Records\n" + "".join("- %s: PASS | evidence/%s.log\n" % (name, name) for name in ids))

    def swap(rel, content):
        """Replace, create or (content None) delete one file. Returns the undo."""
        path = os.path.join(ws, rel)
        before, new_folder = read_bytes(path), not os.path.isdir(os.path.dirname(path))
        if content is None:
            os.remove(path)
        else:
            atomic_write(path, content if isinstance(content, bytes) else content.encode("utf-8"))

        def undo():
            if before is not None:
                atomic_write(path, before)
            elif os.path.lexists(path):
                os.remove(path)
            if new_folder:
                os.rmdir(os.path.dirname(path))
        return undo

    def probe(name, expected, changes):
        """Plant the changes alone, compare the whole verdict, undo, and prove the workspace is clean again."""
        atomic_write(os.path.join(ws, STATE), good[0])
        undo = [swap(rel, content) for rel, content in changes]
        got = lint(ws)
        results[name] = got == expected
        if got != expected:
            wrong.append("%s: got %s" % (name, got))
        for step in reversed(undo):
            step()
        atomic_write(os.path.join(ws, STATE), good[0])
        results["clean after: " + name] = lint(ws) == []

    def text(rel):
        return read_text(os.path.join(ws, rel))[0]

    def edited(rel, mutate):
        document = json.loads(text(rel))
        mutate(document)
        return json.dumps(document)

    try:
        results["init"] = scaffold.init(ws) == []
        proj, findings = scaffold.new_project(ws, "greeter", "2026-01-01")
        early, more = scaffold.new_project(ws, "early", "2026-01-02")
        results["new projects"] = findings == [] and more == []
        results["fresh workspace passes"] = lint(ws) == []
        results["skeleton fails the grammar check"] = any("field Purpose" in f for f in intent.check_grammar(proj))
        results["name traversal refused"] = (bool(scaffold.new_project(ws, "../escape", "2026-01-03")[1])
                                             and not os.path.exists(os.path.join(ws, "escape")))
        legacy = os.path.join(tmp, "legacy")
        atomic_write(os.path.join(legacy, ".ldl-version"), b"0.7.0\n")
        results["init refuses a v0 workspace"] = scaffold.init(legacy) == [
            "W7 .ldl-version: version 0.7.0 is below 1.0.0. " + LEGACY]

        said = os.path.join(tmp, "said.txt")
        atomic_write(said, b"Yes, build exactly this.\n")
        swap(here + "INTENT.md", brief)
        results["valid brief passes the grammar check"] = intent.check_grammar(proj) == []
        results["stand-in cannot confirm version 1"] = intent.confirm(proj, said, "stand-in") == [
            "P2 INTENT.md: version 1 must be confirmed by a human"]
        results["human confirms"] = intent.confirm(proj, said, "human") == []
        results["confirm never overwrites"] = intent.confirm(proj, said, "human") == [
            "P2 INTENT.md: version 1 is already confirmed; raise the title to version 2 to confirm a change"]
        for name in ids:
            swap(here + "evidence/%s.log" % name, "observed run for %s\n" % name)
        swap(here + "evidence/verdicts.json", json.dumps({
            "schema": "ldl-verdicts-v1", "intent_sha256": sha256_bytes(brief.encode("utf-8")),
            "verifier": "verifier-fresh-context", "verified_at": utcnow(),
            "items": [{"id": name, "verdict": "PASS", "evidence": ["evidence/%s.log" % name], "note": ""}
                      for name in ids], "out_of_scene": [], "method_substitutions": []}))
        swap(here + "SHOWCASE.md", showcase)
        judged = os.path.join(tmp, "judged.json")
        atomic_write(judged, json.dumps({"judged_by": "human", "feedback": [], "verdicts": [
            {"id": name, "verdict": "ACCEPT"} for name in ids[:3]]}).encode("utf-8"))
        results["human accepts"] = delivery.accept(proj, judged, said) == []
        results["status is DELIVERED"] = delivery.status(proj)["state"] == "DELIVERED"
        try:
            raw_put(ws, "source.txt", said)
            raw_put(ws, "source.txt", said)
            results["raw-put is create-only"] = False
        except Refused:
            results["raw-put is create-only"] = text("raw/source.txt") == "Yes, build exactly this.\n"
        results["delivered workspace passes"] = lint(ws) == []
        good[0] = read_bytes(os.path.join(ws, STATE))

        index = text("index.md")
        probe("W1 broken link", ["W1 index.md: broken link to wiki/gone.md"],
              [("index.md", index + "- [gone](wiki/gone.md)\n")])
        probe("W1 non-UTF8 document", ["W1 wiki/binary.md: not valid UTF-8"],
              [("wiki/binary.md", b"# ok\n\xff\xfe\n"), ("index.md", index + "- [b](wiki/binary.md)\n")])
        probe("legit: titled, fenced and commented links", [],
              [("index.md", index + '- [r](RULES.md "rules")\n<!-- [x](no.md) -->\n```\n[x](no.md)\n```\n')])
        probe("W2 orphan page", ["W2 wiki/orphan.md: not reachable from index.md by links"],
              [("wiki/orphan.md", "# orphan\n")])
        probe("W4 raw file changed", ["W4 raw/source.txt: raw file changed; raw is immutable"],
              [("raw/source.txt", "edited\n")])
        probe("W4 raw file deleted", ["W4 raw/source.txt: raw file deleted; raw is immutable"],
              [("raw/source.txt", None)])
        grow = "earlier content was changed or removed; this file may only grow"
        probe("W5 log rewritten", ["W5 logs/log.md: " + grow], [("logs/log.md", "# new\n")])
        probe("W5 feedback rewritten", ["W5 %sFEEDBACK.md: %s" % (here, grow)],
              [(here + "FEEDBACK.md", "# new\n")])
        probe("W6 unwritten template", ["W6 CLAUDE.md: installation sentinel still present; write this file "
                                        "for this workspace and remove the sentinel line"],
              [("CLAUDE.md", text("templates/PROJECT_CLAUDE.md"))])
        probe("W7 v0 marker", ["W7 .ldl-version: version 0.7.0 is below 1.0.0. " + LEGACY],
              [(".ldl-version", "0.7.0\n")])
        probe("W7 marker missing", ["W7 .ldl-version: missing; this is not an LDL v1.0 workspace. " + LEGACY],
              [(".ldl-version", None)])
        probe("W4 malformed state", ["W4 %s: unreadable or malformed; nothing was compared. The only way back is "
                                     "lint.py WORKSPACE --rebaseline, which records what is on disk now" % STATE],
              [(STATE, '{"raw": 5}')])
        unregistered = ("not in the baseline (%s). Record files are registered by intent.py confirm and "
                        "delivery.py accept when they write them; a lost baseline comes back only with "
                        "lint.py WORKSPACE --rebaseline" % STATE)
        probe("W4 lost baseline", ["W4 %sraw/%s: %s" % (here, name, unregistered) for name in (
            "acceptance/round-1.json", "confirmations/intent-v1.json", "intent-versions/INTENT-v1.md",
            "utterances/acceptance-round-1.txt", "utterances/intent-v1.txt")], [(STATE, '{"raw": {}, "grow": {}}')])
        probe("W3 folder name", ["W3 projects/Bad Project: folder name must be YYYY-MM-DD_<name> without control characters",
                                 "P1 projects/Bad Project/INTENT.md: missing"],
              [("projects/Bad Project/x.txt", "x")])
        probe("P1 building before confirmation",
              ["P1 projects/2026-01-02_early/product/: not empty before the intent is confirmed (found app.py); "
               "building and verifying start after intent.py confirm"],
              [("projects/2026-01-02_early/product/app.py", "print(1)\n")])
        undo = swap("projects/2026-01-02_early/INTENT.md", brief.replace("- Expected: It prints greeting 2.\n", ""))
        results["P1 missing scene field (exact)"] = intent.check_grammar(early) == [
            "P1 INTENT.md: S-02: field Expected must appear exactly once (found 0)"]
        undo()
        verdicts = here + "evidence/verdicts.json"
        probe("P2 brief edited after confirmation",
              ["P2 %sINTENT.md: changed after confirmation of version 1 (sha256 differs from the record); restore "
               "it, or raise the title version and confirm again" % here,
               "P3 %s: stale: intent_sha256 is not the sha256 of the current INTENT.md; verify every scene again"
               % verdicts], [(here + "INTENT.md", brief.replace("greeting 1", "greeting one"))])
        record = here + "raw/confirmations/intent-v1.json"
        probe("P2 version 1 relabelled as stand-in", ["P2 %s: version 1 must be confirmed by a human" % record,
                                                      "W4 %s: raw file changed; raw is immutable" % record],
              [(record, edited(record, lambda r: r.update(confirmed_by="stand-in")))])
        probe("P3 PASS without evidence", ["P3 %s: S-01: PASS without an evidence file" % verdicts],
              [(verdicts, edited(verdicts, lambda r: r["items"][0].update(evidence=[])))])
        probe("P3 evidence outside evidence/",
              ["P3 %s: S-01: evidence '../../CLAUDE.md' must be a file inside evidence/" % verdicts],
              [(verdicts, edited(verdicts, lambda r: r["items"][0].update(evidence=["../../CLAUDE.md"])))])
        probe("P3 maker as verifier",
              ["P3 %s: verifier 'maker-2' is the maker or the facilitator; the verifier must be separate" % verdicts],
              [(verdicts, edited(verdicts, lambda r: r.update(verifier="maker-2")))])
        probe("P4 UNVERIFIED shown as PASS",
              ["P4 %sSHOWCASE.md: Records: S-03 is shown as PASS but evidence/verdicts.json says UNVERIFIED" % here],
              [(verdicts, edited(verdicts, lambda r: r["items"][2].update(verdict="UNVERIFIED")))])
        probe("P4 internal id in the people-facing part",
              ["P4 %sSHOWCASE.md: internal id S-02 appears outside '## Records'; the people-facing part says "
               "'scene 1', not the id" % here],
              [(here + "SHOWCASE.md", showcase.replace("for part 2.", "for part 2 (S-02)."))])
        stored = here + "raw/acceptance/round-1.json"
        relabelled = edited(stored, lambda r: r.update(judged_by="stand-in"))
        undo = swap(stored, relabelled)
        results["status never delivers a relabelled judge"] = delivery.status(proj)["state"] == "UNKNOWN"
        undo()
        probe("P5 stand-in judge on a human-mode brief",
              ["P5 %s: judged_by stand-in is not allowed: the bound intent's Acceptance mode is not stand-in, so "
               "only the human judges" % stored, "W4 %s: raw file changed; raw is immutable" % stored],
              [(stored, relabelled)])
        failed = [name for name, passed in results.items() if not passed]
        if failed:
            print("SELFTEST FAIL - %d of %d checks" % (len(failed), len(results)))
            print("\n".join(failed + wrong))
            return 1
        print("SELFTEST PASS - %d checks: every hostile fixture caught by its exact verdict, every legit probe "
              "and every teardown clean" % len(results))
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    args = sys.argv[1:]
    paths = [arg for arg in args if not arg.startswith("-")]
    if args == ["--selftest"]:
        return selftest()
    if args in (["-h"], ["--help"]):
        print(__doc__.strip())
        return 0
    if len(paths) > 1 or any(arg != "--rebaseline" for arg in args if arg.startswith("-")):
        print("usage: lint.py [WORKSPACE] [--rebaseline]  or  lint.py --selftest  or  lint.py --help")
        return 2
    root = paths[0] if paths else "."
    if "--rebaseline" in args:
        findings = rebaseline(root)
        if findings:
            return report("REBASELINE", findings)
    return report("LINT", lint(root))


if __name__ == "__main__":
    guarded(main)
