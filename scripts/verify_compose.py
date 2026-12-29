#!/usr/bin/env python3
"""Actually run a generated docker-compose stack and report what really happened.

Standalone: needs only Python 3 + Docker. Never mount host secrets into this.
Do NOT run this on a memory-constrained production host without limits.

Usage:
  python3 verify_compose.py <compose.yml> <project-name> [--report out.json]
                            [--verify-spec spec.json]
                            [--timeout 180] [--max-ram-mb 2048]
                            [--stack-mem-limit-mb 2048]
                            [--ram-window 30] [--ram-interval 5]
                            [--startup-grace 120]
                            [--max-startup-restarts 2]
                            [--restart-stable-window 20]
                            [--allow-host-sock]
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request


SAFE_RO_HOST_PATHS = {"/etc/localtime", "/etc/timezone"}
DOCKER_SOCK_PATHS = {"/var/run/docker.sock", "/run/docker.sock"}

DEFAULT_MAX_STARTUP_RESTARTS = 2
DEFAULT_RESTART_STABLE_WINDOW_S = 20
DEFAULT_STARTUP_POLL_INTERVAL_S = 5

PERMANENT_PULL_ERROR_RE = re.compile(
    r"manifest unknown|pull access denied|repository does not exist|"
    r"requested access to the resource is denied|unauthorized|"
    r"invalid reference format|no matching manifest for|name unknown",
    re.IGNORECASE,
)

TRANSIENT_PULL_ERROR_RE = re.compile(
    r"tls handshake timeout|i/o timeout|client\.timeout exceeded|"
    r"context deadline exceeded|timeout after \d+s|"
    r"connection reset(?: by peer)?|unexpected eof|:\s*eof\b|\beof\s*$|"
    r"temporary failure|connection timed out|no route to host|"
    r"network is unreachable|server misbehaving|try again|"
    r"toomanyrequests|(?:429\s+)?too many requests|retry-after|rate\s*limit(?:ed)?|"
    r"bad gateway|service unavailable|gateway timeout|"
    r"received unexpected http status:\s*5\d\d|"
    r"(?<!:)\b(?:502|503|504)\b",
    re.IGNORECASE | re.MULTILINE,
)


def is_transient_pull_error(error_text: str, rc: int = 1) -> bool:
    """Return True when a docker compose pull error is a transient network/registry fault."""
    if rc == 124:
        return True
    text = error_text or ""
    if not text.strip():
        return False
    if PERMANENT_PULL_ERROR_RE.search(text):
        return False
    return bool(TRANSIENT_PULL_ERROR_RE.search(text))


def pull_with_retry(
    run_compose,
    timeout: int,
    max_attempts: int = 3,
    base_delay: float = 5.0,
    sleep_fn=time.sleep,
) -> dict:
    """Run `docker compose pull` with exponential backoff on transient network/TLS errors."""
    attempts_limit = max(1, int(max_attempts))
    downloaded = False
    last_error = ""
    last_transient = False
    attempts = 0
    for attempt in range(1, attempts_limit + 1):
        attempts = attempt
        rc, out, err = run_compose(["pull"], timeout=timeout)
        combined = (out or "") + (err or "")
        if re.search(r"Pull complete|Downloaded newer image|Downloading", combined):
            downloaded = True
        if rc == 0:
            return {
                "ok": True,
                "attempts": attempts,
                "downloaded": downloaded,
                "transient": False,
                "error": "",
            }
        err_text = (err or out or f"pull exited with rc={rc}").strip()
        last_error = err_text[:2000]
        last_transient = is_transient_pull_error(err_text, rc=rc)
        if not last_transient or attempt >= attempts_limit:
            break
        delay = float(base_delay) * (2 ** (attempt - 1))
        if delay > 0:
            sleep_fn(delay)
    return {
        "ok": False,
        "attempts": attempts,
        "downloaded": downloaded,
        "transient": last_transient,
        "error": last_error,
    }


def sh(args, cwd=None, timeout=300):
    try:
        p = subprocess.run(args, cwd=cwd, capture_output=True, text=True,
                           timeout=timeout)
        return p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired:
        return 124, "", f"timeout after {timeout}s"
    except FileNotFoundError as exc:
        return 127, "", str(exc)


def compose_cmd():
    if shutil.which("docker") is None:
        return None
    rc, _, _ = sh(["docker", "compose", "version"], timeout=30)
    if rc == 0:
        return ["docker", "compose"]
    if shutil.which("docker-compose"):
        return ["docker-compose"]
    return None


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def http_probe(url, timeout=10, host=None, label=None):
    # Do not follow redirects: a liveness probe must not chase a 302 into an
    # https/auth/external URL the plain-HTTP port cannot serve. Any 2xx/3xx
    # (or 401/403) proves the service is up and answering.
    opener = urllib.request.build_opener(_NoRedirect)
    headers = {"User-Agent": "SelfHostVerify/1.0"}
    if host:
        headers["Host"] = host
    extra = {}
    if host:
        extra["host"] = host
    if label:
        extra["label"] = label
    try:
        req = urllib.request.Request(url, headers=headers)
        with opener.open(req, timeout=timeout) as resp:
            return {"url": url, "status": resp.status, "ok": 200 <= resp.status < 400, **extra}
    except urllib.error.HTTPError as exc:
        return {
            "url": url,
            "status": exc.code,
            "ok": (200 <= exc.code < 400) or exc.code in (401, 403),
            **extra,
        }
    except Exception as exc:
        return {"url": url, "status": None, "ok": False, "error": str(exc)[:200], **extra}


def probe_ready(url, grace, interval=5, host=None, label=None):
    """Retry until the app answers, up to a bounded grace period."""
    first = time.time()
    deadline = first + grace
    attempts = 0
    consecutive_5xx = 0
    while True:
        attempts += 1
        r = http_probe(url, host=host, label=label)
        r["attempts"] = attempts
        status = r.get("status")
        if r["ok"]:
            r["ready_after_s"] = round(time.time() - first, 1)
            return r
        if status is not None and status >= 500:
            consecutive_5xx += 1
            if consecutive_5xx >= 3:
                r["error"] = "stable 5xx responses; application is erroring"
                return r
        elif status is not None:
            return r
        else:
            consecutive_5xx = 0
        if time.time() >= deadline:
            r["error"] = (r.get("error", "") + " (startup grace exhausted)").strip()
            return r
        time.sleep(interval)


def parse_stats(out):
    per = {}
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) != 2:
            continue
        name, usage = parts
        m = re.match(r"([\d.]+)([KMGT]?i?B)", usage.split("/")[0].strip())
        if not m:
            continue
        val = float(m.group(1))
        unit = m.group(2)
        mb = val * {"B": 1/1048576, "KiB": 1/1024, "MiB": 1,
                    "GiB": 1024, "TiB": 1048576,
                    "KB": 1/1024, "MB": 1, "GB": 1024, "TB": 1048576}.get(unit, 1)
        per[name] = mb
    return per


def check_unsafe_mounts(cfg_obj, workdir, allow_host_sock=False):
    """Return list of disallowed host bind mounts found in normalized compose JSON."""
    work_norm = os.path.normpath(workdir)
    work_real = os.path.realpath(workdir)
    bad = []
    for svc_name, svc in (cfg_obj.get("services") or {}).items():
        for vol in svc.get("volumes") or []:
            if isinstance(vol, str):
                parts = vol.split(":")
                src = parts[0] if len(parts) >= 2 else ""
                ro = len(parts) >= 3 and "ro" in parts[2].split(",")
                vtype = "bind" if src.startswith(("/", ".")) else "volume"
            elif isinstance(vol, dict):
                vtype = vol.get("type", "")
                src = vol.get("source") or ""
                ro = bool(vol.get("read_only"))
            else:
                continue
            if vtype != "bind" or not src:
                continue
            src_norm = os.path.normpath(src)
            src_real = os.path.realpath(src_norm) if os.path.exists(src_norm) else src_norm
            if src_norm in DOCKER_SOCK_PATHS or src_real in DOCKER_SOCK_PATHS:
                if not allow_host_sock:
                    bad.append(f"{svc_name}:{src_norm}")
                continue
            if src_norm in SAFE_RO_HOST_PATHS and ro:
                continue
            in_work = (
                src_norm == work_norm
                or src_norm.startswith(work_norm + os.sep)
                or src_real == work_real
                or src_real.startswith(work_real + os.sep)
            )
            if not in_work:
                bad.append(f"{svc_name}:{src_norm}")
    return bad


def parse_ps_json(out):
    states = []
    for line in out.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        items = obj if isinstance(obj, list) else [obj]
        for it in items:
            raw_exit = it.get("ExitCode")
            try:
                exit_code = int(raw_exit) if raw_exit is not None else None
            except (TypeError, ValueError):
                exit_code = None
            states.append({
                "name": it.get("Name", ""),
                "service": it.get("Service", ""),
                "image": it.get("Image", ""),
                "state": (it.get("State") or "").lower(),
                "health": (it.get("Health") or "").lower(),
                "exit_code": exit_code,
                "ports_str": it.get("Ports", ""),
                "publishers": it.get("Publishers") or [],
            })
    return states


def inspect_exit_codes(names):
    if not names:
        return {}
    rc, out, _ = sh(
        ["docker", "inspect", "--format",
         "{{.Name}}\t{{.State.Status}}\t{{.State.ExitCode}}\t{{.RestartCount}}\t"
         "{{.HostConfig.RestartPolicy.Name}}\t{{.HostConfig.RestartPolicy.MaximumRetryCount}}"]
        + names,
        timeout=30,
    )
    info = {}
    if rc != 0:
        return info
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) >= 4:
            cname = parts[0].lstrip("/")
            restart_policy = parts[4].strip().lower() if len(parts) >= 5 else ""
            max_retry = int(parts[5]) if len(parts) >= 6 and parts[5].strip().isdigit() else 0
            info[cname] = {
                "status": parts[1].lower(),
                "exit_code": int(parts[2]) if parts[2].lstrip("-").isdigit() else None,
                "restarts": int(parts[3]) if parts[3].isdigit() else 0,
                "restart_policy": restart_policy,
                "max_retry": max_retry,
            }
    return info


def build_container_breakdown(names, per_max):
    if not names or not per_max:
        return []
    rc, out, _ = sh(
        ["docker", "inspect", "--format",
         "{{.Name}}\t{{index .Config.Labels \"com.docker.compose.service\"}}\t{{.Config.Image}}"]
        + names,
        timeout=30,
    )
    meta = {}
    if rc == 0:
        for line in out.splitlines():
            parts = line.split("\t")
            if len(parts) == 3:
                cname = parts[0].lstrip("/")
                meta[cname] = (parts[1] or cname, parts[2] or "")
    rows = []
    for cname, ram in per_max.items():
        svc, img = meta.get(cname, (cname, ""))
        rows.append({"service": svc, "image": img, "ram_mb": round(ram, 1)})
    return sorted(rows, key=lambda r: r["ram_mb"], reverse=True)


def inspect_restart_counts(names):
    """Return {container_name: RestartCount} from `docker inspect`."""
    if not names:
        return {}
    rc, out, _ = sh(
        ["docker", "inspect", "--format", "{{.Name}}\t{{.RestartCount}}"] + names,
        timeout=30,
    )
    if rc != 0:
        return {}
    counts = {}
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) == 2:
            cname = parts[0].lstrip("/")
            raw = parts[1].strip()
            counts[cname] = int(raw) if raw.isdigit() else 0
    return counts


def any_container_restarted(names):
    return any(v > 0 for v in inspect_restart_counts(names).values())


def _daemon_will_restart(meta: dict, exit_code, restarts: int) -> bool:
    """Return True if Docker's restart policy will automatically restart an exited container."""
    policy = (meta.get("restart_policy") or "").strip().lower()
    if policy in ("always", "unless-stopped"):
        return True
    if policy == "on-failure":
        if exit_code == 0:
            return False
        max_retry = int(meta.get("max_retry") or 0)
        return max_retry == 0 or restarts < max_retry
    return False


