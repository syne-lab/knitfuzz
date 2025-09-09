import functools
import os
import sys
import zipfile
from pathlib import Path
from typing import TypedDict

import requests

from knitsock.utils import get_project_root


class Asset(TypedDict):
    name: str
    browser_download_url: str


class Release(TypedDict):
    name: str
    tag_name: str
    assets: list[Asset]


def latest_release() -> Release:
    res = requests.get(
        "https://api.github.com/repos/clangd/clangd/releases/latest", timeout=5
    )
    if not res.ok:
        raise Exception("Failed to fetch latest release")
    return res.json()


def choose_assets(release: Release) -> Asset:
    variants = {
        "win32": "windows",
        "linux": "linux",
        "darwin": "mac",
    }
    variant = variants[sys.platform]
    if variant:
        substr = "clangd-" + variant
        asset_filter = filter(lambda x: x["name"].find(substr) >= 0, release["assets"])
        asset = list(asset_filter)
        if len(asset) > 0:
            return asset[0]
    raise Exception(f"Failed to find asset for platform {sys.platform}")


def install(release: Release, asset: Asset):
    clangd_dir = os.path.join(get_project_root(), "clangd")
    os.makedirs(clangd_dir, exist_ok=True)
    extract_root = os.path.join(clangd_dir, release["tag_name"])
    if os.path.exists(extract_root) and try_find_executable(
        list(Path(extract_root).rglob("*"))
    ):
        return os.path.join(
            extract_root, find_executable(list(Path(extract_root).rglob("*")))
        )
    with open(os.path.join(clangd_dir, asset["name"]), "wb") as f:
        res = requests.get(asset["browser_download_url"])
        if not res.ok:
            raise Exception("Failed to download asset")
        f.write(res.content)
    with zipfile.ZipFile(os.path.join(clangd_dir, asset["name"]), "r") as zip_ref:
        zip_ref.extractall(extract_root)
        executable = find_executable(zip_ref.namelist())
    os.remove(os.path.join(clangd_dir, asset["name"]))
    clangdPath = os.path.join(extract_root, executable)
    os.chmod(clangdPath, 0o755)
    return clangdPath


def try_find_executable(paths: list[str]) -> bool:
    filename = "clangd.exe" if sys.platform == "win32" else "clangd"
    return any(os.path.basename(path) == filename for path in paths)


def find_executable(paths: list[str]) -> str:
    filename = "clangd.exe" if sys.platform == "win32" else "clangd"
    for path in paths:
        if os.path.basename(path) == filename:
            return path
    raise Exception(f"Failed to find executable {filename}")


@functools.cache
def install_latest():
    release = latest_release()
    asset = choose_assets(release)
    return install(release, asset)


if __name__ == "__main__":
    print(install_latest())
