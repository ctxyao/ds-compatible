#!/usr/bin/env python3
from __future__ import annotations

import base64
import csv
import hashlib
import io
import json
import tarfile
import zipfile
from datetime import UTC, datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
RELEASE = ROOT / "artifacts" / "release"
PACKAGE = "ds-compatible"
MODULE = "ds_agent_conformance"


def main() -> int:
    version = _read_project_version()
    DIST.mkdir(parents=True, exist_ok=True)
    RELEASE.mkdir(parents=True, exist_ok=True)

    wheel = _build_wheel(version)
    sdist = _build_sdist(version)
    bundle = _build_release_bundle(version, [wheel, sdist])
    checksum_receipt = _write_checksums(version, [wheel, sdist, bundle])

    payload = {
        "schema_id": "ds-compatible.local-package-build/v0",
        "status": "pass",
        "built_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        "version": version,
        "artifacts": [
            str(wheel.relative_to(ROOT)),
            str(sdist.relative_to(ROOT)),
            str(bundle.relative_to(ROOT)),
            str(checksum_receipt.relative_to(ROOT)),
        ],
        "claim_ceiling": [
            "local package build",
            "not external repository publication",
            "not adoption evidence",
            "not product optimization evidence",
        ],
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


def _build_wheel(version: str) -> Path:
    normalized = PACKAGE.replace("-", "_")
    wheel_name = f"{normalized}-{version}-py3-none-any.whl"
    wheel_path = DIST / wheel_name
    dist_info = f"{normalized}-{version}.dist-info"
    files: list[tuple[str, bytes]] = []

    for path in sorted((ROOT / "src" / MODULE).glob("*.py")):
        arcname = f"{MODULE}/{path.name}"
        files.append((arcname, path.read_bytes()))
    for directory in (
        "fixtures",
        "schemas",
        "artifacts/release",
        "artifacts/outreach",
        "artifacts/source-recheck",
        "artifacts/ecosystem-packet",
    ):
        for path in sorted((ROOT / directory).rglob("*")):
            if path.is_file():
                if path.name.startswith("github-publication-receipt"):
                    continue
                rel = path.relative_to(ROOT)
                arcname = f"{MODULE}/data/{rel}"
                files.append((arcname, path.read_bytes()))

    metadata = "\n".join(
        [
            "Metadata-Version: 2.3",
            f"Name: {PACKAGE}",
            f"Version: {version}",
            "Summary: Offline DeepSeek agent continuity conformance fixtures and receipts.",
            "Requires-Python: >=3.11",
            "License: Apache-2.0",
            "",
        ]
    )
    wheel = "\n".join(
        [
            "Wheel-Version: 1.0",
            "Generator: ds-compatible local builder",
            "Root-Is-Purelib: true",
            "Tag: py3-none-any",
            "",
        ]
    )
    entry_points = "\n".join(
        [
            "[console_scripts]",
            "ds-agent-conformance=ds_agent_conformance.cli:main",
            "",
        ]
    )
    files.extend(
        [
            (f"{dist_info}/METADATA", metadata.encode("utf-8")),
            (f"{dist_info}/WHEEL", wheel.encode("utf-8")),
            (f"{dist_info}/entry_points.txt", entry_points.encode("utf-8")),
        ]
    )

    record_rows = []
    with zipfile.ZipFile(wheel_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for arcname, content in files:
            zf.writestr(arcname, content)
            digest = _urlsafe_sha256(content)
            record_rows.append([arcname, f"sha256={digest}", str(len(content))])

        record_name = f"{dist_info}/RECORD"
        record_rows.append([record_name, "", ""])
        record_io = io.StringIO()
        writer = csv.writer(record_io, lineterminator="\n")
        writer.writerows(record_rows)
        zf.writestr(record_name, record_io.getvalue().encode("utf-8"))

    return wheel_path


def _build_sdist(version: str) -> Path:
    root_name = f"{PACKAGE}-{version}"
    sdist_path = DIST / f"{root_name}.tar.gz"
    with tarfile.open(sdist_path, "w:gz", format=tarfile.PAX_FORMAT) as tf:
        for path in _iter_release_files(include_dist=False):
            tf.add(path, arcname=f"{root_name}/{path.relative_to(ROOT)}")
    return sdist_path


def _build_release_bundle(version: str, package_paths: list[Path]) -> Path:
    bundle_path = DIST / f"{PACKAGE}-{version}-release-bundle.tar.gz"
    root_name = f"{PACKAGE}-{version}-release-bundle"
    with tarfile.open(bundle_path, "w:gz", format=tarfile.PAX_FORMAT) as tf:
        for path in _iter_release_files(include_dist=False):
            tf.add(path, arcname=f"{root_name}/{path.relative_to(ROOT)}")
        for path in package_paths:
            tf.add(path, arcname=f"{root_name}/{path.relative_to(ROOT)}")
    return bundle_path


def _write_checksums(version: str, paths: list[Path]) -> Path:
    checksum_path = RELEASE / f"package-checksums-{version}.json"
    payload = {
        "schema_id": "ds-compatible.package-checksums/v0",
        "generated_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        "version": version,
        "artifacts": [
            {
                "path": str(path.relative_to(ROOT)),
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "bytes": path.stat().st_size,
            }
            for path in paths
        ],
        "claim_ceiling": [
            "local package checksum receipt",
            "not external repository publication",
            "not adoption evidence",
        ],
    }
    checksum_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return checksum_path


def _iter_release_files(*, include_dist: bool) -> list[Path]:
    ignored_parts = {
        ".git",
        "__pycache__",
        ".pytest_cache",
        ".ruff_cache",
        ".venv",
    }
    ignored_suffixes = {".pyc", ".DS_Store"}
    files = []
    for path in ROOT.rglob("*"):
        if path.is_dir():
            continue
        rel = path.relative_to(ROOT)
        if not include_dist and rel.parts and rel.parts[0] == "dist":
            continue
        if rel.parts == ("artifacts", "release", "github-publication-receipt-2026-06-01.json"):
            continue
        if any(part in ignored_parts for part in rel.parts):
            continue
        if any(str(path).endswith(suffix) for suffix in ignored_suffixes):
            continue
        files.append(path)
    return sorted(files)


def _read_project_version() -> str:
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    for line in pyproject.splitlines():
        if line.startswith("version = "):
            return line.split("=", 1)[1].strip().strip('"')
    raise RuntimeError("version not found in pyproject.toml")


def _urlsafe_sha256(content: bytes) -> str:
    digest = hashlib.sha256(content).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


if __name__ == "__main__":
    raise SystemExit(main())
