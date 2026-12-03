#!/usr/bin/env python3
"""LDL v1.0 delivery: verdicts (P3), showcase (P4), acceptance (P5), status. Stdlib only.

  delivery.py reconcile PROJECT            P1 to P5 and the raw baseline (W4) on
                                           one project; verdicts and a written
                                           showcase are required
  delivery.py accept PROJECT --record FILE --utterance FILE
                                           store one acceptance round
  delivery.py status PROJECT [--format md|json]
                                           derived state; read-only, writes nothing

Exit 0 = pass, 1 = fail (status: 1 when the state is UNKNOWN). One finding per
line, prefixed with its rule code. PROJECT is WORKSPACE/projects/<name>.

P3 evidence/verdicts.json, written by the verifier, is bound to the current
   INTENT.md hash, not older than that intent's confirmation, and holds exactly
   one PASS, FAIL or UNVERIFIED per scene and invisible condition. No unknown
   keys. Evidence paths are distinct, real, non-empty files inside evidence/,
   never the verdict file itself. The verifier id is lower case ASCII
   ([a-z0-9][a-z0-9_-]*, at most 64 characters) and, with hyphens and
   underscores removed, contains neither "maker" nor "facilitator". That is a
   naming rule, not identity authentication.
P4 SHOWCASE.md has sections "## 1." to "## 7." and a final "## Records". Every
   non-blank line there is "- <id>: <token>" with an optional " | <text>", the
   text names no other token, and the tokens repeat verdicts.json, so
   UNVERIFIED or FAIL is never shown as PASS. Scene and condition ids stay inside Records. A showcase newer than an
   acceptance round answers each feedback item of that round.
P5 raw/acceptance/round-<r>.json is written only by accept, which computes the
   round, both hashes and the time itself and registers the files in the
   workspace lint baseline. --record FILE carries only judged_by, verdicts and
   feedback. A stand-in may judge only when the bound intent's Acceptance mode
   is stand-in. Each round names its own utterance file, and times never go
   backwards (round after round, and after the confirmation it binds).
W4 status, reconcile and accept read logs/.lint-state.json without writing: a
   changed, deleted or unregistered raw record makes the state UNKNOWN. See
   lint.py --help for the baseline and --rebaseline.

What a PASS here means: declarations and hashes are consistent. It does not
mean the product is good, and "judged_by": "human" is a declared string, not
identity authentication. Nothing here is an OS sandbox. Earlier showcases are
not kept, so the showcase hash of a past round can only be compared with the
current SHOWCASE.md, never re-verified on its own.
"""
import sys

sys.dont_write_bytecode = True

import argparse
import json
import os
import re

import intent as brief
from workflow import (BASELINE_NOTE, DISCLAIMER, Refused, dump_json, extension, guarded, has_content, is_sha,
                      live_lines, load_json, plain_lines, raw_tampering, read_bytes, read_text, report,
                      sha256_bytes, store_records, utcnow, utterance_problem, valid_timestamp)

VERDICT_SCHEMA = "ldl-verdicts-v1"
VERDICT_KEYS = {"schema", "intent_sha256", "verifier", "verified_at", "items", "out_of_scene",
                "method_substitutions"}
VERDICTS = ("PASS", "FAIL", "UNVERIFIED")
ACCEPT_SCHEMA = "ldl-acceptance-v1"
ACCEPT_KEYS = {"schema", "round", "judged_by", "intent_sha256", "showcase_sha256", "verdicts", "feedback",
               "utterance_file", "utterance_sha256", "judged_at"}
INPUT_KEYS = {"judged_by", "verdicts", "feedback"}
JUDGEMENTS = ("ACCEPT", "REVISE", "NOT_INTENDED", "NOT_CHECKED")
CLASSES = ("defect", "missed-intent", "taste", "scope", "process", "limit-accepted")
INTERNAL_ID = re.compile(r"\b[SN]-[0-9]{2}\b")
VERIFIER_ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}")
RECORD_LINE = re.compile(r"- ([SN]-[0-9]{2}): (PASS|FAIL|UNVERIFIED)(?: \| (.*))?")
TOKEN = re.compile(r"(?<![\w./\\-])(UNVERIFIED|PASS|FAIL|NOT_INTENDED|NOT_CHECKED|ACCEPT|REVISE)(?![\w/\\-]|\.\w)")
ANSWER_LINE = re.compile(r"- (FB-[0-9]+-[0-9]{2}): (applied|not applied)(?: \| (.*))?")


