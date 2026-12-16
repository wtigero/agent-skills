---
name: council
description: Use when the user asks to convene a council, get a second opinion, or an independent / outside code review, or says "council". Routes a read-only review to an external agent CLI -- Codex, Claude Code, or both -- over git changes, file paths, or pasted content.
---

# Council

No rubber stamps. Bring outside eyes.

Use Council when one model's confidence is not enough. It convenes an
independent, **read-only** review from Codex, Claude Code, or both -- models
outside the one you are working in -- then returns their findings without
merging away disagreement.

## Ritual

Run when the user asks for an outside review, second opinion, or council:

1. **Choose the scope.**
2. **Summon outside reviewers.**
3. **Keep them blind.**
4. **Demand evidence.**
5. **Return the disagreement.**

If a reviewer cannot run, include a copyable review request in the final
answer even when recorded findings are available. Use the fallback below.

Reviewer runs are **review-only**. Do not fix, patch, refactor, stage, commit, or
edit project files while conducting the reviews. A manual review packet is
allowed as the documented fallback below. If the user also authorized fixes,
continue in a separate implementation phase after returning the reviews.

## Review stance (every member must follow)

Prepend this stance to the prompt of every member you invoke:

> Act as an unbiased outside auditor. Do not assume the author's intent was
> correct and do not rubber-stamp. Ground every finding in the actual code --
> cite `file:line` or the exact snippet. No invented, generic, or speculative
> findings; mark anything you cannot verify as `unverified`. You may search the
> web to confirm API/library behavior, current best practices, deprecations, or
> security advisories, and cite the source. Frame findings as recommendations
> with rationale and trade-offs (for example, "X is usually better than Y
> because ..."), tagged by severity: `blocking`, `consider`, or `nit`. Separate
> correctness and security issues from style preferences. The author decides --
> do not demand changes. Review only; do not edit anything.

Read [the finding rubric](references/finding-rubric.md) and include it in each
review brief. Every finding needs evidence, a concrete consequence and severity,
and relevance to the requested scope. Respect the user's chosen models and
budget; invoking Council is not permission to escalate to a more expensive model.

## Routing -- who reviews

| User says | Run |
| --- | --- |
| `council` / `council both` / engine unspecified | **Both** Codex and Claude, one after the other |
| `council codex ...` | Codex only |
| `council claude ...` | Claude Code only |

Default when no engine is named: **both**. In "both" mode, label the two
outputs `### Codex` and `### Claude`, and keep them independent -- do not feed one
member's review into the other; each reviews the code fresh.

This interface is the same when using the skill from Pi or OpenCode: reviewers
are still the Codex and Claude CLIs. Do not invent Pi/OpenCode review commands
or install an agent extension to satisfy the request.

## Prerequisites

- `codex` and `claude` on PATH (`command -v codex`, `command -v claude`).
- Selected members signed in (`codex login status`; Claude Code authed). If one
  member is unavailable, run the rest and prepare a manual review packet for the
  skipped member.

## What to review (scope)

- **Mode A -- git changes:** work already in git (staged, unstaged, committed, or
  a branch). Run from inside the repo.
- **Mode B -- specific files or content:** explicit paths, or pasted/piped
  content. **No `git add`/commit needed.**

Before a Mode A run, confirm there is something to review:
`git status --short --untracked-files=all` plus `git diff --shortstat` and
`git diff --shortstat --cached`. Only say
"nothing to review" when the relevant status is genuinely empty.

If Mode A is empty, reread the user's request before stopping. If the user named
files, directories, commands, errors, snippets, docs, or pasted content, switch
to Mode B and review that scope instead. Only report "nothing to review" when
both git changes and the user's explicit/implicit review target are empty or
unresolvable.

If Mode A is empty and the user's intent does not identify a concrete Mode B
target, ask one short clarification before invoking any reviewer: "There are no
uncommitted changes. What should the council review -- a path, branch, commit,
or pasted content?" Do not run Codex or Claude until the review scope is clear.

For reviewers that inspect `git diff`, collect untracked paths from
`git status --short --untracked-files=all` and include only permitted, in-scope
paths explicitly. Do not rely on `git diff` alone; it does not contain untracked file contents.

## Before sharing code

Check the selected providers against the project's data-sharing rules and
the user's scope. A read-only CLI can still send context to its provider.
If permission for private code is unclear, ask before invoking that reviewer.
Exclude secrets, unrelated files and private logs from prompts and packets.
If the reviewer can read excluded material from the checkout, use a sanitized
excerpt in an isolated directory or return a local packet for the user.

## Commands per member

Pass the **Review stance** as the prompt/instructions in every command below
(shown as `<stance>`).

**Codex** uses `codex exec --sandbox read-only` for both modes so the review
stance and sandbox are explicit. Do not combine `codex review --uncommitted`
with a positional stance; CLI versions that reject that combination never
start the review.

```bash
# Mode A -- git changes
codex exec --sandbox read-only "<stance> Review uncommitted changes: git diff,
  git diff --cached, and these approved untracked paths: <paths>."

# Mode A -- branch or commit selected by the user
codex exec --sandbox read-only "<stance> Review git diff <base>...HEAD."
codex exec --sandbox read-only "<stance> Review the changes introduced by <sha>."

# Mode B -- paths or piped content
codex exec --sandbox read-only "<stance> Read <paths> and review them."
cat <file> | codex exec --sandbox read-only "<stance> Review the code in <stdin>."
```

**Claude Code** (always headless `-p` + `--permission-mode plan` so it can read
and web-search but cannot edit):

```bash
# Mode A -- git changes
claude -p "<stance> Review the uncommitted git changes (git diff plus approved
  untracked paths: <paths>)." --permission-mode plan

# Mode B -- paths or piped content
claude -p "<stance> Read <paths> and review them." --permission-mode plan
cat <file> | claude -p "<stance> Review the code from stdin." --permission-mode plan
```

If Claude's web tools are denied by tool permissions, append
`--allowedTools "WebSearch WebFetch Read Grep Glob Bash(git status:*) Bash(git diff:*)"`.
This does not fix network or authentication failures. When an external claim
cannot be checked, mark it `unverified` and continue the available review.

## Fallback -- manual review packet

If a selected reviewer CLI is missing, not logged in, blocked by sandbox,
unable to run headlessly, or otherwise unavailable, do not pretend the council
ran.

Return a Markdown review packet inline. If the user asks for a file, write it
to the requested path.

Apply the same exclusions to packets, errors and retained output. Mark each
redaction and omit sensitive values even where verbatim output is requested.

The packet must contain:

1. The review stance.
2. The exact scope to review.
3. Changed files, staged files, and untracked files.
4. Relevant diffs and file contents for untracked files. Use paths only when the
   reviewer can access the same repo checkout.
5. A self-contained prompt for each unavailable reviewer.
6. The exact CLI error that triggered the fallback.

Put the full stance, rubric, scope and review request inside one fenced block
that can be pasted into a fresh session. When both reviewers need the same
brief, label that single block for both. Read the block on its own before
reporting success. Replace references such as `[stance above]` with the actual
instructions. Keep failed executable paths in the error report, outside the
prompt.

Label it clearly:

```text
Council not run. Manual review packet prepared.
```

Do not present the packet as reviewer output.

## Run it

1. Pick members from the routing table.
2. Pick scope (a git diff/branch -> A; explicit paths or pasted content -> B).
3. For Mode A, confirm there is something to review (see above). If there is no
   git diff, reread the user's intent and switch to Mode B when a path, file,
   command, error, snippet, doc, or pasted content was requested. If no concrete
   target is identifiable, ask a short clarification before invoking reviewers.
4. Check the sharing boundary above. Prepend the stance to each command and
   list only approved untracked paths for `git diff` reviewers. In "both" mode, run sequentially.
5. If a member cannot run, produce the manual review packet fallback for that
   member and label it as not reviewed.
6. Preserve each member's complete output **verbatim**, under its `### Codex` /
   `### Claude` heading or in a linked raw artifact when too long to inline.
   Retain errors, exit status, and partial output if a run fails. Do not replace
   the raw review with a summary. If the two disagree, show both.
7. Check each finding against the scoped code and the rubric. Add a separately
   labeled **Aggregator assessment** with `supported`, `unverified`, or `not
   supported` and a reason/evidence pointer for each finding. This is your
   assessment, not a rewritten reviewer verdict. Keep unresolved disagreement
   visible; do not infer consensus from silence or a failed CLI.

Before sending the final report, check each selected reviewer:
- **Ran:** include the raw review or a link, then your assessment.
- **Unavailable:** include the CLI error and a fenced prompt the user can
  paste into a fresh session. Include the full stance and scope inside the
  fence. A status line or summary alone leaves the review incomplete.

## Boundaries

- Reviewer runs stay read-only: Codex always uses `--sandbox read-only`; Claude
  always uses `--permission-mode plan`. Fixes belong to a separate implementation
  phase. Continue with fixes already authorized by the user; otherwise ask before
  changing code.
- Do not invent findings. On a CLI error (not logged in, missing path, empty
  diff), report the exact error and which member produced it.
