---
name: hard-look
description: Use when asked for a read-only code review against project rules, steering, established patterns, or contracts, including checks for defects, missing tests, performance regressions, and code that can be removed or reused.
---

# Hard Look

Review read-only by default. Get an explicit request before editing, staging,
or posting comments. Use the project's own conventions and contracts.

## Ritual

1. **Set the scope and read the rules.**
2. **Trace the change and compare the baseline.**
3. **Check behavior and look for simpler code.**
4. **Report findings with evidence.**

## 1. Set the scope and read the rules

Use the requested paths and revisions. Default to local changes against
`HEAD` in Git. In other projects, use the available diff or before and after
snapshots. State the comparison and what it covers.

- Inventory all changed paths, including additions and renames. For local Git
  changes, inspect staged and unstaged diffs separately so neither hides
  changes. Use `git ls-files --others --exclude-standard` to find relevant
  untracked additions. Keep local changes separate from a revision-only review.
- Read every scoped file and diff. Use working-tree lines for untracked files.
  Read related code outside the scope as evidence for findings in the diff.
- Map each file to its rules before giving a verdict. Read applicable
  `AGENTS.md` files from the project root down to the file, plus project
  steering, path-scoped rules, and linked guidance. Use project docs and
  config to resolve scope and precedence. Explicit rules apply even when
  older code violates them. Mark the affected verdict incomplete when
  required guidance is inaccessible or a conflict remains unresolved.

## 2. Trace the change and compare the baseline

Trace inputs from entry points through callers, validation, state changes,
and consumers. Check the diff and proposed fixes against applicable contracts.
Read payloads, registrations, and serializers. Check HTTP routes, fields,
statuses, and errors, TCP message IDs and replies, Kafka topics and keys, and
OpenAPI schemas, operation IDs, and generated clients.

For each disputed behavior, choose an input that distinguishes the competing
interpretations. Derive the expected result from the contract first, then run
or trace that input through both versions. If both give the same wrong result,
label it pre-existing. Report a regression only when the change introduces or
worsens the failure.

Compare at least two independent examples from before the diff with the same
responsibility in the same layer. Require agreement before calling it a team
pattern. Check for counterexamples and narrower rules.

## 3. Check behavior and look for simpler code

1. **Correctness and safety.** Find inputs or call paths that return a wrong
   result, bypass authorization or validation, or lose data. Check edge cases,
   errors, retries, and partial writes where relevant.
2. **Load and performance.** Use project docs and deployment config to assess
   expected concurrency and data volume. Check races, unbounded growth, and
   repeated work on hot paths. State load assumptions and label inferred impact.
3. **Tests.** Read the tests for changed behavior. For risky behavior they miss,
   name a case that would fail if the behavior broke.
4. **Simplicity and fit.** Check names of files, variables, types, and functions.
   Decide whether the logic belongs in its layer, inline, in a private method,
   or in a separate file. Trace the need for new wrappers, guards, fallbacks,
   options, and dependencies. Look for a helper, DTO, service, or platform
   function that already does the job. Read its definition and callers. Check
   behavior, validation, errors, and dependencies before proposing reuse.
   Name what to delete or reuse and how the smaller change preserves behavior.

## 4. Report findings with evidence

- **Must fix (ต้องแก้).** An explicit rule violation or a demonstrated defect,
  including a security flaw, data loss, or failure under expected load. Give
  the smallest fix that preserves the required contract.
- **Should adjust (ควรปรับ).** A departure from a proven pattern, avoidable
  complexity or cost, or a missing test for a concrete risk.
- **Needs a decision (ต้องตัดสินใจ).** An unresolved contract change, a
  documented tradeoff within current requirements that needs a choice, or
  insufficient evidence to choose a convention. Name what would settle it.

Anchor every finding to a diff `path:line` and cite the applicable rule or
baseline code with its own `path:line`. Describe the concrete scenario and
effect, then give a minimal fix or decision. Identify the snapshot if line
numbers differ. For a rename without changed lines, cite the rename entry
and the declaration in the renamed file.

Close with **Scope** for reviewed paths, revisions, untracked files, and
governing rules. Use **Unverified** for anything you could not confirm.

## Examples with fictional paths

- **Must fix.** `orders/order-handler.ts:34` writes directly to the database.
  `orders/AGENTS.md:12` requires handlers to use the service. Route the write
  through the service and preserve the response and error mapping.
- **Should adjust.** `orders/list-orders.ts:27` parses page limits locally.
  `orders/list-returns.ts:22` and `orders/list-shipments.ts:19` use the shared
  parser in the baseline. Reuse it after confirming it applies the same default
  and cap so the endpoints share one implementation of those limits.
- **Needs a decision.** `events/order-created.ts:18` renames the serialized
  Kafka field `orderId` to `id`. The baseline consumer at
  `shipping/order-created-consumer.ts:42` reads `orderId`. Decide whether to
  preserve the wire field or coordinate a schema migration with consumers.
