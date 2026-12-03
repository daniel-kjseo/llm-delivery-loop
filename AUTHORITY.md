# Authority and release policy

## One authority for "what version is this"

| Question | Answer | Where it is decided |
|---|---|---|
| What is the public stable release? | **v0.7.0** | the published tag `v0.7.0` in the GitHub repository |
| Which commit is that? | the commit the published tag points to | read it from the tag and its GitHub Release, never from a copy pasted into a document |
| What is in this working tree? | the **v1.0.0 candidate**, not a release | `tools/workflow.py` `VERSION`, which `scaffold.py init` writes to `.ldl-version` in a new workspace (1.0.0) |
| Which one may be cited as shipped? | v0.7.0 only, until the tag `v1.0.0` exists | this document |
| How does v1.0.0 become released? | the owner decides, creates the tag `v1.0.0`, and makes a separate metadata commit that updates this table and the README version note | the owner; never a side effect of a merge or a green suite |

`VERSION` is the scaffold's answer to "what do I create today". On this branch
it is ahead of the published tag, so two versions exist side by side and must
not be confused: a claim about what LDL does in a published release refers to
v0.7.0, and a claim about v1.0 says "candidate". The v1.0 tools refuse a v0.x
workspace and offer no migration; v0.x workspaces stay on the toolset at the
tag `v0.7.0`.

The tag is the authority, and a reader who wants the exact commit resolves the
tag rather than trusting a transcribed hash. Every earlier release stays as a
tag. The README of the v1.0 candidate no longer carries the per-version
sections; read them in the README at the tag `v0.7.0`:

- v0.3.0 Evidence & Safety Model
- v0.4.0 Ship-First MVP Loop
- v0.4.1 Safe Pre-Engineering Harness
- v0.4.2 Independent Promotion Boundary
- v0.5.0 Evaluator-First Portfolio Loop
- v0.6.0 Enforced Evaluation
- v0.6.1 Gated Invocation
- v0.7.0 Approved execution, reconciliation, status

## Roles

These are the roles of the v1.0 candidate. The v0.7.0 roles (owner, owner proxy
labelled `delegated-agent`, maker, verifier) are in this file at the tag
`v0.7.0`.

| Role | Who | May do | May never do |
|---|---|---|---|
| Human | the actual person who receives the result | confirm the intent brief, answer stop questions, widen permissions or limits, judge the showcase, accept the result or end the project | be simulated by any agent |
| Facilitator | an agent, the one place that coordinates | run the planning conversation, write the brief and showcase sections 5 to 7, call the verifier, classify feedback, promote lessons to the wiki | change the brief without the human's words, judge a scene, edit showcase sections 1 to 4 |
| Maker | the building agent | build inside the confirmed brief and the permission scope, record its decisions, write the run guide | judge a scene, write the showcase, change the brief |
| Verifier | an agent separated from the maker | perform every scene, give PASS, FAIL or UNVERIFIED, write showcase sections 1 to 4 and Records | change the product, judge from the maker's report |
| Stand-in | an agent separated from the other three, only where the human set `Acceptance mode: stand-in` | judge the showcase at acceptance; confirm a later brief version that only adds scenes, tightens Expected texts or adds scope inside the limits | everything in the list below |

There are two human seats: confirming the intent brief and accepting the
result. The facilitator, the maker and the verifier can fill neither. A
stand-in can sit only in the acceptance seat, only where the human chose that
mode, and may never:

- confirm version 1 of a brief, or judge where the brief says `Acceptance mode: human`;
- answer a stop question, widen the permission scope or the limits, or end the project;
- remove or weaken a scene, a failure scene or an invisible condition, or accept an invisible condition unverified;
- have its acceptance recorded as human acceptance.

A stand-in's acceptance is its own state, `STAND_IN_DELIVERED`. Human
acceptance stays `NOT_RUN` until the person judges, and the person's judgement
always wins. No agent verdict is recorded as `human`.

The owner named in the release policy below is the maintainer who tags and
publishes this repository. That seat is not simulated by an agent either.

## Release policy

1. Tests passing is a *harness* result. It licenses a candidate, not a release.
2. A feature branch or PR may be published after the deterministic suites and
   an independent read-only review pass.
3. Promotion to stable additionally needs recorded evidence that the change was
   exercised on real work, and the owner's decision. It is never automatic from
   a green suite.
4. Efficacy claims (time saved, review burden reduced) need a measured
   baseline *and* recorded human acceptance. Without both, no percentage is
   published. At the tag `v0.7.0` the measurement record keeps
   `claimed_improvement_pct: null` and `tools/execution.py measure-validate`
   refuses anything else. The v1.0 candidate has no measurement tool and makes
   no efficacy claim.
5. Historical version notes stay where they are. Superseding a claim means
   adding the new state, not deleting the old record.
6. v1.0.0 is a candidate. It was exercised in two small trial runs in which an
   AI stand-in sat in the human seat, so acceptance by a real person is not
   recorded for it. Whether that is enough under rule 3 is the owner's call.
   Until the tag `v1.0.0` exists, no document, site page or release note may
   describe v1.0.0 as shipped.
7. Promotion to released is a separate metadata commit. It changes the version
   table above and the README version note, and nothing else rides along.

## What the v1.0 candidate checks are, and are not

- `intent.py confirm` and `delivery.py accept` bind a declared role (`human`
  or `stand-in`) to file hashes and a stored utterance. That is the whole
  claim. It is **not human authentication**: the role is a declared string, and
  an utterance file proves a file exists, not that a person said it.
- Nothing is an **OS sandbox**. The permission scope in a brief is a
  declaration; no process is confined, and enforcement belongs to the runtime's
  permission settings, isolated environments and separate credentials.
- A brief version confirmed by a stand-in is compared byte for byte with the
  previous snapshot. Only five differences pass: the version number in the
  title, new scene blocks, the Expected and Source values of an existing scene,
  failure scenes appended after the existing ones, and new invisible-condition
  blocks without `Accepted unverified: yes`. Whether an Expected text was
  weakened is not machine-checkable, so a human should read every version a
  stand-in confirmed.
- The rule for the verifier id (lower case, and spelling neither maker nor
  facilitator) is a naming rule. It does not prove that the verifier was
  separate.
- `delivery.py status` derives a report and writes nothing. Anything missing,
  unreadable or different from the baseline reports UNKNOWN, which never rolls
  up to a delivered state. An acceptance judged by a stand-in is never reported
  as DELIVERED, and a stand-in cannot deliver a scene the verifier did not
  pass.
- Records written by `intent.py confirm` and `delivery.py accept` enter the
  baseline in `logs/.lint-state.json` at the moment they are written, so an
  edited, deleted or hand-made record is a finding. The baseline lives inside
  the workspace: it is tamper evidence against an agent working inside a
  project, not protection against someone who rewrites the whole workspace.
  `lint.py --rebaseline` accepts whatever is on disk and leaves a dated line in
  `logs/log.md`.

The two sections below describe the toolset as published at the tag `v0.7.0`.
They are kept as the record of that release. `tools/execution.py`,
`tools/invoke.py` and `tools/policy.py` are not part of the v1.0 candidate
tree.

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
