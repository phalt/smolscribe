import subprocess
import sys

from smolscribe import __version__


def test_version_flag_prints_the_package_version():
    result = subprocess.run(
        [sys.executable, "-m", "smolscribe", "--version"], capture_output=True, text=True, check=True
    )
    assert result.stdout.strip() == f"smolscribe {__version__}"
