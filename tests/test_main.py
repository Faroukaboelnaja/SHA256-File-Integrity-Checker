import hashlib
import json
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import main  # noqa: E402


def make_baseline(tmp_path, folder):
    baseline_path = tmp_path / "baseline.json"
    assert main.main(["baseline", str(folder), "--baseline", str(baseline_path)]) == 0
    return baseline_path


def test_unchanged_files(tmp_path, capsys):
    folder = tmp_path / "watch"
    folder.mkdir()
    (folder / "alpha.txt").write_text("alpha", encoding="utf-8")
    (folder / "beta.txt").write_text("beta", encoding="utf-8")
    baseline = make_baseline(tmp_path, folder)

    capsys.readouterr()
    result = main.main(["check", str(folder), "--baseline", str(baseline)])
    output = capsys.readouterr().out

    assert result == 0
    assert "ADDED (0)" in output
    assert "MODIFIED (0)" in output
    assert "DELETED (0)" in output
    assert "UNCHANGED: 2 file(s)" in output


def test_added_file(tmp_path, capsys):
    folder = tmp_path / "watch"
    folder.mkdir()
    (folder / "original.txt").write_text("original", encoding="utf-8")
    baseline = make_baseline(tmp_path, folder)
    (folder / "new_file.txt").write_text("brand new", encoding="utf-8")

    capsys.readouterr()
    result = main.main(["check", str(folder), "--baseline", str(baseline)])
    output = capsys.readouterr().out

    assert result == 0
    assert "ADDED (1)" in output
    assert "  - new_file.txt" in output
    assert "MODIFIED (0)" in output
    assert "DELETED (0)" in output


def test_modified_file(tmp_path, capsys):
    folder = tmp_path / "watch"
    folder.mkdir()
    target = folder / "document.txt"
    target.write_text("first version", encoding="utf-8")
    baseline = make_baseline(tmp_path, folder)
    target.write_text("second version", encoding="utf-8")

    capsys.readouterr()
    result = main.main(["check", str(folder), "--baseline", str(baseline)])
    output = capsys.readouterr().out

    assert result == 0
    assert "ADDED (0)" in output
    assert "MODIFIED (1)" in output
    assert "  - document.txt" in output
    assert "DELETED (0)" in output


def test_deleted_file(tmp_path, capsys):
    folder = tmp_path / "watch"
    folder.mkdir()
    kept = folder / "kept.txt"
    removed = folder / "removed.txt"
    kept.write_text("keep me", encoding="utf-8")
    removed.write_text("delete me", encoding="utf-8")
    baseline = make_baseline(tmp_path, folder)
    removed.unlink()

    capsys.readouterr()
    result = main.main(["check", str(folder), "--baseline", str(baseline)])
    output = capsys.readouterr().out

    assert result == 0
    assert "ADDED (0)" in output
    assert "MODIFIED (0)" in output
    assert "DELETED (1)" in output
    assert "  - removed.txt" in output
    assert "UNCHANGED: 1 file(s)" in output


def test_nested_subfolder_scanning(tmp_path):
    folder = tmp_path / "watch"
    nested = folder / "level1" / "level2"
    nested.mkdir(parents=True)
    top_file = folder / "top.txt"
    nested_file = nested / "deep.txt"
    top_file.write_text("top", encoding="utf-8")
    nested_file.write_text("deep content", encoding="utf-8")

    results = main.scan_folder(folder)

    assert set(results) == {"top.txt", "level1/level2/deep.txt"}
    expected = hashlib.sha256(b"deep content").hexdigest()
    assert results["level1/level2/deep.txt"]["hash"] == expected
    assert results["level1/level2/deep.txt"]["status"] == "OK"


def test_baseline_uses_relative_paths_and_detects_nested_changes(
    tmp_path, capsys
):
    folder = tmp_path / "watch"
    nested = folder / "sub"
    nested.mkdir(parents=True)
    (folder / "root.txt").write_text("root", encoding="utf-8")
    (nested / "child.txt").write_text("child", encoding="utf-8")
    baseline = make_baseline(tmp_path, folder)

    data = json.loads(baseline.read_text(encoding="utf-8"))
    assert set(data["files"]) == {"root.txt", "sub/child.txt"}
    assert all(not Path(name).is_absolute() for name in data["files"])

    (nested / "child.txt").write_text("changed child", encoding="utf-8")
    (nested / "new.txt").write_text("new", encoding="utf-8")

    capsys.readouterr()
    result = main.main(["check", str(folder), "--baseline", str(baseline)])
    output = capsys.readouterr().out

    assert result == 0
    assert "  - sub/new.txt" in output
    assert "  - sub/child.txt" in output
    assert "ADDED (1)" in output
    assert "MODIFIED (1)" in output
    assert "DELETED (0)" in output


def test_sha1_educational_support(tmp_path):
    folder = tmp_path / "watch"
    folder.mkdir()
    target = folder / "sample.txt"
    target.write_text("sha1 example", encoding="utf-8")

    results = main.scan_folder(folder, algorithm="sha1")

    expected = hashlib.sha1(b"sha1 example").hexdigest()
    assert results["sample.txt"]["hash"] == expected
    assert len(results["sample.txt"]["hash"]) == 40


def test_compare_snapshots_categories():
    previous = {"same.txt": "aaa", "changed.txt": "bbb", "gone.txt": "ccc"}
    current = {"same.txt": "aaa", "changed.txt": "zzz", "added.txt": "ddd"}

    changes = main.compare_snapshots(previous, current)

    assert changes == {
        "added": ["added.txt"],
        "modified": ["changed.txt"],
        "deleted": ["gone.txt"],
        "unchanged": ["same.txt"],
    }


def test_missing_folder_returns_error(tmp_path, capsys):
    missing = tmp_path / "does_not_exist"
    result = main.main(["baseline", str(missing)])
    output = capsys.readouterr().out

    assert result == 1
    assert "Scan could not start" in output
