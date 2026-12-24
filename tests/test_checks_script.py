import os
import subprocess
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).parent.parent / "scripts"
ZERO = "0" * 40
FAKE_MAKE = '#!/bin/sh\necho "$*" >> "$MAKE_LOG"\neval "$DURING_CHECKS"\n'


class Repo:
    def __init__(self, tmp_path: Path) -> None:
        self.path = tmp_path / "repo"
        self.log = tmp_path / "make.log"
        bin_dir = tmp_path / "bin"
        bin_dir.mkdir()
        (bin_dir / "make").write_text(FAKE_MAKE)
        (bin_dir / "make").chmod(0o755)
        # Git sets GIT_DIR for a hook, and these tests run in the pre-push hook.
        clean = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        self.env = clean | {
            "PATH": f"{bin_dir}:{os.environ['PATH']}",
            "MAKE_LOG": str(self.log),
            "DURING_CHECKS": "",
            "GIT_CONFIG_GLOBAL": os.devnull,
        }
        self.path.mkdir()
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "Paul")
        self.git("config", "user.email", "paul@example.com")
        self.commit("first")

    def git(self, *args: str) -> str:
        out = subprocess.run(["git", *args], cwd=self.path, env=self.env, capture_output=True, text=True, check=True)
        return out.stdout.strip()

    def commit(self, name: str) -> str:
        (self.path / name).write_text(name)
        self.git("add", name)
        self.git("commit", "-q", "-m", name)
        return self.git("rev-parse", "HEAD")

    def push(self, sha: str, ref: str = "refs/heads/main") -> subprocess.CompletedProcess[str]:
        line = f"refs/heads/main {sha} {ref} {ZERO}\n"
        hook = SCRIPTS / "hooks" / "pre-push"
        return subprocess.run(["sh", hook], cwd=self.path, env=self.env, input=line, capture_output=True, text=True)

    def check(self, during: str = "") -> int:
        env = self.env | {"DURING_CHECKS": during}
        return subprocess.run(["sh", SCRIPTS / "check.sh"], cwd=self.path, env=env, capture_output=True).returncode

    def runs(self) -> list[str]:
        lines = self.log.read_text().splitlines() if self.log.exists() else []
        self.log.unlink(missing_ok=True)
        return lines


@pytest.fixture
def repo(tmp_path: Path) -> Repo:
    return Repo(tmp_path)


def test_a_push_runs_the_checks_and_stops_when_they_fail(repo: Repo):
    sha = repo.git("rev-parse", "HEAD")
    assert repo.push(sha).returncode == 0
    assert repo.runs() == ["check"]
    repo.env["DURING_CHECKS"] = "exit 1"
    assert repo.push(sha).returncode != 0


def test_a_commit_that_passed_does_not_run_the_checks_again(repo: Repo):
    assert repo.check() == 0
    assert repo.runs() == ["check-fast check-slow"]
    assert repo.push(repo.git("rev-parse", "HEAD")).returncode == 0
    assert repo.runs() == []
    assert repo.push(repo.commit("second")).returncode == 0
    assert repo.runs() == ["check"]


@pytest.mark.parametrize(
    "during",
    ["exit 1", "echo x > new", "echo x > new && git add new && git commit -qm new"],
    ids=["failed", "edited", "committed"],
)
def test_checks_that_did_not_test_the_commit_do_not_count(repo: Repo, during: str):
    repo.check(during)
    repo.runs()
    repo.git("clean", "-fdq")
    repo.push(repo.git("rev-parse", "HEAD"))
    assert repo.runs() == ["check"]


def test_a_push_stops_when_the_working_tree_is_not_the_pushed_commit(repo: Repo):
    first = repo.git("rev-parse", "HEAD")
    second = repo.commit("second")
    assert "switch to the branch" in repo.push(first).stderr
    (repo.path / "forgotten.py").write_text("")
    assert "new files" in repo.push(second).stderr
    assert repo.runs() == []


@pytest.mark.parametrize(
    ("sha", "ref"), [("1" * 40, "refs/tags/v1.0.0"), ("1" * 40, "refs/heads/gh-pages"), (ZERO, "refs/heads/old")]
)
def test_tags_docs_and_deletes_do_not_run_the_checks(repo: Repo, sha: str, ref: str):
    assert repo.push(sha, ref).returncode == 0
    assert repo.runs() == []
