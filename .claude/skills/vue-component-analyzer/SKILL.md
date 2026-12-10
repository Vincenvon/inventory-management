---
name: vue-component-analyzer
description: Analyze the structure of Vue 3 components and suggest optimizations for rendering performance and code reuse — oversized components to split, helpers and markup duplicated across files that belong in a shared composable, util or component, unstable v-for keys, expensive template expressions, over-broad watchers, needless deep reactivity, eager imports of heavy views. Produces a prioritized findings report with file:line evidence, then offers to apply the fixes. Use this skill whenever someone asks to audit, review, analyze, clean up, refactor, de-duplicate, speed up or "optimize" Vue components, .vue files, views or a Vue/Vite client — or asks why a Vue page is slow, what could be reused, or where the tech debt is in the frontend — even if they don't say "analyze". Not for backend code, React/Angular, or a pure visual restyle.
---

# Vue component analyzer

The job: read a Vue 3 codebase (or the part the user points at), find the changes that would make it faster or less repetitive, and present them so the user can decide what to do. A good report is short, ranked, and concrete. A bad one lists forty generic best practices that are technically true and practically useless.

Two outputs, in this order:
1. A **findings report** (in chat, and saved to a file if the user asks or the report is long).
2. An **offer to apply fixes** — ask which ones before editing anything. Analysis is cheap to redo; an unwanted refactor across twelve files is not.

## Step 1 — Scope and inventory

Decide what to analyze. If the user named files or a folder, use that. Otherwise find the client source root (usually `src/` next to a `package.json` that depends on `vue`).

Run the bundled scanner to get a structural inventory instead of reading every file blind:

```bash
python <this-skill-dir>/scripts/scan_components.py <src-root> [--json]
```

It reports, per `.vue` file: line counts for template/script/style, whether it uses `<script setup>` or `setup()`, imports, child components, and count of `watch`, `computed`, `v-for`, `v-if`. Across files it reports function names defined in more than one file, `v-for` loops keyed by index, deep watchers, and repeated CSS class roots that suggest copy-pasted components. Treat these as **leads, not findings** — a helper named `formatDate` in five files may be five different formats, and an index key on a static list that never reorders is harmless. Every lead gets verified by reading the code before it goes in the report.

Also read the project's own conventions (CLAUDE.md, existing `composables/`, `utils/`, shared components). A suggestion to "create a composable" when the project already has one for that purpose should instead say "use the existing one".

## Step 2 — Analyze

Read the files the inventory points at, largest and most-duplicated first. Check against `references/checklist.md`, which explains each pattern, how to confirm it's real, and what the fix looks like. Read it before analyzing — it's where the judgment calls are.

The two lenses:

**Performance** — what makes renders slower or more frequent than they need to be: functions called in templates that should be `computed`, filtering/sorting inside `v-for`, `v-if` and `v-for` on the same element, unstable keys, deep watchers on large data, large static data made deeply reactive, heavy views imported eagerly in the router, missing cleanup of listeners/intervals.

**Reuse** — what's written more than once: identical helper functions across files, near-identical components (modals, cards, tables, badges), repeated fetch-and-filter logic in views that a composable could own, constants and maps duplicated in several places, oversized components that mix several responsibilities.

Calibrate severity by impact on *this* app, not in the abstract. Dataset size matters: a missing `computed` over a 20-item list is a nit; over 5,000 rows re-rendered on every keystroke, it's high. Say what you assumed if you can't tell.

## Step 3 — Report

Use this structure:

```markdown
# Vue component analysis — <scope>

## Summary
<2–4 sentences: overall health, the biggest opportunities, rough effort.>

## Findings
| # | Priority | Area | Finding | Where |
|---|----------|------|---------|-------|
| 1 | High | Reuse | `formatDate` defined in 5 files, 3 identical | views/A.vue:12, ... |

### 1. <Finding title>  — High · Reuse
**Evidence:** file:line references (and a short excerpt if it helps).
**Why it matters:** the concrete cost — bug risk, render cost, maintenance.
**Suggested change:** what to extract/change, where it should live, a short code sketch.
**Effort / risk:** S/M/L; what could break.

## Already in good shape
<Brief: things checked that are fine, so the user knows they were covered.>

## Proposed fix order
<Numbered list grouping findings into sensible change sets, safest and highest-value first.>
```

Rules that keep the report useful:
- **Every finding cites file:line.** No evidence, no finding.
- **Rank by impact × confidence.** Put 5–15 findings in the main list; fold minor ones into a short "Minor" list at the end rather than padding.
- **Don't flag what isn't a problem.** If a pattern is fine here, say so in "Already in good shape" or leave it out. False positives cost the user's trust in the whole report.
- **Name the destination for extracted code** using the project's structure (e.g. `src/composables/useFormatters.js`, `src/components/BaseModal.vue`), and note behavior differences between the copies being merged — those are where refactors break things.
- Keep the visual design out of scope unless it overlaps (e.g. duplicated modal CSS is a reuse finding; "the colors are dated" is not).

## Step 4 — Offer fixes

End with a short question: which findings (by number, or "the fix order up to N") should be applied. Don't edit files until the user answers.

When applying:
- Work one change set at a time, in the proposed order.
- Preserve behavior. When merging near-duplicates, keep the differences as props/options rather than silently picking one variant.
- Follow project rules (e.g. if CLAUDE.md requires delegating `.vue` edits to a specific subagent, do that).
- After each set, run the build (`npm run build` or the project's equivalent) and any existing tests, and report the result honestly — including failures.
- Summarize what changed per finding, with files touched.
