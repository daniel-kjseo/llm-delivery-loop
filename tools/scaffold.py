#!/usr/bin/env python3
"""LDL v1.0 scaffolder (stdlib only).

  scaffold.py init WORKSPACE                     create an LDL v1.0 workspace
  scaffold.py new NAME --root WORKSPACE [--date YYYY-MM-DD]
                                                 create one project skeleton

Exit 0 = created, 1 = refused. init never overwrites a file and offers no
migration: a workspace marked below 1.0.0, or a non-empty folder without a
marker, is refused (W7) and stays on the v0.7.0 tag. new refuses a bad name or
date and an existing project (W3).

Change folder or file names here, never per project.
"""
import sys

sys.dont_write_bytecode = True

import argparse
import datetime
import os
import re
import shutil

from workflow import LEGACY, SENTINEL, VERSION, guarded, read_text, version_problem

TOOLS = ("scaffold.py", "lint.py", "intent.py", "delivery.py", "workflow.py")
HANGUL = "%s-%s" % (chr(0xAC00), chr(0xD7A3))  # Korean syllables, kept out of the source bytes
NAME_OK = re.compile("[A-Za-z0-9%s][A-Za-z0-9%s._-]*" % (HANGUL, HANGUL))

WORKSPACE_CLAUDE = """# Workspace instructions

This is an LDL v1.0 workspace (LLM Delivery Loop). The person confirms what they
want and judges the result by using it. Everything between those two moments is
done by AI. Rewrite this file in the user's own words when the workspace is set
up; keep the three parts below.

## Principles
1. State assumptions. While planning, ask the person when unsure. While building, decide, record the decision, and stop only on a stop condition of the shared project protocol.
2. Build only what was asked, in the simplest way.
3. Change only what the task needs.
4. Define success first (the acceptance scenes), then iterate until it is verified.
5. Plan multi-step work first. Approval is needed at two points only: confirming the intent brief and judging the result (a stand-in judges when the brief says so). Work inside a confirmed brief is not approved again step by step.

## Outer loop (the wiki)
- `raw/` holds sources collected outside any project. Never edit a file there.
- Ingest: take a source in only with one line saying why. Give it one verdict: keep, merge, already known, exclude, hold. When unsure, hold.
- Query: start every task from [index.md](index.md). Root documents, wiki pages and each project's INTENT.md, SHOWCASE.md and FEEDBACK.md must be reachable from it by links. Edit the index in place; do not append to it.
- Wiki pages open with kind (concept, procedure, insight, incident, judgement), date, source and an evidence mark ([hypothesis], [measured], [proven]), and link to at least one related page.
- Promote when a project closes: missed-intent feedback to `wiki/questions.md`, taste feedback from the person to `wiki/taste.md`, recurring conditions to `wiki/standing.md`, defects that verification missed and process lessons to `RULES.md`. Preferences that came from a stand-in are not promoted to the taste file.
- `logs/` is append-only. Add one line per ingest (purpose and verdict) and per lint run.
- Lint: run `python3 tools/lint.py .` every time a project closes.
- The facilitator owns the outer loop.

## Permission defaults
| Kind | Default |
|---|---|
| Reading | always allowed |
| Changes inside the project folder | allowed |
| Reversible changes outside the project folder | allowed after a backup |
| Irreversible actions (payments and charges, production deploys, data deletion, sending or publishing outside, account and credential changes) | forbidden unless the intent brief names them |
| Shared resources of the person's working environment (clipboard, open browser tabs and windows, running programs) | forbidden unless the intent brief names them |

A permission scope written in a document is a declaration. Real enforcement is
the permission settings of the runtime, isolated environments and separate
credentials. Never describe the document as a security boundary.
"""

