import os
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parent.parent / "install.sh"
SH = "/bin/sh"

FAKE_UV = """#!/bin/sh
echo "$*" >> "$HOME/uv.log"
if [ "$1 $2" = "tool dir" ]; then echo "$HOME/.local/bin"; exit 0; fi
mkdir -p "$HOME/.local/bin"
printf '#!/bin/sh\\necho smolscribe 0.1.0\\n' > "$HOME/.local/bin/smolscribe"
chmod +x "$HOME/.local/bin/smolscribe"
"""

FAKE_CURL_SERVING_UV_INSTALLER = """#!/bin/sh
echo "$*" >> "$HOME/curl.log"
echo 'echo "UV_NO_MODIFY_PATH=$UV_NO_MODIFY_PATH" >> "$HOME/curl.log"'
echo 'mkdir -p "$HOME/.local/bin"'
echo 'cp "$HOME/fake-uv" "$HOME/.local/bin/uv"'
echo 'chmod +x "$HOME/.local/bin/uv"'
"""


def stub(folder: Path, name: str, body: str) -> None:
    path = folder / name
    path.write_text(body)
    path.chmod(0o755)


class FakeMac:
    def __init__(self, tmp_path: Path) -> None:
        self.stubs = tmp_path / "stubs"
        self.stubs.mkdir()
        self.home = tmp_path / "home"
        self.home.mkdir()
        (self.home / "fake-uv").write_text(FAKE_UV)
        self.state = {"os": "Darwin", "arch": "arm64", "macos": "15.5", "uid": "501", "uv": True, "brew": False}

    def __call__(self, *args: str, script: str | None = None, path_extra: str = "", **env: str):
        state = self.state
        stub(self.stubs, "uname", f'#!/bin/sh\n[ "$1" = -m ] && echo {state["arch"]} || echo {state["os"]}\n')
        stub(self.stubs, "sw_vers", f"#!/bin/sh\necho {state['macos']}\n")
        stub(self.stubs, "id", f"#!/bin/sh\necho {state['uid']}\n")
        stub(self.stubs, "curl", FAKE_CURL_SERVING_UV_INSTALLER)
        for name, present, body in (("uv", state["uv"], FAKE_UV), ("brew", state["brew"], "#!/bin/sh\n")):
            if present:
                stub(self.stubs, name, body)
            else:
                (self.stubs / name).unlink(missing_ok=True)
        path = f"{self.stubs}:/usr/bin:/bin{path_extra}"
        command = [SH, "-c", script, "install.sh", *args] if script else [SH, str(SCRIPT), *args]
        return subprocess.run(
            command,
            env={"HOME": str(self.home), "PATH": path, "SHELL": "/bin/zsh", **env},
            capture_output=True,
            text=True,
        )


@pytest.fixture
def mac(tmp_path: Path) -> FakeMac:
    return FakeMac(tmp_path)


def uv_calls(home: Path) -> list[str]:
    log = home / "uv.log"
    return log.read_text().splitlines() if log.exists() else []


@pytest.mark.parametrize(("os_name", "arch"), [("Linux", "x86_64"), ("Linux", "aarch64"), ("Darwin", "x86_64")])
def test_refuses_other_platforms(mac, os_name, arch):
    mac.state.update(os=os_name, arch=arch)
    result = mac()
    assert result.returncode == 1
    assert f"This system is {os_name} {arch}" in result.stderr
    assert uv_calls(mac.home) == []


@pytest.mark.parametrize("version", ["13.6", "14", "14.1", "14.1.2"])
def test_refuses_macos_before_14_2(mac, version):
    mac.state["macos"] = version
    result = mac()
    assert result.returncode == 1
    assert f"needs macOS 14.2 or later. This Mac has macOS {version}." in result.stderr
    assert uv_calls(mac.home) == []


@pytest.mark.parametrize("version", ["14.2", "14.10", "15", "27.2.1"])
def test_accepts_macos_from_14_2(mac, version):
    mac.state["macos"] = version
    assert mac().returncode == 0


def test_refuses_root(mac):
    mac.state["uid"] = "0"
    result = mac()
    assert result.returncode == 1
    assert "sudo" in result.stderr
    assert uv_calls(mac.home) == []


def test_installs_latest_with_python_3_12(mac):
    result = mac()
    assert result.returncode == 0, result.stderr
    assert uv_calls(mac.home)[0] == "tool install --upgrade --python 3.12 smolscribe"
    assert "smolscribe 0.1.0" in result.stdout
    assert "smolscribe doctor" in result.stdout


def test_second_run_upgrades_in_place(mac):
    mac()
    mac()
    installs = [call for call in uv_calls(mac.home) if call.startswith("tool install")]
    assert installs == ["tool install --upgrade --python 3.12 smolscribe"] * 2


@pytest.mark.parametrize("arg", ["0.2.0", "v0.2.0"])
def test_pins_a_version(mac, arg):
    assert mac(arg).returncode == 0
    assert uv_calls(mac.home)[0].endswith(" smolscribe==0.2.0")


@pytest.mark.parametrize("arg", ["v", "0.2.0; rm -rf ~", "1 2"])
def test_refuses_a_bad_version(mac, arg):
    result = mac(arg)
    assert result.returncode == 1
    assert "Not a version" in result.stderr
    assert uv_calls(mac.home) == []


def test_installs_from_smolscribe_source(mac):
    source = "git+https://github.com/phalt/smolscribe"
    assert mac(SMOLSCRIBE_SOURCE=source).returncode == 0
    assert uv_calls(mac.home)[0].endswith(f" {source}")


def test_refuses_version_and_source_together(mac):
    result = mac("0.2.0", SMOLSCRIBE_SOURCE="/src/smolscribe")
    assert result.returncode == 1
    assert "not both" in result.stderr


def test_installs_uv_without_changing_the_shell_profile(mac):
    mac.state["uv"] = False
    result = mac()
    assert result.returncode == 0, result.stderr
    curl_log = (mac.home / "curl.log").read_text().splitlines()
    assert curl_log == ["-LsSf https://astral.sh/uv/install.sh", "UV_NO_MODIFY_PATH=1"]
    assert "Running the official uv installer" in result.stdout
    assert f"Using uv: {mac.home}/.local/bin/uv" in result.stdout
    assert uv_calls(mac.home)[0] == "tool install --upgrade --python 3.12 smolscribe"


def test_prints_the_path_line_when_the_bin_folder_is_not_on_path(mac):
    result = mac()
    assert f"{mac.home}/.local/bin is not on your PATH." in result.stdout
    assert 'export PATH="$HOME/.local/bin:$PATH"' in result.stdout
    assert "~/.zshrc" in result.stdout


def test_prints_no_path_line_when_the_bin_folder_is_on_path(mac):
    result = mac(path_extra=f":{mac.home}/.local/bin")
    assert "PATH" not in result.stdout


def test_suggests_ollama_with_homebrew(mac):
    mac.state["brew"] = True
    assert "brew install ollama" in mac().stdout


def test_suggests_ollama_download_without_homebrew(mac):
    assert "https://ollama.com/download" in mac().stdout


def test_truncated_download_runs_nothing(mac):
    lines = SCRIPT.read_text().splitlines()
    assert lines[-1] == 'main "$@"'
    for cut in (len(lines) - 1, len(lines) // 2):
        result = mac(script="\n".join(lines[:cut]))
        assert result.stdout == ""
        assert uv_calls(mac.home) == []


def test_script_is_executable_and_posix():
    assert os.access(SCRIPT, os.X_OK)
    assert SCRIPT.read_text().startswith("#!/bin/sh\n")
