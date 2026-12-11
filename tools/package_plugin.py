"""Builds an installable QGIS plugin zip that carries the knowledge base.

In the repository the plugin finds ``knowledge/`` next to the package (the plugin folder is a
link to the package). A zip for another computer needs the knowledge base inside the package:
it goes to ``kaavamaaraysavustaja/tietopohja/``, which ``knowledge_dir()`` prefers.

    .\\.venv\\Scripts\\python tools\\package_plugin.py [--ulos work]

Install the zip in QGIS: Lisäosat → Hallitse ja asenna lisäosia → Asenna ZIP-tiedostosta.
"""

from __future__ import annotations

import argparse
import configparser
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "kaavamaaraysavustaja"
KNOWLEDGE = ROOT / "knowledge"
PLUGIN_NAME = "kaavamaaraysavustaja"
BUNDLED_DIR = "tietopohja"  # kaavamaaraysavustaja.knowledge.manifest.BUNDLED_DIR
SKIP_DIRS = {"__pycache__", BUNDLED_DIR}
SKIP_SUFFIXES = {".pyc", ".pyo"}


def plugin_version(package: Path = PACKAGE) -> str:
    parser = configparser.ConfigParser(interpolation=None)
    parser.read(package / "metadata.txt", encoding="utf-8")
    return parser["general"]["version"]


def _files(base: Path, *, skip_dirs: set[str]) -> list[Path]:
    files = []
    for path in sorted(base.rglob("*")):
        relative = path.relative_to(base)
        if path.is_dir() or path.suffix in SKIP_SUFFIXES or skip_dirs.intersection(relative.parts[:-1]):
            continue
        files.append(path)
    return files


def build_zip(out_dir: Path, *, root: Path = ROOT) -> Path:
    """Write ``kaavamaaraysavustaja-<versio>.zip`` to ``out_dir`` and return its path."""
    package = root / PLUGIN_NAME
    knowledge = root / "knowledge"
    if not (knowledge / "manifest.yaml").exists():
        raise SystemExit(f"Tietopohjan manifestia ei löydy: {knowledge / 'manifest.yaml'}")
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / f"{PLUGIN_NAME}-{plugin_version(package)}.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in _files(package, skip_dirs=SKIP_DIRS):
            archive.write(path, f"{PLUGIN_NAME}/{path.relative_to(package).as_posix()}")
        for path in _files(knowledge, skip_dirs={"__pycache__"}):
            archive.write(path, f"{PLUGIN_NAME}/{BUNDLED_DIR}/{path.relative_to(knowledge).as_posix()}")
        license_file = root / "LICENSE"
        if license_file.exists():
            archive.write(license_file, f"{PLUGIN_NAME}/LICENSE")
    return target


def verify_zip(path: Path) -> list[str]:
    """Unpack the zip and check the bundled knowledge base against its manifest."""
    from kaavamaaraysavustaja.knowledge.manifest import load_manifest, verify_manifest

    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(path) as archive:
            archive.extractall(tmp)
        bundled = Path(tmp) / PLUGIN_NAME / BUNDLED_DIR
        if not (bundled / "manifest.yaml").exists():
            return ["paketista puuttuu tietopohjan manifesti"]
        return verify_manifest(load_manifest(bundled, verify=False), bundled)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Tee QGISiin asennettava lisäosan zip tietopohjineen.")
    parser.add_argument("--ulos", type=Path, default=ROOT / "work", help="kansio, johon zip kirjoitetaan")
    args = parser.parse_args(argv)
    target = build_zip(args.ulos)
    problems = verify_zip(target)
    if problems:
        print("Paketin tietopohja ei ole eheä:\n" + "\n".join(problems), file=sys.stderr)
        return 1
    print(f"Lisäosan paketti: {target}")
    print("Asenna QGISissa: Lisäosat → Hallitse ja asenna lisäosia → Asenna ZIP-tiedostosta.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
