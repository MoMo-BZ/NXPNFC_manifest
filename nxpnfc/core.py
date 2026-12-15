import json
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

from .runner import git

CATALOG = json.loads(Path(__file__).with_name("catalog.json").read_text())


def owner(name):
    return "NXP" if name == "nfc-NXPNFCC_FW" else "NXPNFCProject"


def url(name):
    return f"https://github.com/{owner(name)}/{name}"


def manifest(projects, latest=False):
    root = ET.Element("manifest")
    for org in sorted(set(map(owner, projects))):
        ET.SubElement(root, "remote", name=org, fetch=f"https://github.com/{org}/")
    for name, item in projects.items():
        rev = item["latest"] if latest else item["sha"]
        ET.SubElement(root, "project", name=name, path=name, remote=owner(name), revision=rev)
    ET.indent(root)
    return ET.tostring(root, encoding="unicode") + "\n"


def check(path, source):
    if path.is_symlink() or (path / ".git").is_symlink() or not (path / ".git").is_dir():
        raise ValueError("Expected standalone Git checkout")
    if Path(git(path, "rev-parse", "--show-toplevel")).resolve() != path.resolve():
        raise ValueError("Unexpected work tree")
    if git(path, "remote", "get-url", "origin").removesuffix(".git") != source:
        raise ValueError("Unexpected origin")
    if git(path, "status", "--porcelain", "--ignored"):
        raise ValueError("Local changes or untracked/ignored files")
    for state in (
        "MERGE_HEAD",
        "rebase-merge",
        "rebase-apply",
        "CHERRY_PICK_HEAD",
        "REVERT_HEAD",
    ):
        if (path / ".git" / state).exists():
            raise ValueError("Unfinished Git operation")


def update(base, name, item, action, latest=False, depth=0):
    path = base / name
    source = url(name)
    ref = item["latest"] if latest else item["ref"]
    branch = ref.removeprefix("refs/heads/")
    if not path.exists() and action == "download":
        base.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=base) as tmp:
            staged = Path(tmp) / name
            if depth and not latest:
                staged.mkdir()
                git(staged, "init")
                git(staged, "remote", "add", "origin", source)
                git(staged, "fetch", "--depth", str(depth), "origin", item["sha"])
            else:
                options = ["--depth", str(depth), "--branch", branch] if depth else []
                git(base, "clone", "--no-checkout", *options, "--", source, str(staged))
            if latest:
                git(staged, "checkout", branch)
            else:
                git(staged, "checkout", "--detach", item["sha"])
            if path.exists() or path.is_symlink():
                raise ValueError("Destination already exists")
            staged.rename(path)
    if not path.exists():
        raise ValueError("Missing repository · run Download")
    check(path, source)
    head = git(path, "rev-parse", "HEAD")
    if action == "status":
        return head
    target = item["sha"]
    if latest:
        if git(path, "branch", "--show-current") != branch:
            raise ValueError(f"Expected branch {branch}")
        if action == "sync":
            git(path, "fetch", "origin", ref)
            target = git(path, "rev-parse", "FETCH_HEAD")
            git(path, "merge-base", "--is-ancestor", head, target)
            check(path, source)
            if (
                git(path, "rev-parse", "HEAD") != head
                or git(path, "branch", "--show-current") != branch
            ):
                raise ValueError("Checkout changed during fetch")
            git(path, "merge", "--ff-only", "--no-autostash", target)
            head = git(path, "rev-parse", "HEAD")
        else:
            target = git(path, "ls-remote", "--exit-code", "origin", ref).split()[0]
    if head != target:
        raise ValueError(
            f"HEAD {head} differs from {target}. Use Sync for tracking branches or a new directory"
        )
    return head