def wait_for_startup(
    run_compose,
    oneshot_services,
    timeout,
    startup_grace_s,
    max_startup_restarts=DEFAULT_MAX_STARTUP_RESTARTS,
    restart_stable_window_s=DEFAULT_RESTART_STABLE_WINDOW_S,
    poll_interval=DEFAULT_STARTUP_POLL_INTERVAL_S,
    inspect_fn=None,
    clock_fn=time.time,
    sleep_fn=time.sleep,
) -> dict:
    """Poll compose containers until ready, tolerating bounded early startup restarts.

    Bounded early startup restarts (`RestartCount <= max_startup_restarts` during
    `startup_grace_s`, such as an app container restarting once while its DB
    finishes first-boot initialization) are allowed only if every daemon container
    remains `running` (and `healthy` when a healthcheck is defined) with zero
    additional restarts across `restart_stable_window_s` before `startup_grace_s`
    expires.

    Genuine crash-loops (`RestartCount > max_startup_restarts`, stuck in
    `restarting`, exited without an active restart policy, restarts after
    `startup_grace_s`, or failure to stabilize before `startup_grace_s`) fail fast
    with `all_running=False`. `restart_detected` is set True only for unrecovered,
    crash-loop, or post-grace restarts.
    """
    inspect = inspect_fn or inspect_exit_codes
    start_ts = float(clock_fn())
    deadline = start_ts + max(1.0, float(timeout))
    grace_s = max(0.0, float(startup_grace_s))
    grace_deadline = min(deadline, start_ts + grace_s)
    max_restarts = max(0, int(max_startup_restarts))
    stable_window_s = max(0.0, float(restart_stable_window_s))
    poll_s = max(0.0, float(poll_interval))

    stable_polls = 0
    stable_since = None
    stable_baseline = None
    had_startup_restart = False
    max_observed_restarts: dict[str, int] = {}
    transient_exited_streak: dict[str, int] = {}
    restarting_streak: dict[str, int] = {}

    last_containers: list[dict] = []
    all_running = False
    jobs_ok = not oneshot_services
    restart_detected = False
    baseline_restarts: dict[str, int] = {}
    failure_reason = ""

    while True:
        now = float(clock_fn())
        rc, out, _ = run_compose(["ps", "-a", "--format", "json"], timeout=60)
        states = parse_ps_json(out)
        all_names = [s["name"] for s in states if s["name"]]
        inspected = inspect(all_names) if all_names else {}

        daemon_states = [s for s in states if s["service"] not in oneshot_services]
        oneshot_states = [s for s in states if s["service"] in oneshot_services]

        last_containers = [
            {k: s[k] for k in ("name", "service", "image", "state", "health")}
            for s in states
        ]

        current_restarts: dict[str, int] = {}
        daemon_statuses: dict[str, str] = {}
        fatal_failure = False

        for ds in daemon_states:
            name = ds["name"]
            meta = inspected.get(name, {}) if name else {}
            st = (meta.get("status") or ds["state"] or "").lower()
            ec = meta.get("exit_code") if meta.get("exit_code") is not None else ds.get("exit_code")
            raw_restarts = int(meta.get("restarts") or 0)
            prev_restarts = max_observed_restarts.get(name, 0)
            restarts = max(raw_restarts, prev_restarts)
            if name:
                daemon_statuses[name] = st
                current_restarts[name] = restarts
                if restarts > prev_restarts:
                    had_startup_restart = True
                    max_observed_restarts[name] = restarts
                    if now >= grace_deadline:
                        restart_detected = True
                        failure_reason = (
                            f"restart after startup grace window: {name} (restarts={restarts})"
                        )
                        fatal_failure = True
                        break
                elif restarts > 0:
                    had_startup_restart = True
                    max_observed_restarts[name] = restarts

            if restarts > max_restarts:
                restart_detected = True
                failure_reason = (
                    f"crash loop: {name or ds['service']} restarted {restarts} times "
                    f"(limit {max_restarts})"
                )
                fatal_failure = True
                break

            if st == "dead":
                if had_startup_restart or restarts > 0:
                    restart_detected = True
                failure_reason = f"container {name or ds['service']} is dead"
                fatal_failure = True
                break

            if st == "exited":
                if not _daemon_will_restart(meta, ec, restarts):
                    if had_startup_restart or restarts > 0:
                        restart_detected = True
                    failure_reason = (
                        f"container {name or ds['service']} exited (code={ec}) without restart"
                    )
                    fatal_failure = True
                    break
                transient_exited_streak[name] = transient_exited_streak.get(name, 0) + 1
                if (
                    transient_exited_streak[name] >= 2
                    or now >= grace_deadline
                    or restarts >= max_restarts
                ):
                    if had_startup_restart or restarts > 0:
                        restart_detected = True
                    failure_reason = (
                        f"container {name or ds['service']} remained exited "
                        f"(restarts={restarts})"
                    )
                    fatal_failure = True
                    break
            elif name:
                transient_exited_streak[name] = 0

            if st == "restarting":
                had_startup_restart = True
                restarting_streak[name] = restarting_streak.get(name, 0) + 1
                if restarting_streak[name] >= 3 or now >= grace_deadline:
                    restart_detected = True
                    failure_reason = (
                        f"container {name or ds['service']} stuck restarting "
                        f"(restarts={restarts})"
                    )
                    fatal_failure = True
                    break
            elif name:
                restarting_streak[name] = 0

        if fatal_failure:
            break

        oneshot_failed = False
        oneshot_done = 0
        for os_s in oneshot_states:
            meta = inspected.get(os_s["name"], {})
            st = (meta.get("status") or os_s["state"] or "").lower()
            ec = meta.get("exit_code") if meta.get("exit_code") is not None else os_s["exit_code"]
            if st in ("exited", "dead"):
                if ec == 0:
                    oneshot_done += 1
                else:
                    oneshot_failed = True
                    break
        if oneshot_failed:
            jobs_ok = False
            failure_reason = "oneshot job failed"
            break

        daemons_ready = (not daemon_states) or all(
            (daemon_statuses.get(s["name"]) or s["state"]) == "running"
            and s["health"] in ("", "healthy")
            for s in daemon_states
        )
        all_oneshots_ok = (not oneshot_services) or (
            oneshot_done >= len(oneshot_services)
        )

        if states and daemons_ready and all_oneshots_ok:
            if not had_startup_restart:
                stable_polls += 1
                if stable_polls >= 2:
                    all_running = True
                    jobs_ok = True
                    baseline_restarts = dict(current_restarts)
                    break
            else:
                if stable_since is None or stable_baseline != current_restarts:
                    stable_since = now
                    stable_baseline = dict(current_restarts)
                    stable_polls = 1
                else:
                    stable_polls += 1
                    if stable_polls >= 2 and (now - stable_since) >= stable_window_s:
                        all_running = True
                        jobs_ok = True
                        baseline_restarts = dict(current_restarts)
                        break
        else:
            stable_polls = 0
            stable_since = None
            stable_baseline = None

        if had_startup_restart and now >= grace_deadline:
            restart_detected = True
            failure_reason = (
                f"startup restart did not stabilize within startup_grace_s={int(grace_s)}s"
            )
            break

        if now >= deadline:
            if had_startup_restart:
                restart_detected = True
            failure_reason = "startup timeout exhausted"
            break

        active_deadline = grace_deadline if had_startup_restart else deadline
        remaining = active_deadline - now
        if remaining <= 0:
            if had_startup_restart:
                restart_detected = True
                failure_reason = (
                    f"startup restart did not stabilize within startup_grace_s={int(grace_s)}s"
                )
            else:
                failure_reason = "startup timeout exhausted"
            break
        sleep_fn(min(poll_s, remaining) if poll_s > 0 else 0)

    restarts_by_container = {k: v for k, v in max_observed_restarts.items() if v > 0}
    return {
        "all_running": all_running,
        "jobs_ok": jobs_ok,
        "restart_detected": restart_detected,
        "startup_restarts": sum(restarts_by_container.values()),
        "startup_restarts_by_container": restarts_by_container,
        "baseline_restarts": baseline_restarts,
        "containers": last_containers,
        "failure_reason": failure_reason,
    }


