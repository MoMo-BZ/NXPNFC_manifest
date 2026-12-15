import json
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

from .core import CATALOG, owner, url
from .runner import git

names = set().union(*CATALOG.values())
sha = re.compile("[0-9a-f]{40}")


def require(ok):
    if not ok:
        raise ValueError("Invalid profile, path, URL or revision")


def revision(r):
    require(isinstance(r, str))
    if not sha.fullmatch(r):
        require(
            re.fullmatch(r"refs/(heads|tags)/[A-Za-z0-9_][\w./-]*", r, re.ASCII)
            and ".." not in r
            and "//" not in r
            and all(
                not part.startswith(".") and not part.endswith((".", ".lock"))
                for part in r.split("/")
            )
        )
    return r


def resolve(n, r):
    revision(r)
    if sha.fullmatch(r):
        return r
    rows = git(".", "ls-remote", "--exit-code", url(n), r, r + "^{}")
    refs = {k: v for v, k in (line.split() for line in rows.splitlines())}
    require(r in refs)
    return refs.get(r + "^{}", refs[r])


def lock(version, projects):
    return dict(
        schema=1,
        android=version.split(".")[0],
        release=version,
        generated=datetime.now(timezone.utc).isoformat(),
        projects=[
            dict(name=n, url=url(n), path=n, ref=p["ref"], sha=p["sha"])
            for n, p in projects.items()
        ],
    )


def load(path):
    with Path(path).open("rb") as stream:
        data = stream.read(1000000)
    require(len(data) < 1000000)
    projects = {}
    if data.lstrip().startswith(b"<"):
        require(
            b"<!" not in re.sub(b"<!--.*?-->", b"", data, flags=re.DOTALL) and b"\0" not in data
        )
        try:
            root = ET.fromstring(data.decode())
        except ET.ParseError as e:
            raise ValueError("Invalid XML") from e
        require(
            root.tag == "manifest"
            and len(root.findall("default")) <= 1
            and all(x.tag in ("remote", "default", "project") and not len(x) for x in root)
        )
        remotes = {x.get("name"): x.get("fetch") for x in root.findall("remote")}
        require(len(remotes) == len(root.findall("remote")))
        default = root.find("default")
        d = {} if default is None else default.attrib
        version = "unknown"
        for x in root.findall("project"):
            n = x.get("name")
            require(
                n in names
                and n not in projects
                and x.get("path", n) == n
                and remotes.get(x.get("remote", d.get("remote")))
                == f"https://github.com/{owner(n)}/"
            )
            r = revision(x.get("revision", d.get("revision")))
            projects[n] = dict(ref=r, sha=r if sha.fullmatch(r) else None)
        matches = [
            v
            for v, items in CATALOG.items()
            if projects
            and all(
                n in items and i["ref"] in (items[n]["sha"], items[n]["ref"])
                for n, i in projects.items()
            )
        ]
        if len(matches) == 1:
            version = matches[0]
            for n, i in projects.items():
                if i["sha"]:
                    i["ref"] = CATALOG[version][n]["ref"]
    else:
        obj = json.loads(data)
        require(
            isinstance(obj, dict)
            and obj.get("schema") == 1
            and isinstance(obj.get("projects"), list)
        )
        version = obj.get("release")
        require(
            isinstance(version, str)
            and re.fullmatch(r"unknown|[0-9]{2}\.[0-9A-Z]{2}\.\d{2}", version)
            and obj.get("android") == version.split(".")[0]
        )
        for p in obj["projects"]:
            require(isinstance(p, dict))
            n = p.get("name")
            require(
                isinstance(n, str)
                and n in names
                and n not in projects
                and p.get("path") == n
                and p.get("url") == url(n)
                and isinstance(p.get("sha"), str)
                and sha.fullmatch(p["sha"])
            )
            projects[n] = dict(ref=revision(p.get("ref")), sha=p["sha"])
    require(projects)
    return version, projects


def diff(a, b):
    return {
        n: dict(before=a.get(n), after=b.get(n))
        for n in sorted(a.keys() | b.keys())
        if any(a.get(n, {}).get(k) != b.get(n, {}).get(k) for k in ("sha", "ref"))
    }
