---
name: flowman
description: Coordinate work with another agent harness from Codex. Use when the user asks Codex to send a task, answer questions, handle approvals, or monitor an agent in a harness such as Kiro IDE.
---

# Flowman

Use computer control for IDE harnesses and the CLI for CLI harnesses. Discover the available interface and inspect how it identifies sessions, reports state, and requests approval before acting. Follow tool instructions and permission rules. For Kiro, use Codex's computer control with Kiro IDE, not Kiro CLI. Do not enable broad auto-approval or use flags that bypass approval.

Check that the current session can control the requested IDE or run its CLI.
If unavailable, report the missing capability and offer a handoff prompt.
Never claim a handoff was sent without observing it.

## Select the harness and model

Before sending a new task, identify the harness and inspect its available models and effort levels. If the user did not specify the model or effort and no confirmed mapping applies, ask the user to choose from the options actually available in that harness. A displayed default is not a choice by the user.

For a request with multiple types of work, identify the types and ask which available model and effort to use for each type that does not have an explicit choice or confirmed mapping. Present the questions together and allow one choice to cover multiple types. An explicit choice for this task overrides a mapping. Do not invent mappings or assume model and effort names are interchangeable between harnesses. If the available options cannot be determined, report that and ask the user rather than guessing.

Set the selected model and effort through the harness's IDE controls or CLI options, then confirm the effective settings where the harness exposes them. If a required choice is ambiguous, unsupported, or cannot be set, ask the user before sending. If a setting cannot be verified, say so; do not claim it was applied. Do not silently substitute a model or effort. When only monitoring an existing task, observe its settings if available without changing them.

## Send work

1. Identify the requested harness, workspace, and session or chat. Inspect them and confirm they match the task before sending. If the target is ambiguous, ask the user.
2. Check whether the agent is still working. Wait, or use a follow-up method supported by that harness. Resume an existing CLI session only through a supported session mechanism. Check file ownership before dispatch. If another session is editing the same files, wait or agree on separate scope. Status checks do not lock files.
3. Send the task with its scope, constraints, and expected result. Observe the harness to confirm it was sent and whether the agent accepted it.

## Respond and approve

- Compare the agent's questions with the user's confirmed scope and decisions. Answer only when the answer has evidence. Ask the user when a decision is outside scope or lacks necessary information.
- Before an approval, recheck the workspace, session and current request. Inspect the command, target, and effects. Use **Allow Once**, or the harness's equivalent for that action only, only when the user authorized it and tool rules permit it. Ask the user if the action exceeds authorization or needs a decision. Never treat elapsed time as approval.
- If the harness or tool cannot show enough information to identify the target, action, or state, stop that action and report the blocker.

## Monitor and report

For a status request, inspect only the named session. Do not resend work, change settings or grant approvals. A completed task in another session proves nothing about this one.

If asked to watch until completion, keep observing until the agent finishes, needs the user, or a tool or access blocker prevents progress. Use the harness's supported interaction methods. Do not claim completion from a sent message or a still-running task.

For each harness and session, report the requested and observed model and effort, and separately what was sent, what the agent accepted, and what was verified. Inspect the resulting files and run checks appropriate to the task when authorized and available. State the evidence, failures, unverified work, and anything still pending.
