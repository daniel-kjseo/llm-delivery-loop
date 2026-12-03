#!/usr/bin/env python3
"""LDL v1.0 shared primitives and the raw-put command (stdlib only).

  workflow.py raw-put PROJECT RELATIVE_PATH SOURCE

raw-put copies SOURCE to PROJECT/raw/RELATIVE_PATH. It only creates: an
existing file is never replaced, the destination cannot leave raw/, and no
symlink is followed on the way. Exit 0 = stored, 1 = refused (code R1).

The other tools import the helpers below: hashing, create-only and atomic
writes, readers that turn an unreadable file into a finding instead of a
traceback, and the "judge content by what it renders" text helpers.
"""
import sys

sys.dont_write_bytecode = True  # the tools never leave __pycache__ in a workspace

import argparse
import hashlib
import html
import json
import os
import re
import tempfile
from datetime import datetime, timezone

VERSION = "1.0.0"
SENTINEL = "LDL-TEMPLATE-SENTINEL"  # marks an instruction template nobody has written yet
LEGACY = ("v0.x workspaces are not migrated: check out the v0.7.0 tag of the toolset for them, "
          "or start a new workspace with scaffold.py init")
DISCLAIMER = ("These checks bind declared roles to file hashes. They are not identity authentication "
              "(judged_by and confirmed_by are declared strings) and not an OS sandbox.")
STATE = os.path.join("logs", ".lint-state.json")
RECORD_FOLDERS = ("confirmations", "acceptance", "intent-versions", "utterances")  # written only by the tools
BASELINE_NOTE = ("The baseline file lives inside the workspace: it is tamper evidence against an agent working "
                 "inside a project, not protection against someone who rewrites the workspace wholesale.")
SHA = re.compile(r"[0-9a-f]{64}")
PLACEHOLDER = re.compile(r"todo|tbd|n/?a|placeholder|pending|fill in", re.I)
TAG = re.compile(r"""<[A-Za-z/!?](?:"[^"]*"|'[^']*'|[^>])*(?:>|\Z)""")


class Refused(Exception):
    """An operation the tool will not perform. The message is the reason."""


def guarded(main):
    """Run a CLI entry point. An unexpected error becomes one coded line, not a traceback."""
    try:
        sys.exit(main())
    except Exception as exc:  # noqa: BLE001 - the last line of defence, reported as E0
        print("E0 internal error: %s: %s" % (type(exc).__name__, exc))
        sys.exit(1)


def report(title, findings, passed=""):
    """Print the verdict line and one finding per line. Returns the exit code."""
    if findings:
        print("%s FAIL - %d finding(s)" % (title, len(findings)))
        print("\n".join(findings))
        return 1
    print("%s PASS%s" % (title, passed))
    return 0


# ------------------------------------------------------------ files and hashes
def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def is_sha(value):
    return isinstance(value, str) and bool(SHA.fullmatch(value))


def read_bytes(path):
    """File bytes, or None when the path is missing, unreadable or not a regular file."""
    try:
        if not os.path.isfile(path):
            return None
        with open(path, "rb") as handle:
            return handle.read()
    except OSError:
        return None


def read_text(path):
    """(text, None) or (None, reason). An unreadable file is a finding, never a traceback."""
    if not os.path.lexists(path):
        return None, "missing"
    data = read_bytes(path)
    if data is None:
        return None, "unreadable or not a regular file"
    try:
        return data.decode("utf-8"), None
    except UnicodeDecodeError:
        return None, "not valid UTF-8"


def load_json(path):
    """(document, None) or (None, reason)."""
    text, problem = read_text(path)
    if problem:
        return None, problem
    try:
        return json.loads(text), None
    except (ValueError, RecursionError):
        return None, "not valid JSON"


def dump_json(document):
    return (json.dumps(document, indent=1, sort_keys=True) + "\n").encode("utf-8")


