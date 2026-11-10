# 01A-206 - Operations and end-of-project plan for the data jobs

| | |
|---|---|
| User story | 01A-202 - Finalize and Hand Over the Team Aurora MCP Integration |
| Task | 01A-206 - Document Operations and End-of-Project Plan for the Data Jobs |
| Owner | Bhuvan Sri Sai Damarla |
| Verifier | Santhoshini Batchu (card verifier); job account owner Pooja Shah |
| Built on | `main` at `2490a74` (2 November 2026); VM inventory of 3 November 2026 (read-only) |
| Related | 01A-99 (NASA POWER workflow), 01A-109 (configuration), 01A-110 (first load and validation), 01A-98 and 01A-93 (GSA update check and versioning), 01A-170 (freeze and pause), 01A-205 (partner deployment guide) |

This document is the runbook for the two data jobs on the team's GMU virtual
machine (`aurora`): how each one is run, monitored and recovered, where its logs
and versions are kept, and what happens to it when the project ends.

It contains no keys, tokens or passwords. Access to the VM is through each
member's own GMU account. The ClimateGPT key in `/etc/team-aurora/.env` is used
only by the evaluation runner; neither data job reads it.

## 1. The two jobs at a glance

| | NASA POWER update job | GSA update check |
|---|---|---|
| What it does | Fetches new and revised daily values for 26 places and 7 parameters, validates them and publishes a new store version | Checks whether the Global Solar Atlas provider has published changed files; on request, downloads, validates and publishes a candidate |
| How it runs | Scheduled (cron, UTC) | By hand; no schedule is installed |
| When | Monday to Saturday 06:15 UTC (normal update); Sunday 06:15 UTC (120-day refresh) | About every 15 days (the interval built into the check); GSA is a long-term average with no fixed release date |
| Code | `src/preprocessing/nasa_power_update.py` | `src/preprocessing/gsa_update_workflow.py`, `src/preprocessing/gsa_versioning.py` |
| Configuration | `config/nasa_power_sprint3.json` | `docs/provenance/gsa_manifest.json` (validated raw files) |
| Data | `/srv/team-aurora/data/nasa_power_sprint3` | Raw files `/srv/team-aurora/data/global-solar-atlas/raw`; processed release `data/processed/gsa` in the repository copy |
| State on 3 November 2026 | Paused since 30 October for the evaluation campaigns (01A-170); not resumed, stopped and archived after Campaign 2 (section 5) | Last check: no check recorded on the VM (no state file found on 3 November 2026); the development check of 01A-98 found no change |
| Run by | Pooja Shah's VM account `pshah33` (its crontab) | Any team member with a repository copy on the VM |

## 2. NASA POWER update job

### 2.1 What one run does

Each run reads the latest validated day of every parameter from the store,
requests the following days (in one request per place and year) from the NASA
POWER Daily API, validates every response and merges the values without
duplicates. Only if every response passes does it write a new version under
`versions/` and switch `current.json` to it. A failed run publishes nothing
and leaves the current version in place. Every run, failed or not, writes a
run record to `runs/`. The configuration keeps the newest five versions
(`keep_versions: 5`); the version `current.json` points to is never deleted.

Because cloud amount is published about three months late, a normal run
requests every day after cloud amount's latest stored day (for example 31 July
to 29 October in the run of 30 October). Values already stored are skipped as
duplicates. A value that NASA has changed since it was stored is left as it
was and counted as `revision_ignored`; a normal run never changes a stored
value.

The Sunday run adds `--refresh-days 120`. It starts 120 days earlier still
(2 April in the run of 25 October) and takes NASA's revised values, because
NASA first publishes recent days from near-real-time sources and replaces them
later.

#### Run history to 3 November 2026

