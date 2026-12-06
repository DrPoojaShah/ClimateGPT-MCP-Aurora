# 01A-219 pilot rerun 1, attempt 1: stopped by a connection reset (no evidence)

* **When:** 3 November 2026, 19:02:14 to 19:05:31 UTC, on the Aurora VM in
  tmux session `r219`.
* **Approval:** Matt's go-ahead; the first of the five reruns Pooja approved.
  Under her updated plan, reruns follow 01A-223 (finished and merged, pull
  request 121).
* **Code and data:** PR #122 branch at `2a21a77`, clean tree; frozen store
  version `nasa-power-daily-20261027-r20261030T061501236256Z`.
* **Settings:** `--set pilot --mode mcp --repeats 1 --no-pause --timeout 90
  --max-requests 120 --steps-out`, index on (default), result cache off
  (default).
* Settings and hashes: [settings.txt](settings.txt). Launcher:
  [run-pilot.sh](run-pilot.sh); it loads the key from `/etc/team-aurora/.env`
  and never prints it.

## What happened

* After about 3 minutes, a model request failed with
  `ConnectionResetError: [Errno 104] Connection reset by peer`, raised in
  `http.client.getresponse` (the runner traceback; the log file was not kept).
* `scripts/climategpt_validation/probe.py` `request_json` caught only
  `URLError`, `HTTPError` and timeouts, so the error escaped and the run
  crashed before it wrote its evidence.
* No evidence or steps file exists for this attempt, and the number of
  requests sent is unknown. From the elapsed time, it was probably 20 to 40 of
  the planned 70 or so.
* The endpoint was not probed afterwards.

## Fix

* `request_json` now returns `connection_error` for any `OSError` or
  `http.client.HTTPException` raised after the connection was made. This is
  what its docstring already promised ("never exceptions").
* The runner then stops the campaign as for any other endpoint error, and the
  evidence collected so far is saved.
* New tests in `tests/unit/test_climategpt_validation.py` cover
  `ConnectionResetError`, `RemoteDisconnected` and `IncompleteRead`.
* Only `scripts/climategpt_validation/probe.py` changes. It is listed in the
  01A-170 freeze table.
