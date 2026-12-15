"""Remote evidence never mutates the curated download catalog."""

import json
import re
import tempfile
import time
from pathlib import Path
from urllib.request import urlopen

from .core import CATALOG, url
from .runner import batch, git

SOURCES = ("NFC_NCIHAL_docs", "NXPNFC_Reference", "nfc-NXPNFCC_FW", "NXPAndroidDTA")
TAG = re.compile(r"refs/tags/NFC_AR_.+_(\d{2}\.[0-9A-F]{2}\.[0-9A-F]{2})_OpnSrc", re.I)


def key(version):
    android, minor, patch = version.split(".")
    return int(android), int(minor, 16), int(patch, 16)


def remote(name, _):
    return git(".", "ls-remote", "--heads", "--tags", url(name))


def publications(timeout):
    with urlopen(
        "https://api.github.com/repos/NXPNFCProject/NFC_NCIHAL_docs/releases?per_page=100",
        timeout=timeout,
    ) as response:
        return {
            r["tag_name"]: r.get("published_at")
            for r in json.load(response)
            if not r.get("draft") and not r.get("prerelease")
        }


def evidence(rows):
    tags = {}
    for name, row in rows.items():
        refs = dict(reversed(line.split()) for line in row.get("result", "").splitlines())
        for ref, sha in refs.items():
            match = TAG.fullmatch(ref)
            if match:
                version = match[1].upper()
                if not any(i["ref"] == ref for i in CATALOG.get(version, {}).values()):
                    tags.setdefault(ref, {})[name] = dict(
                        ref=ref, sha=refs.get(ref + "^{}", sha)
                    )
    return dict(sorted(tags.items(), key=lambda t: key(TAG.fullmatch(t[0])[1]), reverse=True))


def updates(rows, android=None):
    latest = {}
    for version in CATALOG:
        latest[version[:2]] = max(latest.get(version[:2], version), version, key=key)
    result = []
    for ref in evidence(rows):
        v = TAG.fullmatch(ref)[1]
        platform = v[:2]
        if platform < min(latest) or ref.upper().startswith("REFS/TAGS/NFC_AR_INFRA_"):
            continue
        if android and platform != android and platform <= max(latest):
            continue
        if key(v) >= key(latest.get(platform, v)):
            result.append(ref)
    return result


def scan(path: Path, force=False):
    cached = None
    try:
        stamp, rows = json.loads(path.read_text())
        if (
            isinstance(stamp, int)
            and isinstance(rows, dict)
            and set(rows) == set(SOURCES)
            and all(
                isinstance(row, dict) and isinstance(row.get("result"), str) and row["result"]
                for row in rows.values()
            )
        ):
            updates(rows)
            cached = (stamp, rows)
    except (OSError, TypeError, ValueError, AttributeError):
        pass
    now = int(time.time())
    if cached and not force and 0 <= now - stamp < 21600:
        return "Cached", stamp, rows
    rows = batch(dict.fromkeys(SOURCES), remote, timeout=20, retries=0)
    failed = [n for n in SOURCES if not rows[n].get("result")]
    if failed:
        if cached:
            return (
                "Partial · cached fallback for " + ", ".join(failed),
                stamp,
                {**rows, **{n: cached[1][n] for n in failed}},
            )
        return "Incomplete · unavailable: " + ", ".join(failed), now, rows
    try:
        rows[SOURCES[0]]["published"] = publications(5)
    except (OSError, ValueError, KeyError, TypeError):
        pass
    try:
        with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as f:
            json.dump([now, rows], f)
        Path(f.name).replace(path)
    except OSError:
        return "Live · cache unavailable", now, rows
    return "Live", now, rows
