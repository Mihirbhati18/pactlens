"""Download and unpack the official CUAD archive."""

import os
import re
import shutil
import stat
from hashlib import sha256
from pathlib import Path, PureWindowsPath
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from zipfile import ZipFile

URL = "https://raw.githubusercontent.com/The-Atticus-Project/cuad/main/data.zip"
DATA_DIR = Path("data/external/cuad")


def extract_zip(archive: Path, destination: Path) -> None:
    """Validate every member before writing anything into a fresh directory."""
    root = destination.resolve()
    with ZipFile(archive) as bundle:
        members = []
        for entry in bundle.infolist():
            # Both separators, device names and NTFS streams matter on Windows.
            name = entry.orig_filename.replace("\\", "/")
            parts = name.removesuffix("/").split("/")
            if any(
                part in {"", ".", ".."}
                or part.endswith((".", " "))
                or PureWindowsPath(part).is_reserved()
                or re.search(r'[\x00-\x1f:<>|"?*]', part)
                for part in parts
            ) or stat.S_ISLNK(entry.external_attr >> 16):
                raise ValueError(f"Unsafe ZIP member: {entry.orig_filename!r}")
            target = root.joinpath(*parts).resolve()
            if not target.is_relative_to(root):
                raise ValueError(f"Unsafe ZIP member: {entry.orig_filename!r}")
            members.append((entry, target))

        root.mkdir()
        for entry, target in members:
            if entry.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                with bundle.open(entry) as source, target.open("xb") as output:
                    shutil.copyfileobj(source, output)


def archive_hash(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download(destination: Path = DATA_DIR) -> str:
    archive_name = "data.zip"
    checksum_name = "SHA256SUMS"
    if destination.exists():
        digest = archive_hash(destination / archive_name)
        expected = (destination / checksum_name).read_text(encoding="ascii").split()[0]
        if digest != expected:
            raise ValueError("Existing CUAD archive differs from its recorded SHA-256.")
        return digest

    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".cuad-", dir=destination.parent) as temp:
        staging = Path(temp) / "cuad"
        archive = Path(temp) / archive_name
        with urlopen(URL, timeout=60) as source, archive.open("xb") as output:
            shutil.copyfileobj(source, output)
        digest = archive_hash(archive)
        staging.mkdir()
        extract_zip(archive, staging / "extracted")
        archive.rename(staging / archive_name)
        (staging / checksum_name).write_text(f"{digest}  {archive_name}\n", encoding="ascii")
        os.rename(staging, destination)
    return digest


def main() -> None:
    digest = download()
    print(f"CUAD data.zip SHA-256: {digest}")
    print(f"Recorded in {DATA_DIR / 'SHA256SUMS'}")


if __name__ == "__main__":
    main()
