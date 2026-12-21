"""Windows SDK launcher adapter for the rectangular position checks."""
import argparse
from pathlib import Path
import runpy
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--physx-gpu-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("check", choices=("pairs", "long-pairs", "original", "rectangular", "points"))
    parser.add_argument("family")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    if args.check in ("pairs", "long-pairs"):
        module = "verify"
        flags = [args.family, "--paired", "--output", str(args.output / "pairs.json"),
                 "--frames", str(args.output / "frames")]
        if args.check == "long-pairs":
            flags.append("--long-only")
    elif args.check == "points":
        module = "review_points"
        flags = [args.family, "--backend", "physx_cuda", "--output", str(args.output / "points.json")]
    else:
        if args.family != "office":
            parser.error("The marker regression applies to Office only")
        module = "verify_office_r2"
        flags = [args.check, str(args.output)]
    sys.argv = [module, *flags]
    runpy.run_module("tools.variation.position_profiles." + module, run_name="__main__")


if __name__ == "__main__":
    main()