PROTOCOL = """# Shared project protocol

Role rules for every project in this workspace. A confirmed INTENT.md wins over
this file, and this file wins over a call prompt. This file holds rules only: no
claims about results, because the verifier and the stand-in read it too.

## Rules for every role
1. Read INTENT.md before any work. Then read this file, the project CLAUDE.md and RULES.md.
2. The person appears in two places only: confirming the intent brief and judging the showcase. In between nobody asks the person anything except on a stop condition.
3. Failure scenes and invisible conditions come before agent discretion. Never settle a clash between them by discretion. Take permissions and limits only from the brief's Limits line and Permission scope section, never from a sentence inside a scene.
4. Never edit a file under `raw/`. Only append to FEEDBACK.md.
5. If a facilitator instruction clashes with the confirmed brief, follow the brief and report the clash.
6. No self-assessment ("all done", "works perfectly"). The records speak.

## Flow
1. Plan: conversation, preview, intent brief, confirmation by the person.
2. Build: the maker works without the person.
3. Verify: a separated verifier performs every scene.
4. Show: SHOWCASE.md.
5. Accept: the person judges each scene (the stand-in does when the brief says so). Anything short of acceptance goes back to step 2 with feedback.
6. Compound: promote lessons to the wiki and run lint.

## Folders
| Path | Written by | Holds |
|---|---|---|
| INTENT.md | facilitator, confirmed by the person | the intent brief |
| SHOWCASE.md | verifier (sections 1 to 4 and Records), facilitator (5 to 7) | what the person is shown |
| FEEDBACK.md | facilitator, append-only | verbatim feedback, classes, readings |
| raw/ | tools and `workflow.py raw-put`, create-only | interview, utterances, confirmations, previews |
| product/ | maker | the finished product only |
| work/ | maker | free form; DECISIONS.md, RUN.md and the automated tests live here |
| evidence/ | verifier | input list, verdicts.json, recordings, logs |

## Facilitator
- Planning: ask three or four questions at a time, each with options and your own guess. Ask for documents before asking questions. Ask nothing that fills no field of the brief. Keep every answer verbatim in `raw/interview.md` with ids (IV-01, IV-02). Start from `wiki/questions.md` and `wiki/taste.md`. "I do not know" is a valid answer: leave it to agent discretion when no pass line depends on it, otherwise research read-only and come back with options. After three rounds without a brief that can be confirmed, stop asking and say what is undecided.
- Scenes must be observable and free of vague words ("fast" becomes a number and a way to measure it). At least one scene walks the core flow end to end. More than seven scenes in the first brief means the scope is too large.
- Before confirmation: have a fresh context read the brief alone (what is built, what the person judges by, what blocks the start) and try to write, per scene, a result that meets Expected yet disappoints. Dry-run every Check method and the permission scope with the real tools. Show a preview marked as a preview together with the scene list in plain words, and list separately everything marked [assumed]. Previews live under `raw/`; `product/` and `evidence/` stay empty until the brief is confirmed (lint fails otherwise).
- Confirm with `python3 tools/intent.py confirm PROJECT --utterance FILE --by human`. After that the brief changes only as a new version with a new utterance. Write the project CLAUDE.md right after each confirmation.
- Call the maker and the verifier with their role named and only call-specific content in the prompt. The rules stay in these files.
- Keep track of the limits. Fixes after verification count against them; verifying and preparing the showcase do not. When a limit is reached, building stops and the state as it is gets verified and shown; do not ask the person.
- A defect found outside the scenes goes back to the maker like a FAIL when it matches a failure scene or breaks an invisible condition. Other such defects go back once per round; new ones found on the next verification are shown, not fixed.
- Once per project, before the real verification, hand the verifier a deliberately broken copy under a neutral name and check that it reports a failure. If it does not, replace the verifier or the method. After two failures the showcase says the verification device is unconfirmed and every scene is shown as UNVERIFIED.
- Does not: change the brief without an utterance, judge scenes, edit sections 1 to 4 of the showcase.

## Maker
- Build the smallest working path first: one core scene working end to end as a person would meet it. Turn scenes into failing tests, make them pass, then run everything again.
- Put the finished product in `product/` only. Tests must be repeatable without changing `work/`.
- Record every judgement call in `work/DECISIONS.md` as a table: number, decision, alternatives, reason, cost to undo, tell the person (yes only if an ordinary user would likely have chosen differently had they known).
- Write `work/RUN.md` for the verifier: how to run, test accounts, how to reach each scene's starting state. No claims about results.
- Stop and return to the person in two cases only: an action outside the permission scope is needed, or the brief contradicts itself or a scene proves unreachable. Bundle the questions, attach options and a recommendation, and keep doing unaffected work. A real person answers, also in stand-in mode. Reaching a limit is not a stop.
- A mismatch inside the brief that an interpretation resolves without changing any verdict is not a stop: record it as a decision with tell the person: yes.
- Does not: judge scenes, write the showcase, change the brief.

## Verifier
- A different model than the maker, or at least a fresh context. Inputs until every verdict is given: INTENT.md, `product/`, `work/RUN.md` and the maker's automated tests, plus these rule files. Not the maker's report or test results. Read `work/DECISIONS.md` only after judging. Record the input list in `evidence/`.
- Three layers: run build, tests and static checks yourself; perform every scene as a user on the real surface and record it; then perform each scene again with other values and another order, and explore outside the scenes (odd input, boundaries, interruption, rapid repeats).
- One verdict per scene and invisible condition: PASS, FAIL or UNVERIFIED. UNVERIFIED never becomes PASS. Judge only from what the run showed, not from reading the source. If the Check named in the brief was not possible and another was used, record it under method_substitutions.
- Write `evidence/verdicts.json` (see `templates/verdicts.json`) and sections 1 to 4 plus Records of SHOWCASE.md. After a fix, perform every scene again from a fresh starting state. In verdicts.json use exactly the template's keys, your own verifier id (lower case letters, digits, hyphens, underscores; never a maker or facilitator name), the real UTC time of verification, and no evidence file twice in one item.
- After judging, read `work/DECISIONS.md` and add to the showcase any decision the person should have been told about.
- Recordings show the verifier's own run, one per scene, unedited, failures included. Where video is impossible, use a screenshot sequence and logs and say so.
- Does not: change the product, judge from the maker's report.

## Stand-in
- Used only when the brief's Acceptance mode is stand-in. Separate from facilitator, maker and verifier; one per project across rounds. A stand-in that said REVISE or NOT_INTENDED is never swapped for another to obtain an acceptance.
- Inputs: INTENT.md, the interview, `wiki/taste.md`, `wiki/standing.md`, SHOWCASE.md, `product/`. Not `work/`, not the verifier's notes.
- Run the product as the person would: follow each scene, then use it your own way once. Give ACCEPT, REVISE or NOT_INTENDED per scene with reasons from the brief, the interview or the taste file. What you could not check is NOT_CHECKED and goes to the human.
- May confirm a new brief version only when it adds scenes, tightens Expected texts or adds scope inside the limits. Never: the first confirmation, answers to stop questions, wider permissions or limits, ending the project, dropping or weakening a scene, a failure scene or an invisible condition.
- A stand-in acceptance is recorded as such. The state becomes STAND_IN_DELIVERED and human acceptance stays NOT_RUN until the person judges; the person's judgement always wins. The facilitator then sends the person one page: the state, what is left for them to check, what the stand-in changed in the brief, and how to run the product.

## Showcase format
- Sections: 1 how to run, 2 scene results, 3 what the AI checked because the person cannot see it, 4 defects found outside the scenes, 5 decisions the person should know (at most five, plus the total count and where they are), 6 what was not done and known limits, 7 answers to each feedback item (from the second showing on). Then `## Records`.
- Plain words; the reader may not be a developer. Section 1 is at most three lines. Section 2 is not a table: per scene one verdict line, one procedure to follow and one line on what to look for. Items the person must check personally go first. No delete commands in anything to paste.
- Sections 1 to 7 say "scene 1", never an internal id. Ids and evidence files appear only under `## Records`, where every line is `- <id>: <token>` with an optional ` | <text>` and nothing else.

## Acceptance and feedback
- The person runs the product (preferred) or watches the recordings and says ACCEPT, REVISE or NOT_INTENDED per scene. A scene the verifier left UNVERIFIED is for the person to try; if nobody checked it, record NOT_CHECKED, which is not an acceptance.
- Delivered means: the person accepted every scene in explicit words and every invisible condition is PASS. A condition left FAIL or UNVERIFIED needs the person's explicit words, recorded in a new brief version (the condition removed, or marked `Accepted unverified: yes`).
- The person may end the project at any time. Keep the reason verbatim and promote lessons as usual.
- Append the verbatim feedback to FEEDBACK.md with ids (FB-1-01 is round 1, item 1) and one class each: defect, missed-intent, taste, scope, process, limit-accepted. A defect quotes the scene and the Expected sentence it breaks; with nothing to quote it is missed-intent.
- Fix the criteria, not the product: except for defects, change or add scenes first and rebuild after that. Send the person the reading (classes, plan, changed scenes) every round. New or changed scenes need a confirmed new brief version before work continues.
- Every feedback item gets an answer line in the next showcase. After a rebuild every scene is verified again, not only the changed ones.
- The same scene judged NOT_INTENDED twice in a row reopens the planning conversation with the person for that scene.
- Store each round with `python3 tools/delivery.py accept PROJECT --record FILE --utterance FILE`. With no judgement from the person, wait; never record an acceptance or an ending on your own.

## Tools
- `python3 tools/intent.py check|confirm|verify PROJECT`
- `python3 tools/delivery.py reconcile|accept|status PROJECT`
- `python3 tools/workflow.py raw-put PROJECT RELATIVE_PATH SOURCE`
- `python3 tools/lint.py .` and, only when the baseline in `logs/.lint-state.json` is lost, `python3 tools/lint.py . --rebaseline`
- Files under `raw/confirmations`, `raw/acceptance`, `raw/intent-versions` and `raw/utterances` are written only by the tools. A hand-made, edited or deleted one makes lint fail and the status UNKNOWN.
- The tools bind declarations to hashes. They are not identity authentication and not a sandbox.
"""

