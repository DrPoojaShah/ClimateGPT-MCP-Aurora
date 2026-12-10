# Contributing to the Team Aurora repository

Team Aurora — DAEN 690, Fall 2026 — Version 1.2 (25 September 2026)

Welcome. This file explains how we work together in this repository: how to start a task, how to save and share your work, how we review each other's changes, and how a change reaches `main`. Read it once before your first change and come back to it whenever you are unsure. It applies to code, tests, and documents alike.

The repository holds the ClimateGPT MCP project for Erasmus.ai. Our data sources are Global Solar Atlas and NASA POWER (Surface PM2.5 was the Sprint 1 backup and is no longer used). Tasks live in YouTrack (this file is task 01A-21, under story 01A-19); GitHub holds the code, the documents, and the reviews.

If a rule here stops working for the team, say so at stand-up and change this file through a pull request, the same way as any other change.

## 1. Summary of the rules

| Topic | Rule |
|---|---|
| Long-lived branch | `main` only. It must always be in a working state. |
| Work branches | One short-lived branch per YouTrack task, created from `main`, named `<YouTrack-ID>-<short-description>`, for example `01A-21-contribution-review-workflow`. |
| Commits | Small and focused. The subject line starts with the YouTrack ID, is written in the imperative, and is 72 characters or fewer. |
| Getting code into `main` | Pull request only. No direct commits, no direct pushes, no force pushes. |
| Approvals | One approval from a teammate who is not the author. Authors never approve their own pull request. |
| Automated checks | Run the local checks before every push. The school VM runner checks open PR heads and posts `team-aurora/local-ci`; GitHub Actions remains disabled. See [CI operations](scripts/ci/README.md). |
| Merge method | Squash and merge. Delete the branch after merging. |
| Review turnaround | First response within one working day; full review within two working days. |
| Backlog | YouTrack is the single source of truth for tasks. GitHub holds code, documents, and reviews. |

### Your first day

1. Clone the repository and follow the setup in Section 6. Run `python -m pytest tests/unit` and make sure it passes.
2. Pick your task in YouTrack and note its ID.
3. Create a branch named after the task (Section 2), make your change in small commits (Section 3), push, and open a pull request (Section 4).
4. Ask one teammate to review (Section 5). When they approve, squash and merge, delete the branch, and update the YouTrack task.

## 2. Branching approach

We use GitHub flow. There is one permanent branch and everything else is short-lived.

**`main`.** The only long-lived branch. It always contains the latest reviewed, tested version of the project, and nobody commits to it directly. At the end of each sprint we tag the commit we demonstrated (`v0.1.0` for Sprint 1, `v0.2.0` for Sprint 2, and so on) so the sprint deliverable can always be found again.

**Task branches.** Each YouTrack task gets its own branch, created from the current `main`. If a task turns out to be too big for one pull request, split it into more than one branch and finish them in sequence. Spikes and experiments work the same way; if there is no YouTrack task yet, create one first, because a branch without a task is work nobody can see on the board.

**Naming.** The pattern is `<YouTrack-ID>-<short-description>`:

- The YouTrack ID exactly as it appears on the board, in upper case: `01A-21`.
- Then two to five lower-case words joined by hyphens that say what the branch does.
- Under 50 characters in total. No spaces, slashes, or special characters.

Examples: `01A-21-contribution-review-workflow`, `01A-19-repository-foundation`, `01A-60-solar-city-table`, `01A-61-fix-raster-edge-nodata`.

The two branches created before this rule existed (`feature-pooja` and `feature/01A-22-ci-workflow`) keep their names and are deleted once their work is merged.

**Lifetime.** Aim to merge within a few days. If a branch is open for more than a week, raise it at stand-up so the work can be split or unblocked. Before you open a pull request, bring in the latest `main` (`git pull origin main` on your branch, or the "Update branch" button on GitHub) and resolve any conflicts yourself.

**On the GitHub website.** When you add or edit a file in the browser, always choose "Create a new branch for this commit and start a pull request" and name the branch as above. Never choose "Commit directly to the main branch".

## 3. Commit guidelines

Commits are the project's history. A teammate reading `git log` in December should understand what changed and why without opening the code.

**Keep commits small.** One commit does one thing: adds a lookup, fixes a test, updates a document. Do not mix unrelated changes. Commit as you go, not once at the end of the day.

