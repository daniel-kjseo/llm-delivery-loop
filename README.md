# LDL - LLM Delivery Loop

**A delivery method for AI agents: you say what you want, the agents build and verify it, and you judge the result by using it.**

**LDL** (LLM Delivery Loop) is a pattern for delivering real results with AI agents. In v1.0 the human does two things: confirms what they want, and judges the result by using it. Everything between those two moments is the agents' work, and every project compounds into a wiki that makes the next project shorter. If the [LLM Wiki](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f) compounds knowledge, LDL compounds delivery.

> **Versions.** The published stable release is **v1.0.0**, the tag `v1.0.0` in this repository; that is what "LDL does X" refers to anywhere in this document. For the exact commit, resolve the tag or open its GitHub Release; do not trust a hash transcribed into a document. The v0.7.0 method (four human gates, seven phases, profiles) remains available at the tag `v0.7.0`. There is no migration of v0.x workspaces: the v1.0 tools refuse them, and they stay on the v0.7.0 toolset. One authority: [AUTHORITY.md](AUTHORITY.md). Prevention rules: [REVIEW_LOG.md](REVIEW_LOG.md).

> **Quick start.** Paste this document into your agent and ask: *"Install this into my workspace."* It works with any agent that can read and write files. The reference tools in [`tools/`](tools/) need Python 3.9 or later and only the standard library. Without Python the method still works by hand: create the folder tree below and record hashes with `shasum -a 256 FILE`.

**How to read the rules.** A rule followed by a code in parentheses, such as (P1) or (W4), is checked by the reference tools. A rule without a code is a rule for the agents: it lives in the instruction files, and nothing checks it mechanically.

## Why v1.0 changed the human's role

1. Agents can now finish long tasks alone, drive browsers and simulators, and test their own output. The bottleneck moved from "can the agent build it" to "does the agent know exactly what I want" and "is what came out really what I wanted".
2. v0.7.0 had four human gates, two of them in the middle of the build, and the human judged by reading phase documents and evidence chains. The moment where the human uses the result and judges it was never designed: the v0.7.0 release recorded real human acceptance as NOT_RUN.
3. Controls grew with every version (eight tools, four profiles) until a newcomer could not start. v1.0 keeps the human in two seats, planning and acceptance, and gives everything else to the agents.

## Roles

| Role | Who | Does | Never does |
|---|---|---|---|
| Human | the real person who receives the result | answers the planning questions and confirms the intent brief; uses the showcase, judges each scene, gives feedback | review intermediate documents, approve intermediate steps, test |
| Facilitator | an agent; the one place that coordinates | planning conversation, preview and brief, calling the verifier, taking in and classifying feedback, tracking limits, showcase sections 5 to 7, promotion to the wiki | change the brief without the human's words, judge scenes, edit showcase sections 1 to 4 |
| Maker | an agent; may share a session with the facilitator | research, design, build, its own tests, the decision record, the run guide | judge scenes, write the showcase, change the brief |
| Verifier | an agent separated from the maker | performs every scene as a user would, gives the verdicts, leaves recordings, writes showcase sections 1 to 4 and Records | change the product, judge from the maker's report |
| Stand-in (optional) | an agent separated from the other three, only in projects where the human chose it | at acceptance, uses the product in the human's place and judges | confirm the first brief, widen permissions or limits, build, verify |

Version 1 of a brief is confirmed by the human, never by a stand-in (P2). Acceptance belongs to the human, or to the stand-in where the human chose that mode. The facilitator, the maker and the verifier never fill either seat. The human opens two documents to judge, `INTENT.md` and `SHOWCASE.md`, and appears during build, verification and showcase preparation only to answer a stop question; having none is the normal case.

## The flow in six steps

1. **Plan** (human and agents). The facilitator asks, shows a preview and writes the intent brief (`INTENT.md`); the human confirms it. Once per project.
2. **Build** (agents). The maker works alone inside the confirmed brief and the permission scope. It returns to the human only on one of two stop conditions.
3. **Verify** (agents). A verifier that never saw the maker's report checks the product in three layers, after showing on a deliberately broken copy that it can say FAIL.
4. **Show** (agents). The showcase (`SHOWCASE.md`) lets a non-developer start within five minutes: how to run, then one procedure per scene.
5. **Accept** (human). The human runs the product and says ACCEPT, REVISE or NOT_INTENDED per scene. Accepted means delivered; otherwise the work returns to step 2 with feedback. Feedback is classified, it changes the scenes before it changes the product, and every item gets an answer in the next showcase.
6. **Compound** (agents). Lessons are promoted to the workspace wiki, so the next planning conversation is shorter and the next verification is sharper.

## The intent brief and acceptance scenes

The brief fixes what the human wants in a form they can judge with their own eyes at the end. Each acceptance scene is used three times: as the maker's test target, as the verifier's script, and as the order of the showcase. This is the exact format the tools parse; the example is a complete brief that passes `intent.py check`:

