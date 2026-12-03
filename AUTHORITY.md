# Authority and release policy

## One authority for "what version is this"

| Question | Answer | Where it is decided |
|---|---|---|
| What is the public stable release? | **v1.1.0** | the published tag `v1.1.0` in the GitHub repository |
| Which commit is that? | the commit the published tag points to | read it from the tag and its GitHub Release, never from a copy pasted into a document |
| What does a release contain? | the method ([README.md](README.md)) and an optional starter kit ([TOOLS.md](TOOLS.md), `tools/`) | this document |
| Which starter kit schema does it write? | `.ldl-version` 1.0.0, unchanged since v1.0.0 | `tools/workflow.py` `VERSION`, written by `scaffold.py init` |
| Which one may be cited as shipped? | v1.1.0 | this document |

The tag is the authority. A reader who wants the exact commit resolves the tag
rather than trusting a transcribed hash. Every earlier release stays as a tag:

- `v0.1.0` to `v0.7.0`: the contract, four human gates and seven phases. The
  per-version sections (v0.3.0 Evidence & Safety Model to v0.7.0 Approved
  execution, reconciliation, status) are in the README at the tag `v0.7.0`.
- `v1.0.0`: the intent-and-acceptance loop as an enforced rule set with a
  toolset. Its main text now lives on as [TOOLS.md](TOOLS.md), the optional
  starter kit.
- `v1.1.0`: the same loop presented as a method. The rules of v1.0.0 became
  practices to choose from; the toolset became optional.

The starter kit refuses v0.x workspaces and offers no migration; v0.x
workspaces stay on the toolset at the tag `v0.7.0`.

## Release policy

1. The method is the document. README.md is its reference text; the author
   keeps a Korean edition with the same content. A change to the method is a
   change to README.md. The tools and tests belong to the optional starter
   kit only.
2. Tests passing is a result about the starter kit. It says the scripts do
   what they claim, not that the method works.
3. A change to the method text is merged after an independent read-only
   review. A change to the starter kit additionally needs its suites to pass.
4. A release is the owner's explicit decision. It is never automatic from a
   merge or a green suite. The version note in README.md and the table above
   are updated in the released change, and the tag is made on that commit.
5. No efficacy claim (time saved, quality gained) is published without a
   measured baseline and recorded use by real people. None has been published.
6. History stays. Superseded versions remain at their tags, and a note that is
   no longer current is superseded by adding the new state, not by deleting
   the old record.
7. Each release states its evidence plainly:
   - v1.0.0 (2026-12-04, owner decision): two small trial runs in which an AI
     stood in for the person who judges; use by real people not recorded;
     efficacy unmeasured.
   - v1.1.0 (2026-12-04, owner decision): a change of presentation from rule
     set to method. The loop is unchanged, and so are the starter kit's code
     and tests; its documentation moved to TOOLS.md. The same evidence as
     v1.0.0.

The two sections below describe the toolset as published at the tag `v0.7.0`.
They are kept as the record of that release. `tools/execution.py`,
`tools/invoke.py` and `tools/policy.py` are not part of the v1.x tree.

## What the v0.7.0 mechanisms are, and are not

- The approved-job manifest binds declarations (project, contract hash,
  profile, phase, argv hash, runner, cwd, output root) to an approval written
  outside the project. It is **not an OS sandbox** — nothing confines a
  launched process — and it is **not human authentication** — an approval file
  proves a file exists, not that a person wrote it.
- The invocation lock is POSIX `flock` (macOS/Linux). Windows is not supported;
  `tools/execution.py` reports `LOCK_PLATFORM = "unsupported"` there rather
  than pretending the reservation is atomic.
- A legacy invocation (no `--job`) still works and prints
  `ENFORCEMENT - legacy (limited: ...)`. That label is the accurate description
  of it; do not describe legacy invocation as secured.
- `tools/execution.py status` derives a report and writes nothing. It never
  generates PROGRESS.md or a gate decision, and anything missing or unparsable
  reports UNKNOWN, which can never roll up to PASS.

## Trust and measurement boundary (v0.7.0)

An approved job binds a declaration — project, contract hash, profile, phase, argv hash, runner id and role, cwd, output root — to an approval record stored outside the project. That is the whole claim. It is **not an OS sandbox**: no launched process is confined, and a command that lies about what it writes still writes it. It is **not human authentication**: an approval file proves a file exists outside the maker's tree, not that a person created it, and the owner/launcher alone is responsible for the provenance of the digests it pins. Legacy invocation without `--job` is labelled *limited* and must never be described as secured.

Freezing is the same kind of claim. A contract's `frozen_sha256` only shows the document hashes itself; anyone who edits a truth table can recompute it. Only a digest a caller pinned before the edit (`--expected-sha256`) reports `BOUND`; without it the report reads `UNBOUND`/`NOT_RUN`, never "frozen".

Measurement separates four things that are routinely merged: process completion, artifact validity, reviewer judgement, and the actual recipient's acceptance. `time_to_artifact` is null unless some invocation has a validated reconciliation report, and it measures the launched child process only — not the request-to-acceptance span. Acceptance recorded as a string is `CLAIMED_UNVERIFIED`; `actual_human_acceptance` stays `NOT_RUN` until the actual recipient says otherwise, and no AI proxy substitutes for them. Cost amounts stay null while the billing arrangement is unknown; the 30% improvement figure is a target, not a result.