**Subject line.** `<YouTrack-ID>: <what the commit does>`

- Imperative mood, as if finishing the sentence "this commit will ...": `add`, `fix`, `remove`, `document`; not `added` or `fixes`.
- 72 characters or fewer. Capitalise the first word after the ID. No full stop at the end.
- If the reader needs the reason, leave one blank line after the subject and add a short body. Wrap it at 72 characters.

Examples:

```
01A-21: Add contribution and review workflow document
01A-60: Add PVOUT lookup for pilot cities
01A-61: Fix NoData handling at raster edge

The Global Solar Atlas raster stops at 65°N. Points north of that
returned the NoData value, which the lookup read as zero PVOUT. They
are now returned as null with a coverage flag, so callers can tell
"no data" from "no sun".
```

**Never commit:**

- Secrets or credentials of any kind, including any API key or token. Keys are exported in the shell when a run needs them and are never written to a file; `.env` (git-ignored, copied from `.env.example`) holds settings only. If a key is committed by accident, tell the Scrum Master at once and rotate the key. Removing it from history is not enough.
- Raw data downloads such as GeoTIFF or NetCDF files. `data/raw`, `data/external` and `data/interim` are never committed, and `data/processed` holds only the small reference tables listed in the README (the stores live on the team VM). The README's "Data sources" section records where each dataset comes from and its licence; a checksum is added there when a file is downloaded.
- Generated files: `__pycache__`, `.venv`, `logs/`, build output, editor settings.
- Large binary files. Reports and slides belong in the team's shared drive.

**Before every push,** run the local checks below. The VM runner also checks new commits on open PRs and posts `team-aurora/local-ci` after its next poll. A pending or absent status is not a pass. See [CI operations](scripts/ci/README.md) for deployment, isolation and dependency-bundle details:

```
bash scripts/check.sh
```

It runs the same checks as the runner: `flake8 src tests scripts/mcp_validation --select=E9,F63,F7,F82` (fatal errors only), `black --check src tests scripts/mcp_validation`, `pytest tests/unit`, and `pytest tests/mcp` in the MCP-only environment `.venv-mcp` (created as in the README; set `MCP_PYTHON` to use another interpreter). Install the pinned check tools with `pip install -r requirements-dev.txt`. Runtime packages remain in `requirements.txt`; the CI image's offline package bundle is maintained separately as described in the CI runbook.

**Identity.** Commit under your real name and the email address linked to your GitHub account (`git config user.name "Your Name"`, `git config user.email "you@example.com"`) so your work is attributed to you.

## 4. Pull request process

A pull request (PR) is how a branch reaches `main`. It is also where the team sees the work and where the review happens.

1. **Open it early.** As soon as the branch has something worth looking at, open a PR. Mark it as a draft if it is not ready for review; drafts let teammates see the direction before the work is finished.
2. **Title and description.** The title follows the branch, for example `01A-21: Contribution and review workflow`. The description uses the repository's pull request template and answers four questions: what does this change do; why is it needed, with the YouTrack task link; how was it tested; and what should the reviewer look at closely.
3. **Keep it reviewable.** One PR is what one person can review carefully in about half an hour, roughly 400 changed lines or fewer. Split larger work; a data-loading PR is separate from the tools that use the data.
4. **Ask for review.** Convert the draft to "Ready for review", request one reviewer using Section 5.3, and post a one-line note in the Team Climate A chat so the reviewer sees it.
5. **Respond.** Reply to every comment, either by making the change or by explaining why not. Push follow-up commits to the same branch; do not open a new PR. When everything is addressed, re-request the review.
6. **Merge.** When the PR has one approval, the local checks pass, and every conversation is resolved, the author clicks "Squash and merge", edits the squash commit message to follow the format in Section 3, and deletes the branch when GitHub offers to.
7. **Update the board.** Add the PR link to the YouTrack task and move it to the next state.

**Definition of done.** A PR is done when all of the following are true:

- The work matches the task's exit criteria in YouTrack.
- New or changed code has tests, and all tests pass.
- Documentation affected by the change (README, `docs/`, docstrings) is updated in the same PR.
- The local checks pass.
- One teammate other than the author has approved.
- All review conversations are resolved.
- The branch is squash-merged into `main` and deleted.