```markdown
# Intent v1: Split a bill

- Purpose: After a shared meal nobody wants to work out by hand who owes what.
- Deliverable: A command line tool that splits one bill total among a number of people.
- Users: One person at a terminal right after the meal, with the total in front of them.
- How it is run: python3 product/split.py TOTAL PEOPLE; a missing or wrong argument prints one usage line and exits with code 2.
- Acceptance mode: human
- Limits: 2 hours of building, no paid services.

## Acceptance scenes
Check says how each scene is confirmed: hands-on (you run it yourself), verifier-record (the recording the verifier left) or both.
### S-01 An even split
- Situation: The tool is in product/ and nothing else is set up.
- Action: Run it with total 90.00 and 3 people.
- Expected: It prints three shares of 30.00 and a last line "total 90.00".
- Check: both
- Source: IV-01
### S-02 A total that does not divide evenly
- Situation: Same as the first scene.
- Action: Run it with total 100.00 and 3 people.
- Expected: It prints 33.34, 33.33 and 33.33 and a last line "total 100.00"; the shares add up to the total exactly.
- Check: both
- Source: IV-02
### S-03 A wrong input
- Situation: Same as the first scene.
- Action: Run it with 0 people.
- Expected: It prints one line that names the problem and prints no share; the exit code is 2.
- Check: hands-on
- Source: IV-04

## Failure scenes
1. The shares do not add up to the total.
2. A wrong input ends in a stack trace.
3. It asks a question and waits instead of printing the answer.

## Invisible conditions
### N-01 Nothing leaves the machine
- Condition: The tool opens no network connection and writes no file.
- Check: Run it with the network disabled and compare the folder listing before and after.
- Source: IV-03

## Permission scope
Changes inside the project folder only. No installs, no network access.

## Agent discretion
Internal structure of the code, wording of the usage line.
```

- **Observable.** The human must be able to look and say "it worked" or "it did not". A vague word such as "fast" becomes a number and a way to measure it. At least one scene walks the core use from start to finish.
- **3 to 7 scenes** (P1: at least 3 always, at most 7 in version 1). More than seven in the first brief means the scope is too large: cut it or split the project. A scene that feedback adds beyond seven is handled as a scope addition.
- **3 failure scenes**: concrete situations the human would call a failure (P1: at least three numbered items).
- **Invisible conditions** are requirements the human cannot see by running the product: security, data correctness, performance numbers. Each is an `N-nn` item whose Check says how the verifier will check it, or the section holds the single line `None.` (P1).
- **Source** cites interview ids (`IV-03`) or feedback ids (`FB-1-02`), or says `[assumed]`. At most 30 percent of the scenes may rest on `[assumed]` alone (P1), so a three-scene brief can have none. Above that, ask the human more.
- **Failure scenes and invisible conditions outrank agent discretion.** A clash between them is never settled by discretion.
- Field names and tokens stay in English; the text after them may be in any language. Placeholders, HTML comments and fenced code do not count as content (P1).
- **The planning conversation.** Three or four questions at a time, each with options and the agent's own guess; documents before questions; no question that fills no field of the brief. "I do not know" is a valid answer: it goes to agent discretion when no pass line depends on it, otherwise the agent researches read-only and returns with options. Answers are kept verbatim with ids in the project's `raw/interview.md`. Later projects start from `wiki/questions.md` and `wiki/taste.md` and ask only what changed. After three rounds without a confirmable brief the agent stops asking and says what is undecided.

Before asking for confirmation the facilitator runs six exit tests:

| Test | Passes when |
|---|---|
| E1 Stranger | a fresh context reads only the brief and says what is built, what the human judges by, and what blocks the start; it also checks that the numbers in the scenes and the invisible conditions agree. Every misreading is the next question. |
| E2 Can fail, E3 Observable | three concrete failure scenes are written; every scene has an observable Expected and a Check |
| E4 Looseness | a fresh context tries to write, per scene, a result that meets Expected and would still disappoint. Where that is easy, Expected is too loose. |
| E5 Constraint collision | the scenes are reachable inside the limits; if not, the scope is cut now |
| E6 Primary source | purpose and scenes come from the human's words; assumptions are marked |

E1 and E4 run once. Each finding is handled in one of three ways: a real preference is asked or shown in the preview; a point with one sensible default is closed by the facilitator and marked `[assumed]`; a detail that changes no scene result goes to agent discretion. The facilitator also dry-runs every Check method and the permission scope with the real tools; what does not work is fixed before confirmation or handed to the human as something to check personally.

**At confirmation the human is shown three things together, never the preview alone.** (1) A preview, marked as a preview and thrown away afterwards: a screen sketch or clickable mock-up, example input and output for a command line tool, sample results for data work; at least one example value does not divide evenly. (2) The scene list, one or two plain sentences per scene, with the location of the full brief. (3) A separate list, "things I decided for you", with one line for everything the facilitator closed as `[assumed]`.

