# Briefs

`sup start` adds the standard rules (`worker-rules.md`): where to work, the lock, reporting, what "done" means. Don't
repeat them. A brief says only what is special about this task. Half a page is normal.

Say what is wanted and why, not how to build it. Name what the worker cannot find out: decisions, traps, and what others
are changing right now.

## Worker: `features/<name>/brief.md`

```markdown
# <what will be different for the user>

<Who asked for it and when. What is wrong or missing today, in their words if possible.>

## Goal

<Numbered, checkable results. Include the edge cases that matter: empty, slow, broken, very long, small screen.>

## Settled

<Decisions, each marked as the user's or yours.>

## Read first

<Paths: specs, notes, measurements, earlier attempts and why they failed.>

## Not part of it

<What it must not change, and where that belongs instead. Files another worker is editing.>

## Before you build

<Which questions to send first, and what to go on with meanwhile. If the user approves plans: send the plan and wait.>

## Show it

<How the user will try it, and what cannot be tested here.>
```

**With OpenSpec** (`project.planning = "openspec"`), the plan is an OpenSpec change with the feature's name. Add:

> Use this project's OpenSpec skills to propose and apply the change `<name>`. Tick each task when it is done. Validate
> with `--strict`. Don't archive it before I tell you. Review findings become tasks of the change.

Then point to the change instead of copying from it. Jobs that change no behaviour (tooling, tests, documents) need no
change. Two features must not change the same requirement at the same time.

## Design round

For matters of taste, the first brief asks for two or three clearly different designs:

- They differ in the idea, not in the colour. Each has a sentence on its price.
- Throwaway code on its own branch, no tests, no specs, all of them switchable while running.
- Today's version is next to them. The worker recommends one.

The user tries them and picks or mixes. Save their words in `feedback.md`. The real version starts on a new branch with
a new brief that names the picked state by its commit. The design branch was never merged, so ask before you delete it.

## Reviewer: `features/<name>/review-brief.md`

Start it with `sup start <name> --role reviewer`.

```markdown
# Review <name>

Review `git diff <base>...<branch>` at commit <id>. If there is a `code-review` skill, use it at level <medium|high>,
without posting anything and without fixing.

Requirements: <brief, OpenSpec change or specs>. Rules of the project: AGENTS.md.

**Settled, not up for review:** <the user's decisions, the look they approved>

**Look hardest at:** <where a mistake would hurt: data loss, other users' data, what worked before, two devices at once,
keyboard and touch, errors and slow answers. Name the places.>

**Leave alone:** <servers the user is using, with their ports>
```

For the second look, send the same reviewer the range of commits, the findings file and the rules you settled.

## Questions to the user

One form, at most four questions. Each must make sense without the chat before it: what happens today, what the choice
changes for them, two or three options, your recommendation first. No function names and no requirement IDs.