def atomic_write(path, data, exclusive=False):
    """Write bytes. exclusive=True creates the file and fails if it already exists."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if exclusive:
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(data)
        return
    descriptor, temporary = tempfile.mkstemp(prefix=".ldl-write-", dir=os.path.dirname(path))
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(data)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def put_once(path, data):
    """Create path with data; True when created. The same bytes already there are accepted, anything else refused."""
    try:
        atomic_write(path, data, exclusive=True)
    except FileExistsError:
        if os.path.islink(path) or read_bytes(path) != data:
            raise Refused("%s already exists with different content; raw files are never replaced" % path)
        return False
    return True


def utcnow():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def valid_timestamp(value):
    """True for a UTC time written as YYYY-MM-DDTHH:MM:SSZ that is not in the future."""
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", value):
        return False
    try:
        stamp = datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        return False
    return stamp <= datetime.now(timezone.utc)


def version_problem(root):
    """None when root carries a v1 marker, else the reason (rule W7)."""
    text, problem = read_text(os.path.join(root, ".ldl-version"))
    if problem == "missing":
        return "missing; this is not an LDL v1.0 workspace. " + LEGACY
    if problem:
        return problem
    found = text.strip()
    match = re.fullmatch(r"(\d{1,4})\.(\d{1,4})\.(\d{1,4})", found)
    if match and tuple(int(part) for part in match.groups()) < (1, 0, 0):
        return "version %s is below 1.0.0. %s" % (found, LEGACY)
    if not match or match.group(1) != "1":
        return "unsupported version %r; this toolset reads 1.x.y" % found[:20]
    return None


# ------------------------------------------------------------------ raw/ writes
def raw_destination(project, rel):
    """Absolute path for PROJECT/raw/REL, refused if it could land anywhere else."""
    project = os.path.realpath(project)
    if not os.path.isdir(project):
        raise Refused("project folder missing: %s" % project)
    if not rel or os.path.isabs(rel):
        raise Refused("destination must be a relative path inside raw/")
    raw = os.path.join(project, "raw")
    target = os.path.normpath(os.path.join(raw, rel))
    if target == raw or os.path.commonpath([raw, target]) != raw:
        raise Refused("destination escapes the project raw/ folder")
    current = raw
    for part in [""] + os.path.relpath(target, raw).split(os.sep):
        if part.startswith("."):
            raise Refused("destination must not use hidden names")
        current = os.path.join(current, part) if part else current
        if os.path.islink(current):
            raise Refused("destination traverses a symlink: %s" % os.path.relpath(current, project))
    return target


def raw_put(project, rel, source):
    """Copy source into the project's raw/ folder, create-only. Returns (target, sha256)."""
    data = read_bytes(source)
    if data is None:
        raise Refused("source file missing or not a regular file: %s" % source)
    target = raw_destination(project, rel)
    if os.path.normpath(rel).split(os.sep)[0] in RECORD_FOLDERS:
        raise Refused("raw/%s is a record folder written only by intent.py confirm and delivery.py accept"
                      % os.path.normpath(rel).split(os.sep)[0])
    try:
        atomic_write(target, data, exclusive=True)
    except FileExistsError:
        raise Refused("destination already exists; raw files are never replaced: raw/%s" % rel)
    except OSError as exc:
        raise Refused("cannot write raw/%s: %s" % (rel, exc.strerror))
    return target, sha256_bytes(data)


def extension(path):
    """The source file's extension when it is a plain one, else nothing."""
    found = os.path.splitext(path)[1]
    return found if re.fullmatch(r"\.[A-Za-z0-9]{1,8}", found) else ""


def utterance_problem(project, rel, digest, stem):
    """Why a stored utterance does not back the record named `stem`, or None."""
    if not isinstance(rel, str) or not re.fullmatch(r"raw/utterances/%s(\.[A-Za-z0-9]{1,8})?" % stem, rel):
        return "utterance_file must be this record's own raw/utterances/%s file" % stem
    path = os.path.join(project, rel)
    data = None if os.path.islink(path) else read_bytes(path)
    if data is None:
        return "utterance file %s is missing or not a regular file" % rel
    if sha256_bytes(data) != digest:
        return "utterance file %s does not match utterance_sha256" % rel
    return None


