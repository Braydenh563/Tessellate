"""Pin a llama.cpp release for Settings' one-click llama-server (`src/tessellate/data/llama_server.json`).

    python scripts/pin_llama_server.py [--tag b7000] [--out pins.json]     (needs github.com)

Every platform's file is fetched whole and hashed here, and the hash must also be the one GitHub publishes for it.
`packaging/device_check.py llama-server` then downloads and starts the pinned program as the app does; the pins are
committed only after that passed on Linux, macOS and Windows.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import urllib.request
from pathlib import Path

PINS = Path(__file__).resolve().parents[1] / "src" / "tessellate" / "data" / "llama_server.json"
API = "https://api.github.com/repos/ggml-org/llama.cpp/releases"
#: platform_key(): the release file's name after `llama-<tag>-bin-`. Vulkan where it is built: it runs on any
#: maker's graphics card and carries the processor's code too, for a computer without one.
FILES = {
    "windows-x86_64": "win-vulkan-x64.zip",
    "windows-arm64": "win-cpu-arm64.zip",
    "macos-arm64": "macos-arm64.tar.gz",
    "macos-x86_64": "macos-x64.tar.gz",
    "linux-x86_64": "ubuntu-vulkan-x64.tar.gz",
    "linux-aarch64": "ubuntu-arm64.tar.gz",
}


def get(url: str):  # noqa: ANN201
    asked = urllib.request.Request(url)
    if url.startswith(API) and os.environ.get("GH_TOKEN"):
        asked.add_header("Authorization", f"Bearer {os.environ['GH_TOKEN']}")
    return urllib.request.urlopen(asked, timeout=120)  # noqa: S310 - https, both hosts named above


def chosen(releases: list[dict]) -> dict:
    """The newest release with every platform's file: the one marked latest can hold a pointer to a nightly and no program."""
    for release in releases:
        names = {a["name"] for a in release["assets"]}
        if all(f"llama-{release['tag_name']}-bin-{ending}" in names for ending in FILES.values()):
            return release
    seen = "; ".join(f"{r['tag_name']}: {', '.join(sorted(a['name'] for a in r['assets']))}" for r in releases[:3])
    raise SystemExit(f"None of {len(releases)} releases has every file. {seen}")


def pins(tag: str = "") -> dict:
    with get(API + (f"/tags/{tag}" if tag else "?per_page=40")) as r:
        found = json.load(r)
    release = chosen([found] if tag else found)
    tag, files = release["tag_name"], {a["name"]: a for a in release["assets"]}
    assets = {}
    for platform, ending in FILES.items():
        name = f"llama-{tag}-bin-{ending}"
        digest, size = hashlib.sha256(), 0
        with get(files[name]["browser_download_url"]) as r:
            while chunk := r.read(1 << 20):
                digest.update(chunk)
                size += len(chunk)
        said = files[name].get("digest") or ""
        if said != f"sha256:{digest.hexdigest()}" or size != files[name]["size"]:
            raise SystemExit(f"{name}: hashed {digest.hexdigest()} over {size} bytes, GitHub says {said} over {files[name]['size']}")
        assets[platform] = {
            "url": files[name]["browser_download_url"], "sha256": digest.hexdigest(), "size": size,
            "unpack": "zip" if name.endswith(".zip") else "tar",
            "binary": "llama-server.exe" if platform.startswith("windows") else "llama-server",
        }
    return {"version": tag, "source": "ggml-org/llama.cpp", "licence": "MIT", "assets": assets}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tag", default="")
    parser.add_argument("--out", type=Path, default=PINS)
    args = parser.parse_args()
    args.out.write_text(json.dumps(pins(args.tag), indent=2) + "\n", encoding="utf-8")
    print(args.out.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
