import argparse
import json
import sys
from pathlib import Path

from .core import CATALOG, manifest, update, url
from .discovery import evidence, publications, remote
from .profiles import diff, load, lock, names, resolve, revision
from .runner import batch, git


def source(key):
    return (key, CATALOG[key]) if key in CATALOG else load(key)


def main(argv=None, stop=None):
    p = argparse.ArgumentParser(prog="nxpnfc")
    p.add_argument(
        "command",
        choices=[
            "list",
            "gui",
            "refs",
            "download",
            "status",
            "sync",
            "verify",
            "export",
            "lock",
            "diff",
            "discover",
        ],
    )
    p.add_argument("files", nargs="*")
    group = p.add_mutually_exclusive_group()
    group.add_argument("--release", choices=CATALOG)
    group.add_argument("--input")
    p.add_argument("--repos")
    p.add_argument("--github-releases", action="store_true")
    p.add_argument("--ref")
    p.add_argument("--set", action="append", default=[])
    p.add_argument("--format", choices=["sha", "tag", "branch"], default="sha")
    p.add_argument("--target-dir", type=Path, default=Path("NXPNFCMW_Repos"))
    for key in ("latest", "json"):
        p.add_argument("--" + key, action="store_true")
    for key, val in [("jobs", 4), ("retries", 1), ("timeout", 600), ("depth", 0)]:
        p.add_argument("--" + key, type=int, default=val)
    a = p.parse_args(argv)
    cmd = a.command
    if not (
        1 <= a.jobs <= 32
        and 0 <= a.retries <= 10
        and 1 <= a.timeout <= 86400
        and 0 <= a.depth < 2**31
    ):
        p.error("Invalid transfer options")
    if len(a.files) != (2 if cmd == "diff" else 0):
        p.error("diff requires two inputs")

    def output(data):
        print(json.dumps(data, indent=2))

    def run(items, worker):
        return batch(
            items,
            worker,
            a.jobs,
            a.retries,
            a.timeout,
            stop=stop,
            notify=lambda n, r: print(
                f"{n} {r.get('error', 'OK')}", file=sys.stderr, flush=True
            ),
        )

    try:
        if a.latest and a.format == "tag":
            p.error("Latest cannot export tags")
        if cmd == "gui":
            from .gui import run as gui

            return gui()
        if cmd == "diff":
            changes = diff(*(source(k)[1] for k in a.files))
            if a.json:
                output(changes)
            else:
                print("|Repository|Before|After|\n|---|---|---|")
                for n, row in changes.items():
                    print(
                        "|",
                        n,
                        "|",
                        *(
                            str((item or {}).get("ref", "-"))
                            + " "
                            + str((item or {}).get("sha", ""))
                            + " |"
                            for item in row.values()
                        ),
                    )
            return 0
        if cmd == "discover":
            rows = run(
                sorted_dict(names),
                remote,
            )
            dates = None
            if a.github_releases:
                try:
                    dates = publications(a.timeout)
                except (OSError, ValueError, KeyError, TypeError) as exc:
                    rows["GitHub Releases"] = {"error": str(exc)}
            candidates = evidence(rows)
            output(
                dict(
                    status="Unverified",
                    releases=list(dates) if dates is not None else None,
                    published_at=dates,
                    candidates=candidates,
                    failed=[n for n in rows if "error" in rows[n]],
                )
            )
            return int(any("error" in x for x in rows.values()))
        if cmd == "list" and not (a.input or a.release):
            output(
                {
                    k: dict(
                        count=len(v),
                        status="Experimental" if k[:2] in ("14", "15", "16") else "Pinned",
                    )
                    for k, v in CATALOG.items()
                }
            )
            return 0
        if not (a.input or a.release):
            p.error("Specify --release or --input")
        version, profile = source(a.input or a.release)
        selected = [n.strip() for n in a.repos.split(",")] if a.repos is not None else profile
        if set(selected) - profile.keys():
            p.error("Unknown repository")
        items = {n: profile[n].copy() for n in selected}
        if a.latest and (a.ref or a.set or any("latest" not in i for i in items.values())):
            p.error("Invalid Latest profile")
        if a.input and (a.ref or a.set):
            p.error("Cannot override imported profile")
        overrides = {}
        for pair in a.set:
            n, r = pair.split("=", 1)
            if n not in items or n in overrides:
                p.error("Invalid override")
            overrides[n] = revision(r)
        for n, i in items.items():
            r = overrides.get(
                n, a.ref if n not in ("NXPAndroidDTA", "nfc-NXPNFCC_FW") else None
            )
            if r is not None:
                i.update(ref=revision(r), sha=None)
            if a.latest:
                i.update(ref=i["latest"], sha=None)

        def work(n, i):
            if cmd == "refs":
                return git(".", "ls-remote", "--heads", "--tags", url(n))
            if cmd == "list":
                return i
            if cmd == "export" and (a.latest or a.format != "sha"):
                return i
            if not i["sha"] and not (a.latest and cmd != "lock"):
                i["sha"] = resolve(n, i["ref"])
            if cmd in ("lock", "export"):
                return i
            return update(a.target_dir, n, i, cmd, a.latest, a.depth)

        existing = {n for n in items if (a.target_dir / n).exists()}
        results = run(items, work)
        if cmd in ("download", "sync", "verify", "status"):
            for n, row in results.items():
                if cmd == "download" and n in existing and "result" in row:
                    row["skipped"] = True
                if "error" in row and not (a.target_dir / n).exists():
                    row["missing"] = True
        failed = sum("error" in r for r in results.values())
        if cmd in ("lock", "export"):
            if failed:
                return 1
            if cmd == "lock":
                output(lock(version, items))
            else:
                if a.format != "sha" or a.latest:
                    prefix = "refs/tags/" if a.format == "tag" else "refs/heads/"
                    for i in items.values():
                        if not i["ref"].startswith(prefix):
                            p.error("Mixed refs: export SHA or select matching repositories")
                        i["sha"] = i["ref"]
                print(manifest(items), end="")
        elif a.json:
            output(dict(projects=results, failed=failed, total=len(items)))
        else:
            for n in items:
                print(n, results[n].get("result", results[n].get("error")))
            print(len(items) - failed, "succeeded,", failed, "failed", file=sys.stderr)
        return int(bool(failed))
    except (ValueError, OSError) as e:
        p.error(str(e))
    except KeyboardInterrupt:
        return 130


def sorted_dict(keys):
    return dict.fromkeys(sorted(keys))


if __name__ == "__main__":
    sys.exit(main())
