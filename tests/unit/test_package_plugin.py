"""The installable plugin zip carries the knowledge base, and the plugin finds it there."""

import zipfile

from kaavamaaraysavustaja.knowledge import manifest
from tools import package_plugin


def test_zip_contains_package_and_verified_knowledge(tmp_path):
    target = package_plugin.build_zip(tmp_path)
    assert target.name == f"kaavamaaraysavustaja-{package_plugin.plugin_version()}.zip"
    names = zipfile.ZipFile(target).namelist()
    assert "kaavamaaraysavustaja/metadata.txt" in names
    assert "kaavamaaraysavustaja/__init__.py" in names
    assert "kaavamaaraysavustaja/tietopohja/manifest.yaml" in names
    assert not [n for n in names if "__pycache__" in n or n.endswith(".pyc")]
    assert package_plugin.verify_zip(target) == []


def test_knowledge_dir_prefers_bundled_copy(tmp_path, monkeypatch):
    monkeypatch.delenv(manifest.ENV_KNOWLEDGE_DIR, raising=False)
    package = tmp_path / "kaavamaaraysavustaja"
    (package / "knowledge").mkdir(parents=True)
    fake_module = package / "knowledge" / "manifest.py"
    fake_module.write_text("")
    monkeypatch.setattr(manifest, "__file__", str(fake_module))
    assert manifest.knowledge_dir() == tmp_path / "knowledge"
    bundled = package / manifest.BUNDLED_DIR
    bundled.mkdir()
    (bundled / manifest.MANIFEST_NAME).write_text("tietopohja: x\n")
    assert manifest.knowledge_dir() == bundled
