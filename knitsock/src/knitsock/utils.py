import functools
import subprocess
from pathlib import Path


@functools.cache
def get_project_root() -> Path:
    return Path(__file__).parent.parent.parent


def get_git_revision_hash() -> str:
    return subprocess.check_output(["git", "rev-parse", "HEAD"]).decode("ascii").strip()
