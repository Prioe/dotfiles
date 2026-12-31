# Briefs

`sup start` adds the standard rules (`worker-rules.md`), so don't repeat them. A brief says only what is special about
this task: what is wanted and why, not how to build it. Half a page is normal.

## Worker: `features/<name>/brief.md`

```markdown
# <what will be different for the user>

<Who asked for it and when. What is wrong or missing today, in their words if possible.>

## Goal

<Numbered, checkable results, with the edge cases that matter.>

## Settled

<Decisions, each marked as the user's or yours.>

## Read first

<Paths: specs, notes, measurements, earlier attempts and why they failed.>

## Not part of it

<What it must not change, and files that another worker is editing.>

## Before you build

<Which questions to send first, and what to go on with meanwhile. If the user approves plans: send the plan and wait.>

## Show it

<How the user will try it, and what cannot be tested here.>
```

## Design round

For matters of taste, the first brief asks for two or three designs that differ in the idea, not in the colour. They are
throwaway code on their own branch, switchable while running, next to today's version. Each comes with its price, and
the worker recommends one.

The user picks or mixes. The real version gets a new branch and a new brief, which names the picked state by its commit.
The design branch was never merged, so ask before you delete it.

## Reviewer: `features/<name>/review-brief.md`

Start it with `sup start <name> --role reviewer`.

```markdown
# Review <name>

Review `git diff <base>...<branch>` at commit <id>. If there is a `code-review` skill, use it at level <medium|high>,
without posting anything and without fixing. Requirements: <paths>.

**Settled, not up for review:** <the user's decisions>

**Look hardest at:** <the places where a mistake would hurt most, and what worked before>

**Leave alone:** <servers the user is using, with their ports>
```

For the second look, send the same reviewer the range of commits, the findings file and the rules you settled.

## Questions to the user

One form, at most four questions. Each must make sense without the chat before it: what happens today, what the choice
changes for them, two or three options, your recommendation first. No function names and no requirement IDs.