WIKI = """# {title}

- Kind: {kind}
- Date: {date}
- Source: LDL v1.0 scaffold
- Evidence: [hypothesis]
- Related: {related}

{body}
"""

INTENT = """# Intent v1: <title>

<!-- The brief the person confirms. Fill every placeholder, then run
python3 tools/intent.py check PROJECT. Field names stay in English; the text
after them may be in any language. -->

- Purpose: <the real problem behind the request, one sentence>
- Deliverable: <what the person holds at the end, one sentence>
- Users: <who uses it and in what situation>
- How it is run: <install, command or address, and what a wrong use reports>
- Acceptance mode: <human or stand-in, decided by the person>
- Limits: <time and cost for building>

## Acceptance scenes

Check says how each scene is confirmed: hands-on (you run it yourself),
verifier-record (the recording the verifier left) or both.

<!-- 3 to 7 scenes. Source cites interview ids (IV-01) or feedback ids
(FB-1-01), or says [assumed]. -->

### S-01 <title>
- Situation: <the starting state>
- Action: <what the person does>
- Expected: <what must be seen or happen, observable, with numbers>
- Check: <hands-on, verifier-record or both>
- Source: <IV-nn, FB-r-nn or [assumed]>

## Failure scenes
1. <a concrete situation you would call a failure>
2. <text>
3. <text>

## Invisible conditions

<!-- Requirements the person cannot see by running it. Write the single line
None. when there are none. -->

### N-01 <title>
- Condition: <text>
- Check: <how the verifier checks it>
- Source: <text>

## Permission scope
<what maker and verifier may do on their own; irreversible actions and shared resources only if named here>

## Agent discretion
<what the AI may decide without asking>
"""

