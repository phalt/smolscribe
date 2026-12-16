"""Makes the real app run as on a supported Linux machine, on any machine. The Linux tests in test_real_app.py put
this folder first on PYTHONPATH, so Python imports it at start. Remove it when L8 turns Linux on.
"""

from dataclasses import replace

from smolscribe import platform

platform.PROFILES[platform.machine()] = replace(platform.LINUX, supported=True)