The confirming words are stored verbatim and the brief is frozen with `intent.py confirm` (P2). From then on `INTENT.md` must keep the confirmed hash; a change is a new version (`# Intent v2: ...`) confirmed with a new utterance, and earlier versions are kept. Until the first confirmation `product/` and `evidence/` must stay empty, apart from `.gitkeep` and `.DS_Store` files (P1); previews live under `raw/`.

## Permission scope, limits, stops and decisions

| Kind of action | Default |
|---|---|
| Reading; changes inside the project folder | allowed |
| Reversible changes outside the project folder | allowed after a backup |
| Irreversible actions (payments and charges, production deploys, data deletion, sending or publishing outside, account and credential changes) | forbidden unless the brief names them |
| Shared resources of the human's working environment (clipboard, open browser tabs and windows, running programs) | forbidden unless the brief names them |

- **A declaration, not a boundary.** The permission scope describes how the maker and the verifier may work. The tools do not enforce it. Enforcement is the runtime's permission settings, isolated environments and separate credentials: the facilitator proposes the settings and the human applies them once before confirming.
- **Limits** are the time and cost for building. Fixes after verification count against them; verifying and preparing the showcase do not. When a limit is reached, building stops and the state as it is gets verified and shown, with the remaining work listed. The human is not asked. A feedback round uses the limits the human states, or the original ones.
- **Build rules.** The smallest working path comes first: one core scene working end to end as a person would meet it. Scenes become failing tests, then pass, then everything runs again. The finished product goes in `product/` only. The run guide `work/RUN.md` tells the verifier how to run it and how to reach each scene's starting state, with no claims about results. How the maker splits the work is its own choice, with three invariants: coordination in one place, workers in isolated contexts, no direct writes to shared truth.
- **Two stop conditions** send the maker back to the human, and nothing else does: an action outside the permission scope is needed, or the brief contradicts itself or a scene proves unreachable. Questions are bundled, each with options and a recommendation, and unaffected work continues. A real person answers, also in stand-in mode. A mismatch that an interpretation resolves without changing any verdict is not a stop; it is recorded as a decision the human is told about.
- **Decisions.** The maker settles everything else itself and records it in `work/DECISIONS.md`: number, decision, alternatives, reason, cost to undo, tell the person. "Tell the person" is yes only when an ordinary user would likely have chosen differently had they known. The showcase surfaces at most five of those, most important first, plus the total count and where the record is. After judging, the verifier reads the record and adds any decision that should have been surfaced.

## Verification and the showcase

- **Separation.** A green maker suite is not a passed product: in both trial runs the separated verifier found defects after the maker's own tests had passed. The verifier is a different model than the maker, or at least a fresh context. Until every verdict is given it receives four things: `INTENT.md`, `product/`, the run guide `work/RUN.md` and the maker's automated tests. It reads the instruction files and `RULES.md` as well, but not the maker's report or test results, and `work/DECISIONS.md` only after judging. The list of inputs is recorded in `evidence/`.
- **Layer 1, deterministic.** The verifier reruns build, tests and static checks itself. Passing is necessary, nothing more.
- **Layer 2, performing the scenes.** Each scene and invisible condition is performed on the real surface (browser, simulator, terminal) as a user would, and recorded: one unedited recording per scene, failures included. Where video is impossible, a screenshot sequence and logs take its place, and the showcase says so.
- **Layer 3, breaking it.** Each scene is performed again with other values and another order, then the verifier explores outside the scenes: odd input, boundaries, interruption, rapid repeats.
- **Checking the verifier.** Once per project, before the real verification, the facilitator hands the verifier a deliberately broken copy of the product under a neutral name. If the verifier does not report a failure, its verdicts are not used and the verifier or the method is replaced. After two failures the showcase says the verification device is unconfirmed and every scene is shown as UNVERIFIED.
- **Verdicts.** The verifier writes `evidence/verdicts.json` with exactly the keys of `templates/verdicts.json`: one `PASS`, `FAIL` or `UNVERIFIED` per scene and invisible condition, bound to the hash of the `INTENT.md` that was verified, with the real UTC time of verification, which cannot be earlier than that brief's confirmation (P3). A PASS needs at least one non-empty evidence file inside `evidence/`, and no file is listed twice in one item (P3). The `verifier` field is the verifier's own id: lower-case letters, digits, hyphens and underscores, never a maker or facilitator name (P3). That is a naming rule, not proof of separation. UNVERIFIED never becomes PASS (P4). A FAIL goes back to the maker with the defect list, and after the fix every scene is verified again from a fresh starting state. A Check that was not possible and was replaced by another goes under `method_substitutions`.
- **Defects found outside the scenes.** One that matches a failure scene or breaks an invisible condition is returned to the maker exactly like a FAIL. Any other is returned once per round; a new one found on the next verification is shown, not fixed.