def file_sha(project, name):
    data = read_bytes(os.path.join(project, name))
    return None if data is None else sha256_bytes(data)


def intent_ids(intent):
    return (intent["scenes"] + sorted(intent["conditions"])) if intent else []


# ------------------------------------------------------------------ P3 verdicts
def evidence_problem(project, value):
    """Why a path does not count as verifier evidence, or None."""
    if not isinstance(value, str) or not value.strip() or os.path.isabs(value) or "\x00" in value:
        return "must be a path relative to the project"
    if os.path.normpath(value).split(os.sep)[0] != "evidence" or os.path.normpath(value) == "evidence":
        return "must be a file inside evidence/"
    root = os.path.join(os.path.realpath(project), "evidence")
    real = os.path.realpath(os.path.join(project, value))
    if os.path.realpath(root) != root or os.path.commonpath([root, real]) != root:
        return "leaves evidence/ through a symlink"
    if not os.path.isfile(real) or os.path.getsize(real) == 0:
        return "missing, empty or not a regular file"
    if os.path.samefile(real, os.path.join(root, "verdicts.json")):
        return "is the verdict file, which cannot be its own evidence"
    return None


def check_verdicts(project, label="", required=False):
    """P3. Returns (findings, {id: verdict}); the map is None when the file is absent or unusable."""
    where = "P3 %sevidence/verdicts.json: " % label
    path = os.path.join(project, "evidence", "verdicts.json")
    if not os.path.lexists(path):
        return ([where + "missing; the verifier has not recorded verdicts"] if required else []), None
    record, problem = load_json(path)
    if problem or not isinstance(record, dict) or set(record) != VERDICT_KEYS:
        return [where + (problem or "must be a JSON object with exactly the keys "
                         + ", ".join(sorted(VERDICT_KEYS)))], None
    out = []
    if record["schema"] != VERDICT_SCHEMA:
        out.append("schema must be " + VERDICT_SCHEMA)
    _, intent, _ = brief.load(project)
    if record["intent_sha256"] != file_sha(project, "INTENT.md"):
        out.append("stale: intent_sha256 is not the sha256 of the current INTENT.md; verify every scene again")
    verifier = record["verifier"]
    if not isinstance(verifier, str) or not VERIFIER_ID.fullmatch(verifier):
        out.append("verifier must be an id of lower case letters, digits, hyphens and underscores "
                   "(at most 64, starting with a letter or digit)")
    elif re.search("maker|facilitator", re.sub("[-_]", "", verifier)):
        out.append("verifier %r is the maker or the facilitator; the verifier must be separate" % verifier)
    bound = bound_intents(project).get(record["intent_sha256"]) if is_sha(record["intent_sha256"]) else None
    if not valid_timestamp(record["verified_at"]):
        out.append("verified_at must be a UTC time like 2026-01-02T03:04:05Z and not in the future")
    elif bound and bound[1] and record["verified_at"] < bound[1]:
        out.append("verified_at is earlier than the confirmation of the intent it binds (%s)" % bound[1])

    def evidence(owner, paths):
        if not isinstance(paths, list):
            out.append("%s: evidence must be a list of paths" % owner)
            return
        seen = set()
        for value in paths:
            problem = evidence_problem(project, value)
            if problem:
                out.append("%s: evidence %r %s" % (owner, value, problem))
            elif os.path.realpath(os.path.join(project, value)) in seen:
                out.append("%s: evidence %r is listed twice" % (owner, value))
            else:
                seen.add(os.path.realpath(os.path.join(project, value)))

    verdicts, expected = {}, intent_ids(intent)
    items = record["items"] if isinstance(record["items"], list) else None
    if items is None:
        out.append("items must be a list")
    for item in items or []:
        if (not isinstance(item, dict) or not isinstance(item.get("id"), str)
                or not {"id", "verdict", "evidence"} <= set(item) <= {"id", "verdict", "evidence", "note"}):
            out.append("items: each item must be an object with id, verdict, evidence and an optional note, "
                       "and no other key")
            continue
        name = item["id"]
        if name in verdicts:
            out.append("%s: more than one verdict item; exactly one is required" % name)
        verdicts[name] = item.get("verdict") if item.get("verdict") in VERDICTS else None
        if name not in expected:
            out.append("%s: not a scene or invisible condition of the current intent" % name)
        if verdicts[name] is None:
            out.append("%s: verdict must be PASS, FAIL or UNVERIFIED" % name)
        evidence(name, item.get("evidence"))
        if verdicts[name] == "PASS" and not item.get("evidence"):
            out.append("%s: PASS without an evidence file" % name)
        if not isinstance(item.get("note", ""), str):
            out.append("%s: note must be text" % name)
    for name in expected:
        if items is not None and name not in verdicts:
            out.append("%s: no verdict item; every scene and invisible condition needs one" % name)
    for index, item in enumerate(record["out_of_scene"] if isinstance(record["out_of_scene"], list) else [None]):
        if (not isinstance(item, dict) or not isinstance(item.get("summary"), str)
                or not isinstance(item.get("breaks", ""), str) or not set(item) <= {"summary", "evidence", "breaks"}):
            out.append("out_of_scene must be a list of objects with summary, evidence and breaks, and no other key")
        else:
            evidence("out_of_scene %d" % (index + 1), item.get("evidence"))
    substitutions = record["method_substitutions"]
    for item in substitutions if isinstance(substitutions, list) else [None]:
        if (not isinstance(item, dict) or set(item) != {"id", "note"} or item["id"] not in expected
                or not isinstance(item["note"], str)):
            out.append("method_substitutions must be a list of objects with exactly a known id and a note")
    return [where + message for message in out], verdicts


