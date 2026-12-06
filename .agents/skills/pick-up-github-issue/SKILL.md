---
name: pick-up-github-issue
description: Pick up a GitHub issue, ask for decisions before Go, then work autonomously through implementation, review, testing, merge, and closure.
---

# Pick up a GitHub issue

## Before Go

Read the repo's agent instructions, the issue and its comments, linked decisions, and open
blockers. State the issue title and what counts as done.

Ask only for decisions or actions that need me. Give a recommended default where possible. Use
clickable choices when supported. Ask one question at a time when the answer changes what you ask
next.

Keep this phase read-only. If there are no questions, say so and wait for **Go**. A lone **Go**
accepts the defaults you stated. An explicit instruction to start counts as Go.

## After Go

When you start work, mark the issue **In progress** using the repo's existing label or project
status so others can see it's been picked up. If the repo has no such label or status, report that
and continue the work.

Own the issue through implementation, testing, merge, and closure, subject to any limits I set.
Follow the repo's workflow.

### Autonomy

After Go, work autonomously to the end. Settle each later choice yourself with the recommended
default and record it in the PR.

Wherever a skill or doc asks the parent or lead developer to approve something (clips, a card
picture, a game fingerprint, starter sign-off), dispatch an independent fresh-context review agent
with the evidence instead. Its APPROVE, with no blocking findings, is the approval: record it where
the workflow records approvals and name the agent review as the approver. A REJECT is a finding to
fix and review again.

Gemini calls are the one checkpoint: they cost money. Before any Gemini call, follow
`$gemini-calls`, then ask me in chat with the model, call count and estimated cost, and wait for
my yes. Keep going on independent work while you wait.

### Required skills

- **`$code-review`** for every change. Run the Spec and Standards reviews with fresh-context
  reviewers. Address verified blockers and recheck affected paths.
- **`$pr`** when preparing or updating the pull request description.
- **`$tdd`** when building behavior test-first or reproducing a regression.
- **`$diagnosing-bugs`** when the cause of a bug or regression is unclear.
- **`$worksheet-to-game`** for new or corrected worksheet drafts. Use the language review skill
  it selects.
- **`$improve-codebase-architecture`** when I ask for an architecture review. Apply the agreed
  changes within the approved scope.
- **`$handoff`** if another session needs to take over.

Use the repo's other applicable skills as well. If a named skill is unavailable, follow the
equivalent repo workflow and report what you could verify.

## Finish

Exercise the changed behavior through its normal entry point. On the family tablet, verify media
volume is **0** before testing and restore the original settings afterward. Verify audible
playback by transcript and offline playback with airplane mode on, keeping the volume at 0.

Track CI on the merge candidate. Diagnose failures, retry transient failures, and rerun checks
affected by fixes. Record which acceptance items passed, which still need evidence, and which I
explicitly waived.

Honor any merge hold. Otherwise, when the required reviews, checks, and acceptance items are
satisfied or explicitly waived, merge the PR if one is needed. Verify the issue is closed. If the
merge didn't close it automatically, close it. Report the PR, merge result, the agent
approvals you recorded, and any outstanding work. If something only I can do blocks the issue,
such as typing the signing password, ask for that specific action and keep going on independent
work.
