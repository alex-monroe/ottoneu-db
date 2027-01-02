"""deploy/droplet/auto-deploy.sh, run against throwaway git repos with the
system commands (systemctl, flock, npm, pip) stubbed."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

DROPLET = Path(__file__).resolve().parents[2] / "deploy" / "droplet"


def git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false", *args],
        cwd=cwd, check=True, capture_output=True, text=True,
    ).stdout.strip()


def stub(path: Path, body: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"#!/bin/sh\n{body}\n")
    path.chmod(0o755)


class Droplet:
    def __init__(self, tmp: Path):
        self.tmp, self.main, self.repo = tmp, tmp / "main", tmp / "droplet"
        self.units, self.bin, self.calls = tmp / "units", tmp / "bin", tmp / "calls"
        self.main.mkdir()
        git(self.main, "init", "-q", "-b", "main")
        shutil.copytree(DROPLET, self.main / "deploy" / "droplet")
        (self.main / ".gitignore").write_text("venv\nnode_modules\n")
        (self.main / "pyproject.toml").write_text("v1")
        (self.main / "web").mkdir()
        (self.main / "web" / "package-lock.json").write_text("v1")
        self.commit("first")
        git(tmp, "clone", "-q", str(self.main), str(self.repo))

        self.units.mkdir()
        self.install_units()
        self.calls.write_text("")
        (self.repo / "web" / "node_modules").mkdir()
        self.worm("inactive")
        stub(self.bin / "flock", "exit 0")
        stub(self.bin / "sleep", "exit 0")
        stub(self.bin / "npm", f'echo npm >> "{self.calls}"')
        stub(self.repo / "venv" / "bin" / "pip", f'echo pip >> "{self.calls}"')

    def commit(self, message: str) -> None:
        git(self.main, "add", "-A")
        git(self.main, "commit", "-q", "-m", message)

    def install_units(self) -> None:
        for unit in [*self.main.glob("deploy/droplet/*.service"), *self.main.glob("deploy/droplet/*.timer")]:
            shutil.copy(unit, self.units)

    def worm(self, state: str) -> None:
        stub(self.bin / "systemctl", f"echo {state}")

    def deploy(self) -> subprocess.CompletedProcess:
        self.calls.write_text("")
        return subprocess.run(
            [str(self.repo / "deploy" / "droplet" / "auto-deploy.sh")], capture_output=True, text=True,
            env={**os.environ, "PATH": f"{self.bin}:{os.environ['PATH']}",
                 "DEPLOY_UNIT_DIR": str(self.units), "DEPLOY_LOCK": str(self.tmp / "lock")},
        )

    def installs(self) -> list[str]:
        return self.calls.read_text().split()

    def current(self) -> bool:
        return git(self.repo, "rev-parse", "HEAD") == git(self.main, "rev-parse", "HEAD")


@pytest.fixture
def droplet(tmp_path: Path) -> Droplet:
    d = Droplet(tmp_path)
    assert d.deploy().returncode == 0  # the first run records the dependency stamps
    return d


def test_pulls_new_commits_without_reinstalling(droplet: Droplet):
    (droplet.main / "code.py").write_text("new")
    droplet.commit("change code")
    result = droplet.deploy()
    assert result.returncode == 0, result.stderr
    assert droplet.current() and "change code" in result.stdout
    assert droplet.installs() == []


@pytest.mark.parametrize("state", ["activating", "active", "deactivating"])
def test_waits_while_the_worm_is_running(droplet: Droplet, state: str):
    (droplet.main / "code.py").write_text("new")
    droplet.commit("change code")
    droplet.worm(state)
    assert droplet.deploy().returncode == 0
    assert not droplet.current()
    droplet.worm("failed")  # a loop that died is not running
    assert droplet.deploy().returncode == 0
    assert droplet.current()


@pytest.mark.parametrize("path,tool", [("pyproject.toml", "pip"), ("web/package-lock.json", "npm")])
def test_reinstalls_only_what_changed(droplet: Droplet, path: str, tool: str):
    (droplet.main / path).write_text("v2")
    droplet.commit("bump")
    assert droplet.deploy().returncode == 0
    assert droplet.installs() == [tool]
    droplet.deploy()
    assert droplet.installs() == []


def test_retries_a_failed_install(droplet: Droplet):
    stub(droplet.bin / "npm", "exit 1")
    (droplet.main / "web" / "package-lock.json").write_text("v2")
    droplet.commit("bump")
    assert droplet.deploy().returncode != 0
    stub(droplet.bin / "npm", f'echo npm >> "{droplet.calls}"')
    assert droplet.deploy().returncode == 0
    assert droplet.installs() == ["npm"]


def test_fails_until_a_changed_unit_is_installed(droplet: Droplet):
    unit = droplet.main / "deploy" / "droplet" / "ottoneu-live-worm.service"
    unit.write_text(unit.read_text() + "# changed\n")
    droplet.commit("change unit")
    for _ in range(2):
        result = droplet.deploy()
        assert result.returncode != 0
        assert "ottoneu-live-worm.service" in result.stdout
    assert droplet.current()
    droplet.install_units()
    assert droplet.deploy().returncode == 0


def test_refuses_to_merge_when_the_droplet_has_its_own_commit(droplet: Droplet):
    (droplet.repo / "local.py").write_text("local")
    git(droplet.repo, "add", "-A")
    git(droplet.repo, "commit", "-q", "-m", "local")
    (droplet.main / "code.py").write_text("new")
    droplet.commit("change code")
    assert droplet.deploy().returncode != 0
    assert (droplet.repo / "local.py").exists() and not droplet.current()
