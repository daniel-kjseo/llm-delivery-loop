# LDL - LLM Delivery Loop

**A method for building things with AI: you decide what you want and judge what you get; the AI builds in between; every project makes the next one easier.**

LDL (LLM Delivery Loop) is a delivery method in the same family as Waterfall, Agile and Prototyping, for work where AI agents do most of the building. It is not a rulebook and not a tool. It offers a loop, a few roles, a few artifacts, and a set of practices you pick from to fit your project. If the [LLM Wiki](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f) compounds knowledge, LDL compounds delivery.

> **Version.** This is LDL 1.1, release `v1.1.0`. Release `v1.0.0` described the same loop as a set of enforced rules with a toolset; 1.1 keeps the loop and makes everything else a choice. The toolset is still here as an optional starter kit: [TOOLS.md](TOOLS.md). Releases and policy: [AUTHORITY.md](AUTHORITY.md). Lessons that shaped the method: [REVIEW_LOG.md](REVIEW_LOG.md).

> **Quick start.** Paste this document into your agent (Claude Code, Codex, Cursor, Gemini CLI, or any agent that can read and write files) and say: *"Use LDL for this: (what you want)."* Nothing to install.

## Why a method for AI-built work

Every delivery method puts the human's effort where the scarce thing is.

- **Waterfall** assumes building is slow and expensive, so it fixes the whole specification before building starts.
- **Agile** assumes a team builds in short iterations, so it keeps the customer close and adapts every few weeks.
- **Prototyping** assumes nobody knows yet what users want, so it builds throwaway versions to learn.

When AI agents build, building is fast and cheap. Two things become scarce instead: **knowing exactly what you want**, and **knowing whether what came out is really it**. LDL spends the human's time on those two and gives the rest to the AI.

| Method | Optimizes for | Where the human spends time | Feedback comes from |
|---|---|---|---|
| Waterfall | a predictable large build | writing and approving specifications | the end of the project |
| Agile (e.g. Scrum) | adapting to change in a team | planning and review every iteration | a working increment every few weeks |
| Prototyping | learning what users want | evaluating throwaway prototypes | the prototype |
| **LDL** | getting from a wish to a result you accept, when AI builds | saying what you want, then trying what came out | the result itself, often within hours |

LDL combines well with the others: a Scrum team can run LDL inside a sprint, and a prototype can be an LDL project.

## Values

We value

- **results you can try** over reports about progress,
- **agreeing what "done" looks like** over prescribing how to build it,
- **an independent check** over the builder's own assurance,
- **learning carried into the next project** over starting from zero each time.

There is value in the items on the right; we value the items on the left more.

## Principles

1. The human's time goes to two moments: saying what they want, and judging what they got.
2. "Done" is described as scenes a person can see: *when I do this, that happens.*
3. Show something early: a preview before building, then the smallest working slice.
4. The builder does not grade its own work.
5. Between the two moments the AI decides, keeps a record of its decisions, and asks only when it must.
6. When the result is wrong because the description of done was wrong, fix the description first, then the product.
7. What a project teaches is written down where the next project will read it.
8. Use as much of the method as the project needs. A one-hour script and a payment system do not need the same ceremony.

## The loop

```
  Intent ---> Build ---> Check ---> Show ---> Judge ---> Learn
    ^                                           |
    |------------------ feedback ---------------|
```

### 1. Intent: say what you want

Turn a wish into a description of done that the person can judge with their own eyes.

- **Talk, do not fill in a form.** The AI asks a few questions at a time, offers options and its own guess, and asks for existing material (notes, screenshots, an old version) before asking more.
- **Write acceptance scenes.** Each scene is a situation, an action and an expected result that a person can observe. Three to seven scenes are enough for a small project; at least one walks the main use from start to finish.
- **Add what would count as failure**, and requirements nobody can see by trying the result: security, data correctness, speed.
- **Say what the AI may decide alone and what it must not do**: spending money, deleting data, publishing, touching production.
- **Show a preview** (a sketch, a sample output, a clickable mock-up) and confirm the scenes against it. People judge pictures and examples better than paragraphs.

Output: an **intent brief**.

### 2. Build: let the AI work

- The AI works inside the brief without asking for approval step by step.
- The smallest end-to-end slice comes first: one scene working as a person would meet it. Scenes become tests.
- Choices the brief left open are made and written in a decision log; the few that a user would likely have chosen differently are flagged for the showcase.
- A good default: the AI stops and asks only when it needs something the brief did not allow, or when the brief turns out to contradict itself.
- If the time or cost limit is reached, it stops building, checks and shows what exists, and says what is left.

