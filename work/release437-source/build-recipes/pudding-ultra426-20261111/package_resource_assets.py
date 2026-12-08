#!/usr/bin/env python3
"""Append the exact R4 six-member container as one STORED asset to an isolated unsigned archive."""
from __future__ import annotations

import hashlib
import argparse
import os
from pathlib import Path
import shutil
import zipfile

TASK = Path(__file__).resolve().parent
SOURCE = TASK / "app-src/assets/m10r-legendary/r4-bottom-resource-container.zip"
BUILD_ROOT = TASK / "local-build-work"
WORKSPACE_MARKER = ".m10r-r4-candidate-build-workspace"
WORKSPACE_VALUE = "R4 bottom-control isolated unsigned archive work only; never a release APK.\n"
ENTRY_NAME = "assets/m10r-legendary/r4-bottom-resource-container.zip"
SOURCE_SIZE = 96460666
SOURCE_SHA256 = "ad227a08ac54737652257a47c250de539b728fb26062ad096dec9be9b862ce53"
INNER = (
    ("assets/m10r-legendary/inplace-hk-resources-only.apk", 95696515,
     "37c2ca3f5878fff499ad921653faee509096a66a50f2fc0e511ddeab9d29821f"),
    ("assets/m10r-legendary/inplace-hk-resources-only.apk.members.json", 747616,
     "aee0dadf2ab49b90fd690c2918b20e7ca66e4a007a36b607d77c43c567263afe"),
    ("assets/m10r-legendary/inplace-hk-resources-only.apk.receipt.json", 465,
     "6b151d21b908ab4b37f8fc03117ea152ff627b2a8c16a7e3b0051aaae96d26e4"),
    ("assets/m10r-legendary/hk-bottom-control-resources.ap_", 13700,
     "4c44e4c27d419391cf86a9bea3766a57772bd75baacdd0d6e2b6329687892c42"),
    ("assets/m10r-legendary/hk-bottom-control-resources.ap_.members.json", 487,
     "4702cd9023e6af0b706fc34eb3d5569996eff58618f3d6b67a2042f0157db580"),
    ("assets/m10r-legendary/hk-bottom-control-resources.ap_.receipt.json", 677,
     "cf760b90c0edf2fb4aee6aec56c2c3da439999cb9752047fc8b52e3ad62f02be"),
)


def sha_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def verify_source() -> None:
    if SOURCE.is_symlink() or not SOURCE.is_file() or SOURCE.stat().st_size != SOURCE_SIZE:
        raise ValueError("R4 six-member resource package is missing/unsafe/size-mismatched")
    if sha_file(SOURCE) != SOURCE_SHA256:
        raise ValueError("R4 six-member resource package SHA mismatch")
    with zipfile.ZipFile(SOURCE, "r") as archive:
        entries = archive.infolist()
        names = [entry.filename for entry in entries]
        if len(names) != len(set(names)) or set(names) != {name for name, _, _ in INNER}:
            raise ValueError("R4 six-member package inner member set is not exact")
        for name, size, digest in INNER:
            entry = archive.getinfo(name)
            if entry.is_dir() or entry.compress_type != zipfile.ZIP_STORED or entry.file_size != size:
                raise ValueError(f"R4 six-member inner member contract mismatch: {name}")
            actual = hashlib.sha256()
            with archive.open(entry) as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    actual.update(block)
            if actual.hexdigest() != digest:
                raise ValueError(f"R4 six-member inner member SHA mismatch: {name}")


def append_resource_package(unsigned_archive: Path, output_archive: Path | None = None) -> Path:
    """Create a distinct no-clobber archive and append one exact ZIP_STORED asset."""
    verify_source()
    supplied = Path(unsigned_archive)
    if supplied.is_symlink():
        raise ValueError("unsigned archive path must not be a symlink")
    root = BUILD_ROOT.resolve(strict=True)
    source_archive = supplied.resolve(strict=True)
    try:
        source_archive.relative_to(root)
    except ValueError as error:
        raise ValueError("unsigned archive must be inside R4 local-build-work") from error
    if not source_archive.is_file():
        raise ValueError("unsigned archive must be a regular file")

    marker = source_archive.parent / WORKSPACE_MARKER
    if marker.is_symlink() or not marker.is_file() or marker.read_text(encoding="utf-8") != WORKSPACE_VALUE:
        raise ValueError("R4 local archive workspace marker missing or changed")

    requested = Path(output_archive) if output_archive is not None else source_archive.with_name(
        source_archive.stem + ".with-r4-bottom-assets" + source_archive.suffix)
    if requested.is_symlink():
        raise ValueError("output archive path must not be a symlink")
    target = requested.resolve(strict=False)
    try:
        target.relative_to(root)
    except ValueError as error:
        raise ValueError("asset-bearing output must be inside R4 local-build-work") from error
    if target == source_archive or target.exists():
        raise ValueError("asset-bearing output must be a new no-clobber path")

    with zipfile.ZipFile(source_archive, "r") as archive:
        names = [entry.filename for entry in archive.infolist()]
        if len(names) != len(set(names)):
            raise ValueError("unsigned archive already has duplicate ZIP entries")
        if ENTRY_NAME in names:
            raise ValueError("unsigned archive already contains the R4 six-member asset entry")

    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    created = os.fstat(fd)
    try:
        with os.fdopen(fd, "wb") as output, source_archive.open("rb") as source:
            shutil.copyfileobj(source, output, length=1024 * 1024)
            output.flush()
            os.fsync(output.fileno())
        with zipfile.ZipFile(target, "a") as archive:
            archive.write(SOURCE, ENTRY_NAME, compress_type=zipfile.ZIP_STORED)
        with zipfile.ZipFile(target, "r") as archive:
            names = [entry.filename for entry in archive.infolist()]
            if len(names) != len(set(names)) or names.count(ENTRY_NAME) != 1:
                raise ValueError("output ZIP contains a duplicate or missing R4 six-member asset")
            entry = archive.getinfo(ENTRY_NAME)
            if entry.compress_type != zipfile.ZIP_STORED or entry.file_size != SOURCE_SIZE:
                raise ValueError("output asset method or size differs from source contract")
            digest = hashlib.sha256()
            with archive.open(entry) as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(block)
            if digest.hexdigest() != SOURCE_SHA256:
                raise ValueError("output R4 six-member package bytes differ from pinned source")
        return target
    except BaseException:
        try:
            current = target.stat()
            if (current.st_dev, current.st_ino) == (created.st_dev, created.st_ino):
                target.unlink()
        except FileNotFoundError:
            pass
        raise


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('unsigned_archive', nargs='?', help='aapt2-linked unsigned archive under local-build-work')
    parser.add_argument('--output', help='new no-clobber asset-bearing archive under local-build-work')
    args = parser.parse_args()
    if args.output and not args.unsigned_archive:
        parser.error('--output requires an unsigned_archive')
    verify_source()
    print(f"PINNED {ENTRY_NAME} size={SOURCE_SIZE} sha256={SOURCE_SHA256}")
    if args.unsigned_archive:
        output = append_resource_package(Path(args.unsigned_archive), Path(args.output) if args.output else None)
        print(f"CREATED_HOST_ARCHIVE {output} size={output.stat().st_size} sha256={sha_file(output)}")
    else:
        print("No APK, unsigned module, or ZIP was built. Future order: aapt2 link -> append this STORED asset -> zipalign/sign.")


if __name__ == "__main__":
    main()
