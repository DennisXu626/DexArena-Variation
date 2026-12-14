"""Run the meeting under the allocated Linux Python environment and a bounded guard."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import socket
import sys
import time

import guard_core as guard
from peer_prepare import CODE, R, S, ASSETS, prepare as prepare_peers

OBJECTS = ASSETS / "cabinet_pour"
PORT = 18772


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare():
    if not Path("/usr/bin/bwrap").is_file():
        raise FileNotFoundError("/usr/bin/bwrap")
    R.mkdir(exist_ok=True)
    if shutil.disk_usage(R).free <= 20 << 30:
        raise OSError("Need more than 20 GiB free")
    rows = json.loads((CODE / "models.json").read_bytes())
    if len(rows) != 627 or not OBJECTS.is_dir():
        raise ValueError(f"Check the model list and directory {OBJECTS}")
    for directory in ("models", "tmp", "cache", "home"):
        (R / directory).mkdir(exist_ok=True)
    for name, size, sha in rows:
        src, dst = OBJECTS / name, R / "models" / name
        if not dst.resolve().is_relative_to(R / "models") or src.stat().st_size != size:
            raise ValueError(f"Check asset: {src}")
        if not dst.exists():
            dst.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(src, dst)
        if digest(dst) != sha:
            raise ValueError(f"Check SHA256: {dst}")
    prepare_peers()
    # Keep the selected environment, not an installer's private search path.
    settings = {"python": sys.executable, "assets": os.environ.get("MS_ASSET_DIR")}
    (R / "environment.json").write_text(json.dumps(settings))
    print("627 private cabinet model files verified", flush=True)


def command(probe):
    settings = json.loads((R / "environment.json").read_bytes())
    python = Path(settings["python"])
    tmp, cache, home = (str(R/x) for x in ("tmp", "cache", "home"))
    env = dict(HOME=home, TMPDIR=tmp,TEMP=tmp,TMP=tmp,XDG_CACHE_HOME=cache,
               XDG_CONFIG_HOME=home+"/.config", XDG_RUNTIME_DIR=tmp, OMP_NUM_THREADS="1",
               OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1",
               PYTHONNOUSERSITE="1",PYTHONPATH=os.pathsep.join(map(str, [CODE, S])),
               LD_LIBRARY_PATH=str(python.parent.parent/"lib"),
               CUDA_CACHE_PATH=cache+"/cuda",
               CUDA_CACHE_MAXSIZE="33554432",__GL_SHADER_DISK_CACHE_PATH=cache,
               __GL_SHADER_DISK_CACHE_SIZE="33554432",MPLCONFIGDIR=cache+"/matplotlib",TORCH_HOME=cache+"/torch")
    if settings["assets"]:
        env["MS_ASSET_DIR"] = settings["assets"]
    if probe:
        env["CUDA_VISIBLE_DEVICES"]=""
    else:
        if not all(os.environ.get(name, "").isdigit() for name in ("SLURM_JOB_ID", "SLURM_JOB_GPUS")):
            raise RuntimeError("One Slurm GPU allocation is required")
        if not os.environ.get("CUDA_VISIBLE_DEVICES"):
            env["CUDA_VISIBLE_DEVICES"]=os.environ["SLURM_JOB_GPUS"]
    cmd=["/usr/bin/bwrap","--die-with-parent","--ro-bind","/","/","--dev-bind","/dev","/dev",
         "--tmpfs","/dev/shm","--proc","/proc","--unsetenv","DISPLAY","--bind",tmp,"/tmp"]
    for d in (tmp,cache,home):
        cmd.extend(["--bind",d,d])
    cmd.extend(["--bind",str(R/"models"),str(OBJECTS),"--chdir",str(CODE)])
    for k,v in env.items():cmd.extend(["--setenv",k,v])
    cmd.extend([str(python),"-B"])
    if probe:
        cmd.append(str(CODE/"probe.py"))
    else:
        cmd.extend([str(CODE/"overview_server.py"),"--port",str(PORT)])
    return cmd


def supervise(probe):
    if not probe and not (R / "probe_ok.json").is_file():
        raise RuntimeError("Run remote_run.py prepare and probe first")
    argv = command(probe)
    label="probe_"+str(time.time_ns()) if probe else "session_"+os.environ["SLURM_JOB_ID"]
    run=R/label
    (run/"source").mkdir(parents=True)
    static={"peers"}
    def size(p):
        if p.is_file():return p.stat().st_size
        return sum((Path(dirpath)/n).stat().st_size for dirpath,_,files in os.walk(p) for n in files)
    frozen=sum(size(R/d) for d in static)
    stats={"peak_bytes":0,"samples":0,"minimum_free_bytes":shutil.disk_usage(R).free}
    def capacity():
        total=frozen+sum(size(p) for p in R.iterdir() if p.name not in static)
        free=shutil.disk_usage(R).free
        stats.update(samples=stats["samples"]+1,peak_bytes=max(total,stats["peak_bytes"]),
                     minimum_free_bytes=min(free,stats["minimum_free_bytes"]))
        if total>=768<<20 or free<20<<30:return "storage_limit"
    if capacity():
        raise OSError("Runtime storage limit")
    if probe:
        with socket.socket() as test:test.bind(("127.0.0.1",PORT))
    app_limit = 1920
    receipt=guard.run_owned(argv,run,capacity,max_seconds=60 if probe else app_limit,log_limit=8<<20)
    capacity()
    (run/"capacity.json").write_text(json.dumps(stats))
    if probe:
        print((run/"logs/application.log").read_text()[-3200:])
        print(receipt)
        if not receipt["returncode"] and not receipt["stop_reason"]:
            (R/"probe_ok.json").write_text(json.dumps({"run":label,"guard":digest(CODE/"guard_core.py"),"time":time.time()}))
    return int(bool(receipt["returncode"] or receipt["stop_reason"] or not (receipt["cleanup"] or {}).get("complete")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("prepare", "probe", "meeting"))
    mode = parser.parse_args().mode
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (64 << 20, 64 << 20))
    if mode in {"prepare", "probe"}:
        (R / "probe_ok.json").unlink(missing_ok=True)
    if mode == "prepare":
        prepare()
    else:
        sys.exit(supervise(mode == "probe"))