| Runs | Result |
|---|---|
| 17 runs, 13 October to 30 October 2026 | 12 published, 4 no update (26 to 29 October: NASA had published no new day), 1 failed |
| Sunday refresh of 18 October | Published |
| Sunday refresh of 25 October | **Failed**: NASA returned 3,258.48 mm/day of precipitation for Lagos on 29 June 2026, outside the accepted range of 0 to 2,000 mm/day. One failed response fails the whole run, so no revision was taken; the current version stayed as it was (section 2.6) |
| Current version | `nasa-power-daily-20261027-r20261030T061501236256Z`, published 30 October 2026 06:16 UTC, 1,713,972 rows; the version frozen for both campaigns |

### 2.2 Schedule

The schedule is in the crontab of the VM account `pshah33` (Pooja Shah). Times
are UTC; the VM clock is set to UTC. While paused, each line starts with
`#PAUSED# `:

```text
#PAUSED# 15 6 * * 1-6 cd $HOME/aurora-updater && $HOME/202670-001-Team-Aurora/.venv/bin/python -m src.preprocessing.nasa_power_update --config config/nasa_power_sprint3.json --store /srv/team-aurora/data/nasa_power_sprint3 >> $HOME/logs/nasa_power_update.log 2>&1
#PAUSED# 15 6 * * 0 cd $HOME/aurora-updater && $HOME/202670-001-Team-Aurora/.venv/bin/python -m src.preprocessing.nasa_power_update --config config/nasa_power_sprint3.json --store /srv/team-aurora/data/nasa_power_sprint3 --refresh-days 120 >> $HOME/logs/nasa_power_update.log 2>&1
```

Both lines were paused on 30 October 2026 so that Campaigns 1 and 2 grade
against the same data (01A-170). The schedule as it was before the pause is
saved in `/home/pshah33/crontab.backup-20261030`.

The job runs the code in a separate clone, `/home/pshah33/aurora-updater`, so
that work in the team's other clones never changes the running job. Its Python
is the virtual environment of `/home/pshah33/202670-001-Team-Aurora` (Python
3.14.4). The store folder belongs to the group `aurora-data`, which all six
team members are in.

### 2.3 Run

All commands run on the VM from the job's clone
(`cd /home/pshah33/aurora-updater`), with its Python
(`/home/pshah33/202670-001-Team-Aurora/.venv/bin/python`, written `python`
below). A run by hand is done from the same account (`pshah33`), so the files
it writes have the same owner as the scheduled runs.

| Purpose | Command |
|---|---|
| Normal update (what the Monday to Saturday line runs) | `python -m src.preprocessing.nasa_power_update --config config/nasa_power_sprint3.json --store /srv/team-aurora/data/nasa_power_sprint3` |
| Revision refresh (what the Sunday line runs) | The same command with `--refresh-days 120` |
| Optional: build the read-only SQLite file of the current version (off by default; `docs/mcp/nasa-power-sqlite-store.md`) | `python -m src.mcp.nasa_power_sqlite build --store /srv/team-aurora/data/nasa_power_sprint3`, or add `--build-sqlite` to the update command |
| Validate the current version (22 checks) | `python scripts/validation/check_nasa_power_store.py --store /srv/team-aurora/data/nasa_power_sprint3 --config config/nasa_power_sprint3.json --out /tmp/nasa-power-validation.json` |
| Test run without touching the shared store | Add `--store /tmp/nasa_check --end 20010131` to the update command (26 real requests, about 30 seconds) |

The update prints `run <id>: published` or `run <id>: no_update` and exits 0;
any other outcome prints the reason and exits 1, so cron's log captures it.

**The schedule is not resumed.** It stays paused through Campaign 2 and goes
directly to the final stop and archive in section 5 after Campaign 2 is graded.
This replaces the "to be resumed after Campaign 2" note in 01A-170. Reasons: no
evaluation run after Campaign 2 needs newer data, the partner runs its own copy
(section 5.1), and the Sunday refresh is expected to fail on the Lagos value
(section 2.6).

The commands below are kept only for the case that the team decides otherwise,
for example to take newer data for a demonstration. Resume the schedule:

```bash
# as pshah33
crontab -l > ~/crontab.backup-$(date -u +%Y%m%d)                # keep a copy
crontab -l | sed 's/^#PAUSED# //' | crontab -                    # remove the pause mark
crontab -l | grep -c '^15 6 .*nasa_power_update'                 # must print 2
```