**Urgent fixes.** If `main` is broken, for example `pytest` fails on `main` itself, the fix still goes through a PR. Ask for a reviewer directly in the Team Climate A chat and expect a same-day turnaround. We never skip review to save time.

## 5. Peer review expectations

Review is how we share knowledge and catch problems early. It is not a gate to get past. Every member reviews as well as authors.

### 5.1 What the reviewer checks

Read the whole change, not just the diff summary. Pull the branch and run it if the change touches behaviour. Check in this order:

1. **Does it do what the task asks?** Compare the change with the task's exit criteria and the PR description.
2. **Is it correct?** Look for logic errors and unhandled cases: NoData cells, points outside the raster's coverage, wrong units.
3. **Is it tested?** New behaviour needs a test. A bug fix needs a test that would have caught the bug.
4. **Is data handled responsibly?** Source, licence, and attribution are preserved. No raw data or keys are committed. Provenance fields are filled in.
5. **Is it understandable?** Names are clear, functions are short, comments explain why rather than what, and documentation is updated.
6. **Does it follow this document?** Branch name, commit messages, PR template.

Anything `flake8` or `black` already enforces is not worth a comment. Let the tools do it.

### 5.2 How to comment

- Be specific. Point to the line and say what to change and why. "This returns 0 for a point outside the raster instead of null; see line 42" is useful. "Looks wrong" is not.
- Label each comment so the author knows its weight:
  - `blocking:` must be fixed before merging.
  - `question:` you want to understand something; the answer may be "no change needed".
  - `suggestion:` a better approach the author may adopt or decline.
  - `nit:` small polish; never blocks a merge.
- Be kind and assume good intent. Comment on the code, never on the person. Say what is good as well as what needs work.
- Use "Request changes" only when there is at least one `blocking:` comment. Otherwise use "Comment" or "Approve".
- Approve when the change is good enough to merge, not when it is perfect. Small follow-ups become new tasks.

### 5.3 Who reviews what

Anyone can review anything, and everyone should sometimes review outside their own area. As a default, ask the teammate closest to the change:

| Area of the change | First choice | Second choice |
|---|---|---|
| Data loading, source files, data documentation | Pranavi, Wafaa | Bhuvan |
| Server, tools, architecture, MCP protocol | Santhoshini | John |
| Tests, checks, Docker, deployment | John | Santhoshini |
| Project documents, ADRs, README, process | Bhuvan, Pooja | Any member |

If the first choice wrote the PR, go to the second choice. Two members must never be the only people who review each other's work; the Scrum Master watches the spread of reviewers across each sprint.

### 5.4 Turnaround

- The reviewer acknowledges a request within one working day and finishes the review within two working days.
- A reviewer who cannot meet that says so at once and hands the PR to someone else. A silent, stalled PR blocks the author.
- Authors respond to review comments within one working day.
- Stand-up includes the question "which PRs are waiting on review?"

### 5.5 Disagreements

Most disagreements are settled in the PR thread. If author and reviewer still disagree after two rounds, they talk it through at the next stand-up or in a short call, and the Scrum Master decides if needed. The decision and its reason are written in the PR. If it changes how we work generally, it becomes an update to this document or an Architecture Decision Record in `docs/adr/`, started from `docs/adr/0000-template.md`.

## 6. Contribution guidelines