def evaluate_final_daemons(final_states, oneshot_services, baseline_restarts, current_restarts):
    """Verify daemon containers stay running/healthy with zero new restarts after startup."""
    final_daemons = [s for s in final_states if s["service"] not in oneshot_services]
    final_daemon_names = [s["name"] for s in final_daemons if s["name"]]
    post_startup_restart = any(
        current_restarts.get(name, 0) > baseline_restarts.get(name, 0)
        for name in final_daemon_names
    )
    all_healthy = (not final_daemons) or all(
        s["state"] == "running" and s["health"] in ("", "healthy")
        for s in final_daemons
    )
    return {
        "final_daemons": final_daemons,
        "final_daemon_names": final_daemon_names,
        "all_running": all_healthy and not post_startup_restart,
        "post_startup_restart": post_startup_restart,
    }


def inspect_health_errors(names):
    """Return failing healthcheck diagnostics from `docker inspect` for unhealthy containers."""
    if not names:
        return []
    rc, out, _ = sh(
        ["docker", "inspect", "--format", "{{.Name}}\t{{json .State.Health}}"] + names,
        timeout=30,
    )
    if rc != 0:
        return []
    errors = []
    for line in out.splitlines():
        parts = line.split("\t", 1)
        if len(parts) != 2:
            continue
        cname = parts[0].lstrip("/")
        raw_health = parts[1].strip()
        if not raw_health or raw_health == "null":
            continue
        try:
            hobj = json.loads(raw_health)
        except json.JSONDecodeError:
            continue
        if not isinstance(hobj, dict):
            continue
        status = str(hobj.get("Status") or "").lower()
        if status in ("", "healthy"):
            continue
        logs = hobj.get("Log") or []
        last = logs[-1] if isinstance(logs, list) and logs else {}
        errors.append({
            "name": cname,
            "status": status,
            "failing_streak": int(hobj.get("FailingStreak") or 0),
            "exit_code": last.get("ExitCode") if isinstance(last, dict) else None,
            "output": str((last.get("Output") if isinstance(last, dict) else "") or "").strip()[:300],
        })
    return errors