Pause it again:

```bash
# as pshah33
crontab -l > ~/crontab.backup-$(date -u +%Y%m%d)
crontab -l | sed '/nasa_power_update/s/^\(15 6\)/#PAUSED# \1/' | crontab -
crontab -l | grep -c '^#PAUSED# 15 6 .*nasa_power_update'        # must print 2
```

Before any resume, read section 2.6: the Sunday refresh is expected to fail
until the Lagos value is resolved.

### 2.4 Monitor

After each scheduled run (or at least once a week), check four things. None of
them needs network access or a key. The store and its run records can be read
by every member of `aurora-data`.

| Check | Command | Healthy result |
|---|---|---|
| Current version and dates | `python3 -c "import json; p=json.load(open('/srv/team-aurora/data/nasa_power_sprint3/current.json')); print(p['dataset_version'], p['published_at']); print(p['latest_validated_date'])"` | Published within the last day while the schedule runs; temperature and precipitation about 3 days behind today, irradiance about 5, cloud amount about 3 months |
| Last run outcome | `ls -t /srv/team-aurora/data/nasa_power_sprint3/runs \| head -3`, then open the newest record | `"outcome": "published"` or `"no_update"`; `"validation_status": "passed"` |
| Log (readable by `pshah33`) | `tail -n 30 /home/pshah33/logs/nasa_power_update.log` | One `run ...: published` or `no_update` line per day; no `failed` |
| Space | `df -h /srv/team-aurora` and `du -sh /srv/team-aurora/data/nasa_power_sprint3/versions` | At least 2 GB free; about 1.4 GB for five versions |

Run the validation script (section 2.3) after any recovery and before a
version is used for evaluation.

### 2.5 Recover

All paths below are full paths. The run records and the lock file are in the
shared store (`/srv/team-aurora/data/nasa_power_sprint3/runs/` and `/srv/team-aurora/data/nasa_power_sprint3/update.lock`), not in the job's clone.

| Symptom | Cause | What to do |
|---|---|---|
| `outcome: failed`, reason mentions HTTP, timeout or name resolution | NASA POWER API or network unavailable | Nothing to repair: the current version is unchanged. The next scheduled run fetches the missed days. To catch up sooner, run the normal update by hand |
| `FAILED: another update is running (update.lock exists)` and no update process is running (`pgrep -af nasa_power_update` shows nothing) | A run was killed (reboot, out of memory) before it could remove its lock | Check `cat /srv/team-aurora/data/nasa_power_sprint3/update.lock` (run id and process id); confirm the process is gone; delete `/srv/team-aurora/data/nasa_power_sprint3/update.lock`; run the normal update by hand |
| `outcome: failed`, reason `N of 26 responses failed validation` | NASA sent a value outside its physical range, or changed the response | Find the problem in the run record: `python3 -c "import json,sys; r=json.load(open(sys.argv[1])); [print(q['place'], q['problems']) for q in r['requests'] if q.get('problems')]" /srv/team-aurora/data/nasa_power_sprint3/runs/<run id>.json`. Do not widen the range to force it through. Keep the current version and open a YouTrack task with the record attached. See section 2.6 for the case found on 25 October |
| The daily tool returns `data_access_failure` for windows around 18 to 19 October 2026 | NASA moved from API v2.10.0 to v2.10.1 between the 21 and 22 October runs; records in one request must share one version | Known issue reported on 30 October 2026 (fix not merged on 3 November 2026). The data in the store is correct; only reading across the boundary fails |
| `MemoryError`, or the run is killed | Each run reads the whole store (about 2.4 to 2.9 GB peak memory) | Stop other large jobs on the VM and run again; check `free -h` |
| No space left on the device | Old versions or other files filled the disk | Remove files that are not part of the store; never delete the version named in `current.json`. Lowering `keep_versions` takes effect at the next successful run |
| A published version is later found to be wrong | A fault not caught by validation | Pause the schedule; point `current.json` back to an earlier version (section 2.7); run the validation script; record the reason in YouTrack |