# ------------------------------------------------------------------ P4 showcase
def answers_due(project, showcase_sha):
    """(round, feedback ids) the current showcase must answer.

    A showcase answers the round before the one it was first judged in; a
    showcase no round has judged yet answers the latest round.
    """
    rounds = []
    for _, path in sorted(acceptance_files(project).items()):
        record, _ = load_json(path)
        rounds.append(record if isinstance(record, dict) else {})
    judged = [index for index, record in enumerate(rounds) if record.get("showcase_sha256") == showcase_sha]
    previous = (judged[0] if judged else len(rounds)) - 1
    feedback = rounds[previous].get("feedback") if previous >= 0 else None
    items = feedback if isinstance(feedback, list) else []
    return previous + 1, [item["id"] for item in items if isinstance(item, dict) and isinstance(item.get("id"), str)]


def check_showcase(project, verdicts, label="", required=False):
    """P4. `verdicts` is the map from check_verdicts (None when unusable)."""
    where = "P4 %sSHOWCASE.md: " % label
    text, problem = read_text(os.path.join(project, "SHOWCASE.md"))
    if problem == "missing" and not required:
        return []
    if problem:
        return [where + problem]
    lines = live_lines(text)
    if not any(has_content(line) for line in lines if not line.startswith("#")):
        return [where + "still the skeleton; there is nothing to show yet"] if required else []
    out = []
    headings = [line.rstrip() for line in lines if line.startswith("## ")]
    for number in range(1, 8):
        count = sum(1 for heading in headings if heading.startswith("## %d." % number))
        if count != 1:
            out.append("a section heading starting with '## %d.' must appear exactly once (found %d)"
                       % (number, count))
    if headings.count("## Records") != 1 or headings[-1] != "## Records":
        out.append("'## Records' must appear exactly once, as the final section")
    plain = [line.rstrip() for line in plain_lines(text)]
    cut = max([i for i, line in enumerate(plain) if line == "## Records"] or [len(plain)])
    for name in sorted(set(INTERNAL_ID.findall("\n".join(plain[:cut])))):
        out.append("internal id %s appears outside '## Records'; the people-facing part says 'scene 1', "
                   "not the id" % name)

    shown, answers = {}, {}
    for line in plain[cut + 1:]:
        verdict, answer = RECORD_LINE.fullmatch(line), ANSWER_LINE.fullmatch(line)
        match = verdict or answer
        said = (match.group(3) or "") if match else ""
        if match and (set(TOKEN.findall(said)) - {match.group(2)}
                      or (match.group(2) == "applied" and re.search(r"(?<![\w-])not applied(?![\w-])", said))
                      or (match.group(2) == "not applied" and re.match(r"\s*applied\b", said))):
            out.append("Records: %s: the text after '|' carries another verdict or answer token; a line says "
                       "one thing" % match.group(1))
        if verdict:
            shown.setdefault(verdict.group(1), []).append(verdict.group(2))
        elif answer:
            answers.setdefault(answer.group(1), []).append((answer.group(2), answer.group(3) or ""))
        elif line:
            out.append("Records: every line must read '- S-01: PASS | evidence/...' or '- FB-1-01: applied' "
                       "(or 'not applied | reason'); found %r" % line[:40])
    _, intent, _ = brief.load(project)
    expected = intent_ids(intent)
    if verdicts is None:
        out.append("Records cannot be checked: evidence/verdicts.json is missing or unusable, and the verdict "
                   "part of a showcase comes only from the verifier's records")
    for name in expected:
        tokens = shown.get(name, [])
        if len(tokens) != 1:
            out.append("Records: %s must have exactly one line (found %d)" % (name, len(tokens)))
        elif verdicts is not None and tokens[0] != verdicts.get(name):
            out.append("Records: %s is shown as %s but evidence/verdicts.json says %s"
                       % (name, tokens[0], verdicts.get(name)))
    for name in sorted(set(shown) - set(expected)):
        out.append("Records: %s is not a scene or invisible condition of the current intent" % name)

    number, due = answers_due(project, sha256_bytes(text.encode("utf-8")))
    for name in due:
        given = answers.get(name, [])
        if len(given) != 1:
            out.append("Records: feedback item %s of round %d must have exactly one answer line (found %d)"
                       % (name, number, len(given)))
        elif given[0][0] == "not applied" and not has_content(given[0][1]):
            out.append("Records: %s: 'not applied' needs a reason after '|'" % name)
    for name in sorted(set(answers) - set(due)):
        out.append("Records: %s is not a feedback item this showcase has to answer" % name)
    return [where + message for message in out]


