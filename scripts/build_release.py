#!/usr/bin/env python3
"""Build and verify deterministic Misaki release artifacts from an exact Git commit."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

FORBIDDEN_PARTS = {
    ".DS_Store",
    ".git",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".venv",
    ".wheel-verify",
    "__pycache__",
    "build",
    "dist",
    "node_modules",
}
FORBIDDEN_SUFFIXES = {".pyc", ".pyo", ".pfx", ".p12", ".pem", ".key"}
MAX_ARCHIVE_ENTRY_BYTES = 64 * 1024 * 1024
MAX_ARCHIVE_BYTES = 256 * 1024 * 1024


class ReleaseError(RuntimeError):
    pass


def run(command: list[str], *, cwd: Path | None = None, env: dict[str, str] | None = None) -> bytes:
    result = subprocess.run(command, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if result.returncode:
        rendered = " ".join(command)
        raise ReleaseError(
            f"{rendered} failed with {result.returncode}:\n"
            f"{result.stderr.decode(errors='replace').strip()}"
        )
    return result.stdout


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def git(repo: Path, *arguments: str) -> list[str]:
    return ["git", "-c", f"safe.directory={repo}", "-C", str(repo), *arguments]


def resolve_commit(repo: Path, ref: str) -> tuple[str, str, str]:
    commit = run(git(repo, "rev-parse", "--verify", f"{ref}^{{commit}}")).decode().strip()
    tree = run(git(repo, "rev-parse", f"{commit}^{{tree}}")).decode().strip()
    epoch = run(git(repo, "show", "-s", "--format=%ct", commit)).decode().strip()
    if len(commit) != 40 or not epoch.isdigit():
        raise ReleaseError("Git did not return a full source commit and Unix timestamp.")
    return commit, tree, epoch


def verify_remote_tag(repo: Path, remote: str, tag: str, commit: str) -> dict[str, str]:
    refs = run(git(repo, "ls-remote", remote, f"refs/tags/{tag}", f"refs/tags/{tag}^{{}}")).decode().splitlines()
    parsed: dict[str, str] = {}
    for line in refs:
        object_id, ref = line.split("\t", 1)
        parsed[ref] = object_id
    peeled = parsed.get(f"refs/tags/{tag}^{{}}", parsed.get(f"refs/tags/{tag}", ""))
    if peeled != commit:
        raise ReleaseError(
            f"Remote tag {tag} resolves to {peeled or 'missing'}, not requested commit {commit}."
        )
    return {"tag": tag, "verification": "git ls-remote", "object": peeled}


def verify_supplied_tag(tag: str, supplied: str, commit: str) -> dict[str, str]:
    if len(supplied) != 40:
        raise ReleaseError("--tag-object must be a full 40-character Git object ID.")
    if supplied != commit:
        raise ReleaseError(f"Supplied {tag} object {supplied} does not equal source commit {commit}.")
    return {"tag": tag, "verification": "verified-by-caller", "object": supplied}


def read_pyproject(repo: Path, commit: str) -> dict:
    data = run(git(repo, "show", f"{commit}:pyproject.toml"))
    if sys.version_info >= (3, 11):
        import tomllib

        return tomllib.loads(data.decode("utf-8"))
    raise ReleaseError("The release builder requires Python 3.11 or newer.")


def export_source(repo: Path, commit: str, archive_path: Path, export_dir: Path) -> dict[str, str]:
    archive = run(git(repo, "archive", "--format=tar", "--output", str(archive_path), commit))
    if archive:
        raise ReleaseError("git archive unexpectedly wrote binary data to stdout.")
    archive_hash = sha256(archive_path)
    paths: dict[str, str] = {}
    with tarfile.open(archive_path, "r:") as bundle:
        for member in bundle.getmembers():
            pure = PurePosixPath(member.name)
            if pure.is_absolute() or ".." in pure.parts:
                raise ReleaseError(f"Unsafe source archive path: {member.name}")
            if member.issym() or member.islnk() or member.isdev():
                raise ReleaseError(f"Unexpected link/device in source export: {member.name}")
            if member.isfile():
                stream = bundle.extractfile(member)
                if stream is None or member.size > MAX_ARCHIVE_ENTRY_BYTES:
                    raise ReleaseError(f"Cannot safely export {member.name}.")
                value = stream.read()
                if any(part in FORBIDDEN_PARTS for part in pure.parts) or pure.suffix in FORBIDDEN_SUFFIXES:
                    raise ReleaseError(f"Forbidden generated or sensitive path in source export: {member.name}")
                paths[member.name] = sha256_bytes(value)
        bundle.extractall(export_dir, filter="data")
    return {"sha256": archive_hash, "paths": paths}


def archive_members(path: Path) -> dict[str, bytes]:
    members: dict[str, bytes] = {}
    if path.suffix == ".whl":
        with zipfile.ZipFile(path) as archive:
            for info in archive.infolist():
                if info.is_dir():
                    continue
                if info.file_size > MAX_ARCHIVE_ENTRY_BYTES:
                    raise ReleaseError(f"Artifact member too large: {info.filename}")
                members[info.filename] = archive.read(info)
    elif path.name.endswith(".tar.gz"):
        with tarfile.open(path, "r:gz") as archive:
            for info in archive.getmembers():
                if info.isdir():
                    continue
                if not info.isfile() or info.size > MAX_ARCHIVE_ENTRY_BYTES:
                    raise ReleaseError(f"Unsupported artifact member: {info.name}")
                stream = archive.extractfile(info)
                if stream is None:
                    raise ReleaseError(f"Cannot read artifact member: {info.name}")
                members[info.name] = stream.read()
    else:
        raise ReleaseError(f"Unsupported distribution artifact: {path.name}")
    if sum(map(len, members.values())) > MAX_ARCHIVE_BYTES:
        raise ReleaseError(f"Expanded distribution exceeds {MAX_ARCHIVE_BYTES} bytes: {path.name}")
    return members


def validate_name(path: str) -> None:
    pure = PurePosixPath(path)
    if pure.is_absolute() or ".." in pure.parts:
        raise ReleaseError(f"Unsafe distribution member: {path}")
    for part in pure.parts:
        if part in FORBIDDEN_PARTS or Path(part).suffix in FORBIDDEN_SUFFIXES:
            raise ReleaseError(f"Forbidden distribution member: {path}")


def validate_distributions(
    artifacts: list[Path],
    source_paths: dict[str, str],
    package_version: str,
    requires_python: str,
) -> dict[str, dict]:
    reports: dict[str, dict] = {}
    for artifact in artifacts:
        members = archive_members(artifact)
        source_mismatches: list[str] = []
        member_hashes: dict[str, str] = {}
        for name, value in members.items():
            validate_name(name)
            member_hashes[name] = sha256_bytes(value)

        if artifact.suffix == ".whl":
            metadata_names = [name for name in members if name.endswith(".dist-info/METADATA")]
            if len(metadata_names) != 1:
                raise ReleaseError("Wheel must contain exactly one METADATA file.")
            metadata = members[metadata_names[0]].decode("utf-8")
            version_line = next((line for line in metadata.splitlines() if line.startswith("Version: ")), "")
            python_line = next((line for line in metadata.splitlines() if line.startswith("Requires-Python: ")), "")
            if version_line != f"Version: {package_version}":
                raise ReleaseError(f"Wheel version mismatch: {version_line}")
            built_python = python_line.removeprefix("Requires-Python: ").strip()
            normalized_built = sorted(part.strip() for part in built_python.split(","))
            normalized_source = sorted(part.strip() for part in requires_python.split(","))
            if normalized_built != normalized_source:
                raise ReleaseError(f"Wheel Requires-Python mismatch: {python_line}")
        elif artifact.name.endswith(".tar.gz"):
            roots = {name.partition("/")[0] for name in members}
            if len(roots) != 1:
                raise ReleaseError(f"Source archive must contain one top-level directory: {artifact.name}")
            root = next(iter(roots))
            for name, value in members.items():
                relative = name[len(root) + 1 :]
                if relative in source_paths and sha256_bytes(value) != source_paths[relative]:
                    source_mismatches.append(relative)
            required = {"pyproject.toml", "README.md", "LICENSE"}
            missing = sorted(path for path in required if f"{root}/{path}" not in members)
            if missing:
                raise ReleaseError(f"Source archive is missing {missing}.")
            if source_mismatches:
                raise ReleaseError(
                    f"Source archive changed tracked source files: {', '.join(sorted(source_mismatches))}"
                )
        reports[artifact.name] = {
            "sha256": sha256(artifact),
            "bytes": artifact.stat().st_size,
            "entries": len(members),
            "member_sha256": member_hashes,
        }
    return reports


def build_once(
    repo: Path,
    commit: str,
    uv: str,
    python: str,
    work: Path,
    run_number: int,
    offline: bool,
    source_epoch: str,
    no_build_isolation: bool,
) -> tuple[list[Path], dict[str, str]]:
    archive_path = work / f"source-{run_number}.tar"
    source_dir = work / f"source-{run_number}"
    output_dir = work / f"dist-{run_number}"
    source_dir.mkdir()
    output_dir.mkdir()
    source = export_source(repo, commit, archive_path, source_dir)
    command = [
        uv,
        "build",
        str(source_dir),
        "--python",
        python,
        "--out-dir",
        str(output_dir),
        "--no-create-gitignore",
        "--no-progress",
    ]
    if offline:
        command.append("--offline")
    if no_build_isolation:
        command.append("--no-build-isolation")
    environment = os.environ.copy()
    environment["SOURCE_DATE_EPOCH"] = source_epoch
    environment["UV_NO_PROGRESS"] = "1"
    run(command, env=environment)
    artifacts = sorted(path for path in output_dir.iterdir() if path.suffix in {".whl"} or path.name.endswith(".tar.gz"))
    if len(artifacts) != 2:
        raise ReleaseError(f"Expected one wheel and one sdist, found: {[path.name for path in artifacts]}")
    return artifacts, source


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--ref", required=True, help="Full source commit SHA used to build.")
    parser.add_argument("--tag", required=True, help="Remote release tag; its commit must equal --ref.")
    parser.add_argument("--remote", default="origin")
    parser.add_argument(
        "--tag-object",
        help=(
            "Offline tag verification: a 40-character object ID independently read from "
            "the canonical GitHub refs. Required when remote Git authentication is unavailable."
        ),
    )
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--python", default="3.15.2")
    parser.add_argument("--uv", default="uv")
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--no-build-isolation", action="store_true")
    args = parser.parse_args()

    repo = args.repo.resolve()
    output = args.output.resolve()
    if output.exists():
        raise ReleaseError(f"Output must not exist: {output}")
    commit, tree, epoch = resolve_commit(repo, args.ref)
    tag = (
        verify_supplied_tag(args.tag, args.tag_object, commit)
        if args.tag_object
        else verify_remote_tag(repo, args.remote, args.tag, commit)
    )
    pyproject = read_pyproject(repo, commit)
    package_version = pyproject["project"]["version"]
    requires_python = pyproject["project"]["requires-python"]

    staging = repo / "build" / "release"
    staging.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f"{commit[:12]}-", dir=staging) as temporary:
        work = Path(temporary)
        built1, source1 = build_once(
            repo, commit, args.uv, args.python, work, 1, args.offline, epoch, args.no_build_isolation
        )
        built2, source2 = build_once(
            repo, commit, args.uv, args.python, work, 2, args.offline, epoch, args.no_build_isolation
        )
        if [(path.name, sha256(path)) for path in built1] != [(path.name, sha256(path)) for path in built2]:
            raise ReleaseError("Two isolated builds produced different artifact names or hashes.")
        if source1["paths"] != source2["paths"]:
            raise ReleaseError("Two isolated source exports differ.")

        reports = validate_distributions(built1, source1["paths"], package_version, requires_python)
        output.mkdir(parents=True)
        final: list[Path] = []
        for artifact in built1:
            destination = output / artifact.name
            shutil.copy2(artifact, destination)
            final.append(destination)

        build_python = run([args.uv, "python", "find", args.python]).decode().strip()
        build_python_version = run([build_python, "--version"]).decode().strip()
        provenance = {
            "schema": "misaki.release-provenance/v1",
            "repository": pyproject["project"]["urls"]["Repository"],
            "tag": tag,
            "commit": commit,
            "tree": tree,
            "sourceDateEpoch": int(epoch),
            "package": {
                "name": pyproject["project"]["name"],
                "version": package_version,
                "requiresPython": requires_python,
            },
            "tools": {
                "python": build_python_version.removeprefix("Python "),
                "uv": run([args.uv, "--version"]).decode().strip(),
            },
            "sourceArchiveSha256": source1["sha256"],
            "repeatedBuild": True,
            "artifacts": reports,
        }
        provenance_path = output / "provenance.json"
        provenance_path.write_text(
            json.dumps(provenance, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        checksums = [output / "provenance.json", *final]
        checksum_lines = "".join(f"{sha256(path)}  {path.name}\n" for path in checksums)
        (output / "SHA256SUMS.txt").write_text(checksum_lines, encoding="utf-8")

    print(f"commit={commit}")
    print(f"tag={args.tag}")
    print(f"output={output}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except ReleaseError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(2) from error