SHOWCASE = """# Showcase: {name}

<!-- Sections 1 to 4 and Records are written by the verifier from evidence/
only. Sections 5 to 7 are added by the facilitator, each item with its source.
Plain words, no self-assessment, no internal ids outside Records. See the
Showcase format rules in projects/CLAUDE.md. -->

## 1. How to run

## 2. Scene results

## 3. Checked by the AI because you cannot see it

## 4. Defects found outside the scenes

## 5. Decisions you should know about

## 6. Not done and known limits

## 7. Answers to your feedback

## Records

<!-- One line per scene and invisible condition, the verdict copied from
evidence/verdicts.json:
- S-01: PASS | evidence/S-01.log
From the second showing on, one line per feedback item of the previous round:
- FB-1-01: applied
- FB-1-02: not applied | the reason
-->
"""

FEEDBACK = """# Feedback: {name}

Append only. For each round the facilitator adds below: the verbatim feedback
with ids (FB-1-01 is round 1, item 1), the class of each item (defect,
missed-intent, taste, scope, process, limit-accepted) and the reading sent back
to the person. Earlier text is never edited or deleted.
"""

PROJECT_CLAUDE = """# Project instructions: {name}

> """ + SENTINEL + """: unwritten skeleton. The facilitator writes this file right after the intent brief is confirmed, updates it for every new version, and deletes this line.

Copied from the confirmed INTENT.md (the brief wins where they differ):
- Permission scope:
- Limits:
- Acceptance mode:

From wiki/standing.md:
- Tool limits that apply here:

Not in this file: how to run the product (the maker writes work/RUN.md), claims
about results, the maker's working notes. The verifier and the stand-in read
this file too.
"""