`SHOWCASE.md` has seven numbered sections and a final `## Records` (P4): 1 how to run (one command or one address, three lines at most); 2 scene results (per scene one verdict line, one procedure to follow and one line on what to look for; not a table; anything the human must check personally comes first); 3 what the AI checked because the human cannot see it; 4 defects found outside the scenes that remain; 5 decisions the human should know about; 6 what was not done and known limits, including a limit that was reached; 7 answers to each feedback item of the previous round. The verifier writes 1 to 4 and Records from `evidence/` only. The facilitator adds 5 to 7, each item with its source, and never edits 1 to 4.

The reader may not be a developer, so: plain words; no self-assessment such as "all done"; steps to paste are whole independent blocks and contain no delete commands; nobody types the same thing twice. Sections 1 to 7 say "scene 1" and never an internal id (P4). Ids and evidence paths live only in `## Records`, and the verdicts there must repeat `verdicts.json` token for token (P4). Every non-blank line under `## Records` reads `- <id>: <token>`, optionally followed by ` | <text>`, and nothing else is allowed there: no indentation, no other bullets, no tables, no fences, and no second verdict or answer token in the text after the bar (P4). Examples: `- S-01: PASS | evidence/S-01.log`, `- FB-1-01: applied` and `- FB-1-02: not applied | the reason`.

## Acceptance and feedback

The human runs the product (preferred) or watches the recordings and gives one token per scene: `ACCEPT` (this is what I wanted), `REVISE` (right idea, fix this) or `NOT_INTENDED` (not what I meant). A scene the verifier left UNVERIFIED is for the human to try; a scene nobody checked is `NOT_CHECKED`, which is not an acceptance. The facilitator stores each round with `delivery.py accept` (P5): who judged (`human` or `stand-in`), one verdict per scene, the feedback items, and the verbatim words beside them. With no judgement from the human the agents wait; they never record an acceptance or an ending on their own.

**Delivered** means two things hold: the human accepted every scene in explicit words, and every invisible condition is PASS. A condition left FAIL or UNVERIFIED needs the human's explicit words in a new brief version: the condition removed, or marked `Accepted unverified: yes`. Accepting everything while also asking for changes is still delivered; the facilitator asks whether to run one more round. The human may also ACCEPT a scene the verifier marked FAIL: the project is still delivered, and the status lists that scene under `accepted despite verifier FAIL`.

Feedback is appended verbatim to `FEEDBACK.md`, which only grows (W5), with ids (`FB-1-01` is round 1, item 1) and one class per item. The same ids and classes go into the acceptance record (P5).

| Class | Meaning | What changes | Promoted to |
|---|---|---|---|
| `defect` | the scene is right and the product does not match it; verification missed it | the product | `RULES.md` |
| `missed-intent` | the scene was wrong or missing because planning did not ask | the scene | `wiki/questions.md` |
| `taste` | a preference, not right or wrong | the scene: the preference is written into Expected | `wiki/taste.md` |
| `scope` | a new demand that was not in the brief | the human decides: now or later | nothing |
| `process` | about the showcase or the way of working | the next showcase | `RULES.md` or `wiki/standing.md` |
| `limit-accepted` | the human accepts a known limit | nothing | nothing; recorded only |

- **Feedback fixes the criteria, not the product.** Only a defect is fixed directly, and the reason verification missed it becomes a rule. Everything else changes or adds a scene first; the rebuild follows. A defect must quote the scene and the Expected sentence it breaks; with nothing to quote it is missed-intent.
- Every round the facilitator sends the human its reading: the class per item, the plan, the changed scenes. The human may change a class. New or changed scenes need a confirmed new brief version before work continues; a round of defects only does not wait.
- **Every feedback item gets an answer** in the next showcase: applied, or not applied with the reason (P4). After a rebuild every scene is verified again, not only the changed ones.
- The same scene judged NOT_INTENDED twice in a row stops the fixing and reopens the planning conversation for that scene.
- The human may end the project at any time. That is one way of closing, not a failure: the reason is kept verbatim and lessons are promoted as usual.

**Stand-in mode.** When the human cannot judge every round, the brief may set `Acceptance mode: stand-in`. The stand-in is one agent per project, separate from facilitator, maker and verifier. It receives the brief, the interview, `wiki/taste.md`, `wiki/standing.md`, the showcase and `product/`, but not `work/` or the verifier's notes. It runs the product as the human would, uses it once in its own way, and gives its reasons from the brief, the interview or the taste file. The prompt it was given is kept verbatim in `evidence/` and must not lead the verdict. A stand-in may confirm a later brief version only to add or tighten, and the tool holds it to that (P2): the new brief is compared byte for byte with the previous snapshot, and only five differences pass. They are the version number in the title; new scene blocks; the Expected and Source values of an existing scene; failure scenes appended after the existing ones; new invisible-condition blocks. Everything else must be identical, and added or changed text may not contain a heading (also an underlined one), an HTML comment, a code fence or a control character. The sentences a stand-in writes inside Expected and Source are not machine-checked, so agents take permissions and limits only from their own sections, never from a sentence inside a scene. A stand-in may not:

- confirm version 1 of a brief (P2), or judge when the brief's mode is `human` (P5);
- accept a scene the verifier did not pass: a stand-in ACCEPT on a scene marked FAIL or UNVERIFIED blocks `STAND_IN_DELIVERED` and is listed under `blocked by`, because only the human can accept that;
- answer a stop question, widen the permission scope or the limits, or end the project (P2: the header fields, the Permission scope section and the Agent discretion section stay byte-identical in a version it confirms);
- remove or weaken a scene, a failure scene or an invisible condition, or accept a condition unverified (P2 refuses a removed, moved or renamed block, a changed Situation, Action or Check, a changed existing failure scene and a new `Accepted unverified: yes`; whether an Expected text was weakened is not machine-checkable, so a human should read every version a stand-in confirmed);
- pass an item it could not check (that is `NOT_CHECKED` and goes to the human), reopen planning after two NOT_INTENDED verdicts in a row on one scene, or continue past a reached limit: all three go to the human;
- be replaced by another stand-in after saying REVISE or NOT_INTENDED in order to obtain an acceptance, or have its preferences promoted to the taste file, which holds only what came from the human's own words.

**Two delivered states.** `DELIVERED` exists only when the human judged. A stand-in's acceptance is `STAND_IN_DELIVERED`, and human acceptance stays `NOT_RUN`. The facilitator then sends the human one page: the state, what is left for them to check, what the stand-in changed in the brief, and how to run the product. The human may judge at any time and that judgement wins; where it differs from the stand-in's, the difference goes into the taste file.

## Instruction layers and the wiki

Nobody is in the room during the build, so the rules live in files, not in conversation. In tools that load nested `CLAUDE.md` files the four layers apply themselves.

| Layer | File | Holds |
|---|---|---|
| Global | the user's global instruction file | the five base principles |
| Workspace | `CLAUDE.md` | identity and principles, the wiki protocol, the permission defaults |
| Shared project protocol | `projects/CLAUDE.md` | the rules per role: the flow, what each role does and never does, folders, the decision record and run guide, stop conditions, inputs per role, the showcase format. It opens with "read INTENT.md before any work". |
| Project | `projects/YYYY-MM-DD_name/CLAUDE.md` | permission scope, limits and acceptance mode copied from the confirmed brief, plus tool limits from the standing conditions. Not how to run the product. |

A confirmed `INTENT.md` wins over these files, and they win over a call prompt. The facilitator calls the maker and the verifier with the role named and only call-specific content; the rules are read from the files. Instruction files hold no claims about results, because the verifier and the stand-in read them too. The five base principles:

1. State assumptions; when unsure, ask. While planning that means asking the human. While building it means deciding, recording the decision, and stopping only on a stop condition.
2. Build only what was asked, in the simplest way.
3. Change only what the task needs.
4. Define success first, then iterate until it is verified.
5. Plan multi-step work first. Approval is needed at two points only: confirming the intent brief and judging the result. Work inside a confirmed brief is not approved again step by step. (This is the principle v1.0 revised.)

The workspace root is the wiki, the outer loop kept from v0.7.0, and the facilitator owns it:

- **Ingest.** A source enters root `raw/` only with one line saying why, logged in `logs/`. It gets one verdict: keep, merge, already known, exclude, hold. When unsure, hold.
- **Query.** Every task starts from `index.md`. Root documents, wiki pages and each project's `INTENT.md`, `SHOWCASE.md` and `FEEDBACK.md` are reachable from it by links (W1, W2). The index is edited in place, never appended to.
- **Lint.** A script, not a habit: `python3 tools/lint.py .` once every time a project closes.
- **Typed pages.** A wiki page opens with its kind (concept, procedure, insight, incident, judgement), date, source and an evidence mark (`[hypothesis]`, `[measured]`, `[proven]`), and links to at least one related page.
- **Fixed pages.** `wiki/questions.md` holds the questions that would have prevented a missed-intent item. `wiki/taste.md` holds the human's recurring preferences and reasons for rejection, and every point where the human overruled a stand-in. `wiki/standing.md` holds what is the same every time for this user and environment: usual permission settings, limits, tool limits. `RULES.md` holds prevention rules, each with its origin: what verification missed, what to add to the next break attempt, lessons about the showcase. Planning, the verifier's layer 3 and the stand-in all read these pages.
- **Closing.** Delivered and closed are different. A project is closed when it is delivered, stand-in delivered or ended by the human, and the facilitator has promoted the lessons and run the lint once. Closing has no status value in the tools; it is the facilitator's act.