### 2.6 Known issues on 3 November 2026

**Sunday refresh blocked by one NASA value.** NASA POWER returned 3,258.48
mm/day of corrected precipitation (`PRECTOTCORR`) for Lagos, Nigeria on 29 June
2026 in the refresh of 25 October. The workflow accepts 0 to 2,000 mm/day, so
the response failed validation and the whole refresh failed. Normal runs are
not affected, because they start after 30 July. Every refresh starts about four
months back (because of the cloud amount delay), so 29 June stays in the
refresh window until cloud amount reaches late October, around late January
2027. Until then each Sunday refresh will fail in the same way, unless NASA
corrects the value, and revised values are not taken: the run of 30 October
counted 3,056 such values (`revision_ignored`). The store holds no wrong value;
it only misses NASA's later revisions. The schedule is not resumed (section
2.3), so this does not affect the project. If the team ever resumes it, re-run
the refresh by hand once first; if it still fails on the same value, the team
decides between reporting the value to NASA POWER and waiting, or a
reviewed code change that stores a value outside the range as `unavailable`
with a reason instead of failing the run.

**Requests across the API version change.** See the table above (reported on
30 October 2026).

### 2.7 Point `current.json` back to an earlier version

Run as `pshah33` from the job's clone, for a version still in `versions/`:

```bash
S=/srv/team-aurora/data/nasa_power_sprint3
cp $S/current.json $S/current.json.bak-$(date -u +%Y%m%dT%H%M%SZ)
ls -1 $S/versions                      # pick the version to restore
python - "$S" nasa-power-daily-YYYYMMDD-rYYYYMMDDTHHMMSSffffffZ <<'EOF'
import json, os, sys
from pathlib import Path
from src.preprocessing import nasa_power_update as npu
store, target = Path(sys.argv[1]), sys.argv[2]
cur = npu.read_pointer(store)
data = store / "versions" / target / npu.DATA_FILE
rows = npu.read_rows(data)
pointer = {
    "dataset_version": target,
    "data_path": f"versions/{target}/{npu.DATA_FILE}",
    "sha256": npu.sha256_bytes(data.read_bytes()),
    "rows": len(rows),
    "latest_validated_date": npu.watermarks(rows, list(cur["latest_validated_date"])),
    "request_floor": cur["request_floor"],
    "published_at": npu.utc_now(),
    "run_id": target.rsplit("-", 1)[-1],
    "restored_from": cur["dataset_version"],
}
tmp = store / "current.json.tmp"
tmp.write_text(json.dumps(pointer, indent=2) + "\n")
os.replace(tmp, store / "current.json")
print("current version is now", target)
EOF
```

The commands rebuild the pointer the workflow wrote for that version (same
version name, data path, checksum, row count, latest dates and first day) and
add `restored_from`. They were tested on a two-version test store: every
field matched the original pointer, and the next normal update fetched the
later days again and published.

## 3. GSA update check

### 3.1 What it does

The Global Solar Atlas is a long-term average. It changes only when the
provider publishes a new release, which has no fixed date. The check compares
the provider's download list (file name, size and file date per layer) with
the validated raw manifest `docs/provenance/gsa_manifest.json`. By default it
only detects; it downloads and publishes only when asked (`--apply`), and a
candidate replaces the validated files only after every validation check
passes (01A-98). The processed release is then archived and recorded with
`gsa_versioning` (01A-93).

### 3.2 Run

From an up-to-date clone of `main` on the VM, with the raw files of the shared
folder (`export GSA_RAW_DIR=/srv/team-aurora/data/global-solar-atlas/raw`):

