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
from collections.abc import Iterable, Iterator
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


def chosen(releases: Iterable[dict]) -> dict[str, tuple[str, dict]]:
    """Each platform's file from the newest release that holds one, as (tag, file). Read newest first and no further than
    it must be: the release marked latest can hold no program, and Intel Macs were dropped after some older one."""
    found: dict[str, tuple[str, dict]] = {}
    for release in releases:
        files = {a["name"]: a for a in release["assets"]}
        for platform, ending in FILES.items():
            held = files.get(f"llama-{release['tag_name']}-bin-{ending}")
            if held and platform not in found:
                found[platform] = (release["tag_name"], held)
        if len(found) == len(FILES):
            return found
    raise SystemExit(f"No release read holds a file for: {', '.join(p for p in FILES if p not in found)}")


def listed(tag: str = "") -> Iterator[dict]:
    if tag:
        with get(f"{API}/tags/{tag}") as r:
            yield json.load(r)
    for page in range(1, 0 if tag else 11):  # GitHub lists the newest thousand
        with get(f"{API}?per_page=100&page={page}") as r:
            yield from json.load(r)


def hashed(tag: str, file: dict, platform: str) -> dict:
    """The file fetched whole: its hash and size here must be the ones GitHub publishes."""
    digest, size = hashlib.sha256(), 0
    with get(file["browser_download_url"]) as r:
        while chunk := r.read(1 << 20):
            digest.update(chunk)
            size += len(chunk)
    if file.get("digest") != f"sha256:{digest.hexdigest()}" or size != file["size"]:
        raise SystemExit(f"{file['name']}: hashed {digest.hexdigest()} over {size} bytes, GitHub says {file.get('digest')} over {file['size']}")
    return {
        "version": tag, "url": file["browser_download_url"], "sha256": digest.hexdigest(), "size": size,
        "unpack": "zip" if file["name"].endswith(".zip") else "tar",
        "binary": "llama-server.exe" if platform.startswith("windows") else "llama-server",
    }


def pins(tag: str = "") -> dict:
    files = chosen(listed(tag))
    return {"source": "ggml-org/llama.cpp", "licence": "MIT", "assets": {p: hashed(*files[p], p) for p in FILES}}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tag", default="")
    parser.add_argument("--out", type=Path, default=PINS)
    args = parser.parse_args()
    args.out.write_text(json.dumps(pins(args.tag), indent=2) + "\n", encoding="utf-8")
    print(args.out.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
