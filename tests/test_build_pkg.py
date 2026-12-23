"""Tests for build_pkg.py: nothing local to the build machine may reach a release."""

import sys
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import build_pkg

LOCAL_FILES = {
    "libs/config.ini": "[schema1]\nuser = scott\npassword = not-a-real-password\n",
    "libs/config.ini.bak": "[schema1]\npassword = not-a-real-password\n",
    "libs/pk_designate_settings.json": "{}",
    "tools/local.env": "KEY=value\n",
    "loaders/run.log": "log line\n",
}
RELEASE_FILES = {
    "libs/__init__.py": "",
    "libs/en_kjv.json": "{}",
    "loaders/__init__.py": "",
    "tools/__init__.py": "",
    "assets/readme.txt": "asset\n",
}


@pytest.fixture
def project(tmp_path, monkeypatch):
    """A small project laid out like HoonyTools, with local files on the build machine."""
    root = tmp_path / "project"
    files = {**LOCAL_FILES, **RELEASE_FILES, "HoonyTools.pyw": "print('hello')\n", "README.md": "readme\n"}
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    monkeypatch.setattr(build_pkg, "SOURCE_DIR", root)
    # The real one ends every process with "HoonyTools" in its command line.
    monkeypatch.setattr(build_pkg, "kill_running_processes", lambda: None)
    return root


def built_exe(root):
    name = "HoonyTools.exe" if build_pkg.IS_WINDOWS else "HoonyTools"
    return root / "dist" / name


def bundled_names(exe):
    readers = pytest.importorskip("PyInstaller.archive.readers")
    return {name.replace("\\", "/") for name in readers.CArchiveReader(str(exe)).toc}


def test_source_zip_leaves_out_local_files(project):
    assert build_pkg.cmd_package("9.9.9")

    with zipfile.ZipFile(project / "dist" / "HoonyTools_v9.9.9_python.zip") as zf:
        names = {name.removeprefix("HoonyTools/") for name in zf.namelist()}
    assert names & set(LOCAL_FILES) == set()
    assert set(RELEASE_FILES) <= names


def test_exe_leaves_out_local_files(project):
    pytest.importorskip("PyInstaller")

    assert build_pkg.cmd_exe()

    names = bundled_names(built_exe(project))
    assert names & set(LOCAL_FILES) == set()
    assert set(RELEASE_FILES) <= names


def test_exe_with_a_local_file_inside_fails_the_build_and_is_removed(project, monkeypatch):
    pytest.importorskip("PyInstaller")
    monkeypatch.setattr(build_pkg, "_clean_staging_dir", lambda staging: None)

    assert not build_pkg.cmd_exe(version="9.9.9")

    assert not built_exe(project).exists()
    assert list((project / "dist").glob("*.zip")) == []


def test_local_files_are_recognised_in_windows_style_names():
    names = ["libs\\config.ini", "libs\\en_kjv.json", "pandas\\tests\\setup.ini", "libs\\session.py"]

    assert build_pkg.find_local_files(names) == ["libs/config.ini"]
