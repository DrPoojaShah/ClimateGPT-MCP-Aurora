<!--
  BEFORE COMMITTING — three edits are required:

  1. Replace every "AUR" with the real YouTrack issue prefix. Open any ticket and read
     the URL: .../youtrack/issue/<PREFIX>-<number>
  2. Fill in the team roster in Section 2 and the sign-off table in Section 12.
  3. Confirm whether your MCP server uses stdio or HTTP transport (Section 8.1) and
     delete whichever paragraph does not apply.

  Commit this file at the repository root with the exact name CONTRIBUTING.md.
  Then delete this comment block.
-->

# Contributing — Team Aurora

**Repository:** `GMU-DAEN-Program/202670-001-Team-Aurora`
**Project:** Expanding ClimateGPT through Model Context Protocol Data Integrations
**Course:** GMU DAEN 690 Capstone · Fall 2026 · Industry sponsor: Erasmus.ai

This document defines how Team Aurora develops, reviews, and integrates work in this
repository. Every contribution follows the process below so that our history stays
traceable, our reviews stay consistent, our sponsor's credentials stay out of Git, and
our MCP server keeps working for everyone who has it configured.

| | |
| --- | --- |
| **Applies to** | Every branch, commit, and pull request in this repository |
| **Audience** | All Team Aurora members; faculty and sponsor reviewers |
| **Status** | Team agreement — see the sign-off record in Section 12 |
| **Maintainer** | Bhuvan Sri Sai Damarla |
| **Changing this document** | Open a `docs/` branch and a pull request; requires team agreement to merge |
| **License** | Contributions are licensed under Apache-2.0, per the repository `LICENSE` |

---

## Contents

