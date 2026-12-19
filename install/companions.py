"""Install only missing Codex skills from pinned, content-verified source trees."""

from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import shutil
import stat
import subprocess
import sys
import tempfile
from zipfile import ZipFile, BadZipFile

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "skills"
sys.path.insert(0, str(SOURCE / "video-director/scripts"))
from skill_inventory import CORE, HOST, declared, discover, roots


def entries(archive, spec):
    """Map approved regular members only. Ignore GitHub's changing zip prefix."""
    prefix = spec["path"].rstrip("/")
    prefix = prefix + "/" if prefix else ""
    names = {}
    seen = set()
    size = 0
    for entry in archive.infolist():
        if entry.is_dir():
            continue
        _, sep, src = entry.filename.partition("/")
        if not sep:
            continue
        if src.startswith(prefix):
            dest = src[len(prefix) :]
            if spec.get("include") and not any(
                dest == name or (name.endswith("/") and dest.startswith(name))
                for name in spec["include"]
            ):
                continue
        elif src in spec.get("notices", []):
            dest = "_upstream/" + src
        else:
            continue
        components = dest.split("/")
        if (
            not dest
            or "\\" in dest
            or ":" in dest
            or "\0" in dest
            or any(
                p in ("", ".", "..") or p.endswith((" ", ".")) or PureWindowsPath(p).is_reserved()
                for p in components
            )
            or stat.S_ISLNK(entry.external_attr >> 16)
            or dest.casefold() in seen
        ):
            raise ValueError(f"Unsafe or duplicate archive path: {dest!r}")
        size += entry.file_size
        if size > 512 * 1024**2 or len(names) >= 12000:
            raise ValueError("Skill exceeds unpacking limits")
        seen.add(dest.casefold())
        names[dest] = entry
    if "SKILL.md" not in names:
        raise ValueError(f"No SKILL.md in {prefix}")
    return names


def fingerprint(archive, mapping):
    """Pin names and file bytes, independent of archive compression/timestamps."""
    h = hashlib.sha256()
    for rel, entry in sorted(mapping.items()):
        h.update(rel.encode("utf-8") + b"\0")
        with archive.open(entry) as f:
            h.update(hashlib.file_digest(f, "sha256").digest())
    return h.hexdigest()


def verify(path, requested):
    with ZipFile(path) as archive:
        for name, spec in requested.items():
            mapping = entries(archive, spec)
            if fingerprint(archive, mapping) != spec["sha256"]:
                raise ValueError("SHA-256 mismatch for " + name)


def obtain(cache, source, requested):
    repo, commit = source["repo"], source["commit"]
    dest = cache / (repo.replace("/", "-") + "-" + commit[:12] + ".zip")
    if dest.is_file():
        try:
            verify(dest, requested)
            return dest
        except (BadZipFile, OSError, ValueError, RuntimeError):
            print("  Invalid cached archive, retrying", repo)
    print("  Fetching", ", ".join(requested))
    part = dest.with_suffix(".zip.part")
    for url in (
        f"https://codeload.github.com/{repo}/zip/{commit}",
        f"https://api.github.com/repos/{repo}/zipball/{commit}",
    ):
        try:
            subprocess.run(
                [
                    str(Path(os.environ["SystemRoot"]) / "System32/curl.exe"),
                    "-fsSL",
                    "--proto",
                    "=https",
                    "--proto-redir",
                    "=https",
                    "--connect-timeout",
                    "15",
                    "--max-time",
                    "1200",
                    "--speed-limit",
                    "1024",
                    "--speed-time",
                    "60",
                    "--max-filesize",
                    str(512 * 1024**2),
                    "-o",
                    str(part),
                    url,
                ],
                check=True,
                timeout=1210,
            )
            verify(part, requested)
            part.replace(dest)
            return dest
        except (OSError, subprocess.SubprocessError, ValueError, RuntimeError, BadZipFile) as exc:
            print("  Retry or check source:", repo, str(exc)[:250])
    raise RuntimeError(f"Could not verify {repo} at {commit[:12]}. Rerun Install.cmd.")


def extended(path):
    """Use Win32 extended paths for deeply nested skill assets and caches."""
    if os.name != "nt":
        return path
    value = str(path.absolute())
    if value.startswith("\\\\?\\"):
        return value
    if value.startswith("\\\\"):
        return "\\\\?\\UNC\\" + value[2:]
    return "\\\\?\\" + value