# ------------------------------------------------- content judged as it renders
def rendered(markup):
    """Markup as it renders: tags dropped (an unclosed tag swallows the rest), references decoded.

    A small fixed rule instead of html.parser, whose treatment of unclosed
    markup differs between Python versions.
    """
    return html.unescape(TAG.sub("", markup)).strip()


def has_content(markup):
    """True when the value renders real text: not empty markup, a rule, or a placeholder word."""
    text = re.sub(r"[*_`~]+", "", rendered(markup)).strip()
    return bool(re.search(r"[^\W_]", text)) and not PLACEHOLDER.fullmatch(text)


def plain_lines(text):
    """Lines with HTML comments removed. Only a newline ends a line, here and everywhere in the tools."""
    return re.sub(r"<!--.*?(?:-->|\Z)", "", text, flags=re.S).replace("\r\n", "\n").split("\n")


def live_lines(text):
    """Lines that can define structure: HTML comments removed, fenced code skipped.

    An unclosed comment or fence hides everything after it, as it would render.
    """
    kept, fence = [], None
    for line in plain_lines(text):
        marker = re.match(r"\s*(`{3,}|~{3,})", line)
        if fence is None and marker:
            fence = marker.group(1)
        elif fence is not None:
            if marker and marker.group(1).startswith(fence) and not line.strip().strip(fence[0]):
                fence = None
        else:
            kept.append(line)
    return kept


# ------------------------------------------------- the raw baseline (rule W4)
def workspace_of(project):
    """(workspace root, folder name) when project is WORKSPACE/projects/NAME in a v1 workspace, else (None, None)."""
    path = os.path.abspath(project)
    root = os.path.dirname(os.path.dirname(path))
    if os.path.basename(os.path.dirname(path)) != "projects" or version_problem(root):
        return None, None
    return root, os.path.basename(path)


def load_state(root):
    """(state, None) or (None, reason). A missing file is an empty baseline."""
    path = os.path.join(root, STATE)
    if not os.path.lexists(path):
        return {"raw": {}, "grow": {}}, None
    state, problem = load_json(path)
    if (problem or not isinstance(state, dict) or set(state) != {"raw", "grow"}
            or not isinstance(state["raw"], dict) or not isinstance(state["grow"], dict)
            or not all(is_sha(value) for value in state["raw"].values())
            or not all(isinstance(value, dict) and type(value.get("len")) is int and is_sha(value.get("sha"))
                       for value in state["grow"].values())):
        return None, ("unreadable or malformed; nothing was compared. The only way back is "
                      "lint.py WORKSPACE --rebaseline, which records what is on disk now")
    return state, None


def scan_raw(root, folder, baseline, learn=False, learn_records=False):
    """W4 for FOLDER/raw against baseline {path from root: sha256}. Returns (findings, paths seen).

    learn records the first sighting of an ordinary file. A file in one of a
    project's record folders is registered only by the tool that writes it
    (or by --rebaseline, learn_records), so an unregistered one is a finding.
    """
    out, seen = [], set()
    raw = os.path.join(folder, "raw")
    if os.path.islink(raw):
        return ["W4 %s: raw folder is a symlink; it must be a real folder" % os.path.relpath(raw, root)], seen
    for current, dirs, files in os.walk(raw):
        dirs.sort()
        for name in list(dirs):
            if os.path.islink(os.path.join(current, name)):
                out.append("W4 %s: symlink inside raw/; raw holds real files only"
                           % os.path.relpath(os.path.join(current, name), root))
                dirs.remove(name)
        for name in sorted(files):
            path = os.path.join(current, name)
            key = os.path.relpath(path, root)
            seen.add(key)
            data = None if os.path.islink(path) else read_bytes(path)
            record = folder != root and os.path.relpath(path, raw).split(os.sep)[0] in RECORD_FOLDERS
            if data is None:
                out.append("W4 %s: %s" % (key, "symlink inside raw/; raw holds real files only"
                                          if os.path.islink(path) else "unreadable raw file"))
            elif key in baseline:
                if baseline[key] != sha256_bytes(data):
                    out.append("W4 %s: raw file changed; raw is immutable" % key)
            elif learn_records or (learn and not record):
                baseline[key] = sha256_bytes(data)
            elif record:
                out.append("W4 %s: not in the baseline (%s). Record files are registered by intent.py confirm "
                           "and delivery.py accept when they write them; a lost baseline comes back only with "
                           "lint.py WORKSPACE --rebaseline" % (key, STATE))
    return out, seen


