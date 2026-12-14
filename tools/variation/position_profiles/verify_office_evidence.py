"""Audit the published office votes, action tapes, native events, handoffs and video frames."""
import argparse
from contextlib import ExitStack
import gzip
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

import imageio_ffmpeg
import numpy as np

from .review import evidence_directory


SCREEN = evidence_directory("office") / "screen"


def digest(data):
    return sha256(data).hexdigest()


def require(test, where):
    if not test:
        raise ValueError(f"Inconsistent evidence in {where}")


def short(section, ledger, archive_root):
    manifest = SCREEN / ledger["manifest"]
    spec = json.loads(manifest.read_bytes())
    require(digest(manifest.read_bytes()) == ledger["manifest_sha256"], manifest)
    tape = manifest.parent / spec["commands"]
    require(digest(tape.read_bytes()) == spec["commands_sha256"], tape)
    require(spec["cases"].keys() == ledger["rows"].keys(), section)
    votes = {}
    with ExitStack() as stack:
        tapes = stack.enter_context(np.load(tape, allow_pickle=False))
        archives = {name: stack.enter_context(ZipFile(archive_root / name))
                    for name in {r["archive"] for r in ledger["rows"].values()}}
        for key, row in spec["cases"].items():
            record = ledger["rows"][key]
            archive = archives[record["archive"]]
            raw, trace = archive.read(key+".json"), archive.read(key+".npz")
            receipt = json.loads(raw)
            require(digest(raw) == record["receipt_sha256"] and
                    digest(trace) == record["trace_sha256"] == receipt["trace_sha256"], key)
            expected = row["point"]
            require(receipt["id"] == key and receipt["reset"]["request"] == receipt["request"] == expected
                    and receipt["profile"] == "rectangular" and receipt["seed"] == row["seed"]
                    and receipt["config"]["sim_backend"] == "physx_cpu" and receipt["explicit_resets"] == 1
                    and receipt["action_sha256"] == row["action_sha256"] == digest(tapes[key].tobytes())
                    and receipt["manifest_sha256"] == ledger["manifest_sha256"], key)
            events = receipt["events"]
            first = next((i for i, event in enumerate(events) if event["success"]), None)
            steps = len(events)-1
            votes[key] = "P" if first is not None else "F"
            require(first != 0 and first == receipt["first_native"] == record["first_native"]
                    and steps == receipt["steps"] == record["terminal_steps"]
                    and votes[key] == receipt["vote"] == record["vote"]
                    and (first == steps or (first is None and steps == row["max_steps"])), key)
            with np.load(BytesIO(trace), allow_pickle=False) as state:
                require(len(state["robot_qpos"]) == len(state["robot_qvel"]) == steps+1, key)
    passed = 0
    require(ledger["groups"].keys() == spec["groups"].keys(), section)
    for key, group in spec["groups"].items():
        ids = group["cases"]
        n, p = len(ids), sum(votes[k] == "P" for k in ids)
        t = (2*n+2)//3
        require(len(set(ids)) == n == group["N"] and t == group["T"] and
                ledger["groups"][key] == dict(P=p,F=n-p,U=0,N=n,T=t), key)
        passed += p >= t
    print(f"{section}: {sum(v=='P' for v in votes.values())}/{len(votes)} native successes, "
          f"{passed}/{len(spec['groups'])} groups at threshold")
    return passed == len(spec["groups"])


def long_episodes():
    folder = SCREEN / "long"
    cases = json.loads((folder / "manifest.json").read_bytes())["cases"]
    require(len({json.dumps(c["point"], sort_keys=True) for c in cases.values()}) == 4, "hard layouts")
    count = 0
    for key, case in cases.items():
        compiled = folder / case["actions_and_states"]
        video = folder / case["video"]
        event_file = folder / case["events"]
        require(digest(compiled.read_bytes()) == case["trace_sha256"] and
                digest(video.read_bytes()) == case["video_sha256"] and
                digest(event_file.read_bytes()) == case["events_sha256"], key)
        log = json.loads(gzip.decompress(event_file.read_bytes()))
        film = json.loads((folder / case["film_receipt"]).read_bytes())
        replay = json.loads((folder / (key+"-replay.json")).read_bytes())
        steps = len(log["events"])-1
        first = next((i for i, e in enumerate(log["events"]) if e["success"]), None)
        require(film["explicit_resets"] == replay["explicit_resets"] == 1 and replay["passed"] and
                replay["max_joint_error_rad"] < 2e-5 and replay["request"] == film["request"] == case["point"] and
                first == steps == film["first_native_success"] == replay["first_native_success"] == case["steps"] and
                log["events"][-1]["stage"] == 7 and film["qpos_max_error_vs_source_rad"] < 2e-5 and
                film["source_sha256"] == case["trace_sha256"] and film["video_sha256"] == case["video_sha256"], key)
        transitions = [(i, e["stage"]) for i,e in enumerate(log["events"]) if i and (i == 1 or e["stage"] != log["events"][i-1]["stage"])]
        require([stage for _, stage in transitions] == list(range(8)) and
                list(map(list, transitions)) == case["stage_transitions"] == replay["stage_transitions"], key)
        with np.load(compiled, allow_pickle=False) as z:
            require(digest(z["actions"].tobytes()) == case["action_sha256"] and
                    len(z["actions"]) == steps and len(z["qpos"]) == len(z["qvel"]) == steps+1, key)
            for h in log["handoffs"]:
                i, j = h["start_frame"], h["end_frame"]
                require(0 <= i < j <= steps and i+1 == h["first_control_step"] and
                        np.array_equal(h["first_sent"], z["actions"][i]) and
                        np.array_equal(h["last_sent"], z["actions"][j-1]) and
                        np.array_equal(h["start_qpos"], z["qpos"][i]) and
                        np.array_equal(h["end_qpos"], z["qpos"][j]), key)
        frames, _ = imageio_ffmpeg.count_frames_and_secs(str(video))
        require(frames == film["frames"] == 1+(steps+1)//2, video)
        print(f"{key}: native success on step {first}, {frames} decoded frames")
        count += 1
    print(f"Continuous two-arm episodes {count}/{len(cases)}")
    return count == 4


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive-dir", type=Path, help="Root containing receipts/ and history/")
    args = parser.parse_args()
    inventory = json.loads((SCREEN / "raw-archives.json").read_bytes())
    roots = [args.archive_dir] if args.archive_dir else [SCREEN, Path(inventory["storage_root"])]
    archive_root = next((p for p in roots if all((p / name).is_file() for name in inventory["files"])), None)
    if archive_root is None:
        parser.error("Supply --archive-dir with the five archives listed in " + str(SCREEN / "raw-archives.json"))
    for name, entry in inventory["files"].items():
        archive = archive_root / name
        require(archive.stat().st_size == entry["bytes"] and digest(archive.read_bytes()) == entry["sha256"], name)
    print(f"Checked {len(inventory['files'])}/{len(inventory['files'])} external archive hashes")
    ledger = json.loads((SCREEN / "votes.json").read_bytes())
    checks = [short(section, ledger[section], archive_root) for section in ("regular", "near")]
    checks.append(long_episodes())
    return int(not all(checks))


if __name__ == "__main__":
    raise SystemExit(main())