@contextmanager
def staging(dest):
    """Refuse to merge with or replace a user directory, even after a race."""
    dest = Path(extended(dest))
    with tempfile.TemporaryDirectory(prefix=".vd-", dir=dest.parent) as tmp:
        folder = Path(tmp) / dest.name
        yield folder
        if not (folder / "SKILL.md").is_file() or declared(folder / "SKILL.md") != dest.name:
            raise ValueError(f"Unexpected skill identity for {dest.name}")
        if os.path.lexists(dest):
            raise FileExistsError(f"Destination appeared during installation: {dest}")
        folder.rename(dest)


def install_archive(path, name, spec, dest):
    with ZipFile(path) as archive:
        mapping = entries(archive, spec)
        if fingerprint(archive, mapping) != spec["sha256"]:
            raise ValueError(f"Unverified archive for {name}")
        with staging(dest) as folder:
            for rel, entry in mapping.items():
                target = folder / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(entry) as src, target.open("xb") as out:
                    shutil.copyfileobj(src, out)


def completed(jobs):
    pending = set(jobs)
    while pending:
        done, pending = wait(pending, timeout=30, return_when=FIRST_COMPLETED)
        if not done:
            names = sorted(name for job in pending for name in jobs[job])
            print("  Waiting for skill downloads:", ", ".join(names), flush=True)
        yield from done


def install(root, target, *, locations=None, sources=None, fetch=obtain):
    if sources is None:
        sources = json.loads((HERE / "skills.lock.json").read_bytes())["sources"]
    target.mkdir(exist_ok=True, parents=True)
    cache = root / "downloads/skills"
    cache.mkdir(exist_ok=True, parents=True)
    locations = roots(target) if locations is None else locations
    known = discover(locations)
    results = {}

    def record(name, action, path, detail=""):
        results[name] = {"action": action, "path": str(path)}
        if detail:
            results[name]["detail"] = detail
        print(f"  {action:9} {name}  {detail or path}")

    def missing(name):
        if name in known:
            record(name, "skipped", known[name])
        elif os.path.lexists(target / name):
            record(
                name, "conflict", target / name, "Existing path without SKILL.md. Left untouched."
            )
        else:
            return True
        return False

    for name in CORE:
        if missing(name):
            try:
                with staging(target / name) as folder:
                    shutil.copytree(
                        SOURCE / name, folder, ignore=shutil.ignore_patterns("__pycache__", "*.pyc")
                    )
                record(name, "installed", target / name)
            except (OSError, ValueError) as err:
                record(name, "failed", target / name, str(err))
    # No source request is sent unless that repository supplies a missing skill.
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = {}
        for source in sources:
            wanted = {n: s for n, s in source["skills"].items() if missing(n)}
            if wanted:
                jobs[pool.submit(fetch, cache, source, wanted)] = wanted
        for job in completed(jobs):
            requested = jobs[job]
            try:
                archive = job.result()
            except Exception as exc:
                for name in requested:
                    record(name, "failed", target / name, str(exc))
                continue
            for name, spec in requested.items():
                try:
                    fresh = discover(locations)
                    if name in fresh:
                        record(name, "skipped", fresh[name])
                        continue
                    install_archive(archive, name, spec, target / name)
                    record(name, "installed", target / name)
                except Exception as exc:
                    record(name, "failed", target / name, str(exc))

    report = {
        "destination": str(target),
        "skills": dict(sorted(results.items())),
        "host_provided": list(HOST),
    }
    output = root / "skill-report.json"
    with tempfile.TemporaryDirectory(dir=root) as folder:
        staged = Path(folder) / "report.json"
        staged.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        staged.replace(output)
    print("  Host capabilities (not installed by this script):", ", ".join(HOST))
    failed = [k for k, v in results.items() if v["action"] in ("conflict", "failed")]
    print("  Skill report:", output)
    print(
        "  Installed",
        sum(v["action"] == "installed" for v in results.values()),
        "/ skipped",
        sum(v["action"] == "skipped" for v in results.values()),
        "/ unresolved",
        len(failed),
    )
    return failed
