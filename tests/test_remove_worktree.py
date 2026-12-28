"""`scripts/remove_worktree.sh`: safe post-merge worktree cleanup.

The seam is the script's CLI against real temporary git repositories, so the tests pin the git
behaviour that matters — clean-tree refusal, squash-merge detection via a deleted remote branch,
and `--stale` selection — without depending on the checkout this suite runs in.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "remove_worktree.sh"


def git(cwd: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    result = subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
    )
    if check and result.returncode != 0:
        raise AssertionError(
            f"git {' '.join(args)} failed in {cwd}:\n{result.stdout}\n{result.stderr}"
        )
    return result


def run_script(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [str(SCRIPT), *args],
        cwd=repo,
        capture_output=True,
        text=True,
    )


@pytest.fixture
def repo(tmp_path: Path) -> tuple[Path, Path]:
    remote = tmp_path / "remote.git"
    git(tmp_path, "init", "--bare", "--initial-branch=main", str(remote))
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "--initial-branch=main")
    git(root, "config", "user.email", "test@example.com")
    git(root, "config", "user.name", "Test User")
    (root / "tests").mkdir()
    (root / "tests" / "conftest.py").write_text("# marker\n", encoding="utf-8")
    (root / "README.md").write_text("seed\n", encoding="utf-8")
    git(root, "add", ".")
    git(root, "commit", "-m", "seed")
    git(root, "remote", "add", "origin", str(remote))
    git(root, "push", "-u", "origin", "main")
    return root, remote


def add_pushed_worktree(
    repo: Path, remote: Path, branch: str, *, delete_remote: bool = True
) -> Path:
    path = repo.parent / f"{repo.name}-worktrees" / branch.replace("/", "-")
    path.parent.mkdir(parents=True, exist_ok=True)
    git(repo, "worktree", "add", "-b", branch, str(path), "origin/main")
    (path / f"{branch.replace('/', '-')}.txt").write_text("change\n", encoding="utf-8")
    git(path, "add", ".")
    git(path, "commit", "-m", f"work on {branch}")
    git(path, "push", "-u", "origin", branch)
    if delete_remote:
        # Simulate gh pr merge --delete-branch: remote branch disappears, while the local
        # remote-tracking ref and branch remain.
        git(remote, "update-ref", "-d", f"refs/heads/{branch}")
    return path


def branch_exists(repo: Path, branch: str) -> bool:
    result = git(repo, "show-ref", "--verify", "--quiet", f"refs/heads/{branch}", check=False)
    return result.returncode == 0


def test_script_exists_and_is_executable():
    assert SCRIPT.is_file(), f"missing {SCRIPT}"
    assert os.access(SCRIPT, os.X_OK), "remove_worktree.sh is not executable"


@pytest.mark.parametrize("by", ["branch", "path"])
def test_removes_a_clean_worktree_after_its_remote_branch_is_deleted(repo, by):
    root, remote = repo
    branch = "docs/example"
    path = add_pushed_worktree(root, remote, branch)

    result = run_script(root, branch if by == "branch" else str(path))

    assert result.returncode == 0, result.stdout + result.stderr
    assert not path.exists()
    assert not branch_exists(root, branch)
    assert str(path) not in git(root, "worktree", "list", "--porcelain").stdout


def test_refuses_a_dirty_worktree(repo):
    root, remote = repo
    branch = "docs/dirty"
    path = add_pushed_worktree(root, remote, branch)
    (path / "untracked.txt").write_text("do not lose me\n", encoding="utf-8")

    result = run_script(root, branch)

    assert result.returncode != 0
    assert "dirty" in (result.stdout + result.stderr).lower()
    assert path.exists()
    assert branch_exists(root, branch)


def test_refuses_a_branch_whose_remote_still_exists(repo):
    root, remote = repo
    branch = "docs/live"
    path = add_pushed_worktree(root, remote, branch, delete_remote=False)

    result = run_script(root, branch)

    assert result.returncode != 0
    assert "remote branch" in (result.stdout + result.stderr).lower()
    assert path.exists()
    assert branch_exists(root, branch)


def test_refuses_a_branch_with_unpushed_commits(repo):
    root, remote = repo
    branch = "docs/ahead"
    path = add_pushed_worktree(root, remote, branch)
    (path / "extra.txt").write_text("local only\n", encoding="utf-8")
    git(path, "add", ".")
    git(path, "commit", "-m", "unpushed")

    result = run_script(root, branch)

    assert result.returncode != 0
    assert "unpushed" in (result.stdout + result.stderr).lower()
    assert path.exists()
    assert branch_exists(root, branch)


def test_refuses_the_main_worktree_and_locked_worktrees(repo):
    root, remote = repo
    result = run_script(root, str(root))
    assert result.returncode != 0
    assert "main worktree" in (result.stdout + result.stderr).lower()

    branch = "docs/locked"
    path = add_pushed_worktree(root, remote, branch)
    git(root, "worktree", "lock", str(path))
    result = run_script(root, branch)
    assert result.returncode != 0
    assert "locked" in (result.stdout + result.stderr).lower()
    assert path.exists()
    assert branch_exists(root, branch)


def test_stale_sweep_removes_only_eligible_worktrees(repo):
    root, remote = repo
    eligible_a = add_pushed_worktree(root, remote, "docs/a")
    eligible_b = add_pushed_worktree(root, remote, "docs/b")
    live = add_pushed_worktree(root, remote, "docs/live", delete_remote=False)
    dirty = add_pushed_worktree(root, remote, "docs/dirty")
    (dirty / "untracked.txt").write_text("keep\n", encoding="utf-8")

    result = run_script(root, "--stale")

    assert result.returncode == 0, result.stdout + result.stderr
    assert not eligible_a.exists() and not branch_exists(root, "docs/a")
    assert not eligible_b.exists() and not branch_exists(root, "docs/b")
    assert live.exists() and branch_exists(root, "docs/live")
    assert dirty.exists() and branch_exists(root, "docs/dirty")
    assert "kept" in result.stdout.lower() or "skip" in result.stdout.lower()