### 3. Check: someone else tries it

- Someone other than the builder performs each scene as a user would: a different model, a fresh context of the same model, or a person. In a single-agent tool, a new session or a subagent that sees only the brief and the result is enough.
- Then they try to break it: other values, another order, odd input, interruption.
- Each scene gets a verdict with evidence: a recording, a log, a screenshot. Report "could not check" as it is, not as "works".
- Failures go back to Build. After a fix it pays to check every scene again, not only the fixed one.

### 4. Show: make it easy to try

- Prepare the result so the person can start within five minutes: how to run it, then one short procedure per scene and what to look for.
- Write for someone who may not be a developer. Say plainly what was not checked and which decisions the AI made on its own.

Output: a **showcase**.

### 5. Judge: try it and decide

- The person tries the result and says, for each scene: *this is it*, *fix this*, or *this is not what I meant*.
- Who judges is the project's call. Usually it is the person who wanted the result. It can be a user, a teammate, or, when that fits the stakes, an AI given the brief, the person's own words and preferences, and the result. Note who judged.
- Feedback is sorted before anything is changed: a **defect** (the result misses a scene), a **missed intent** (the scene itself was wrong or missing), a **preference**, or **new scope**. A defect usually means fixing the product; the others usually mean changing the scenes first.
- The loop returns to Build until the result is accepted or the person decides to stop.

### 6. Learn: carry it forward

- When the project ends, move what it taught into a shared knowledge base: questions that should have been asked at the start, the person's recurring preferences, constraints that are always the same, and checks that caught or missed defects.
- The next project starts by reading it, so its first conversation is shorter and its checks are sharper.

## Roles

| Role | Responsibility | Usually held by |
|---|---|---|
| **Owner** | wants the result, describes done, judges | a person |
| **Builder** | builds within the intent, logs decisions | an AI agent, or several |
| **Checker** | checks each scene independently, with evidence | a different model or a fresh context; sometimes a person |
| **Coordinator** (optional) | runs the conversation, calls builder and checker, keeps the records and the knowledge base | an AI agent; in small projects the builder's own session |

Roles can be combined in small projects. Keep the builder and the checker apart wherever you can; when you cannot, say so in the showcase.

## Artifacts

All formats are suggestions. Keep them small; a page each is plenty.

- **Intent brief** (`INTENT.md`): purpose, deliverable, who uses it, acceptance scenes, failure scenes, invisible requirements, what the AI may and may not do, limits on time and cost.
- **Showcase** (`SHOWCASE.md`): how to run it, one procedure and one verdict per scene, what was not checked, the decisions worth knowing.
- **Feedback log** (`FEEDBACK.md`): what the owner said, how it was sorted, what changed.
- **Knowledge base**: a folder of markdown notes that the AI writes and keeps up to date, one page per topic, reachable from one index page (the LLM Wiki style), plus the instruction files your agents load (for example `CLAUDE.md` or `AGENTS.md`, layered from global to workspace to project).

A scene looks like this:

```markdown
### Scene 2: A total that does not divide evenly
- Situation: the tool is installed; nothing else is set up.
- Action: run it with a total of 100.00 and 3 people.
- Expected: it prints 33.34, 33.33 and 33.33, and the shares add up to 100.00.
```

A workspace can be as simple as this:

```
workspace/
  CLAUDE.md          how agents work here (or AGENTS.md, or your tool's equivalent)
  index.md           the entry page of the knowledge base
  wiki/              what earlier projects taught: questions, preferences, standing conditions, lessons
  projects/
    2026-12-04_name/
      INTENT.md      what you want, as scenes
      SHOWCASE.md    how to try the result, and what was checked
      FEEDBACK.md    what you said, and what changed
                     everything else is the AI's working space
```

## Practices

Pick the practices that pay off for your project. None of them is mandatory.

