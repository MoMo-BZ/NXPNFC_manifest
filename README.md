# NXP NFC Middleware Downloader

[中文使用说明](README_CN.md) · [V2 notes](docs/V2.md)

Download public NXP NFC middleware with Android Repo or Python 3.9+ and Git.
This community tool does not include AOSP, private components or customer hotfixes.

| Profile | Projects | Repo manifest |
|---|---:|---|
| 12.0D.00 | 12 | 12.0D.xml |
| 13.09.00 | 16 | default.xml (unchanged) |
| 17.07.00 | 13 | manifests/17.07.00.xml |

## Quick start

![NXP NFC Middleware Downloader on macOS with all 13 Android 17 repositories selected for release 17.07.00](docs/images/gui.png)

Run `python3 -m nxpnfc gui`, keep Android 17 selected and Follow branches unchecked,
choose a separate folder and click Download. The GUI defaults to depth 1.
Advanced offers ref overrides or branch sync, shallow cloning, verification, folder access, commit IDs and logs. Use the CLI for job counts, status, XML, locks and diff.
Retry Failed retries selected failures. Download fills gaps and skips verified repositories.

Refresh bypasses the six-hour cache in `~/.nxpnfc-refs.json`. Startup checks
docs, Reference, firmware and DTA in the background. Candidate tags are advisory.
Publication dates come from GitHub Releases when available. Follow branches tracks
moving refs including firmware master. Use a separate folder for this mode.

## Android Repo

```sh
repo init -u https://github.com/MoMo-BZ/NXPNFC_manifest.git -m manifests/17.07.00.xml
repo sync -j4
```

Omit `-m manifests/17.07.00.xml` to keep the original Android 13 default.

## Python

From this checkout, run the following commands. Optional installation with
`python3 -m pip install .` in a virtual environment provides the `nxpnfc` command.

```sh
python3 -m nxpnfc list
python3 -m nxpnfc list --release 17.07.00
python3 -m nxpnfc download --release 17.07.00 --target-dir ./a17
python3 -m nxpnfc verify --release 17.07.00 --target-dir ./a17
python3 -m nxpnfc gui
```

The CLI uses Git directly. The optional GUI requires Tkinter.
Profiles pin commits in [catalog.json](nxpnfc/catalog.json). Android 17 uses
12 release tags plus a **DTA snapshot** of br_ar_new_dta_arch at 6eb33a2,
not an official matching DTA release tag.

Use separate directories for each version, Repo workspace and tracking mode.
Add `--repos NXPNFC_Reference,NXPAndroidDTA` to select projects.
Use `refs` to query remote heads and tags, `status` to inspect local commits,
and `export` to print XML. Supply `--release` for each operation.

```sh
python3 -m nxpnfc download --release 17.07.00 --latest --target-dir ./tracking
python3 -m nxpnfc sync --release 17.07.00 --latest --target-dir ./tracking
```

Only Android 17 has tracking branches. Sync only fast-forwards clean tracking
checkouts. Pinned sync verifies without switching commits. Re-run download
to fill missing repositories. Failures return nonzero and successful projects
are retained. The CLI defaults to full history. No dependency on GitHub API tokens.

## V2.x development build

Experimental profiles 14.0F.00, 15.0C.00 and 16.09.00 include DTA snapshots.
Use Python 3.9+ and a recent Git. Run from the checkout or install locally with pipx.

```sh
nxpnfc lock --release 17.07.00 > a17.lock.json
nxpnfc download --input a17.lock.json --jobs 4 --depth 1 --target-dir ./pinned
nxpnfc verify --input a17.lock.json --target-dir ./pinned --json
nxpnfc export --input a17.lock.json > pinned.xml
nxpnfc lock --input pinned.xml > restored.lock.json
nxpnfc diff 16.09.00 17.07.00 > changes.md
nxpnfc discover --github-releases > candidates.json
```

Use --ref for common projects and repeat --set NAME=REF for overrides including firmware and DTA.
Use full branch/tag refs or 40-character commit IDs. --latest tracks branches.
Export defaults to SHA, or select --format tag or --format branch for homogeneous selections.
Only flat XML with known GitHub projects and matching directory names is supported.
Imported symbolic revisions resolve at runtime. Save the lock for repeatable downloads.
--timeout applies per network command in seconds. --retries restarts a failed transfer.
Ctrl+C cancels pending work. Completed checkouts are retained. Discovery is advisory only.