# ---------------------------------------------------------------- P5 acceptance
def acceptance_files(project):
    """{round: path} of the stored acceptance records, by file name."""
    folder = os.path.join(project, "raw", "acceptance")
    try:
        names = os.listdir(folder)
    except OSError:
        return {}
    matches = [(re.fullmatch(r"round-([1-9][0-9]{0,5})\.json", name), name) for name in names]
    return {int(match.group(1)): os.path.join(folder, name) for match, name in matches if match}


def judgement_problems(record, intent, number):
    """Problems in judged_by, verdicts and feedback against the bound intent and the round number."""
    out = []
    if record.get("judged_by") not in brief.MODES:
        out.append("judged_by must be human or stand-in")
    elif record["judged_by"] == "stand-in" and intent["mode"] != "stand-in":
        out.append("judged_by stand-in is not allowed: the bound intent's Acceptance mode is not stand-in, "
                   "so only the human judges")
    seen = []
    verdicts = record.get("verdicts")
    for item in verdicts if isinstance(verdicts, list) else [None]:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str):
            out.append("verdicts must be a list of objects with id and verdict")
            continue
        name = item["id"]
        if name not in intent["scenes"]:
            out.append("%s: not a scene of the bound intent (invisible conditions are judged by the verifier)"
                       % name)
        elif name in seen:
            out.append("%s: more than one verdict; exactly one is required" % name)
        if item.get("verdict") not in JUDGEMENTS:
            out.append("%s: verdict must be ACCEPT, REVISE, NOT_INTENDED or NOT_CHECKED" % name)
        seen.append(name)
    for name in intent["scenes"]:
        if name not in seen:
            out.append("%s: no verdict; every scene needs one" % name)
    seen = []
    feedback = record.get("feedback")
    for item in feedback if isinstance(feedback, list) else [None]:
        if not isinstance(item, dict) or set(item) != {"id", "class", "text"} or not isinstance(item["id"], str):
            out.append("feedback must be a list of objects with exactly id, class and text")
            continue
        name = item["id"]
        if not re.fullmatch(r"FB-%d-[0-9]{2}" % number, name):
            out.append("%s: feedback id must look like FB-%d-01 in round %d" % (name, number, number))
        if name in seen:
            out.append("%s: duplicate feedback id" % name)
        if item["class"] not in CLASSES:
            out.append("%s: class must be one of %s" % (name, ", ".join(CLASSES)))
        if not isinstance(item["text"], str) or not has_content(item["text"]):
            out.append("%s: text must hold the verbatim feedback" % name)
        seen.append(name)
    return out