VERDICTS_JSON = """{
 "schema": "ldl-verdicts-v1",
 "intent_sha256": "sha256 of INTENT.md as it was verified",
 "verifier": "verifier-1",
 "verified_at": "YYYY-MM-DDTHH:MM:SSZ",
 "items": [
  {"id": "S-01", "verdict": "PASS", "evidence": ["evidence/S-01.log"], "note": ""},
  {"id": "N-01", "verdict": "UNVERIFIED", "evidence": [], "note": "why it could not be verified"}
 ],
 "out_of_scene": [
  {"summary": "a defect found outside the scenes", "evidence": ["evidence/extra-01.log"], "breaks": ""}
 ],
 "method_substitutions": [
  {"id": "N-01", "note": "the Check in the brief was not possible; what was done instead"}
 ]
}
"""

ACCEPTANCE_JSON = """{
 "judged_by": "human",
 "verdicts": [
  {"id": "S-01", "verdict": "ACCEPT"}
 ],
 "feedback": [
  {"id": "FB-1-01", "class": "defect", "text": "the verbatim feedback item"}
 ]
}
"""

INDEX = """# Index

Edit this file in place; do not append to it. Root documents, wiki pages and
each project's INTENT.md, SHOWCASE.md and FEEDBACK.md are reachable from here.

## Workspace
- [Workspace instructions](CLAUDE.md)
- [Verification rules](RULES.md)
- [Shared project protocol](projects/CLAUDE.md)
- [Outer-loop log](logs/log.md)

## Wiki
- [Question bank](wiki/questions.md)
- [Taste file](wiki/taste.md)
- [Standing conditions](wiki/standing.md)

## Projects
"""

RULES = """# Verification rules

Prevention rules, one per lesson, each with its origin (a feedback id or a
project). Every role reads this before starting; the verifier uses it when
trying to break the product.

Record here: the kind of defect that verification missed and where it came from,
what to add to the next break attempt, lessons about the showcase and the way of
working.
"""


def workspace_files():
    today = datetime.date.today().isoformat()
    pages = {
        "questions": ("Question bank", "procedure", "[taste file](taste.md), [standing conditions](standing.md)",
                      "Questions that would have prevented a missed-intent feedback item. Planning conversations "
                      "start here. One line per question, with the feedback id it came from."),
        "taste": ("Taste file", "judgement", "[question bank](questions.md), [standing conditions](standing.md)",
                  "Recurring preferences and reasons for rejection, taken from the person's own words, each with "
                  "its source. Also every point where the person overruled a stand-in. Nothing a stand-in "
                  "preferred goes here."),
        "standing": ("Standing conditions", "procedure", "[question bank](questions.md), [taste file](taste.md)",
                     "Conditions that are the same every time for this user and environment: usual permission "
                     "settings, limits, environment, limits of the tools."),
    }
    files = {".ldl-version": VERSION + "\n", "CLAUDE.md": WORKSPACE_CLAUDE, "RULES.md": RULES, "index.md": INDEX,
             "logs/log.md": "# Outer-loop log (append-only)\n", "projects/CLAUDE.md": PROTOCOL,
             "templates/INTENT.md": INTENT, "templates/SHOWCASE.md": SHOWCASE.replace("{name}", "<name>"),
             "templates/FEEDBACK.md": FEEDBACK.replace("{name}", "<name>"),
             "templates/PROJECT_CLAUDE.md": PROJECT_CLAUDE.replace("{name}", "<name>"),
             "templates/verdicts.json": VERDICTS_JSON, "templates/acceptance.json": ACCEPTANCE_JSON}
    for name, (title, kind, related, body) in pages.items():
        files["wiki/%s.md" % name] = WIKI.format(title=title, kind=kind, date=today, related=related, body=body)
    return files


def write_new(path, content):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if not os.path.lexists(path):
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(content)


