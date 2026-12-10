#!/usr/bin/env python3
"""Trusted Linux CI controller; PR code runs only in offline containers.
See scripts/ci/README.md. GITHUB_TOKEN must be explicit, never a gh fallback.
"""

import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import selectors
import signal
import subprocess
import tempfile
import time
import urllib.request
import uuid

VERSION = "isolated-v2"
CONTEXT = "team-aurora/local-ci"
REPO = "GMU-DAEN-Program/202670-001-Team-Aurora"
MAX_OUTPUT = 1024 * 1024
MAX_ARCHIVE = 256 * 1024 * 1024


class InfrastructureError(Exception):
    pass


def clean_env():
    return {"PATH": "/usr/local/bin:/usr/bin:/bin", "LANG": "C.UTF-8"}


def redact(text, token):
    if token:
        text = text.replace(token, "[REDACTED]")
    return re.sub(r"https://[^\s/@]+:[^\s/@]+@", "https://[REDACTED]@", text)


def failure_summary(log, fallback, token=""):
    """Put the failing case and a bounded diagnostic directly in GitHub status.

    Prefer pytest's summary over installation chatter. Status descriptions have
    a 140-character limit, including our runner prefix. Logs remain private.
    """
    clean = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", redact(log, token))
    lines = [" ".join(line.split()) for line in clean.splitlines() if line.strip()]
    for line in lines:
        match = re.match(r"(?:FAILED|ERROR) (\S+)(?: - (.*))?", line)
        if match:
            case = match[1].split("::", 1)[-1]
            detail = match[2] or "see failing test"
            if detail.endswith("...") or not match[2]:
                detail = next(
                    (
                        re.sub(r"^(?:E |.*\|\s*)", "", line)
                        for line in reversed(lines)
                        if line.startswith("E ")
                        or re.search(r"\|\s+(?:\w*Error|\w*Exception):", line)
                    ),
                    detail,
                )
            return f"FAIL {case}: {detail}"[: 140 - len(f"[{VERSION}] ")]
    for line in reversed(lines):
        if re.search(
            r"error|failed|exception|would reformat|timed out|output limit|SHA mismatch",
            line,
            re.IGNORECASE,
        ):
            return line[: 140 - len(f"[{VERSION}] ")]
    return (lines[-1] if lines else fallback)[: 140 - len(f"[{VERSION}] ")]


def command(args, timeout=60, env=None, stdin=None, output_limit=MAX_OUTPUT):
    """Bound runtime and output. Never inherit credentials or use a shell."""
    p = subprocess.Popen(
        args,
        stdin=stdin or subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        env=env or clean_env(),
        start_new_session=True,
    )
    output = bytearray()
    deadline = time.monotonic() + timeout
    try:
        with selectors.DefaultSelector() as selector:
            selector.register(p.stdout, selectors.EVENT_READ)
            while selector.get_map():
                if time.monotonic() >= deadline:
                    raise InfrastructureError("command timed out")
                for key, _ in selector.select(timeout=0.1):
                    chunk = os.read(key.fileobj.fileno(), 65536)
                    if not chunk:
                        selector.unregister(key.fileobj)
                        continue
                    output.extend(chunk)
                    if len(output) > output_limit:
                        raise InfrastructureError("job exceeded output limit")
        return p.wait(timeout=max(0.1, deadline - time.monotonic())), output.decode(
            "utf-8", errors="replace"
        )
    finally:
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        p.wait()
        p.stdout.close()


def checked(args, **kwargs):
    code, output = command(args, **kwargs)
    if code:
        raise InfrastructureError(output[-4000:] or "command failed")
    return output.strip()


