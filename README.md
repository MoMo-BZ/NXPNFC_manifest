# NXP NFC Middleware Downloader

[中文使用说明](README_CN.md) · [V2 notes](docs/V2.md)

Download public NXP NFC middleware with Android Repo or Python 3.9+ and Git.
This community tool does not include AOSP, private components or customer hotfixes.

| Profile | Projects | Repo manifest |
|---|---:|---|
| 12.0D.00 | 12 | 12.0D.xml |
| 13.09.00 | 16 | default.xml (unchanged) |
| 17.07.00 | 13 | manifests/17.07.00.xml |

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
are retained. Git downloads full history. No dependency on GitHub API tokens.