## Folder tree

This is what `scaffold.py` writes; the notes also say what the agents and the tools add later. Rename things in the script, never per project. Files under `raw/` never change once the lint has seen them (W4), so a later round of interview answers goes into a new file.

```
workspace/
  .ldl-version          1.0.0
  CLAUDE.md             workspace instructions
  RULES.md              verification and prevention rules, each with its origin
  index.md              the index; managed documents are reachable from here
  raw/                  sources collected outside any project; never edited
  wiki/                 questions.md, taste.md, standing.md, and your own pages
  templates/            INTENT.md, SHOWCASE.md, FEEDBACK.md, PROJECT_CLAUDE.md, verdicts.json, acceptance.json
  logs/                 log.md, append-only; .lint-state.json is the baseline the tools keep
  tools/                scaffold.py, lint.py, intent.py, delivery.py, workflow.py
  projects/
    CLAUDE.md           shared project protocol
    YYYY-MM-DD_name/    the start date; never renamed
      CLAUDE.md         project instructions, written after confirmation
      INTENT.md         the intent brief; the human confirms it
      SHOWCASE.md       what the human or the stand-in is shown and judges
      FEEDBACK.md       verbatim feedback, classes and readings; append-only
      raw/              interview and previews; utterances/, intent-versions/, confirmations/ and acceptance/ are written only by the tools
      product/          the finished product only
      work/             the maker's space, free form; DECISIONS.md, RUN.md and the automated tests
      evidence/         the verifier's output: input list, verdicts.json, recordings, logs
```

## The reference tools

Five files, standard library only. Every command exits 0 on pass and 1 on fail, and prints one finding per line with its rule code. `PROJECT` is a project folder inside a v1 workspace, such as `projects/2026-12-03_split-bill`; `confirm`, `accept`, `reconcile` and `status` report W4 for a folder anywhere else, and `lint.py` runs on the workspace root, not on a project. `confirm` stores the utterance, a byte snapshot of the brief and a record with both hashes as create-only files under `raw/`. `accept` refuses unless `reconcile` passes; its `--record` is a JSON file with only `judged_by`, `verdicts` and `feedback` (template in `templates/acceptance.json`), and the tool computes the round number, both hashes and the time itself. `raw-put` reports a refusal as R1, which includes any path into the four record folders named below, and an unexpected internal error in any tool is one line with code E0.

```
python3 tools/scaffold.py init WORKSPACE                 # create a workspace; never overwrites a file
python3 tools/scaffold.py new NAME --root WORKSPACE      # create a project skeleton and add it to index.md (--date YYYY-MM-DD, default today)
python3 tools/intent.py check PROJECT                    # P1: grammar of INTENT.md
python3 tools/intent.py confirm PROJECT --utterance FILE --by human   # P2: freeze the current version (--by stand-in for a later version)
python3 tools/intent.py verify PROJECT                   # P2 and W4: is the confirmed brief still frozen, are its records untouched
python3 tools/workflow.py raw-put PROJECT RELATIVE_PATH SOURCE   # copy a file into PROJECT/raw/, create-only
python3 tools/delivery.py reconcile PROJECT              # P1 to P5 on one project; verdicts and a written showcase required
python3 tools/delivery.py accept PROJECT --record FILE --utterance FILE   # P5: store one acceptance round
python3 tools/delivery.py status PROJECT                 # derived state; read-only (--format json for machines)
python3 tools/lint.py WORKSPACE                          # W1 to W7 on the workspace, P1 to P5 on every project
python3 tools/lint.py WORKSPACE --rebaseline             # only after the baseline was lost: record what is on disk, note it in logs/log.md
python3 tools/lint.py --selftest                         # plant hostile fixtures, demand the exact verdict for each
```

**Records and the baseline.** `confirm` and `accept` register every file they write in the lint baseline, `logs/.lint-state.json`, at the moment they write it. An edited, deleted or hand-made file under `raw/confirmations`, `raw/acceptance`, `raw/intent-versions` or `raw/utterances` is a W4 finding in `lint.py`, `intent.py verify` and `delivery.py reconcile`, and makes `delivery.py status` UNKNOWN. If the baseline cannot be updated, `confirm` and `accept` store nothing. So is a missing baseline while records exist. The only way back is `--rebaseline`, which accepts whatever is on disk as the new baseline and appends one dated line to `logs/log.md`. Each record names its own utterance file, and times never go backwards: a confirmation is not earlier than the previous version's (P2), an acceptance round is not earlier than the previous round or the confirmation it binds (P5), and `verified_at` is not earlier than the confirmation of the brief it binds (P3).