def archive_commit(url, ref, expected_sha, destination, token="", askpass=None):
    """Fresh bare fetch; verify exact SHA before exporting any PR content."""
    if not re.fullmatch(r"[0-9a-f]{40}", expected_sha):
        raise InfrastructureError("invalid expected commit SHA")
    env = clean_env()
    env.update({"GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0"})
    if token:
        env.update({"GITHUB_TOKEN": token, "GIT_ASKPASS": str(askpass)})
    with tempfile.TemporaryDirectory(prefix="fetch-", dir=destination.parent) as d:
        git = ["git", "-c", "core.hooksPath=/dev/null", "-C", d]
        checked(git + ["init", "--bare", "-q"], env=env)
        checked(
            git + ["fetch", "--quiet", "--depth=1", "--no-tags", url, ref],
            env=env,
            timeout=120,
        )
        actual = checked(git + ["rev-parse", "FETCH_HEAD^{commit}"], env=env)
        if actual != expected_sha:
            raise InfrastructureError(
                "PR moved during fetch; SHA mismatch; retry next poll"
            )
        with destination.open("wb") as out:
            p = subprocess.Popen(
                git + ["archive", "--format=tar", actual],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                env=clean_env(),
                start_new_session=True,
            )
            total = 0
            deadline = time.monotonic() + 60
            try:
                with selectors.DefaultSelector() as sel:
                    sel.register(p.stdout, selectors.EVENT_READ)
                    while sel.get_map():
                        if time.monotonic() > deadline:
                            raise InfrastructureError("archive timeout")
                        for key, _ in sel.select(0.1):
                            chunk = os.read(key.fileobj.fileno(), 65536)
                            if not chunk:
                                sel.unregister(key.fileobj)
                                continue
                            total += len(chunk)
                            if total > MAX_ARCHIVE:
                                raise InfrastructureError(
                                    "source archive exceeds 256 MiB"
                                )
                            out.write(chunk)
                if p.wait(timeout=5):
                    raise InfrastructureError("git archive failed")
            finally:
                if p.poll() is None:
                    os.killpg(p.pid, signal.SIGKILL)
                p.wait()
                p.stdout.close()


def run_job(archive, image, timeout=600):
    name = "aurora-ci-" + uuid.uuid4().hex
    args = [
        "docker",
        "run",
        "--rm",
        "-i",
        "--name",
        name,
        "--label",
        "org.team-aurora.ci=isolated-v2",
        "--pull=never",
        "--network=none",
        "--read-only",
        "--user=65532:65532",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges:true",
        "--pids-limit=128",
        "--memory=1536m",
        "--memory-swap=1536m",
        "--cpus=1.5",
        "--ulimit",
        "nofile=1024:1024",
        "--log-driver=none",
        "--tmpfs",
        "/work:rw,exec,nosuid,nodev,size=768m,uid=65532,gid=65532,mode=700",
        "--tmpfs",
        "/tmp:rw,noexec,nosuid,nodev,size=128m,mode=1777",
        "--env",
        "HOME=/work",
        "--env",
        "PYTHONDONTWRITEBYTECODE=1",
        "--entrypoint",
        "/usr/local/bin/python",
        image,
        "-I",
        "/opt/ci/job.py",
    ]
    try:
        with archive.open("rb") as source:
            code, log = command(args, timeout=timeout, stdin=source)
        if code == 0:
            return "success", "flake8, black, pytest passed", log
        if code == 1:
            return "failure", "checks failed; see CI host logs", log
        return "error", "job setup/runtime error; see CI host logs", log
    finally:
        command(["docker", "rm", "-f", name], timeout=20)