def bound_intents(project):
    """{intent sha256: (parsed snapshot, confirmed_at or None)} for every version whose snapshot matches its record."""
    found = {}
    for version, path in brief.confirmations(project).items():
        record, _ = load_json(path)
        data = brief.snapshot(project, version)
        if isinstance(record, dict) and data is not None and sha256_bytes(data) == record.get("intent_sha256"):
            stamp = record.get("confirmed_at")
            found[record["intent_sha256"]] = (brief.parse(data.decode("utf-8", "replace"))[0],
                                              stamp if valid_timestamp(stamp) else None)
    return found


def check_acceptance(project, label=""):
    """P5. Returns (findings, records in round order)."""
    files = acceptance_files(project)
    out, records = [], []
    rounds = sorted(files)
    if rounds != list(range(1, len(rounds) + 1)):
        out.append("P5 %sraw/acceptance: round numbers must be contiguous from 1 (found %s)" % (label, rounds))
    intents, last = bound_intents(project), None
    for number in rounds:
        where = "P5 %sraw/acceptance/round-%d.json: " % (label, number)
        record, problem = load_json(files[number])
        if problem or not isinstance(record, dict) or set(record) != ACCEPT_KEYS:
            out.append(where + (problem or "must be a JSON object with exactly the keys "
                                + ", ".join(sorted(ACCEPT_KEYS))))
            continue
        records.append(record)
        problems = []
        if record["schema"] != ACCEPT_SCHEMA:
            problems.append("schema must be " + ACCEPT_SCHEMA)
        if type(record["round"]) is not int or record["round"] != number:
            problems.append("round must be the integer %d from the file name" % number)
        if not is_sha(record["showcase_sha256"]):
            problems.append("showcase_sha256 must be a sha256 hex string")
        judged_at = record["judged_at"] if valid_timestamp(record["judged_at"]) else None
        if judged_at is None:
            problems.append("judged_at must be a UTC time like 2026-01-02T03:04:05Z and not in the future")
        elif last and judged_at < last:
            problems.append("judged_at is earlier than round %d" % (number - 1))
        last = judged_at or last
        problem = utterance_problem(project, record["utterance_file"], record["utterance_sha256"],
                                    "acceptance-round-%d" % number)
        if problem:
            problems.append(problem)
        bound = intents.get(record["intent_sha256"]) if is_sha(record["intent_sha256"]) else None
        if bound is None:
            problems.append("intent_sha256 is not the hash of a confirmed intent version")
        else:
            if judged_at and bound[1] and judged_at < bound[1]:
                problems.append("judged_at is earlier than the confirmation of the intent version it binds")
            problems += judgement_problems(record, bound[0], number)
        out += [where + problem for problem in problems]
    return out, records


# ------------------------------------------------------ reconcile, accept, status
def reconcile(project, label=""):
    """P1 to P5 on one project, with a confirmation, verdicts and a written showcase required."""
    out = raw_tampering(project) + brief.check_grammar(project, label) + brief.check_freeze(project, label)
    if not brief.confirmations(project):
        out.append("P2 %sraw/confirmations: no confirmation record; the intent is not confirmed" % label)
    findings, verdicts = check_verdicts(project, label, required=True)
    out += findings + check_showcase(project, verdicts, label, required=True)
    return out + check_acceptance(project, label)[0]


def accept(project, record_path, utterance):
    """Store one acceptance round. Returns findings; empty means stored."""
    out = reconcile(project)
    if out:
        return out
    number = len(acceptance_files(project)) + 1
    record, problem = load_json(record_path)
    if problem or not isinstance(record, dict):
        return ["P5 record: %s: %s" % (record_path, problem or "must be a JSON object")]
    for key in sorted(set(record) - INPUT_KEYS):
        out.append("P5 record: unexpected key %s; give only judged_by, verdicts and feedback. The tool computes "
                   "the round, the hashes and the time itself" % key)
    _, intent, _ = brief.load(project)
    out += ["P5 record: " + problem for problem in judgement_problems(record, intent, number)]
    said = read_bytes(utterance)
    if said is None or not said.strip():
        out.append("P5 utterance: %s is missing or empty; an acceptance needs the verbatim words" % utterance)
    if out:
        return out
    try:
        said_rel = "utterances/acceptance-round-%d%s" % (number, extension(utterance))
        stored = {"schema": ACCEPT_SCHEMA, "round": number, "judged_by": record["judged_by"],
                  "intent_sha256": file_sha(project, "INTENT.md"),
                  "showcase_sha256": file_sha(project, "SHOWCASE.md"),
                  "verdicts": [{"id": item["id"], "verdict": item["verdict"]} for item in record["verdicts"]],
                  "feedback": record["feedback"], "utterance_file": "raw/" + said_rel,
                  "utterance_sha256": sha256_bytes(said), "judged_at": utcnow()}
        store_records(project, [(said_rel, said), ("acceptance/round-%d.json" % number, dump_json(stored))])
    except (Refused, OSError) as exc:
        return ["P5 raw/: nothing stored: %s" % exc]
    return []


