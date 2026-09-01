<!--
  BEFORE YOU COMMIT THIS FILE — two edits are required:

  1. Replace every occurrence of "AUR" with your project's real YouTrack issue prefix.
     Find it by opening any ticket and reading the URL:
     .../youtrack/issue/<PREFIX>-<number>  →  the prefix is what you need.
  2. Fill in the sign-off table in Section 10 once the team has agreed to this workflow.

  Delete this comment block afterwards.
-->

# Contributing — Team Aurora

This document defines how Team Aurora develops, reviews, and integrates work on GitHub.
Every contribution to this repository follows the process below so that our history stays
traceable, our reviews stay consistent, and no work is lost or silently overwritten.

| | |
| --- | --- |
| **Applies to** | Every branch, commit, and pull request in this repository |
| **Audience** | All Team Aurora members |
| **Status** | Agreed by the team — see the sign-off record in Section 10 |
| **Maintainer** | Bhuvan Sri Sai Damarla |
| **Changes to this document** | Open a `docs/` branch and a pull request; requires team agreement to merge |

---

## Contents

1. [Branching Strategy](#1-branching-strategy)
2. [Commit Guidelines](#2-commit-guidelines)
3. [Pull Request Process](#3-pull-request-process)
4. [Peer Review Expectations](#4-peer-review-expectations)
5. [Handling Merge Conflicts](#5-handling-merge-conflicts)
6. [Contribution Ground Rules](#6-contribution-ground-rules)
7. [Escalation and Disagreement](#7-escalation-and-disagreement)
8. [Quick Reference](#8-quick-reference)
9. [Enforcing This Workflow on GitHub](#9-enforcing-this-workflow-on-github)
10. [Availability, Sign-off, and Version History](#10-availability-sign-off-and-version-history)
- [Appendix A — Pull Request Template](#appendix-a--pull-request-template)

---

## 1. Branching Strategy

We use **GitHub Flow**: one permanent branch, plus short-lived branches for each unit of work.
It was chosen over Git Flow because our project ships continuously within sprints rather than
in versioned releases, so a long-lived `develop` branch would add ceremony without benefit.

> **Note:** the examples below use `AUR` as the YouTrack issue prefix. Replace it with this
> project's actual prefix, visible in any issue URL.

### 1.1 Permanent branch

| Branch | Purpose | Rules |
| --- | --- | --- |
| `main` | Always working, always demo-ready. Represents the current state of the project. | Protected. No direct pushes. Changes arrive only through an approved pull request. |

### 1.2 Working branches

Every piece of work gets its own branch, cut from the latest `main`:

```bash
git checkout main
git pull origin main
git checkout -b feature/AUR-42-user-login-form
```

**Naming convention:** `<type>/<YouTrack-ID>-<short-description>`

| Type | Use for | Example |
| --- | --- | --- |
| `feature/` | New functionality | `feature/AUR-42-user-login-form` |
| `fix/` | Bug fixes | `fix/AUR-58-null-check-on-signup` |
| `docs/` | Documentation only | `docs/AUR-31-contribution-workflow` |
| `chore/` | Setup, config, dependencies, tooling | `chore/AUR-12-add-eslint-config` |
| `test/` | Adding or fixing tests | `test/AUR-67-auth-service-coverage` |
| `refactor/` | Restructuring without behaviour change | `refactor/AUR-70-extract-api-client` |

Rules:

- Always include the **YouTrack issue ID** so a branch traces back to a ticket.
- Lowercase, hyphen-separated. No spaces, no underscores, no personal names.
- **One branch = one ticket.** Do not bundle unrelated changes.
- Keep branches short-lived — aim to merge within **2–3 days**, and always before sprint end.
- Bring `main` into your branch regularly so conflicts stay small (see Section 5).
- Delete the branch once its pull request is merged.

---

## 2. Commit Guidelines

### 2.1 Format

We follow **Conventional Commits**:

```
<type>(<optional scope>): <short summary in the imperative>

<optional body — what changed and why>

<optional footer — YouTrack ID, breaking changes>
```

Types: `feat`, `fix`, `docs`, `style`, `refactor`, `test`, `chore`.

Good examples:

```
feat(auth): add email and password validation to login form

Validates format on blur and blocks submit until both fields pass.
Server-side validation is handled separately in AUR-45.

Refs: AUR-42
```

```
fix(api): handle null response from user profile endpoint

Refs: AUR-58
```

```
docs: define branching, pull request, and peer review workflow

Refs: AUR-31
```

Avoid: `update`, `fixed stuff`, `changes`, `asdf`, `final`, `final version 2`.

### 2.2 Commit rules

- **Summary line:** imperative mood ("add", not "added" or "adds"), 72 characters or fewer,
  no trailing period.
- **Reference the ticket** in the footer (`Refs: AUR-42`). Keeping the raw issue ID in the
  message is also what lets YouTrack's GitHub integration link the commit to the issue
  automatically, so do not abbreviate or reformat it.
- **One logical change per commit.** Don't mix a refactor, a bug fix, and a new feature.
- **Commit often, push at least daily.** Unpushed work is invisible to the team and at risk.
- **Never commit:** secrets, API keys, `.env` files, credentials, `node_modules/`, build
  output, database dumps, or IDE folders. Keep `.gitignore` current — if you had to
  `git add -f` something, stop and ask.
- **Never force-push** to `main`, or to any branch someone else is reviewing or has pulled.

---

## 3. Pull Request Process

A pull request is the only way code enters `main`.

### 3.1 Before opening a PR

- [ ] Your branch is up to date with `main` and conflicts are resolved locally
- [ ] The project builds and runs
- [ ] Existing tests pass; new tests added where it makes sense
- [ ] You re-read your own diff and removed debug logs, commented-out code, and stray files
- [ ] The linked ticket's exit criteria are actually met

### 3.2 Opening the PR

1. Push your branch and open a PR against `main`.
2. **Title:** `[AUR-42] Add user login form` — ticket ID first, then a plain-language summary.
3. **Description:** fill in the PR template (`.github/pull_request_template.md`, reproduced in
   Appendix A). At minimum:
   - What changed and why
   - Link to the YouTrack ticket
   - How to test it — numbered steps a reviewer can actually follow
   - Screenshots or a short recording for any UI change
4. **Assign reviewers:** at least one other team member.
5. **Link back:** paste the PR URL into the YouTrack issue and move the issue to *In Review*.
6. Mark the PR as **Draft** if you want early feedback on unfinished work.

### 3.3 Size

Keep PRs small — under roughly **400 changed lines** where possible. Large PRs receive shallow
reviews. If a ticket is outgrowing that, split it into stacked PRs or sub-tickets.

### 3.4 Merge requirements

| Requirement | Rule |
| --- | --- |
| Approvals | At least **one** approving review from someone other than the author |
| Conversations | All review comments resolved |
| Checks | All CI checks passing (once CI is configured) |
| Merge method | **Squash and merge**, so `main` keeps one clean commit per ticket |
| Who merges | The **author**, after approval — they know whether anything is still pending |
| After merge | Delete the branch; move the YouTrack ticket to *To Verify* |

**Never merge your own PR without an approval.** The single exception is a documented
emergency — a broken `main` blocking the whole team. In that case, post in the team channel
explaining what you merged and why, and obtain a retroactive review the same day.

---

## 4. Peer Review Expectations

Review catches defects early and spreads knowledge across the team. It is a normal, expected
part of everyone's week — not a favour, and not optional.

### 4.1 Service level

| Expectation | Standard |
| --- | --- |
| First response | Within **24 hours** on a weekday |
| Reviewers per PR | Minimum **one**; **two** for architecture, security, or shared-module changes |
| Reviewer rotation | Spread reviews across the team so no one becomes a bottleneck and everyone sees the whole codebase |
| Blocked on a review | Ping the reviewer in the team channel; if there is still no response after another 24 hours, reassign to another member |
| Unavailable | If you cannot review within 24 hours, say so on the PR and hand it to someone else |

### 4.2 What a reviewer checks

1. **Correctness** — does it do what the ticket asked? Are edge cases and error states handled?
2. **Exit criteria** — does the change satisfy the YouTrack ticket's acceptance criteria?
3. **Readability** — clear names, sensible structure, comments where the *why* isn't obvious.
4. **Consistency** — follows existing project patterns, style, and file organisation.
5. **Tests** — is the new behaviour covered, and do the tests assert something meaningful?
6. **Safety** — no hard-coded secrets, no unvalidated input, nothing broken for other modules.
7. **Scope** — the PR does what its description says, and nothing unrelated.

### 4.3 How to review well

- Comment on the **code, not the person**: "this could return null here" — not "you forgot".
- Label severity so the author knows what is a gate and what is not:
  - **Blocking** — must be fixed before merge.
  - **Suggestion** — improvement, author's call.
  - **Nit** — cosmetic, non-blocking.
- Ask questions when you don't understand. An unclear diff is itself useful feedback.
- Say what's good, not only what's wrong.
- Approve only when it is genuinely ready. Rubber-stamping defeats the purpose of the process.

### 4.4 Receiving a review

- Respond to every comment — fix it, or explain why not.
- Push follow-up commits to the same branch; don't open a fresh PR.
- Resolve conversations once addressed; leave anything you disagreed with for the reviewer to
  resolve.
- Disagreement is fine and expected. If you and a reviewer are stuck, follow Section 7 rather
  than letting the PR sit for days.

---

## 5. Handling Merge Conflicts

Conflicts are resolved by the **branch author, on their own branch** — never during the merge
into `main`.

```bash
git checkout main
git pull origin main

git checkout feature/AUR-42-user-login-form
git merge main
# Git lists the conflicted files. Open each one, resolve the <<<<<<< / ======= / >>>>>>> markers,
# then:
git add <resolved-files>
git commit                       # accept the default merge commit message
git push
```

Rules:

- Do this **before** opening a PR, and again if `main` moves ahead while your PR is open.
- If a conflict touches code you didn't write, talk to its author before overwriting it.
- Never resolve a conflict by deleting someone else's work to make the error go away.
- If a conflict is large or you are unsure, stop and ask in the team channel. Recovering from
  a bad resolution is far more expensive than a five-minute conversation.

---

## 6. Contribution Ground Rules

- **Every change traces to a YouTrack ticket.** No ticket, no branch. If work is needed and no
  ticket exists, create one first.
- **Keep ticket state current** as you go:

  *To Do* → *In Progress* (branch created) → *In Review* (PR open) → *To Verify* (merged) →
  *Done* (verified by another team member)

- **Communicate in the open.** Blockers go in the team channel, not in a direct message, so
  anyone able to help can see them.
- **Don't work outside your ticket.** Spot an unrelated problem? Open a new ticket for it.
- **Ask early.** Two days stuck is more expensive than a five-minute question.
- **Leave the repository better than you found it** — but in a separate, ticketed PR.

---

## 7. Escalation and Disagreement

1. **Discuss on the PR.** Most disagreements resolve once both sides explain their reasoning.
2. **Still stuck after one round?** Move it to the team channel and tag a third member for a
   tie-break. Do not let a PR stall silently.
3. **Design-level disagreement** (architecture, tooling, scope): raise it at the next stand-up
   and decide as a team. Record the outcome in the relevant YouTrack ticket.
4. **Time-boxed:** no PR should sit unresolved for more than **48 hours** without either a
   decision or an explicit note on the PR saying what it is waiting for.

---

## 8. Quick Reference

```bash
# 1. Start work on AUR-42
git checkout main && git pull origin main
git checkout -b feature/AUR-42-user-login-form

# 2. Work, then commit
git add .
git commit -m "feat(auth): add email and password validation to login form" \
           -m "Refs: AUR-42"

# 3. Stay current with main
git checkout main && git pull origin main
git checkout feature/AUR-42-user-login-form && git merge main

# 4. Push and open a PR
git push -u origin feature/AUR-42-user-login-form
#    → Open the PR on GitHub
#    → Title: "[AUR-42] Add user login form"
#    → Fill the template, assign a reviewer
#    → Paste the PR link into YouTrack, move the ticket to In Review

# 5. After approval
#    → Squash and merge, delete the branch
#    → Move the ticket to To Verify
```

---

## 9. Enforcing This Workflow on GitHub

These repository settings make the process above automatic rather than a matter of memory.
Configure them once. *(Requires repository admin rights.)*

**Branch protection** — *Settings → Branches → Add branch protection rule*, branch name
pattern `main`:

- [x] Require a pull request before merging
  - [x] Require approvals — set to **1**
  - [x] Dismiss stale pull request approvals when new commits are pushed
- [x] Require conversation resolution before merging
- [x] Require status checks to pass before merging *(enable once CI exists)*
- [x] Do not allow bypassing the above settings
- [ ] Allow force pushes — leave **off**
- [ ] Allow deletions — leave **off**

**Merge settings** — *Settings → General → Pull Requests*:

- [x] Allow squash merging — keep as the default
- [ ] Allow merge commits — turn **off**
- [ ] Allow rebase merging — turn **off**
- [x] Automatically delete head branches

**Files in the repository:**

| File | Location | Effect |
| --- | --- | --- |
| `CONTRIBUTING.md` | Repository root | GitHub links to it automatically when anyone opens a pull request or issue |
| `pull_request_template.md` | `.github/` | Pre-fills every new pull request with our checklist |
| `.gitignore` | Repository root | Keeps secrets, dependencies, and build output out of history |

---

## 10. Availability, Sign-off, and Version History

### 10.1 Availability

- This document lives at the root of the Team Aurora repository, so it is visible to every
  member with repository access, and GitHub surfaces it automatically on the pull request and
  issue screens.
- The link is pinned in the team communication channel.
- The link is attached to the YouTrack ticket for this task.

### 10.2 Team sign-off

This workflow is a team agreement, not one person's preference. Each member confirms they have
read it and will follow it.

| Team member | Role | Agreed on |
| --- | --- | --- |
| Bhuvan Sri Sai Damarla | Author | |
| | | |
| | | |
| | | |
| | | |

### 10.3 Version history

| Version | Date | Author | Change |
| --- | --- | --- | --- |
| 1.0 | 2026-09-01 | Bhuvan Sri Sai Damarla | Initial workflow: branching, commits, pull requests, peer review, enforcement |

---

## Appendix A — Pull Request Template

Save the block below as `.github/pull_request_template.md` in the repository root's `.github`
folder. GitHub will pre-fill every new pull request with it.

```markdown
## Summary

<!-- What does this PR change, and why? 2-4 sentences. -->

## YouTrack Ticket

<!-- Paste the issue link. -->

Refs: AUR-

## Type of Change

- [ ] Feature (`feat`)
- [ ] Bug fix (`fix`)
- [ ] Documentation (`docs`)
- [ ] Refactor (`refactor`)
- [ ] Tests (`test`)
- [ ] Chore / config (`chore`)

## How to Test

1.
2.
3.

## Screenshots / Recording

<!-- Required for any UI change. Delete this section if not applicable. -->

## Author Checklist

- [ ] Branch is up to date with `main` and conflicts are resolved
- [ ] Project builds and runs locally
- [ ] Existing tests pass; new tests added where appropriate
- [ ] I reviewed my own diff and removed debug logs, commented-out code, and stray files
- [ ] No secrets, keys, `.env` files, or build artifacts committed
- [ ] The linked ticket's exit criteria are met
- [ ] At least one reviewer assigned

## Notes for Reviewers

<!-- Anything specific you want a second opinion on, or areas you're unsure about. -->
```