def raw_tampering(project):
    """W4 for one project against the workspace baseline. Read-only."""
    root, name = workspace_of(project)
    if root is None:
        return ["W4 %s: not a project folder of a v1 workspace (expected WORKSPACE/projects/<name>), so there "
                "is no baseline for its raw/ records" % project]
    state, problem = load_state(root)
    if problem:
        return ["W4 %s: %s" % (STATE, problem)]
    out, seen = scan_raw(root, os.path.join(root, "projects", name), state["raw"])
    prefix = os.path.join("projects", name, "raw") + os.sep
    return out + ["W4 %s: raw file deleted; raw is immutable" % key for key in sorted(state["raw"])
                  if key.startswith(prefix) and key not in seen]


def register_raw(project, names):
    """Add files a tool just wrote under PROJECT/raw/ (paths relative to raw/) to the workspace baseline."""
    root, name = workspace_of(project)
    state, problem = load_state(root) if root else (None, "no workspace")
    if problem:
        raise Refused("written, but not registered in %s: %s" % (STATE, problem))
    for rel in names:
        key = os.path.join("projects", name, "raw", rel)
        state["raw"].setdefault(key, sha256_bytes(read_bytes(os.path.join(root, key))))
    try:
        atomic_write(os.path.join(root, STATE), dump_json(state))
    except OSError as exc:
        raise Refused("cannot update the baseline %s: %s" % (STATE, exc.strerror))


def store_records(project, files):
    """Create [(path under raw/, bytes)] and register them in the baseline: all of it or nothing.

    The last file is the record itself and must not exist yet. When anything
    fails, including the baseline update, the files created here are removed.
    """
    targets = [raw_destination(project, rel) for rel, _ in files]
    created = []
    try:
        for target, (_, data) in zip(targets, files):
            if target is targets[-1]:
                atomic_write(target, data, exclusive=True)
                created.append(target)
            elif put_once(target, data):
                created.append(target)
        register_raw(project, [rel for rel, _ in files])
    except (Refused, OSError) as exc:
        for target in created:
            try:
                os.unlink(target)
                os.rmdir(os.path.dirname(target))
            except OSError:
                pass
        raise Refused(str(exc) if isinstance(exc, Refused) else "cannot write under raw/: %s" % exc.strerror)


def main():
    parser = argparse.ArgumentParser(description="LDL v1.0 workspace operations. " + DISCLAIMER)
    commands = parser.add_subparsers(dest="command", required=True)
    put = commands.add_parser("raw-put", help="copy a file into PROJECT/raw/, create-only")
    put.add_argument("project")
    put.add_argument("relative_path")
    put.add_argument("source")
    args = parser.parse_args()
    try:
        target, digest = raw_put(args.project, args.relative_path, args.source)
    except Refused as exc:
        print("RAW PUT REFUSED - 1 finding(s)")
        print("R1 raw-put: %s" % exc)
        return 1
    print("RAW PUT PASS - raw/%s sha256 %s" % (args.relative_path, digest))
    return 0


if __name__ == "__main__":
    guarded(main)
