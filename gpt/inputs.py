"""GPT | Resolve an immutable set of input files, with no edits to sibling projects."""
import argparse
import hashlib
import json
import os
import subprocess
import time
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import URLError

HERE = Path(__file__).resolve().parent
MANIFEST = json.loads((HERE / "input_files.json").read_text(encoding="utf-8"))
REF = MANIFEST["ref"]
REPO = "hakimwsu/spring-2027"


def valid(data, item):
    # Same byte identity as git hash-object, including the Git blob header.
    header = b"blob %d\0" % len(data)
    return (len(data) == item["size"] and
            hashlib.sha1(header + data, usedforsecurity=False).hexdigest() == item["sha"])


def resolve(cache, allow_download=False, checkout=HERE.parent, manifest=MANIFEST):
    """Try the cache, an exact local copy, Git history, then optional public download."""
    cache = cache.resolve()
    if cache == checkout.resolve():
        raise ValueError("Use a separate cache directory")
    ref = manifest["ref"]
    for item in manifest["files"]:
        path = item["path"]
        target, original = cache / path, checkout / path
        if target.exists():
            if not valid(target.read_bytes(), item):
                raise ValueError(f"Unexpected bytes in {target}. Choose a fresh cache.")
            continue
        data = original.read_bytes() if original.is_file() else b""
        if not valid(data, item) and (checkout / ".git").exists():
            try:
                data = subprocess.run(["git", "show", f"{ref}:{path}"], cwd=checkout,
                                      capture_output=True, check=True).stdout
            except (FileNotFoundError, subprocess.CalledProcessError):
                data = b""
        if not valid(data, item):
            if not allow_download:
                raise FileNotFoundError(f"Missing {path}. Run with --download once.")
            url = f"https://raw.githubusercontent.com/{REPO}/{ref}/{path}"
            for delay in (0, 2, 5):
                time.sleep(delay)
                try:
                    with urlopen(Request(url, headers={"User-Agent": "spring-2027-replay"}),
                                 timeout=45) as response:
                        data = response.read(item["size"] + 1)
                    break
                except URLError:
                    if delay == 5:
                        raise
            if not valid(data, item):
                raise ValueError(f"Input failed verification for {path}")
        target.parent.mkdir(exist_ok=True, parents=True)
        temporary = target.with_suffix(target.suffix + ".tmp")
        temporary.write_bytes(data)
        os.replace(temporary, target)
    return cache


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path, default=HERE / ".inputs")
    p.add_argument("--download", action="store_true")
    a = p.parse_args()
    print("Verified", len(MANIFEST["files"]), "inputs at", resolve(a.cache, a.download))