def status(project):
    """Derive the delivery state from the records on disk. Read-only.

    NOT_CONFIRMED        no confirmation record
    BUILDING             confirmed; no verdicts bound to the current intent
    VERIFYING            current verdicts exist and some are FAIL
    READY_TO_SHOW        current verdicts exist and none is FAIL
    IN_FEEDBACK          the latest acceptance has a REVISE or NOT_INTENDED, or
                         is bound to an older INTENT.md or SHOWCASE.md
    DELIVERED            the latest acceptance is by the human, bound to the
                         current hashes, every scene ACCEPT, every invisible
                         condition PASS or accepted unverified in the brief
    STAND_IN_DELIVERED   the same, judged by the stand-in; never DELIVERED
    UNKNOWN              something needed is missing, unreadable or fails its
                         rule, or a raw record differs from the lint baseline;
                         never rolled up to a delivered state
    A human may ACCEPT a scene the verifier marked FAIL: that still delivers and
    is listed as "accepted despite verifier FAIL". A stand-in accepting a scene
    the verifier marked FAIL or UNVERIFIED is a blocker.
    An acceptance that is bound and has no REVISE but still lacks something
    (a NOT_CHECKED scene, an unverified condition) falls back to VERIFYING or
    READY_TO_SHOW with the reasons under blocked_by.
    """
    report_ = {"schema": "ldl-status-v1", "project": os.path.basename(os.path.abspath(project)),
               "state": "UNKNOWN", "intent_version": None, "confirmed_by": None, "acceptance_mode": None,
               "verifier_verdicts": {}, "acceptance_round": None, "judged_by": None, "human_acceptance": "NOT_RUN",
               "for_the_human_to_check": [], "accepted_despite_verifier_fail": [], "blocked_by": [],
               "findings": [], "note": DISCLAIMER}

    def done(state, findings=()):
        report_["state"] = state
        report_["findings"] = list(findings)
        if report_["judged_by"] == "human":
            report_["human_acceptance"] = "ACCEPTED" if state == "DELIVERED" else "NOT_ACCEPTED"
        return report_

    if not os.path.isdir(project):
        return done("UNKNOWN", ["P1 %s: project folder missing" % project])
    tampering = raw_tampering(project)
    if tampering:
        return done("UNKNOWN", tampering)
    confirmed = brief.confirmations(project)
    if not confirmed:
        return done("NOT_CONFIRMED")
    intent_findings = brief.check_grammar(project) + brief.check_freeze(project)
    verdict_findings, verdicts = check_verdicts(project)
    showcase_findings = check_showcase(project, verdicts)
    acceptance_findings, rounds = check_acceptance(project)
    _, intent, _ = brief.load(project)
    top, _ = load_json(confirmed[max(confirmed)])
    report_["intent_version"] = max(confirmed)
    report_["confirmed_by"] = top.get("confirmed_by") if isinstance(top, dict) else None
    report_["acceptance_mode"] = intent["mode"] if intent else None
    report_["verifier_verdicts"] = verdicts or {}
    if acceptance_findings:
        return done("UNKNOWN", acceptance_findings)
    if rounds:
        latest = rounds[-1]
        report_["acceptance_round"], report_["judged_by"] = latest["round"], latest["judged_by"]
        judged = {item["id"]: item["verdict"] for item in latest["verdicts"]}
        unchecked = sorted(name for name, verdict in judged.items() if verdict == "NOT_CHECKED")
        report_["for_the_human_to_check"] = unchecked
        current = (file_sha(project, "INTENT.md"), file_sha(project, "SHOWCASE.md"))
        if current[1] is None:
            intent_findings.append("P4 SHOWCASE.md: missing or unreadable, but an acceptance round is recorded")
        if None in current:
            return done("UNKNOWN", intent_findings)
        if (current != (latest["intent_sha256"], latest["showcase_sha256"]) or "REVISE" in judged.values()
                or "NOT_INTENDED" in judged.values()):
            return done("IN_FEEDBACK", intent_findings + verdict_findings + showcase_findings)
    if intent_findings or (rounds and (verdict_findings or showcase_findings or verdicts is None)):
        return done("UNKNOWN", intent_findings + verdict_findings + showcase_findings)
    if rounds:
        blocked = ["scene %s was not checked at acceptance" % name for name in unchecked]
        blocked += ["invisible condition %s is %s and the human has not accepted it unverified"
                    % (name, verdicts.get(name)) for name, accepted in sorted(intent["conditions"].items())
                    if verdicts.get(name) != "PASS" and not accepted]
        doubted = [name for name in sorted(judged) if judged[name] == "ACCEPT" and verdicts.get(name) != "PASS"]
        if latest["judged_by"] == "human":
            report_["accepted_despite_verifier_fail"] = [name for name in doubted if verdicts.get(name) == "FAIL"]
        else:
            blocked += ["the stand-in accepted scene %s, which the verifier marked %s; only the human can accept "
                        "that" % (name, verdicts.get(name)) for name in doubted]
        report_["blocked_by"] = blocked
        if not blocked:
            return done("DELIVERED" if latest["judged_by"] == "human" else "STAND_IN_DELIVERED")
    record, _ = load_json(os.path.join(project, "evidence", "verdicts.json"))
    stale = (isinstance(record, dict) and is_sha(record.get("intent_sha256"))
             and record["intent_sha256"] != file_sha(project, "INTENT.md"))
    if stale or not os.path.lexists(os.path.join(project, "evidence", "verdicts.json")):
        return done("BUILDING", verdict_findings)
    if verdict_findings or verdicts is None:
        return done("UNKNOWN", verdict_findings)
    return done("VERIFYING" if "FAIL" in verdicts.values() else "READY_TO_SHOW", showcase_findings)