| Step | Command | Result |
|---|---|---|
| 1. Detect (read-only) | `python -m src.preprocessing.gsa_versioning check --json-out /tmp/gsa-check.json` | Exit 0 = no change; 2 = change detected; 1 = error |
| 2. Detect and record the check | `python -m src.preprocessing.gsa_update_workflow` | Updates the check date in `data/interim/gsa_update/gsa_update_state.json`; downloads nothing |
| 3. Only if step 1 or 2 reports a change | `python -m src.preprocessing.gsa_update_workflow --apply` | Downloads the changed files as candidates, validates them and promotes them only if they pass |
| 4. After a promotion | Run the processing pipeline, then `python -m src.preprocessing.gsa_versioning publish --candidate <new output>` and `python -m src.preprocessing.gsa_versioning record` | Archives the previous processed release under `data/processed/gsa_releases/` and appends the new one to `docs/provenance/gsa_release_history.json`; commit that file through a pull request |
| Status at any time | `python -m src.preprocessing.gsa_versioning status` | Current and archived releases and the history |

The current release is `gsa-v2.2.68-2026-05-06`, the version frozen for the
campaigns. A new release during the campaign window is not applied (01A-170).

### 3.3 Monitor

| Where | What it shows |
|---|---|
| `data/interim/gsa_update/gsa_update_state.json` | Monitoring year, last check date, last action |
| `data/interim/gsa_update/status/run.json` | The latest run: action, validation status, publication status |
| `data/interim/gsa_update/status/history/` | One snapshot per run (append-only) |
| `docs/provenance/gsa_release_history.json` (git) | Every release installed |

### 3.4 Recover

| Symptom | What to do |
|---|---|
| `check` exits 1 | Usually the provider site is unreachable; try again later. The validated files are not touched |
| `--apply` ends with `download_failed` or `candidate_failed` | The current validated release stays in use; the state file records the failure. Save `status/run.json` and try again later |
| Validation of a candidate fails | The candidate is rejected and the current release is kept. Record the failing check in YouTrack; a real provider change in format needs a code change |
| `publish` exits 1 (same version, different files) | A pipeline change, not a provider change; publish only with `--allow-reprocess` after review |

## 4. Where logs, versions and records are kept

| Item | Location | In git |
|---|---|---|
| NASA POWER versions (about 270 MB each, newest five) | `/srv/team-aurora/data/nasa_power_sprint3/versions/` | No |
| Current NASA POWER version pointer | `/srv/team-aurora/data/nasa_power_sprint3/current.json` | No |
| NASA POWER run records (one per run, with every request URL, status, checksum and API version) | `/srv/team-aurora/data/nasa_power_sprint3/runs/` | No |
| NASA POWER cron log | `/home/pshah33/logs/nasa_power_update.log` | No |
| NASA POWER configuration | `config/nasa_power_sprint3.json` | Yes |
| Validation evidence of the first load | `docs/updates/01A-110-evidence/` | Yes |
| GSA raw files | `/srv/team-aurora/data/global-solar-atlas/raw` | No |
| GSA raw manifest and release history | `docs/provenance/gsa_manifest.json`, `docs/provenance/gsa_release_history.json` | Yes |
| GSA check state and run history | `data/interim/gsa_update/` in the clone where the check was run (none on the VM on 3 November 2026) | No |
| Schedule backup | `/home/pshah33/crontab.backup-20261030` | No |

## 5. End-of-project plan

### 5.1 Decision

**Stop and archive on the GMU VM. The partner runs its own copy.**

At the partner meeting of 28 October 2026, Erasmus.ai chose a deployment guide
with the partner hosting the system (01A-170, partner decisions), and HTTP as
the MCP transport with no authentication at the MCP layer. The update code,
configuration and documentation are in the repository and packaged for the
partner (01A-205, 01A-213), so the partner can run the same update job on its
own machine. The GMU VM and the team's accounts end with the course, so no one
on the team can keep the jobs running after the semester.

| | |
|---|---|
| Owner after handover | Erasmus.ai, in its own environment, following the deployment guide (01A-205). No one takes over the jobs on the GMU VM |
| Until then | The schedule stays paused (since 30 October 2026); it is not resumed (section 2.3) |
| When the VM jobs stop | After Campaign 2 is graded and its evidence is committed, and no later than Friday 11 December 2026, before the Capstone Showcase on 14 December |
| Who does it | Pooja Shah (the job runs in her account), with a second team member checking each step |
| Status | Decided by the task owner on 5 November 2026 on the basis of the partner decision of 28 October; the approval of this pull request by the reviewer confirms it for the team |