**Setting up.** Follow [Getting Started in the README](README.md#getting-started): Python 3.12, a main virtual environment with `requirements.txt`, `requirements-dev.txt` and the hash-locked `requirements-mcp.txt`, the MCP-only environment `.venv-mcp` that `scripts/check.sh` uses for the MCP suite, and `.env` copied from `.env.example` with the key left empty. Then run `python -m pytest tests/unit`. When it passes, tell the Scrum Master so the team knows everyone can run the project.

### Automatic Python formatting (one-time setup per checkout)

After this change merges, save/commit your current work and bring `origin/main`
into your task branch (`git fetch origin`, then `git merge origin/main`). Resolve
any conflicts before continuing. Updating `main` does not update existing task
branches automatically.

From the repository root, with your Python 3.12 project virtual environment
activated, run:

```sh
python -m pip install -r requirements-dev.txt
python -m pre_commit install
python -m pre_commit run --all-files
```

The first command installs the developer tools pinned to CI's versions. The
second activates the hook in this local checkout; cloning or pulling the config
alone does not activate it. The third formats existing tracked Python files in
`src/`, `tests/` and `scripts/mcp_validation/`, matching the CI runner's scope.
Initial setup requires network access to download Black's isolated environment.
This hook does not format notebooks, Markdown or datasets.

On subsequent commits, Black 26.1.0 runs on staged Python files in those paths.
If it edits files, the commit pauses: review `git diff`, stage only the intended
formatted files with `git add <file-paths>`, then commit again. An initial
"files were modified" result means the formatter made changes; rerun the command
after reviewing them. Keep the virtual environment used to install the hook; if
it is recreated, rerun the install commands. Do not use `--overwrite` on existing
hooks; normal installation preserves existing hooks through pre-commit migration.

CI still checks formatting and runs tests after you push; it does not edit your
branch. Black standardizes style, not correctness. A hook can be skipped or left
uninstalled, so it does not replace CI. To format/check manually:

```sh
python -m black src tests
python -m black --check src tests
```

When changing Black versions, update both `scripts/ci/tools.txt` and the hook's
`rev` together, and validate/redeploy the CI image before adopting the new version.
See the [Black integration guide](https://black.readthedocs.io/en/stable/integrations/source_version_control.html)
and [pre-commit setup guide](https://pre-commit.com/#install).

**Where things go.**

| Folder | Contents |
|---|---|
| `src/` | The application code. |
| `tests/` | Tests, mirroring the layout of `src/`. |
| `data/` | `raw`, `external`, `interim`, `processed`. Not committed, except the small reference tables in `data/processed/`; the README says where the data come from and how to fetch or build them. |
| `docker/` | Container setup for the MCP server (`docker/mcp/`), used with `docker-compose.mcp.yml` at the root. |
| `docs/` | Documents kept with the code, including Architecture Decision Records in `docs/adr/`. |

**Decisions.** Anything that changes the architecture, a data-source choice, or a team rule is written as an Architecture Decision Record in `docs/adr/`, copied from `docs/adr/0000-template.md` (Title, Status, Context, Decision, Consequences). The ADR goes through a PR like any other change, so the review is the team's agreement.

**Documentation travels with the change.** A PR that changes behaviour also updates the README, the relevant page in `docs/`, and docstrings. Reviewers check this.

**Tasks and issues.** YouTrack is the backlog; we do not use GitHub Issues for planning. If you find a bug or an idea while working, create a YouTrack task and mention it at stand-up. A branch and PR follow from the task.

**Licences and attribution.** Every data source has attribution requirements; the current sources (Global Solar Atlas, NASA POWER) are CC BY 4.0. Code that returns data must carry the source name, dataset title, reporting period, and URL in its response, and the README records the licence terms. Do not add a new data source without a feasibility note and an ADR.

**Communication.** Post PR links and review requests in the Team Climate A chat. Keep technical discussion in the PR so it is recorded. Bring anything that blocks you for more than a day to stand-up.

## 7. Repository settings and enforcement

The repository is private on GitHub's free plan, so branch protection
rules and rulesets are not available and GitHub Actions is disabled.
The rules in this document are therefore enforced by convention:
every change goes through a pull request with one approval, and the
author runs `bash scripts/check.sh` (fatal-error flake8, black,
`pytest tests/unit` and `pytest tests/mcp`) locally before requesting review. If the repository becomes public or
the plan changes, the administrator enables: require a pull request,
1 approval, dismiss stale approvals, require conversation resolution,
no force pushes, no deletions.

Two settings that are available on the free plan have been requested
from the program administrators (no Team Aurora member has the admin
role on this repository): allow only "Squash merging", and
"Automatically delete head branches". Until they are switched on, both
are followed by convention: the author picks "Squash and merge" and
deletes the branch afterwards.

## 8. Where this guidance lives

- `CONTRIBUTING.md` (this file) in the repository root, linked from the README. This is the version the team follows.
- `.github/PULL_REQUEST_TEMPLATE/pull_request_template.md`, which asks the four questions from Section 4 on every PR.
- `docs/adr/0000-template.md`, the starting point for every Architecture Decision Record.
- A formatted copy attached to YouTrack task 01A-21 for the course record.

Changes to this document go through a pull request with one approval, like everything else. The version and date on line 3 are updated in the same PR.