def detect_oneshot_services(cfg: dict) -> set[str]:
    """Return service names referenced with condition: service_completed_successfully."""
    if not isinstance(cfg, dict):
        return set()
    services = cfg.get("services")
    if not isinstance(services, dict):
        return set()
    oneshots: set[str] = set()
    for svc_def in services.values():
        if not isinstance(svc_def, dict):
            continue
        deps = svc_def.get("depends_on")
        if not isinstance(deps, dict):
            continue
        for dep_name, dep_cfg in deps.items():
            if not dep_name or not isinstance(dep_cfg, dict):
                continue
            cond = str(dep_cfg.get("condition") or "").strip().lower()
            if cond == "service_completed_successfully":
                oneshots.add(str(dep_name))
    return oneshots


def synth_env_value(v: str) -> str:
    """Synthesize a sandbox-safe placeholder value for an unset compose variable."""
    u = (v or "").upper()
    if u in ("TZ", "TIMEZONE", "GENERIC_TIMEZONE"):
        return "UTC"
    if u in ("LOG_LEVEL", "RUST_LOG"):
        return "info"
    if u == "APP_KEY" or u.endswith("_APP_KEY"):
        return os.urandom(16).hex()
    if u in ("DOMAIN", "APP_URL", "BASE_URL", "PUBLIC_URL", "WEBHOOK_URL", "N8N_EDITOR_BASE_URL") or u.endswith(("_URL", "_URI")):
        return "http://localhost"
    if u.endswith(("_HOST",)) or u in ("HOST", "N8N_HOST"):
        return "localhost"
    if u.endswith(("_EMAIL",)) or u == "EMAIL":
        return "admin@example.com"
    if u.startswith(("DISABLE_",)):
        return "false"
    if u.endswith(("_ALLOWED", "_ENABLED", "_DEBUG", "ALLOW_SIGNUP")):
        return "true"
    if u == "TOTP_VAULT_KEY" or u.endswith("_VAULT_KEY"):
        return base64.b64encode(os.urandom(32)).decode("ascii")
    if u == "SECRET_KEY_BASE" or u.endswith("_SECRET_KEY_BASE"):
        return os.urandom(48).hex()
    return os.urandom(24).hex()