def init(root):
    """Create the workspace tree. Returns findings; empty means created or already there."""
    if os.path.lexists(root) and not os.path.isdir(root):
        return ["W7 %s: not a folder" % root]
    marker = os.path.join(root, ".ldl-version")
    if os.path.lexists(marker):
        problem = version_problem(root)
        if problem:
            return ["W7 .ldl-version: %s" % problem]
    elif os.path.isdir(root) and [name for name in os.listdir(root) if not name.startswith(".")]:
        return ["W7 %s: folder is not empty and has no .ldl-version marker; init does not adopt or migrate it. %s"
                % (root, LEGACY)]
    here = os.path.dirname(os.path.abspath(__file__))
    try:
        for folder in ("raw", "wiki", "templates", "logs", "tools", "projects"):
            os.makedirs(os.path.join(root, folder), exist_ok=True)
        for rel, content in workspace_files().items():
            write_new(os.path.join(root, rel), content)
        for name in TOOLS:
            target = os.path.join(root, "tools", name)
            if os.path.isfile(os.path.join(here, name)) and not os.path.lexists(target):
                shutil.copy2(os.path.join(here, name), target)
    except OSError as exc:
        return ["W7 %s: cannot create the workspace here: %s" % (root, exc.strerror)]
    return []


def new_project(root, name, date=None):
    """Create projects/DATE_NAME and register it in index.md. Returns (project path, findings)."""
    problem = version_problem(root)
    if problem:
        return None, ["W7 .ldl-version: %s" % problem]
    date = date or datetime.date.today().isoformat()
    try:
        valid_date = bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", date)) and datetime.date.fromisoformat(date)
    except ValueError:
        valid_date = False
    if not valid_date:
        return None, ["W3 date: must be a real date written YYYY-MM-DD, got %r" % date]
    if not NAME_OK.fullmatch(name):
        return None, ["W3 name: invalid project name %r (letters, digits, dot, underscore and hyphen only; no "
                      "path separators)" % name]
    rel = "projects/%s_%s" % (date, name)
    project = os.path.join(root, "projects", "%s_%s" % (date, name))
    index = os.path.join(root, "index.md")
    if os.path.lexists(project):
        return None, ["W3 %s: already exists" % rel]
    if os.path.islink(os.path.join(root, "projects")):
        return None, ["W3 projects: is a symlink; it must be a real folder"]
    text, problem = read_text(index)
    if problem or "## Projects\n" not in text:
        return None, ["W1 index.md: %s" % (problem or "no '## Projects' section to register the project in")]
    entry = "- %s (%s): [intent](%s/INTENT.md), [showcase](%s/SHOWCASE.md), [feedback](%s/FEEDBACK.md)\n" % (
        name, date, rel, rel, rel)
    try:
        for folder in ("raw", "product", "work", "evidence"):
            os.makedirs(os.path.join(project, folder))
        for file_name, content in (("CLAUDE.md", PROJECT_CLAUDE), ("INTENT.md", INTENT), ("SHOWCASE.md", SHOWCASE),
                                   ("FEEDBACK.md", FEEDBACK)):
            write_new(os.path.join(project, file_name), content.replace("{name}", name))
        with open(index, "w", encoding="utf-8") as handle:
            handle.write(text.replace("## Projects\n", "## Projects\n" + entry, 1))
    except OSError as exc:
        return None, ["W3 %s: cannot create the project: %s" % (rel, exc.strerror)]
    return project, []


def main():
    parser = argparse.ArgumentParser(description="LDL v1.0 scaffolder. No migration from v0.x: " + LEGACY)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init", help="create a workspace").add_argument("workspace")
    sub = commands.add_parser("new", help="create a project skeleton")
    sub.add_argument("name")
    sub.add_argument("--root", required=True, help="the workspace folder")
    sub.add_argument("--date", help="YYYY-MM-DD, default today")
    args = parser.parse_args()
    if args.command == "init":
        created, findings = args.workspace, init(args.workspace)
    else:
        created, findings = new_project(args.root, args.name, args.date)
    if findings:
        print("SCAFFOLD FAIL - %d finding(s)" % len(findings))
        print("\n".join(findings))
        return 1
    print(created)
    return 0


if __name__ == "__main__":
    guarded(main)
