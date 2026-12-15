import argparse
import subprocess
import sys
from pathlib import Path

from .core import CATALOG, git, manifest, update, url


def main(argv=None):
    parser = argparse.ArgumentParser(prog="nxpnfc")
    parser.add_argument("command", choices="list gui refs download status sync verify export".split())
    parser.add_argument("--release", choices=CATALOG)
    parser.add_argument("--latest", action="store_true")
    parser.add_argument("--repos", help="Comma-separated names")
    parser.add_argument("--target-dir", type=Path, default=Path("NXPNFCMW_Repos"))
    args = parser.parse_args(argv)
    if args.command == "gui":
        from .gui import run
        return run()
    if args.command == "list" and not args.release:
        for key, profile in CATALOG.items():
            print(key, len(profile))
        return 0
    if not args.release:
        parser.error("--release required")
    profile = CATALOG[args.release]
    names = [n.strip() for n in args.repos.split(",")] if args.repos is not None else profile
    if set(names) - profile.keys():
        parser.error("Unknown repository")
    projects = {n: profile[n] for n in names}
    if args.latest and not all("latest" in p for p in projects.values()):
        parser.error("No latest profile for this release")
    if args.command == "export":
        print(manifest(projects, args.latest), end="")
        return 0
    failed = False
    for name, item in projects.items():
        try:
            if args.command == "refs":
                result = git(".", "ls-remote", "--heads", "--tags", url(name))
            elif args.command == "list":
                result = item["latest"] if args.latest else item["ref"] + " " + item["sha"]
            else:
                result = update(args.target_dir, name, item, args.command, args.latest)
            print(name, result, flush=True)
        except (OSError, ValueError, subprocess.CalledProcessError) as error:
            failed = True
            print(name, error, file=sys.stderr)
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