def load_verify_spec(path):
    if not path:
        return {}
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    return data if isinstance(data, dict) else {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("compose")
    ap.add_argument("project")
    ap.add_argument("--report", default="")
    ap.add_argument("--verify-spec", default="")
    ap.add_argument("--timeout", type=int, default=180)
    ap.add_argument("--max-ram-mb", type=int, default=2048)
    ap.add_argument("--stack-mem-limit-mb", type=int, default=2048)
    ap.add_argument("--ram-window", type=int, default=30)
    ap.add_argument("--ram-interval", type=int, default=5)
    ap.add_argument("--startup-grace", type=int, default=120)
    ap.add_argument(
        "--max-startup-restarts",
        type=int,
        default=int(os.getenv("VERIFY_MAX_STARTUP_RESTARTS", str(DEFAULT_MAX_STARTUP_RESTARTS))),
    )
    ap.add_argument(
        "--restart-stable-window",
        type=int,
        default=int(os.getenv("VERIFY_RESTART_STABLE_WINDOW", str(DEFAULT_RESTART_STABLE_WINDOW_S))),
    )
    ap.add_argument("--pull-retries", type=int, default=int(os.getenv("VERIFY_PULL_RETRIES", "3")))
    ap.add_argument("--pull-retry-delay", type=float, default=float(os.getenv("VERIFY_PULL_RETRY_DELAY", "5")))
    ap.add_argument("--allow-host-sock", action="store_true")
    args = ap.parse_args()
    grace = int(os.getenv("VERIFY_STARTUP_TIMEOUT", args.startup_grace))

    try:
        spec = load_verify_spec(args.verify_spec)
    except Exception as exc:
        spec = {}
        spec_load_err = str(exc)
    else:
        spec_load_err = ""

    oneshot_services = set(spec.get("oneshot_services") or [])
    http_probes_spec = spec.get("http_probes") or []
    require_http = bool(spec.get("require_http", True))
    require_all_ports = bool(spec.get("require_all_ports", False))

    started = time.time()
    report = {
        "project": args.project,
        "compose_file": os.path.abspath(args.compose),
        "verdict": "failed_config",
        "config_valid": False, "config_error": "",
        "images_pulled": False, "pull_error": "", "pull_downloaded": False,
        "pull_attempts": 0, "pull_transient": False,
        "requires_build": False,
        "containers": [], "all_running": False,
        "restart_detected": False,
        "startup_restarts": 0, "startup_restarts_by_container": {},
        "ports": [], "http_checks": [],
        "route_checks": [], "job_checks": [],
        "total_ram_mb": None, "largest_container_mb": None,
        "per_container_ram_mb": {}, "container_breakdown": [],
        "stack_mem_limit_mb": args.stack_mem_limit_mb,
        "ram_sample_window_s": args.ram_window,
        "ram_sample_interval_s": args.ram_interval,
        "ram_samples": 0, "ram_idle": True,
        "startup_grace_s": grace,
        "missing_env_vars": [], "healthcheck_errors": [], "logs_tail": "", "elapsed_s": 0,
    }

    if spec_load_err:
        report["config_error"] = f"invalid verify-spec: {spec_load_err}"
        emit(report, args.report, started)
        return 2

    cc = compose_cmd()
    if cc is None:
        report["config_error"] = "docker compose not available"
        report["verdict"] = "no_docker"
        emit(report, args.report, started)
        return 2

    if not os.path.isfile(args.compose):
        report["config_error"] = "compose file not found"
        emit(report, args.report, started)
        return 2

    workdir = tempfile.mkdtemp(prefix="selfhost-verify-")
    shutil.copyfile(args.compose, os.path.join(workdir, "docker-compose.yml"))

    with open(args.compose, encoding="utf-8") as fh:
        _ctext = fh.read()
    _vars = set(re.findall(r"\$\{([A-Za-z_][A-Za-z0-9_]*)(?::?-[^}]*)?\}", _ctext))
    _vars |= set(re.findall(r"\$([A-Za-z_][A-Za-z0-9_]*)", _ctext))
    _supplied, _envlines = [], []

    for _v in sorted(_vars):
        if _v in os.environ:
            continue
        if re.search(r"\$\{" + re.escape(_v) + r":?-[^}]*\}", _ctext):
            continue
        _envlines.append(f"{_v}={synth_env_value(_v)}")
        _supplied.append(_v)
    if _envlines:
        with open(os.path.join(workdir, ".env"), "w", encoding="utf-8") as fh:
            fh.write("\n".join(_envlines) + "\n")
    report["supplied_env_vars"] = _supplied

    compose_files = ["-f", "docker-compose.yml"]

    def c(args_list, timeout=300):
        return sh(cc + compose_files + args_list, cwd=workdir, timeout=timeout)

    try:
        rc, out, err = c(["config", "--format", "json"], timeout=60)
        report["config_valid"] = rc == 0
        if rc != 0:
            report["config_error"] = (err or out)[:2000]
            report["missing_env_vars"] = sorted(set(
                re.findall(r"required variable (\w+) is missing", err or "")
            ))
            emit(report, args.report, started)
            return 1

        try:
            cfg_obj = json.loads(out)
        except json.JSONDecodeError:
            cfg_obj = {}
        services = cfg_obj.get("services") or {}
        auto_oneshot = detect_oneshot_services(cfg_obj)
        if auto_oneshot:
            oneshot_services |= auto_oneshot
            report["auto_oneshot_services"] = sorted(auto_oneshot)

        bad_mounts = check_unsafe_mounts(cfg_obj, workdir, args.allow_host_sock)
        if bad_mounts:
            report["verdict"] = "unsafe_mount"
            report["config_error"] = (
                "refused unsafe host bind mount: " + ", ".join(bad_mounts)
            )
            emit(report, args.report, started)
            return 1

        has_build = any(bool(svc.get("build")) for svc in services.values())
        if has_build or re.search(r"^\s+build:\s*(?:$|\S)", _ctext, flags=re.M):
            report["requires_build"] = True
            report["verdict"] = "requires_build"
            report["config_error"] = (
                "stack builds images from source; this sandbox only runs "
                "prebuilt registry images"
            )
            emit(report, args.report, started)
            return 1

        if args.stack_mem_limit_mb > 0 and services:
            per_svc_mb = min(
                args.stack_mem_limit_mb,
                max(512, int(args.stack_mem_limit_mb * 0.6))
                if len(services) > 2
                else max(256, args.stack_mem_limit_mb // len(services)),
            )
            override = {"services": {}}
            for name, svc_def in services.items():
                if not svc_def.get("mem_limit") and not (
                    ((svc_def.get("deploy") or {}).get("resources") or {})
                    .get("limits", {})
                    .get("memory")
                ):
                    override["services"][name] = {
                        "mem_limit": f"{per_svc_mb}m",
                        "memswap_limit": f"{per_svc_mb + 256}m",
                    }
            if override["services"]:
                override_path = os.path.join(workdir, "compose.override.yml")
                with open(override_path, "w", encoding="utf-8") as fh:
                    json.dump(override, fh, indent=2)
                compose_files.extend(["-f", "compose.override.yml"])
                rc_ov, out_ov, err_ov = c(["config", "-q"], timeout=30)
                if rc_ov != 0:
                    report["config_error"] = (err_ov or out_ov)[:2000]
                    emit(report, args.report, started)
                    return 1

        pull_res = pull_with_retry(
            c,
            timeout=args.timeout * 2,
            max_attempts=args.pull_retries,
            base_delay=args.pull_retry_delay,
        )
        report["images_pulled"] = pull_res["ok"]
        report["pull_downloaded"] = pull_res["downloaded"]
        report["pull_attempts"] = pull_res["attempts"]
        report["pull_transient"] = pull_res["transient"]
        if not pull_res["ok"]:
            report["pull_error"] = pull_res["error"]
            report["verdict"] = "failed_pull"
            emit(report, args.report, started)
            return 1

        rc, out, err = c(["up", "-d"], timeout=args.timeout)
        if rc != 0:
            report["verdict"] = "failed_start"
            report["logs_tail"] = (err or out)[:3000]
            emit(report, args.report, started)
            return 1

        startup_res = wait_for_startup(
            c,
            oneshot_services=oneshot_services,
            timeout=args.timeout,
            startup_grace_s=grace,
            max_startup_restarts=args.max_startup_restarts,
            restart_stable_window_s=args.restart_stable_window,
        )
        report["containers"] = startup_res["containers"]
        report["all_running"] = startup_res["all_running"]
        report["restart_detected"] = startup_res["restart_detected"]
        report["startup_restarts"] = startup_res["startup_restarts"]
        report["startup_restarts_by_container"] = startup_res["startup_restarts_by_container"]
        jobs_ok = startup_res["jobs_ok"]
        startup_baseline_restarts = startup_res["baseline_restarts"]

        if oneshot_services:
            rc, out, _ = c(["ps", "-a", "--format", "json"], timeout=60)
            cur_states = parse_ps_json(out)
            inspected = inspect_exit_codes([s["name"] for s in cur_states if s["name"]])
            by_svc = {s["service"]: s for s in cur_states}
            job_checks = []
            for svc in sorted(oneshot_services):
                s = by_svc.get(svc)
                if not s:
                    job_checks.append({"service": svc, "status": "missing", "exit_code": None, "ok": False})
                else:
                    meta = inspected.get(s["name"], {})
                    st = meta.get("status") or s["state"]
                    ec = meta.get("exit_code") if meta.get("exit_code") is not None else s["exit_code"]
                    job_checks.append({
                        "service": svc,
                        "status": st,
                        "exit_code": ec,
                        "ok": st == "exited" and ec == 0,
                    })
            report["job_checks"] = job_checks
            jobs_ok = all(j["ok"] for j in job_checks)

        daemon_names = [
            s["name"] for s in report["containers"]
            if s["name"] and s.get("service") not in oneshot_services
        ]
        per_max = {}
        samples = 0
        if report["all_running"] and daemon_names:
            window_end = time.time() + args.ram_window
            while True:
                rc, out, _ = sh(["docker", "stats", "--no-stream", "--format",
                                 "{{.Name}}\t{{.MemUsage}}"] + daemon_names, timeout=30)
                if rc == 0:
                    cur = parse_stats(out)
                    for k, v in cur.items():
                        per_max[k] = max(per_max.get(k, 0.0), v)
                    samples += 1
                if time.time() >= window_end:
                    break
                time.sleep(args.ram_interval)
        report["per_container_ram_mb"] = {k: round(v, 1) for k, v in per_max.items()}
        report["ram_samples"] = samples
        if per_max:
            report["total_ram_mb"] = round(sum(per_max.values()), 1)
            report["largest_container_mb"] = round(max(per_max.values()), 1)
            report["container_breakdown"] = build_container_breakdown(daemon_names, per_max)

        rc, out, _ = c(["ps", "-a", "--format", "json"], timeout=60)
        final_states = parse_ps_json(out)
        if final_states:
            report["containers"] = [
                {k: s[k] for k in ("name", "service", "image", "state", "health")}
                for s in final_states
            ]
        final_daemons = [s for s in final_states if s["service"] not in oneshot_services]
        final_daemon_names = [s["name"] for s in final_daemons if s["name"]]
        final_restarts = inspect_restart_counts(final_daemon_names)
        if report["all_running"]:
            post_check = evaluate_final_daemons(
                final_states,
                oneshot_services,
                startup_baseline_restarts,
                final_restarts,
            )
            if not post_check["all_running"]:
                report["all_running"] = False
            if post_check["post_startup_restart"]:
                report["restart_detected"] = True
        elif any(v > 0 for v in final_restarts.values()):
            report["restart_detected"] = True

        ports = set()
        for it in final_daemons:
            for pub in it.get("publishers") or []:
                pp = pub.get("PublishedPort")
                if pp:
                    ports.add(int(pp))
            for p in re.findall(r"(?:0\.0\.0\.0:|127\.0\.0\.1:|:::|\[::\]:)(\d+)->", it.get("ports_str", "")):
                ports.add(int(p))
        report["ports"] = sorted(ports)

        if report["all_running"]:
            if http_probes_spec:
                for pr in http_probes_spec:
                    port = int(pr["port"])
                    path = str(pr.get("path") or "/")
                    if not path.startswith("/"):
                        path = "/" + path
                    host = pr.get("host") or None
                    label = pr.get("label") or host or f":{port}{path}"
                    res = probe_ready(f"http://127.0.0.1:{port}{path}", grace, host=host, label=label)
                    report["route_checks"].append(res)
                    report["http_checks"].append(res)
            elif require_http:
                for port in report["ports"][:6]:
                    report["http_checks"].append(
                        probe_ready(f"http://127.0.0.1:{port}/", grace))
            if (http_probes_spec or require_http) and final_daemon_names:
                after_http_restarts = inspect_restart_counts(final_daemon_names)
                if any(
                    after_http_restarts.get(name, 0) > startup_baseline_restarts.get(name, 0)
                    for name in final_daemon_names
                ):
                    report["all_running"] = False
                    report["restart_detected"] = True

        if oneshot_services and not jobs_ok:
            report["verdict"] = "failed_job"
        elif not report["all_running"]:
            report["verdict"] = "failed_start"
        elif http_probes_spec:
            if not report["route_checks"] or not all(h["ok"] for h in report["route_checks"]):
                report["verdict"] = "failed_routes"
            else:
                report["verdict"] = "verified"
        elif require_http:
            if not report["ports"]:
                report["verdict"] = "no_published_port"
            elif require_all_ports and not all(h["ok"] for h in report["http_checks"]):
                report["verdict"] = "failed_http"
            elif report["http_checks"] and not any(h["ok"] for h in report["http_checks"]):
                report["verdict"] = "failed_http"
            else:
                report["verdict"] = "verified"
        else:
            report["verdict"] = "verified"

        if not report["all_running"] and final_daemon_names:
            report["healthcheck_errors"] = inspect_health_errors(final_daemon_names)

        if report["verdict"] != "verified":
            rc, out, err = c(["logs", "--tail", "80"], timeout=90)
            report["logs_tail"] = (out + err)[:4000]

        if report["total_ram_mb"] and report["total_ram_mb"] > args.max_ram_mb:
            report["ram_warning"] = (
                f"measured {report['total_ram_mb']} MB exceeds sandbox budget "
                f"{args.max_ram_mb} MB"
            )

        emit(report, args.report, started)
        return 0 if report["verdict"] == "verified" else 1

    finally:
        c(["down", "-v", "--remove-orphans"], timeout=180)
        shutil.rmtree(workdir, ignore_errors=True)


def emit(report, path, started):
    report["elapsed_s"] = round(time.time() - started, 1)
    text = json.dumps(report, indent=2, ensure_ascii=False)
    if path:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
    print(text)


if __name__ == "__main__":
    sys.exit(main())
