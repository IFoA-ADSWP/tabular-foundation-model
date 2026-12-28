"""`scripts/remove_worktree.sh`: safe post-merge worktree cleanup.

The seam is the script's CLI against real temporary git repositories, so the tests pin the git
behaviour that matters — clean-tree refusal, squash-merge detection via a deleted remote branch,
and `--stale` selection — without depending on the checkout this suite runs in.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "remove_worktree.sh"


def _clean_env() -> dict[str, str]:
    env = dict(os.environ)
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR"):
        env.pop(name, None)
    return env


def git(cwd: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    result = subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        env=_clean_env(),
    )
    if check and result.returncode != 0:
        raise AssertionError(
            f"git {' '.join(args)} failed in {cwd}:\n{result.stdout}\n{result.stderr}"
        )
    return result


def run_script(repo: Path, *args: str, path: str | None = None) -> subprocess.CompletedProcess:
    env = _clean_env()
    if path is not None:
        env["PATH"] = path
    return subprocess.run(
        [str(SCRIPT), *args],
        cwd=repo,
        capture_output=True,
        text=True,
        env=env,
    )


def write_gh_stub(
    tmp_path: Path, output: str, args_file: Path | None = None
) -> str:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    lines = ["#!/bin/sh"]
    if args_file is not None:
        lines.append(f'printf "%s\\n" "$@" > "{args_file}"')
    lines.append(f"printf '%s\\n' '{output}'" if output else ":")
    gh = bin_dir / "gh"
    gh.write_text("\n".join(lines) + "\n", encoding="utf-8")
    gh.chmod(0o755)
    return f"{bin_dir}:{os.environ['PATH']}"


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
    (root / ".gitignore").write_text(".DS_Store\n", encoding="utf-8")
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


def test_removes_a_tree_carrying_ignored_macos_metadata(repo):
    root, remote = repo
    branch = "docs/macos"
    path = add_pushed_worktree(root, remote, branch)
    (path / ".DS_Store").write_text("finder metadata\n", encoding="utf-8")
    (path / "tests" / ".DS_Store").write_text("nested metadata\n", encoding="utf-8")

    result = run_script(root, branch)

    assert result.returncode == 0, result.stdout + result.stderr
    assert not path.exists()
    assert not branch_exists(root, branch)


def _git_wrapper(tmp_path: Path, body: str) -> str:
    real_git = shutil.which("git")
    assert real_git
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    wrapper = bin_dir / "git"
    wrapper.write_text(
        "#!/bin/sh\n"
        'if [ "$1" = "worktree" ] && [ "$2" = "remove" ]; then\n'
        f"{body}\n"
        "fi\n"
        f'exec "{real_git}" "$@"\n',
        encoding="utf-8",
    )
    wrapper.chmod(0o755)
    return f"{bin_dir}:{os.environ['PATH']}"


def test_falls_back_when_git_deregisters_then_leaves_the_directory(repo, tmp_path):
    root, remote = repo
    branch = "docs/race"
    path = add_pushed_worktree(root, remote, branch)
    real_git = shutil.which("git")
    assert real_git
    wrapper = _git_wrapper(
        tmp_path,
        f'  last=""\n'
        f'  for arg in "$@"; do last="$arg"; done\n'
        f'  "{real_git}" worktree remove "$last"\n'
        f'  mkdir -p "$last"\n'
        f'  printf metadata > "$last/.DS_Store"\n'
        f"  exit 1",
    )

    result = run_script(root, branch, path=wrapper)

    assert result.returncode == 0, result.stdout + result.stderr
    assert not path.exists()
    assert not branch_exists(root, branch)


def test_refuses_when_git_worktree_remove_fails_but_the_tree_is_still_registered(repo, tmp_path):
    root, remote = repo
    branch = "docs/race-fail"
    path = add_pushed_worktree(root, remote, branch)
    wrapper = _git_wrapper(tmp_path, "  exit 1")

    result = run_script(root, branch, path=wrapper)

    assert result.returncode != 0
    assert "could not remove the registered worktree" in result.stderr
    assert path.exists()
    assert branch_exists(root, branch)
    assert str(path) in git(root, "worktree", "list", "--porcelain").stdout


def test_removes_a_locally_merged_branch_ancestor_when_named_explicitly(repo):
    root, remote = repo
    branch = "docs/local"
    path = root.parent / f"{root.name}-worktrees" / branch.replace("/", "-")
    path.parent.mkdir(parents=True, exist_ok=True)
    git(root, "worktree", "add", "-b", branch, str(path), "origin/main")
    (path / "local.txt").write_text("local work\n", encoding="utf-8")
    git(path, "add", ".")
    git(path, "commit", "-m", "local work")
    git(root, "merge", "--ff-only", branch)
    git(root, "push", "origin", "main")

    result = run_script(root, branch)

    assert result.returncode == 0, result.stdout + result.stderr
    assert not path.exists()
    assert not branch_exists(root, branch)


def test_stale_sweep_keeps_a_fresh_unstarted_unpushed_worktree(repo):
    root, _remote = repo
    branch = "docs/fresh"
    path = root.parent / f"{root.name}-worktrees" / branch.replace("/", "-")
    path.parent.mkdir(parents=True, exist_ok=True)
    git(root, "worktree", "add", "-b", branch, str(path), "origin/main")

    result = run_script(root, "--stale")

    assert result.returncode == 0, result.stdout + result.stderr
    assert path.exists()
    assert branch_exists(root, branch)
    assert f"kept: {path}" in result.stdout


def test_removes_when_tracking_ref_was_pruned_but_gh_confirms_a_merged_pr(repo, tmp_path):
    root, remote = repo
    branch = "docs/pruned"
    path = add_pushed_worktree(root, remote, branch)
    head = git(root, "rev-parse", f"refs/heads/{branch}").stdout.strip()
    git(root, "update-ref", "-d", f"refs/remotes/origin/{branch}")
    args_file = tmp_path / "gh-args"
    path_env = write_gh_stub(tmp_path, head, args_file)

    result = run_script(root, branch, path=path_env)

    assert result.returncode == 0, result.stdout + result.stderr
    assert not path.exists()
    assert not branch_exists(root, branch)
    args = args_file.read_text(encoding="utf-8").splitlines()
    assert "merged" in args and "--head" in args and branch in args


def test_pruned_tracking_fallback_refuses_local_commits_after_the_merged_pr(repo, tmp_path):
    root, remote = repo
    branch = "docs/pruned-ahead"
    path = add_pushed_worktree(root, remote, branch)
    merged_head = git(root, "rev-parse", f"refs/heads/{branch}").stdout.strip()
    git(root, "update-ref", "-d", f"refs/remotes/origin/{branch}")
    (path / "later.txt").write_text("unpushed work\n", encoding="utf-8")
    git(path, "add", ".")
    git(path, "commit", "-m", "local commit after the merged PR")

    result = run_script(root, branch, path=write_gh_stub(tmp_path, merged_head))

    assert result.returncode != 0
    assert "not in the merged PR head" in (result.stdout + result.stderr)
    assert path.exists()
    assert branch_exists(root, branch)


def test_pruned_tracking_fallback_refuses_when_gh_has_no_merged_pr(repo, tmp_path):
    root, remote = repo
    branch = "docs/pruned-unmerged"
    path = add_pushed_worktree(root, remote, branch)
    git(root, "update-ref", "-d", f"refs/remotes/origin/{branch}")

    result = run_script(root, branch, path=write_gh_stub(tmp_path, ""))

    assert result.returncode != 0
    assert "no merged PR confirmed" in (result.stdout + result.stderr)
    assert path.exists()
    assert branch_exists(root, branch)


def test_refuses_a_detached_worktree(repo):
    root, _remote = repo
    path = root.parent / f"{root.name}-worktrees" / "detached"
    path.parent.mkdir(parents=True, exist_ok=True)
    git(root, "worktree", "add", "--detach", str(path), "origin/main")

    result = run_script(root, str(path))

    assert result.returncode != 0
    assert "detached" in (result.stdout + result.stderr).lower()
    assert path.exists()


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
    assert f"kept: {live} (remote branch origin/docs/live still exists)" in result.stdout
    assert f"kept: {dirty} (dirty)" in result.stdout