class Controller:
    def __init__(self, workdir, image, token):
        self.workdir, self.image, self.token = workdir, image, token
        self.askpass = Path(__file__).resolve().parent / "ci" / "askpass.py"

    def api(self, method, path, body=None):
        req = urllib.request.Request(
            "https://api.github.com" + path,
            data=json.dumps(body).encode() if body is not None else None,
            method=method,
            headers={
                "Authorization": "Bearer " + self.token,
                "Accept": "application/vnd.github+json",
                "User-Agent": "team-aurora-" + VERSION,
            },
        )
        with urllib.request.urlopen(req, timeout=30) as response:
            return json.load(response)

    def status(self, sha, state, description):
        self.api(
            "POST",
            f"/repos/{REPO}/statuses/{sha}",
            {
                "state": state,
                "context": CONTEXT,
                "description": f"[{VERSION}] {description}"[:140],
            },
        )

    def pulls(self):
        page = 1
        while True:
            rows = self.api(
                "GET", f"/repos/{REPO}/pulls?state=open&per_page=100&page={page}"
            )
            yield from rows
            if len(rows) < 100:
                break
            page += 1

    def write_json(self, path, data):
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2) + "\n")
        tmp.replace(path)

    def poll(self):
        self.recover()
        statepath = self.workdir / "state.json"
        state = json.loads(statepath.read_text()) if statepath.exists() else {}
        revision = hashlib.sha256(Path(__file__).read_bytes()).hexdigest() + self.image
        errors = 0
        for pr in self.pulls():
            sha, number = pr["head"]["sha"], int(pr["number"])
            key = f"{number}:{sha}:{revision}"
            previous = state.get(key, {})
            if previous.get("state") in ("success", "failure"):
                continue
            if previous.get("retry_after", 0) > time.time():
                continue
            result, summary, log = "error", "controller interrupted; will retry", ""
            try:
                self.write_json(
                    self.workdir / f"inflight-{sha}.json", {"sha": sha, "pr": number}
                )
                self.status(sha, "pending", "running isolated checks")
                with tempfile.TemporaryDirectory(dir=self.workdir, prefix="job-") as d:
                    archive = Path(d) / "source.tar"
                    archive_commit(
                        f"https://github.com/{REPO}.git",
                        f"refs/pull/{number}/head",
                        sha,
                        archive,
                        self.token,
                        self.askpass,
                    )
                    result, summary, log = run_job(archive, self.image)
            except Exception as exc:
                result, summary = "error", "infrastructure error; retry current head"
                log = redact(str(exc), self.token)
            logfile = (
                self.workdir / "logs" / f"pr{number}-{sha[:12]}-{int(time.time())}.log"
            )
            logfile.write_text(redact(log, self.token))
            if result in ("failure", "error"):
                summary = failure_summary(log, summary, self.token)
            try:
                self.status(sha, result, summary)
                (self.workdir / f"inflight-{sha}.json").unlink(missing_ok=True)
            except Exception as exc:
                errors += 1
                print(
                    "status reporting failed:", redact(str(exc), self.token), flush=True
                )
                continue
            attempts = previous.get("attempts", 0) + 1
            state[key] = {
                "state": result,
                "attempts": attempts,
                "log": logfile.name,
                "retry_after": time.time() + min(3600, 300 * 2 ** min(attempts - 1, 4)),
            }
            self.write_json(statepath, state)
            errors += result == "error"
            print(f"PR #{number} {sha[:12]}: {result} ({summary})", flush=True)
        for path in sorted(
            (self.workdir / "logs").glob("*.log"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )[200:]:
            path.unlink()
        self.write_json(
            self.workdir / "heartbeat.json",
            {
                "last_poll_completed": time.time(),
                "infrastructure_errors": errors,
                "runner": VERSION,
                "image": self.image,
            },
        )

    def recover(self):
        for path in self.workdir.glob("inflight-*.json"):
            job = json.loads(path.read_text())
            self.status(job["sha"], "error", "interrupted job; queued for retry")
            path.unlink()


def require_expected_login(actual, expected):
    """Fail closed unless the token belongs to the configured CI account."""
    expected = (expected or "").strip()
    if not expected:
        raise SystemExit("CI_EXPECTED_LOGIN is required in /etc/team-aurora-ci/env")
    if actual != expected:
        raise SystemExit("CI credential does not belong to the configured CI account")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--archive", type=Path, help="offline validation; never posts statuses"
    )
    parser.add_argument("--timeout", type=int, default=600)
    parser.add_argument(
        "--recover", action="store_true", help="close interrupted status"
    )
    args = parser.parse_args()
    image = os.environ.get("CI_IMAGE", "")
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", image):
        raise SystemExit("CI_IMAGE must be an immutable, locally installed image ID")
    if args.archive:
        result, summary, log = run_job(args.archive, image, args.timeout)
        print(log)
        print(result + ": " + summary)
        return {"success": 0, "failure": 1, "error": 2}[result]
    token = os.environ.pop("GITHUB_TOKEN", "")
    if not token:
        raise SystemExit("GITHUB_TOKEN is required; no implicit gh account fallback")
    workdir = Path(os.environ.get("CI_WORKDIR", "/var/lib/team-aurora-ci"))
    workdir.mkdir(parents=True, exist_ok=True)
    (workdir / "logs").mkdir(exist_ok=True)
    with (workdir / "runner.lock").open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return 0
        controller = Controller(workdir, image, token)
        require_expected_login(
            controller.api("GET", "/user").get("login"),
            os.environ.get("CI_EXPECTED_LOGIN"),
        )
        if args.recover:
            controller.recover()
        else:
            controller.poll()
    return 0


if __name__ == "__main__":
    os.umask(0o077)
    raise SystemExit(main())
