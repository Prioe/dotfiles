---
name: avoiding-ui-slop
description: "Use before building, styling or reviewing any user-facing UI: web pages, artifacts, dashboards, app screens, components, TUIs, and the copy in them (labels, buttons, empty states, headings). Catalogues the LLM UI smells (eyebrows, fake status badges, purple gradients, card nesting, emoji, marketing copy, prompt leakage) and how to avoid them."
---

# Avoiding UI slop

Read `references/LLM_UI_SMELLS.md` in full before the first line of UI code or copy. Source:
https://gist.github.com/birep/bb865b2799d3f86d55fde62d7911afbb

Every visual element and every string must orient the user, show state, or lead to the next action. Anything that only
looks like modern software gets cut.

Before you call UI work done, run the checklist in section 4 of the reference over every screen you touched. Pay most
attention to copy: read each string as the end user and delete anything that echoes your instructions, the tech stack,
or the server's internal state.

These rules hold alongside any design skill (such as `artifact-design`); where that skill sets a palette or layout,
still apply the smell checks to what you build with it.