| Code | What it checks |
|---|---|
| W1 | every relative link reachable from `index.md` resolves |
| W2 | root documents, wiki pages and each project's `INTENT.md`, `SHOWCASE.md` and `FEEDBACK.md` are reachable from `index.md` |
| W3 | `projects/` and its project folders are real folders, not symlinks, named `YYYY-MM-DD_name` without control characters |
| W4 | files under any `raw/` never change or disappear; no symlinks; a file in a project's four record folders was registered by the tool that wrote it |
| W5 | `logs/` and every `FEEDBACK.md` only grow |
| W6 | `CLAUDE.md` and `projects/CLAUDE.md` do not carry the unwritten-template sentinel |
| W7 | `.ldl-version` is 1.x.y; a v0.x or unmarked non-empty folder is refused |
| P1 | intent grammar; before the first confirmation `product/` and `evidence/` hold nothing but `.gitkeep` or `.DS_Store` files |
| P2 | freeze: `INTENT.md` keeps the confirmed hash, versions are contiguous, each record names its own utterance file, times do not go backwards, version 1 is confirmed by a human, a stand-in version differs from the previous snapshot only in the five allowed ways |
| P3 | `verdicts.json`: exactly the template's keys, bound to the current `INTENT.md` and not older than its confirmation, one verdict per scene and condition, evidence files that exist and are not repeated, a verifier id that follows the naming rule |
| P4 | showcase: sections 1 to 7 and Records, Records lines in the fixed format and equal to `verdicts.json`, no internal ids outside Records, each feedback item of the previous round answered |
| P5 | acceptance rounds: contiguous, bound to a confirmed brief, each naming its own utterance file, times not going backwards, one verdict per scene, valid feedback ids and classes, a stand-in judges only in stand-in mode |

`delivery.py status` derives one state from the records on disk and writes nothing. An acceptance that lacks something (a NOT_CHECKED scene, an unverified condition, a stand-in ACCEPT on a scene the verifier did not pass) falls back to VERIFYING or READY_TO_SHOW with the reasons listed under `blocked by`. A scene the human accepted although the verifier marked it FAIL appears under `accepted despite verifier FAIL` (JSON key `accepted_despite_verifier_fail`) and does not block DELIVERED.

| State | Meaning |
|---|---|
| `NOT_CONFIRMED` | no confirmation record |
| `BUILDING` | confirmed; no verdicts bound to the current brief |
| `VERIFYING` | current verdicts exist and some are FAIL |
| `READY_TO_SHOW` | current verdicts exist and none is FAIL |
| `IN_FEEDBACK` | the latest acceptance has a REVISE or NOT_INTENDED, or is bound to an older `INTENT.md` or `SHOWCASE.md` |
| `DELIVERED` | the latest acceptance is by the human, bound to the current files, every scene ACCEPT, every invisible condition PASS or accepted unverified in the brief |
| `STAND_IN_DELIVERED` | the same, judged by the stand-in |
| `UNKNOWN` | something needed is missing, unreadable or fails its rule, or a raw record differs from the baseline; exit code 1; never rolled up to a delivered state |

**What the checks are not.** They bind declarations to file hashes and report whether those are consistent. A PASS does not mean the product is good. They are not identity authentication: `--by human` and `"judged_by": "human"` are declared strings, and the rule for the verifier id is a naming rule. They are not an OS sandbox: nothing confines a process, and the permission scope is not enforced. Whether an Expected text was weakened is not machine-checkable. The baseline lives inside the workspace: it is tamper evidence against an agent working inside a project, not protection against someone who rewrites the whole workspace or edits `logs/.lint-state.json` itself. Earlier showcases are not kept, so a past round's showcase hash can only be compared with the current file. The lint does not judge wiki page headers, showcase wording or the project instruction file.

## Installation procedure, executed by the agent

