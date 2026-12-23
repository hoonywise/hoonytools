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
    "libs/pk_designate_settings.json.bak": "{}",
    "tools/local.env": "KEY=value\n",
    "loaders/run.log": "log line\n",
    "loaders/run.log.1": "log line\n",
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
    # PyInstaller splits --add-data at a colon, which a folder name may contain outside Windows.
    root = tmp_path / ("project" if build_pkg.IS_WINDOWS else "release:2026")
    files = {**LOCAL_FILES, **RELEASE_FILES, "HoonyTools.pyw": "import keyring\n", "README.md": "readme\n"}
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


def test_exe_with_a_local_file_inside_fails_the_build_and_is_removed(project, monkeypatch, capsys):
    pytest.importorskip("PyInstaller")
    monkeypatch.setattr(build_pkg, "_files_to_skip", lambda folder, names: set())

    assert not build_pkg.cmd_exe(version="9.9.9")

    assert "contains local files: libs/config.ini" in capsys.readouterr().out
    assert not built_exe(project).exists()
    assert list((project / "dist").glob("*.zip")) == []


def test_exe_without_keyring_fails_the_build_and_is_removed(project, capsys):
    """Without this, a build machine that lacks keyring makes an EXE that cannot save passwords."""
    pytest.importorskip("PyInstaller")
    (project / "HoonyTools.pyw").write_text("print('hello')\n", encoding="utf-8")

    assert not build_pkg.cmd_exe(version="9.9.9")

    output = capsys.readouterr().out
    assert "keyring is not in the EXE" in output
    assert "pip install -r requirements.txt" in output
    assert not built_exe(project).exists()


def test_exe_check_copes_with_names_in_another_encoding(project, monkeypatch):
    pytest.importorskip("PyInstaller")
    (project / "assets" / "caf\u00e9.txt").write_text("asset\n", encoding="utf-8")
    monkeypatch.setenv("PYTHONIOENCODING", "cp1252")

    assert build_pkg.cmd_exe()


def test_a_link_to_a_local_file_is_not_staged(project, tmp_path):
    link = project / "assets" / "settings.txt"
    try:
        link.symlink_to(project / "libs" / "config.ini")
    except OSError:
        pytest.skip("this system does not allow symbolic links")

    build_pkg._stage_folders(tmp_path / "staging")

    assert not (tmp_path / "staging" / "assets" / "settings.txt").exists()


def test_local_files_never_reach_the_staging_folder_even_if_copying_fails(project, tmp_path, monkeypatch):
    real_copytree = build_pkg.shutil.copytree

    def copytree_failing_on_tools(src, dst, **kwargs):
        if src.name == "tools":
            raise OSError("copy failed")
        return real_copytree(src, dst, **kwargs)

    monkeypatch.setattr(build_pkg.shutil, "copytree", copytree_failing_on_tools)

    with pytest.raises(OSError, match="copy failed"):
        build_pkg._stage_folders(tmp_path / "staging")

    assert (tmp_path / "staging" / "libs" / "en_kjv.json").exists()
    assert not (tmp_path / "staging" / "libs" / "config.ini").exists()


def test_local_files_are_recognised_in_windows_style_names():
    names = ["libs\\config.ini", "libs\\en_kjv.json", "pandas\\tests\\setup.ini", "libs\\session.py"]

    assert build_pkg.find_local_files(names) == ["libs/config.ini"]