1. [Repository Map](#1-repository-map)
2. [Team and Reviewers](#2-team-and-reviewers)
3. [Local Setup](#3-local-setup)
4. [Branching Strategy](#4-branching-strategy)
5. [Commit Guidelines](#5-commit-guidelines)
6. [What Must Never Be Committed](#6-what-must-never-be-committed)
7. [Pull Request Process](#7-pull-request-process)
8. [Peer Review Expectations](#8-peer-review-expectations)
9. [Handling Merge Conflicts](#9-handling-merge-conflicts)
10. [Contribution Ground Rules](#10-contribution-ground-rules)
11. [Enforcing This Workflow on GitHub](#11-enforcing-this-workflow-on-github)

---

## 1. Repository Map

Know where your change belongs before you start. Anything that doesn't fit here is worth a
question in the team channel first.

| Path | Contains | Notes |
| --- | --- | --- |
| `src/` | MCP server implementation, tool definitions, data-source connectors | The main body of work |
| `tests/` | `pytest` suites | New behaviour in `src/` should arrive with a test |
| `data/` | **Small sample/fixture data only** | See Section 6 — full climate datasets do not belong in Git |
| `logs/` | Runtime log output | See Section 6 — the directory is tracked, its contents are not |
| `docker/` | Dockerfiles and container build assets | Changes here affect every teammate — see Section 7.4 |
| `docker-compose.yml` | Local service orchestration | Same — flag it in the PR description |
| `.github/` | PR template, workflows, GitHub config | |
| `requirements.txt` | Python dependencies | Pin versions — see Section 5.3 |
| `setup.py` | Package metadata | |
| `.env.example` | **Template** of required environment variables, with no real values | The contract for what secrets a contributor needs |
| `.gitignore` | Files Git must ignore | Keep current; never bypass it with `git add -f` |
| `README.md` | Project overview and setup | Update it when your change alters setup or usage |
| `LICENSE` | Apache-2.0 | |

---

## 2. Team and Reviewers

| Name | GitHub handle | Role |
| --- | --- | --- |
| Bhuvan Sri Sai Damarla | `Bdamarla26` | Team member |
| | | |
| | | |
| | | |
| | | |
| Dr. Pooja Shah | `DrPoojaShah` | Faculty |
| Bernard Schmid | `bschmid5-gmu-daen` | Faculty / Program |

Peer review is done **by team members**. Faculty and sponsor stakeholders may review at
milestones, but a faculty review is not a substitute for a teammate's review, and waiting on
one is not a reason to leave a PR unmerged.

---

## 3. Local Setup

Do this once, before your first contribution.

```bash
git clone https://github.com/GMU-DAEN-Program/202670-001-Team-Aurora.git
cd 202670-001-Team-Aurora

python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

pip install -r requirements.txt
pip install -e .                   # installs the package from setup.py in editable mode

cp .env.example .env               # then fill in your own credentials in .env
```

`.env` is ignored by Git and must stay that way. If `.env.example` is missing a variable you
needed, that is a bug — add the key (with a placeholder value, never a real one) in your PR.

---

## 4. Branching Strategy

We use **GitHub Flow**: one permanent branch, plus short-lived branches for each unit of work.
It suits a capstone that integrates continuously across sprints; Git Flow's long-lived
`develop` branch would add ceremony without a release cycle to justify it.

> The examples below use `AUR` as the YouTrack issue prefix. Replace it with this project's
> actual prefix, visible in any issue URL.

### 4.1 Permanent branch

| Branch | Purpose | Rules |
| --- | --- | --- |
| `main` | Always working. The MCP server on `main` must always start and respond to a tool call. | No direct pushes. Changes arrive only through an approved pull request. |

### 4.2 Working branches

Every piece of work gets its own branch, cut from the latest `main`:

```bash
git checkout main
git pull origin main
git checkout -b feature/AUR-42-noaa-temperature-tool
```

**Naming convention:** `<type>/<YouTrack-ID>-<short-description>`

| Type | Use for | Example |
| --- | --- | --- |
| `feature/` | New MCP tools, resources, or data-source integrations | `feature/AUR-42-noaa-temperature-tool` |
| `fix/` | Bug fixes | `fix/AUR-58-handle-empty-api-response` |
| `docs/` | Documentation only | `docs/AUR-31-contribution-workflow` |
| `chore/` | Dependencies, Docker, config, tooling | `chore/AUR-12-pin-mcp-sdk-version` |
| `test/` | Adding or fixing tests | `test/AUR-67-connector-coverage` |
| `refactor/` | Restructuring without behaviour change | `refactor/AUR-70-extract-api-client` |

Rules:

- Always include the **YouTrack issue ID** so a branch traces back to a ticket.
- Lowercase, hyphen-separated. No spaces, no underscores, no personal names.
- **One branch = one ticket.** Do not bundle unrelated changes.
- Keep branches short-lived — aim to merge within **2–3 days**, and always before sprint end.
- Bring `main` into your branch regularly so conflicts stay small (Section 9).
- Delete the branch once its pull request is merged.

---

## 5. Commit Guidelines

### 5.1 Format

We follow **Conventional Commits**:

```
<type>(<optional scope>): <short summary in the imperative>

<optional body — what changed and why>

<optional footer — YouTrack ID, breaking changes>
```

Types: `feat`, `fix`, `docs`, `style`, `refactor`, `test`, `chore`.

Examples from this project:

```
feat(tools): add NOAA daily temperature retrieval tool

Exposes get_daily_temperature(station_id, start, end) over MCP.
Returns an empty result set rather than raising when the station
has no data for the range.

Refs: AUR-42
```

```
fix(connectors): handle 429 rate limit from the climate data API

Refs: AUR-58
```

```
chore(deps): pin mcp to 1.x and requests to 2.x in requirements.txt

Refs: AUR-12
```

Avoid: `update`, `fixed stuff`, `changes`, `asdf`, `final`, `final version 2`.

### 5.2 Commit rules

- **Summary line:** imperative mood ("add", not "added" or "adds"), 72 characters or fewer,
  no trailing period.
- **Reference the ticket** in the footer (`Refs: AUR-42`). Keeping the raw issue ID intact is
  also what lets YouTrack's GitHub integration link the commit to the issue automatically, so
  do not abbreviate or reformat it.
- **One logical change per commit.** Don't mix a refactor, a bug fix, and a new tool.
- **Commit often, push at least daily.** Unpushed work is invisible to the team and at risk.
- **Never force-push** to `main`, or to any branch someone else is reviewing or has pulled.

### 5.3 Python and dependency conventions

- Follow **PEP 8**. Four-space indentation, `snake_case` for functions and variables,
  `PascalCase` for classes.
- Add **type hints** and a short **docstring** to every public function, especially MCP tool
  handlers — the docstring is what a model reads to decide whether to call your tool, so it is
  functional code, not decoration.
- **Pin dependency versions** in `requirements.txt` (`mcp==1.2.3`, not `mcp`). An unpinned
  requirements file means two teammates run different code and debug different bugs.
- **Never edit `requirements.txt` casually.** Adding, removing, or bumping a dependency must be
  called out explicitly in the PR description with a reason. Emptying or wholesale-rewriting it
  requires team agreement first.
- Tests go in `tests/` and run with `pytest`. Run the full suite before opening a PR.

---

## 6. What Must Never Be Committed

This section is not advisory. Every item here is a blocking review failure.

### 6.1 Secrets and credentials

We integrate external climate data APIs on behalf of an industry sponsor. Credentials
therefore exist on every teammate's machine, and this is the single most likely way to damage
the project.

- **Never commit `.env`**, API keys, tokens, passwords, or any file containing a real
  credential — not in code, not in a notebook output, not in a config example, not in a test
  fixture, not in a log file.
- `.env.example` holds **key names and placeholder values only**. When your change requires a
  new environment variable, add it to `.env.example` in the same PR so nobody else's setup
  silently breaks.
- Read secrets with `os.environ` / `python-dotenv`. Never hard-code a fallback value that is a
  real key.
- **If a secret is ever committed, treat it as compromised.** Deleting it in a later commit does
  not remove it from history. Tell the team immediately, rotate the credential with the
  provider, and notify faculty. Speed matters far more than embarrassment.

### 6.2 Data files

The `data/` directory is for **small sample and fixture files** that make tests and examples
runnable — kilobytes, not gigabytes.

- Full climate datasets, API dumps, and generated extracts stay **out of Git**. Git stores every
  version of every binary forever; a few large files will make the repository slow to clone for
  everyone, permanently.
- Data the project depends on should be **fetched by a documented script or connector**, so the
  pipeline is reproducible rather than a file someone happened to have.
- Respect the licensing and terms of use of every external data source, and any confidentiality
  terms attached to material Erasmus.ai provides. When in doubt, ask faculty before committing.

### 6.3 Logs and generated output

- `logs/` is tracked as a **directory** (via a `.gitkeep`), but its contents are not. Runtime
  logs must be listed in `.gitignore`.
- Committed log files create noise, constant merge conflicts, and — because logs capture request
  parameters — are a common accidental route for leaking a key.
- Same for `__pycache__/`, `*.pyc`, `.venv/`, `.pytest_cache/`, `.ipynb_checkpoints/`,
  `*.egg-info/`, `.DS_Store`, and IDE folders.

### 6.4 The bypass rule

If `git add` refuses a file, `.gitignore` is doing its job. **Never reach for `git add -f`.**
If you believe a file genuinely needs tracking, raise it with the team and change `.gitignore`
deliberately, in its own PR.

---

## 7. Pull Request Process

A pull request is the only way code enters `main`.

### 7.1 Before opening a PR

- [ ] Branch is up to date with `main` and conflicts are resolved locally
- [ ] `pytest` passes
- [ ] The server starts and responds to at least one tool call
- [ ] No secrets, `.env`, large data files, or logs in the diff — check `git status` and read
      your own diff on GitHub
- [ ] `.env.example` updated if you added an environment variable
- [ ] `README.md` updated if you changed setup or usage
- [ ] The linked ticket's exit criteria are actually met

### 7.2 Opening the PR

1. Push your branch and open a PR against `main`.
2. **Title:** `[AUR-42] Add NOAA daily temperature tool` — ticket ID first, then a plain summary.
3. **Description:** fill in the PR template (`.github/pull_request_template.md`, reproduced in
   Appendix B). The **How to Test** section must give numbered steps a reviewer can actually
   run, including the MCP Inspector command and a sample tool call with expected output.
4. **Assign reviewers:** at least one other team member.
5. **Link back:** paste the PR URL into the YouTrack issue and move the issue to *In Review*.
6. Mark the PR as **Draft** if you want early feedback on unfinished work.

### 7.3 Size

Keep PRs under roughly **400 changed lines** where possible. Large PRs get shallow reviews. If a
ticket is outgrowing that, split it into stacked PRs or sub-tickets.

### 7.4 Changes that require two reviewers

Most PRs need one approval. These need **two**, because a mistake affects everyone's environment
or everyone's clients:

- **MCP tool schema changes** — adding, renaming, or removing a tool, or changing a parameter's
  name, type, or required/optional status. Every client already configured against our server
  breaks on a rename. Call these out explicitly in the PR title and description.
- **`requirements.txt`, `setup.py`, `docker/`, or `docker-compose.yml`** — these change how the
  project runs on every teammate's machine.
- **Authentication, credential handling, or `.gitignore`.**

### 7.5 Merge requirements

| Requirement | Rule |
| --- | --- |
| Approvals | At least **one** approving review from a teammate other than the author; **two** for Section 7.4 changes |
| Conversations | All review comments resolved |
| Checks | All CI checks passing (once CI is configured) |
| Merge method | **Squash and merge**, so `main` keeps one clean commit per ticket |
| Who merges | The **author**, after approval — they know whether anything is still pending |
| After merge | Delete the branch; move the YouTrack ticket to *To Verify* |

**Never merge your own PR without an approval.** The single exception is a documented
emergency — a broken `main` blocking the whole team. Post in the team channel explaining what
you merged and why, and get a retroactive review the same day.

---

## 8. Peer Review Expectations

Review catches defects early and spreads knowledge across the team. It is a normal, expected
part of everyone's week — not a favour, and not optional.

### 8.1 Project-specific checks

These are specific to an MCP server and are easy to miss. Treat each as **blocking**.

**Never write to stdout in a stdio-transport server.** MCP's documentation is explicit: *"Never
write to stdout. Writing to stdout will corrupt the JSON-RPC messages and break your server. The
`print()` function writes to stdout by default, so keep it out of a STDIO server entirely."* A
stray `print()` for debugging will break the server in a way that looks like a mysterious
protocol error, not like a logging bug. Reviewers should search the diff for `print(` and reject
it. Use `logging.getLogger(__name__)`, which writes to stderr.
*(If our server uses HTTP transport instead, stdout logging is safe and this rule does not
apply — delete this paragraph and keep the next one.)*

**Logging goes through the `logging` module,** one logger per module, so output lands in `logs/`
and stays out of the protocol stream.

**Tool docstrings and schemas are user-facing.** The description and parameter schema are what a
model reads to decide whether and how to call the tool. Review them as carefully as the logic:
vague or wrong descriptions cause wrong tool calls, and no test will catch that.

**Secrets never reach a tool response or a log line.** Check that error handling doesn't echo a
request URL containing an API key.

**External API failures are handled.** Climate data endpoints rate-limit, time out, and return
empty results. A tool that raises an unhandled exception on a 429 breaks the client session.

### 8.2 Service level

| Expectation | Standard |
| --- | --- |
| First response | Within **24 hours** on a weekday |
| Reviewers per PR | Minimum **one**; **two** for the changes listed in Section 7.4 |
| Reviewer rotation | Spread reviews across the team so no one becomes a bottleneck and everyone sees the whole codebase |
| Blocked on a review | Ping the reviewer in the team channel; if there is still no response after another 24 hours, reassign |
| Unavailable | If you cannot review within 24 hours, say so on the PR and hand it to someone else |

### 8.3 General review checklist

1. **Correctness** — does it do what the ticket asked? Are edge cases and error states handled?
2. **Exit criteria** — does the change satisfy the YouTrack ticket's acceptance criteria?
3. **Actually run it** — for any tool change, run the MCP Inspector against the branch and call
   the tool. "Looks fine" is not a review of an integration.
4. **Readability** — clear names, sensible structure, comments where the *why* isn't obvious.
5. **Consistency** — follows existing patterns, PEP 8, and the repository layout.
6. **Tests** — is the new behaviour covered, and do the tests assert something meaningful?
7. **Hygiene** — no secrets, no large data, no logs, no `print()`, no debug leftovers.
8. **Scope** — the PR does what its description says, and nothing unrelated.

### 8.4 How to review well

- Comment on the **code, not the person**: "this could return `None` here" — not "you forgot".
- Label severity so the author knows what is a gate and what is not:
  - **Blocking** — must be fixed before merge.
  - **Suggestion** — improvement, author's call.
  - **Nit** — cosmetic, non-blocking.
- Ask questions when you don't understand. An unclear diff is itself useful feedback.
- Say what's good, not only what's wrong.
- Approve only when it is genuinely ready. Rubber-stamping defeats the purpose.

### 8.5 Receiving a review

- Respond to every comment — fix it, or explain why not.
- Push follow-up commits to the same branch; don't open a fresh PR.
- Resolve conversations once addressed; leave anything you disagreed with for the reviewer.
- Disagreement is fine. If you and a reviewer are stuck: discuss on the PR, then take it to the
  team channel for a third opinion, then to stand-up. **No PR sits unresolved for more than 48
  hours** without either a decision or a note saying what it is waiting for.

---

## 9. Handling Merge Conflicts

Conflicts are resolved by the **branch author, on their own branch** — never during the merge
into `main`.

```bash
git checkout main
git pull origin main

git checkout feature/AUR-42-noaa-temperature-tool
git merge main
# Resolve the <<<<<<< / ======= / >>>>>>> markers in each conflicted file, then:
git add <resolved-files>
git commit
git push
```

- Do this **before** opening a PR, and again if `main` moves ahead while your PR is open.
- If a conflict touches code you didn't write, talk to its author before overwriting it.
- Never resolve a conflict by deleting someone else's work to make the error go away.
- Conflicts in `requirements.txt` deserve extra care — take the union of both sides'
  dependencies, don't pick one side wholesale.
- If a conflict is large or you are unsure, stop and ask. Recovering from a bad resolution costs
  far more than a five-minute conversation.

---

## 10. Contribution Ground Rules

- **Every change traces to a YouTrack ticket.** No ticket, no branch. If work is needed and no
  ticket exists, create one first.
- **Keep ticket state current:** *To Do* → *In Progress* (branch created) → *In Review* (PR
  open) → *To Verify* (merged) → *Done* (verified by another team member).
- **Communicate in the open.** Blockers go in the team channel, not a direct message.
- **Don't work outside your ticket.** Spot an unrelated problem? Open a new ticket.
- **Ask early.** Two days stuck is more expensive than a five-minute question.
- **This repository is private and sponsor-affiliated.** Do not share code, credentials, data, or
  screenshots outside the team, faculty, and Erasmus.ai without checking with faculty first.

---

## 11. Enforcing This Workflow on GitHub

Written rules are followed inconsistently; repository settings are followed always. These
settings make the process above automatic.

> **Two constraints to be aware of before requesting these.** First, this repository is
> **private**, and GitHub's documentation states that protected branches are available on private
> repositories only with GitHub Pro, Team, Enterprise Cloud, or Enterprise Server — not GitHub
> Free. Second, applying them requires **repository admin rights**, which team members typically
> do not hold on a program-owned repository. Ask Dr. Pooja Shah or the `GMU-DAEN-Program` org
> owner to apply them, or to grant admin on this repository. If the plan does not support it,
> the rules in this document still stand as a team commitment — record that limitation in the
> YouTrack ticket so the gap is visible rather than silent.

**Branch protection** — *Settings → Branches → Add branch protection rule*, pattern `main`
(newer UI: *Settings → Rules → Rulesets*):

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

**Files:**

| File | Location | Effect |
| --- | --- | --- |
| `CONTRIBUTING.md` | Repository root | GitHub links to it automatically when anyone opens a PR or issue |
| `pull_request_template.md` | `.github/` | Pre-fills every new PR with our checklist |
| `.gitignore` | Repository root | Must cover `.env`, `logs/*`, `data/` large files, `__pycache__/`, `.venv/`, `*.egg-info/` |

---
