"""Present a running Slurm meeting, or submit once with the lab's GPU monitor."""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser

import host

PORT = 18772
URL = f"http://127.0.0.1:{PORT}"
API = urllib.request.build_opener(urllib.request.ProxyHandler({}))
IDENTITY = "cabinet-pairpc-overview-v1"


def get(path,body=None,timeout=8):
    raw=json.dumps(body).encode() if body is not None else None
    req=urllib.request.Request(URL+path,data=raw,headers={"Content-Type":"application/json"} if raw else {})
    try:
        with API.open(req,timeout=timeout) as res:
            data=res.read((1<<20)+1)
            assert len(data)<=1<<20
            return data if path=="/" else json.loads(data)
    except urllib.error.HTTPError as exc:
        raise RuntimeError(exc.read(2000).decode(errors="replace")) from exc


def choose_gpu():
    monitor = Path(os.environ["DEMO_MONITOR"])
    node = os.environ["DEMO_NODE"]
    if not monitor.is_file() or not re.fullmatch(r"[A-Za-z0-9_.-]+", node):
        raise ValueError("Check DEMO_MONITOR and DEMO_NODE")
    p = subprocess.run([sys.executable, "-B", str(monitor), "query", "--node", node],
                       capture_output=True, timeout=22, check=True)
    scene = json.loads(p.stdout)
    if not (scene["ok"] and scene["telemetry_validated"] and 0 <= scene["age_seconds"] < 60):
        raise RuntimeError("No recent, validated GPU telemetry")
    available = [g for g in scene["gpus"] if g["memory_free_mib"] >= 32768
                 and g["shard_free"] == g["shard_total"] and g["utilization_percent"] <= 10
                 and g["node"] == node]
    if not available:
        raise RuntimeError("No idle whole GPU with 32 GiB free")
    return node, max(int(g["physical_gpu_index"]) for g in available)


def submit():
    remote = os.environ["DEMO_REMOTE"]
    if not re.fullmatch(r"/[A-Za-z0-9._/-]+", remote) or ".." in remote.split("/"):
        raise ValueError("DEMO_REMOTE must be an absolute Linux directory without spaces")
    node, gpu = choose_gpu()
    label = ".runtime/meeting_" + str(time.time_ns())
    # This GRES syntax is specific to the lab cluster. No automatic retries.
    args = (f"--parsable --nodelist={node} --gres=gpu:{gpu} --partition=a100 --time=00:33:00 "
            "--cpus-per-task=2 --mem=32G --no-requeue --export=NONE --output=/dev/null "
            f"--error=/dev/null --chdir={remote} --job-name=pairpc_overview")
    command = (f"cd {remote} && test -s .runtime/probe_ok.json && test -f job.sh && umask 077 && "
               f"mkdir {label} && /opt/slurm/bin/sbatch {args} "
               '--deadline="$(date -d \'+2095 seconds\' +%Y-%m-%dT%H:%M:%S)" '
               f"{remote}/job.sh > {label}/jobid && cat {label}/jobid")
    print(f"Submission record: {remote}/{label}/jobid", flush=True)
    output = host.remote(command, 24).decode().strip().split(";")[0]
    if not output.isdigit():
        raise RuntimeError("Job ID unknown. Inspect the submission record before retrying.")
    print(f"Job {output} (physical GPU {gpu})", flush=True)
    return output


def status(job):
    # Slurm retains recently finished jobs in scontrol even after they leave squeue.
    out=host.remote(f"/opt/slurm/bin/scontrol show job -o {job}",14).decode()
    return dict(field.split("=",1) for field in out.split() if "=" in field)


@contextmanager
def tunnel():
    cmd=host.SSH+["-o","ExitOnForwardFailure=yes","-N","-L",f"127.0.0.1:{PORT}:127.0.0.1:{PORT}",host.HOST]
    p=subprocess.Popen(cmd,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    try:yield p
    finally:
        if p.poll() is None:
            p.terminate()
            try:p.wait(timeout=5)
            except subprocess.TimeoutExpired:p.kill();p.wait(timeout=5)


def readiness(job,tun,existing):
    start=time.monotonic()
    next_check=0
    running_at=None
    while True:
        if tun.poll() is not None:raise RuntimeError("SSH 隧道已退出")
        try:h=get("/api/health",timeout=1.5)
        except (OSError,ValueError):h=None
        if h:
            if h!={"id":IDENTITY,"job":job}:raise RuntimeError("收到其他会话的响应")
            return
        now=time.monotonic()
        if existing:
            if now-start >= 120:
                raise RuntimeError("No matching meeting on this host within 120 seconds")
            time.sleep(2)
            continue
        if now>=next_check:
            state=status(job)["JobState"]
            if state=="RUNNING":
                if running_at is None:running_at=now
            elif state not in {"PENDING","CONFIGURING"}:
                raise RuntimeError("启动期间 Slurm 状态 "+state)
            elif now-start>=116:
                host.remote(f"/opt/slurm/bin/scancel --state=PENDING {job}")
                raise RuntimeError("达到排队上限")
            next_check=now+6
        if running_at is not None and now-running_at>100:raise RuntimeError("服务未就绪")
        time.sleep(1.25 if now-start<8 else 3)


def run(existing=None):
    host.check_alias()
    with socket.socket() as check:
        check.bind(("127.0.0.1", PORT))
    job = existing or submit()
    closed = False
    try:
        with tunnel() as tun:
            readiness(job, tun, existing)
            print(URL + "  |  Ctrl+C to disconnect. Use the page button to end the meeting.", flush=True)
            webbrowser.open(URL)
            try:
                while tun.poll() is None:
                    time.sleep(6)
                    try:
                        if get("/api/health", timeout=3).get("job") != job:
                            break
                    except OSError:
                        break
            finally:
                if not existing:
                    try:
                        if get("/api/health", timeout=3).get("job") == job:
                            closed = bool(get("/api/close", {}, timeout=4)["closed"])
                    except (OSError, RuntimeError):
                        pass
    finally:
        if not existing and not closed and status(job)["JobState"] in {"PENDING","RUNNING","CONFIGURING"}:
            host.remote(f"/opt/slurm/bin/scancel {job}")


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=["meeting","connect"])
    parser.add_argument("--job",help="Slurm meeting job ID")
    args=parser.parse_args()
    if args.mode=="connect" and not re.fullmatch(r"[0-9]+", args.job or ""):
        parser.error("connect requires --job ID")
    if args.mode!="connect" and args.job:
        parser.error("--job is for connect only")
    run(args.job)
