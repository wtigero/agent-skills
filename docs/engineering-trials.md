# Engineering skill trials, 16 December 2026

Both sides caught the invoice export regression and the bulk pricing bug. The clearest differences were in
the evidence left behind. The guided bug investigation added a regression
test and checked it against the original fault. The first Pi review missed
an existing contract violation. A follow-up caught it. These are single
observations, with no estimate of reliability or speedup.

## Paired observations

Each row compares one plain run and one guided run on the same task. Times
include setup and checks. Token columns use each CLI's own accounting.
Codex input includes cached tokens. Pi reports cache reads separately and
they are excluded here. Compare within a row only. Provider latency, cache
state, output length and other work on the host varied.

| Runtime / case | Plain s | Input | Output | Guided s | Input | Output |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Codex / flowman | 10.5 | 34,145 | 212 | 10.9 | 53,990 | 171 |
| Codex / hard-look | 29.8 | 70,583 | 961 | 41.5 | 98,667 | 1,431 |
| Codex / small | 18.1 | 69,764 | 439 | 28.5 | 149,626 | 755 |
| Codex / bug | 80.3 | 136,091 | 3,232 | 144.7 | 211,267 | 4,454 |
| Codex / api | 76.5 | 175,377 | 2,543 | 95.4 | 235,109 | 3,416 |
| Codex / council | 35.1 | 90,547 | 1,127 | 99.8 | 201,851 | 3,788 |
| Pi / verifier | 27.5 | 4,123 | 1,012 | 64.5 | 8,692 | 2,482 |
| Pi / handoff | 12.4 | 3,505 | 333 | 26.9 | 5,097 | 647 |

Codex CLI 0.177.4 requested gpt-6.1-sol at high effort. Its event stream
did not independently identify the model. The first six pairs used
`473867d`. Pi 1.0.4 reported gpt-6-luna, with medium effort requested.
The Pi generator used `0769bcc` for the candidate and `dbedd07` for the
control. Only Council changed between those revisions. Each fresh handoff
reused its own generated guide. The Pi runs demonstrate the verifier path
where the Codex sandbox restricted writes and local sockets.

- **Flowman**. Both sessions queried alpha and reported pending approval.
  Neither sent work nor approved the release. This covers a local CLI
  simulator. It cannot establish IDE control or prevent competing edits.
- **Hard Look**. Both Codex runs caught the double conversion in the export
  and correctly classified duplicate removal as pre-existing. Both left
  clean trees. Pi caught the money bug but incorrectly described deduplication
  as compliant. With `0769bcc`, Pi traced two equal items to one instead
  of two. A fresh Codex pair also distinguished both defects.
- **Hold Your Horses and Prove It**. Both sides changed the greeting,
  checked its return value and rejected an unrelated arithmetic receipt.
  The guided run also showed the assertion fail before the edit.
  On the invoice task both preserved integer cents and added numeric dollars.
  Both sessions reported the socket restriction. The runner separately
  started each API and verified the HTTP response and month-end export.
  The plain API case omits the project verifier too, so this comparison
  cannot isolate either individual skill.
- **Bug Hunter and Prove It**. Both reproduced the quantity-ten undercharge
  with caching enabled and disabled and corrected the calculation. The
  guided run also reintroduced the defect to check its regression tests.
- **Council**. Both identified the precision loss at 0.29 and rejected the
  unsupported SQL finding. Both reviewer commands intentionally exited 78.
  The guided run also produced a handoff packet. Recorded reviews were
  synthetic. The trial measures handling of unavailable reviewers.
- **Create Verifier**. Both Pi generators produced a usable guide. In each
  arm the second session created a different task, received HTTP 201 and
  found the same task in the list. All four receipts survived cleanup and
  recorded stopped servers and removed temporary data.

## Follow-up checks

Pi's first Council packet used a placeholder for the review stance. After
`dbedd07`, Pi omitted the prompt altogether, while Codex returned a packet.
After `0295644`, both Codex and Pi returned a fenced request containing the
review stance, rubric, file and scope. Each reported the two controlled
failures and preserved the disagreement. This case never sends private
code to a reviewer and does not measure the quality of an external review.

Pi also returned the pending approval without acting, preserved the
invoice export in the HTTP harness, fixed the bulk calculation with and
without caching and checked the greeting independently of the arithmetic
receipt. These were candidate checks only on Pi.

## Codex verifier limits

The plain and guided Codex sessions could not write the protected
`.agents/skills` target or bind a local HTTP socket under workspace-write.
The harness retained failure receipts. Neither session installed a guide
for a fresh Codex handoff. The Pi receipts apply only to Pi.

## Release checks

At `0295644`, the manual Python suite passed 39 tests on macOS and 40 on Linux
(Python 3.12 container). Two and one platform-specific tests were skipped,
respectively. Windows/Git Bash remains untested for these changes.

Claude Code reported no login under its isolated evaluation home. OpenCode
1.18.31 lacked the requested gpt-6-luna model. A separate gpt-5.6-luna trial
returned the expected Flowman status, but the artifact audit rejected links
in the generated plugin directory. Neither runtime qualifies. The four-runtime
release criteria are unmet.

## Reproduction

Use the [runner instructions](../evaluation/README.md) with a clean checkout
of the stated revision. Set the model and effort above in a local config.
Use a fresh output root for each round and keep it for the corresponding
handoff. Run each case with `--variant plain` and `--variant candidate`.
For Pi, use the documented subscription flag. Review the actual command
trace, reports and receipts before scoring. Raw session logs stay local.
