import os
import signal
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

context = threading.local()


class Cancelled(Exception):
    pass


def git(path, *args):
    cmd = ["git", "-C", str(path), *args]
    event = getattr(context, "stop", threading.Event())
    if event.is_set():
        raise Cancelled()
    network = args[0] in ("clone", "fetch", "ls-remote")
    if not network:
        return subprocess.run(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=True
        ).stdout.strip()
    if args[0] != "ls-remote":
        cmd.insert(4, "--progress")
    p = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        errors="replace",
        env=dict(os.environ, GIT_TERMINAL_PROMPT="0"),
        start_new_session=os.name != "nt",
    )
    name = getattr(context, "name", "git")

    def log():
        for line in p.stderr:
            if "%" in line and line.startswith(("Receiving", "Resolving", "Updating")):
                print(f"{name} {line.strip()}", file=sys.stderr, flush=True)

    reader = threading.Thread(target=log, daemon=True)
    reader.start()
    output = []
    t = threading.Thread(target=lambda: output.append(p.stdout.read()), daemon=True)
    t.start()
    end = time.monotonic() + getattr(context, "timeout", 600)
    try:
        while p.poll() is None:
            if event.wait(0.1):
                raise Cancelled()
            if time.monotonic() > end:
                raise TimeoutError("Git timeout")
    finally:
        if p.poll() is None:
            if os.name == "nt":
                subprocess.run(
                    ["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True
                )
            else:
                try:
                    os.killpg(p.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
        p.wait()
        t.join()
        reader.join()
        p.stdout.close()
        p.stderr.close()
    if p.returncode:
        raise ConnectionError(f"git {args[0]} failed ({p.returncode})")
    return output[0].strip()


def batch(items, worker, jobs=4, retries=1, timeout=600, stop=None, notify=None):
    stop = stop or threading.Event()

    def run(name):
        context.name = name
        context.timeout = timeout
        context.stop = stop
        for i in range(retries + 1):
            try:
                if stop.is_set():
                    raise Cancelled()
                return {"result": worker(name, items[name])}
            except Cancelled:
                return {"error": "cancelled"}
            except (TimeoutError, ConnectionError) as e:
                if i == retries:
                    return {"error": str(e)}
                print(f"{name} retry {i + 1}", file=sys.stderr)
                stop.wait(min(2**i, 8))
            except subprocess.CalledProcessError as e:
                return {"error": f"git {e.cmd[3]} failed ({e.returncode})"}
            except (ValueError, OSError) as e:
                return {"error": str(e)}

    results = {}
    with ThreadPoolExecutor(jobs) as pool:
        futures = {pool.submit(run, n): n for n in items}
        try:
            for f in as_completed(futures):
                n = futures[f]
                results[n] = f.result()
                if notify:
                    notify(n, results[n])
        except BaseException:
            stop.set()
            raise
    return results