def render(report_):
    """The status report as plain markdown."""
    def listed(values):
        return ", ".join(values) if values else "none"

    lines = ["# Status: %s" % report_["project"], "",
             "- state: %s" % report_["state"],
             "- intent: version %s, confirmed by %s, acceptance mode %s"
             % (report_["intent_version"], report_["confirmed_by"], report_["acceptance_mode"]),
             "- verifier verdicts: %s" % listed(["%s %s" % pair for pair in sorted(
                 report_["verifier_verdicts"].items())]),
             "- latest acceptance: round %s, judged by %s" % (report_["acceptance_round"], report_["judged_by"]),
             "- human acceptance: %s" % report_["human_acceptance"],
             "- for the human to check: %s" % listed(report_["for_the_human_to_check"]),
             "- accepted despite verifier FAIL: %s" % listed(report_["accepted_despite_verifier_fail"]),
             "- blocked by: %s" % listed(report_["blocked_by"]),
             "- findings: %s" % (len(report_["findings"]) or "none")]
    lines += ["  - " + finding for finding in report_["findings"]]
    return "\n".join(lines + ["", "Derived from the records on disk; nothing was written. " + report_["note"]])


def main():
    parser = argparse.ArgumentParser(
        description="LDL v1.0 delivery: verdict reconciliation, acceptance records and derived status.",
        epilog="The verifier id rule is a naming rule. " + DISCLAIMER + " " + BASELINE_NOTE)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("reconcile", help="P1 to P5 on one project").add_argument("project")
    sub = commands.add_parser("accept", help="store one acceptance round; refuses if reconcile fails",
                              epilog=DISCLAIMER)
    sub.add_argument("project")
    sub.add_argument("--record", required=True, help="JSON with judged_by, verdicts and feedback only")
    sub.add_argument("--utterance", required=True, help="file with the verbatim judging words")
    sub = commands.add_parser("status", help="derived state; read-only")
    sub.add_argument("project")
    sub.add_argument("--format", choices=("md", "json"), default="md")
    args = parser.parse_args()
    if args.command == "reconcile":
        return report("RECONCILE", reconcile(args.project))
    if args.command == "accept":
        findings = accept(args.project, args.record, args.utterance)
        if findings:
            return report("ACCEPT", findings)
        print("ACCEPT PASS - round stored; state is now %s" % status(args.project)["state"])
        print("note: " + DISCLAIMER)
        return 0
    found = status(args.project)
    print(json.dumps(found, indent=1) if args.format == "json" else render(found))
    return 1 if found["state"] == "UNKNOWN" else 0


if __name__ == "__main__":
    guarded(main)
