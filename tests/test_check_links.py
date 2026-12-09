"""Regression tests for case-exact Markdown link resolution against the Git index."""

import subprocess
from pathlib import Path

from scripts.check_links import broken_links


def test_broken_links_uses_case_exact_tracked_paths(tmp_path: Path, monkeypatch) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)

    (repo / "docs" / "assets").mkdir(parents=True)
    (repo / "docs" / "guide.md").write_text("Guide content\n", encoding="utf-8")
    (repo / "docs" / "top10.md").write_text("Top ten\n", encoding="utf-8")
    (repo / "docs" / "assets" / "README.md").write_text("Assets\n", encoding="utf-8")
    (repo / "README.md").write_text(
        "[existing](docs/guide.md)\n"
        "[missing](docs/missing.md)\n"
        "[wrong case](docs/Top10.md)\n"
        "[directory](docs/assets/)\n"
        "[external](https://example.com/docs)\n"
        "[anchor](#overview)\n",
        encoding="utf-8",
    )
    subprocess.run(["git", "add", "README.md", "docs"], cwd=repo, check=True)
    monkeypatch.chdir(repo)

    assert broken_links() == [
        "README.md:2: docs/missing.md -> docs/missing.md",
        "README.md:3: docs/Top10.md -> docs/Top10.md",
    ]