| Practice | What it does | Worth it when |
|---|---|---|
| Acceptance scenes | describe done as observable situations | almost always |
| Preview before building | catches misunderstanding before any code exists | anything with a screen or an output format |
| Uneven example values | a preview with numbers that do not divide evenly shows rounding and edge cases early | money, counts, dates |
| Smallest slice first | one scene working end to end before anything else | almost always |
| Scenes as tests | each scene becomes an automated test before the code | code |
| Decision log | the AI records what it chose and why; a few are flagged for the owner | multi-step builds |
| Two stop conditions | the AI interrupts the owner only for missing permission or a contradictory brief | unattended builds |
| Independent checker | a different model or fresh context performs every scene | most code; the builder's own passing tests help, but are not a verdict on their own |
| Broken-copy check | hand the checker a deliberately broken copy first and confirm it says "fails" | when you rely on an AI checker |
| Break-it pass | other values, other order, odd input, interruption | anything others will use |
| Showcase for non-developers | steps first, jargon and ids last | when the owner is not a developer |
| Feedback sorting | defect, missed intent, preference or new scope, before changing anything | every feedback round |
| Question bank | questions that would have prevented a missed intent | from the second project on |
| Preference notes | the owner's recurring taste and reasons for rejection | when one person owns many projects |
| Standing conditions | permissions, limits and tool quirks that are always the same | from the second project on |
| Instruction files in layers | rules live in files the agent loads, not in chat | any agent that loads instruction files |
| Pointers, not pasted text | pass context as file paths and hashes, not copied reports | long or multi-agent work |
| Rules as scripts | a rule that matters is checked by a script; the rest is advice | repeated work, teams; see [TOOLS.md](TOOLS.md) |

## Tailoring

- **Small** (an hour, one person): the intent fits in the chat with three scenes; the AI builds; a fresh context checks; you try it. No files beyond the result. At the end, ask the AI to add one lesson to your agent's instruction file.
- **Medium** (days, one product): the full loop with an intent brief, a showcase, a feedback log and a knowledge base.
- **High stakes** (money, personal data, production systems, anything irreversible): add the owner's explicit approval before irreversible steps, enforce permissions in the environment (sandbox, separate credentials, read-only access) rather than in documents, keep an audit trail, and consider the strict starter kit in [TOOLS.md](TOOLS.md).
- **Team**: it helps to have one owner per project; the knowledge base is shared; checkers can be people from the team.

## Anti-patterns

- Reading the AI's report instead of trying the result.
- The builder checking its own work and calling it verified.
- Fixing the product when the description of done was what was wrong.
- Approving every step of the build, which turns the AI back into a typist.
- Heavy ceremony on small work, or none on irreversible work.
- Rules written in documents that nothing and nobody checks.
- Starting every project from zero.

## Getting started

1. Paste this document into your agent and say: *"Use LDL for this: (what you want)."*
2. Answer its questions. Look at the preview, then confirm the scenes.
3. Let it build and check. When it shows you the result, try it and say what is right and what is not.
4. When you are done, say *"File what we learned"*: the AI adds the lessons to your knowledge base or its instruction file. The next project starts from there.

To keep the method between sessions, ask your agent to write the parts you use into its instruction file in your own words. If you want folders, formats and records checked by scripts, the optional starter kit in [`tools/`](tools/) does that; see [TOOLS.md](TOOLS.md).

## What is known

- LDL grew from earlier versions (0.1 to 0.7) that were run on real projects; their failures became the lessons in [REVIEW_LOG.md](REVIEW_LOG.md).
- The 1.x loop was exercised end to end in two small trial runs (a command-line tool and a single-file web page), with an AI standing in for the owner. In both, the independent checker found defects after the builder's own tests had passed, and trying the result surfaced wishes the planning conversation had missed.
- Use by people other than the author is not yet recorded, and the effect on time or quality has not been measured. No improvement figure is claimed.
- If you run it, open an issue with what worked and what broke. That is how the method improves.

## History

- **0.1 to 0.7** (Aug to Sep 2026): a contract, four human gates and seven phases, enforced by a growing toolset. Kept at the tag `v0.7.0`.
- **1.0** (Dec 2026): the human's role reduced to intent and judgment, still enforced by a toolset. Kept at the tag `v1.0.0`.
- **1.1** (Dec 2026): the same loop, presented as a method; the toolset became an optional starter kit.

## About LDL

**LDL - LLM Delivery Loop.** Maintained by [@daniel-kjseo](https://github.com/daniel-kjseo). MIT licensed: use it, fork it, rename it to fit your team.

- Site: <https://daniel-kjseo.github.io/llm-delivery-loop/>
- Source: <https://github.com/daniel-kjseo/llm-delivery-loop>
- Related reading: [LLM Wiki](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f) by Andrej Karpathy. LDL is the delivery-side counterpart.