### 5.2 Stop

All steps run as `pshah33`. The archive is assembled in
`/home/pshah33/archive-final/`, because `/srv/team-aurora` itself is not
writable by team members.

1. Make sure no update is running: `pgrep -af nasa_power_update` shows nothing
   and `/srv/team-aurora/data/nasa_power_sprint3/update.lock` does not exist.
2. Save the schedule:
   `mkdir -p ~/archive-final && crontab -l > ~/archive-final/crontab-final.txt`.
3. Remove the two job lines:
   `crontab -l | sed '/nasa_power_update/d' | crontab -`, then check that
   `crontab -l | grep -c nasa_power_update` prints `0`.
4. Run the validation script on the current version one last time (section
   2.3) with `--out ~/archive-final/validation-final.json`.

### 5.3 Archive

Copy the NASA POWER files into `~/archive-final/nasa-power/`. After
`SHA256SUMS` is written (below), upload the whole `~/archive-final` folder, with
`SHA256SUMS` at its top, to the team's SharePoint Data folder as
`Data > nasa-power > final`, so it outlives the VM:

| What | Why |
|---|---|
| The version named in `current.json` (`versions/<version>/`) | The last validated data |
| The Campaign 1 and 2 version (`nasa-power-daily-20261027-r20261030T061501236256Z`), if different | Reproduces the evaluation |
| `current.json` | Names the version, checksum and latest dates |
| `runs/` (all run records) | Provenance of every request |
| `/home/pshah33/logs/nasa_power_update.log` | Full history of the scheduled runs |
| `validation-final.json` and `crontab-final.txt` | Final state |
| `SHA256SUMS` | `sha256sum` of every file above, written last |

For GSA, the raw files are already on SharePoint (`Data > global-solar-atlas`)
with their checksums in `gsa_manifest.json`, and the release history is in git.
If a GSA check was run on the VM, copy its `data/interim/gsa_update/` and
`data/processed/gsa_releases/` folders into `~/archive-final/gsa/` and include
them in `SHA256SUMS`.

Write the checksums last:
`cd ~/archive-final && find . -type f ! -name SHA256SUMS -exec sha256sum {} + > SHA256SUMS`.

Verify the copy on SharePoint by downloading the whole `final` folder and
checking every file against `SHA256SUMS` from inside that folder:

```bash
cd final && sha256sum -c SHA256SUMS          # on macOS: shasum -a 256 -c SHA256SUMS
```

Every line must end in `OK`, and the command must exit with 0. For a quick spot
check without downloading everything, download `SHA256SUMS` and the files to
check (keeping their folder layout), then check only those entries, for
example:

```bash
grep -E '  \./nasa-power/(current\.json|runs/r20261030T061501236256Z\.json)$' SHA256SUMS | sha256sum -c -
```

The spot check does not replace the full check, which is done once after the
upload. Record the archive location, the final version name and the result of
the full check in the README and in the YouTrack task.

### 5.4 After the stop

The store on the VM is left as it is until GMU removes the VM; with the
schedule removed, nothing writes to it. The MCP tools
keep answering from the last version, and every NASA POWER result carries
that dataset version, so a reader can see when the data stopped. In the
partner's copy, the job runs with the same commands (section 2.3), against a
new store on the partner's machine; the first load from 2001 takes about 20
minutes.

## 6. Exit criteria

| Exit criterion | Where |
|---|---|
| Run, monitor and recover steps written for the NASA POWER job and the GSA update check | Sections 2 and 3 |
| End-of-project decision recorded: owner after handover, or stop-and-archive steps | Section 5 |
| No secrets, keys or passwords in the document | Checked: no key, token or password values; the only key location named is the file path, which is not read by these jobs |
| Reviewed by the verifier who configured the job | Pull request review (the job runs in the account `pshah33`, so that account's owner is asked to review as well) |
| Pull request reviewed and merged | Pull request |