- **Step 0, preflight.** Probe the host: can the agent write instruction files (`CLAUDE.md` and its kin) unattended? Some hosts protect them behind per-file approval, and an unattended install stalls there. If they are protected, present the human one approval packet up front listing every instruction file the install will write: the global file, `CLAUDE.md`, `projects/CLAUDE.md` and one `CLAUDE.md` per project. If the user has no global instruction file, create it with the five base principles. The scaffolder and the lint use the name `CLAUDE.md`; an agent that does not auto-load that name must be told at each session start to read the workspace file, the shared protocol and the project file, because that is not automatic.
- **Step 1, scaffold.** Get the `tools/` folder of the [source repository](https://github.com/daniel-kjseo/llm-delivery-loop) at the same revision as this document. Ask the user where to install, then run `scaffold.py init` once and `scaffold.py new` for the first project. `init` refuses a folder that carries a v0.x marker or is non-empty without a marker (W7), and copies the five tools into the workspace. Install only what is listed here.
- **Step 2, interview and confirm.** Run the planning conversation, keep the answers verbatim under the project's `raw/`, write `INTENT.md`, run `intent.py check` and the exit tests, show the preview with the scene list and the assumed items, and store the human's confirming words with `intent.py confirm`. Do not skip the conversation and write the brief from inference.
- **Step 3, write the instruction files in the user's own words.** `CLAUDE.md` and `projects/CLAUDE.md` are scaffolded as working English defaults. Rewrite them in the user's language and words, keep their parts, and add the user's own rules; never paste this document into them. Write the project `CLAUDE.md` from the confirmed brief and delete its sentinel line. The goal: a future session behaves by the method without ever seeing this file. W6 only refuses a workspace file that still carries the sentinel; whether the files were really rewritten is not checked.
- **Step 4, verify the installation.** Run `python3 tools/lint.py --selftest`, then `python3 tools/lint.py WORKSPACE` on the workspace root, `python3 tools/intent.py verify PROJECT` and `python3 tools/delivery.py status PROJECT` (expected state: BUILDING). Report the output of what was executed, not intentions.

## What is and is not established

- **Efficacy is unmeasured.** There is no baseline and no measured comparison with v0.7.0 or with working without a method.
- Before release, v1.0.0 was exercised in two small end-to-end trial runs, a command-line tool and a single-file web page. It was released by the owner's decision with that as the only recorded use. In both an AI stand-in sat in the human seat, so acceptance by a real person is not established by them. Those runs produced 38 recorded problems with the specification, which were folded back into the method described here.
- Recordings and hands-on use verify only what a person can see. Invisible conditions depend on the verifier, and the verifier can be wrong. A fresh context of the same model is independent access to information, not a different model and not a real user. Maker and verifier work from the same scenes, so a product fitted only to the script can pass. Layer 3 and the human's own use reduce that; they do not remove it.
- A stand-in does not know what the human privately wants; in the two trial runs the stand-in never said NOT_INTENDED. And the facilitator classifies the feedback: if the human does not read the reading, a wrong class stands.
- Not covered yet: deliverables that are documents or analysis (reports, decks), where running and recording do not fit; experiments with real users after launch; whether a permission scope alone is enough for work touching law, payments or personal data.
- Worth recording per project, though no tool collects it and there are no targets yet: the human's time in planning, the time from confirmation to the first showcase, the number of feedback rounds, the items per feedback class, and the stops with their reasons.

## Mapping from v0.7.0

| v0.7.0 | v1.0 |
|---|---|
| Phase 0 interview, verbatim record, exit tests T1 to T5 | kept: step 1 planning, exit tests E1 to E6 |
| Gate 1 contract approval; gate 4 final delivery | became confirmation of the intent brief, and acceptance judged by using the showcase instead of reviewing documents |
| Gate 2 problem finalized; gate 3 solution finalized | removed as human gates; now maker decisions in the decision record |
| Seven phase documents, the PROGRESS ledger, evaluation criteria and the judge grammar | became two documents for the human, INTENT and SHOWCASE, with acceptance scenes and invisible conditions; the rest is the maker's choice |
| The maker never grades its own work; the verifier separation ladder; process, artifact and acceptance as separate verdicts; feedback fixes the criteria | kept; verifier separation is now required, and feedback is made concrete as scene revisions |
| Four instruction layers; the outer loop (Ingest, Query, Lint) and the wiki | kept; the approval points of the fifth principle changed; question bank, taste file and standing conditions added as fixed pages |
| Delegated approval (`delegated-agent`) | only at acceptance, as the stand-in, recorded apart from human acceptance |
| Four profiles; typed gate decisions, owner inbox, approved-job binding, runner ledger; release and experiment ledgers | removed; risk is handled by the permission scope, and experiments with real users are outside v1.0 |
| Eight tools | five tools: scaffold, lint, intent, delivery, workflow |

## Principles

- The human's job: say what they want, and judge the result by using it. The agents' job: everything else.
- A prompt is a request; structure is enforcement. Promote deterministic boundaries to checks, and never make a check pretend to be judgement. Feedback fixes the criteria, not the product.
- This document is a pattern. Fit names and formats to your work, but do it once, in the script. A convention that is only written down will drift.
- The rules here came from things that broke. If something breaks for you, open an issue; that is how the ratchet turns.

## About LDL

**LDL - LLM Delivery Loop.** Maintained by [@daniel-kjseo](https://github.com/daniel-kjseo). MIT licensed: use it, fork it, rename it to fit your team.

- Site: <https://daniel-kjseo.github.io/llm-delivery-loop/>
- Source: <https://github.com/daniel-kjseo/llm-delivery-loop>
- Related reading: [LLM Wiki](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f) by Andrej Karpathy. LDL is the delivery-side counterpart.

Found this useful, or ran it on a real project? Open an issue with what broke. Every failure becomes a rule, which is the whole point.
