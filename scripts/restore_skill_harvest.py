"""Restore the checked-in skill harvest. Downloaded files are data, never executed."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import tarfile
from urllib.parse import quote
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parents[1]
MAX_FILE = 8 * 1024 * 1024


def safe_path(value):
    path = PurePosixPath(value)
    if not path.parts or any(
        p in {".", ".."} or not re.fullmatch(r"[\w .@()+,=!\[\]#&'-]+", p)
        or p.endswith((" ", "."))
        or re.fullmatch(r"CON|PRN|AUX|NUL|(?:COM|LPT)[1-9¹²³]", p.split(".", 1)[0], re.I)
        for p in value.split("/")
    ):
        raise ValueError(f"Unsafe harvest path: {value}")
    return path


def checked(data, expected, path):
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"Harvest checksum differs: {path}")
    return data


def source_contents(source, cache):
    ident, repo, commit = source["id"], source["repo"], source["commit"]
    if (not re.fullmatch(r"[\w-]+", ident)
            or not re.fullmatch(r"[\w.-]+/[\w.-]+", repo)
            or not re.fullmatch(r"[a-f0-9]{40}", commit)):
        raise ValueError("Invalid pinned skill source")
    files = {safe_path(name): digest for name, digest in source["sha256"].items()}
    data = {}
    if cache is None:
        url = f"https://codeload.github.com/{repo}/tar.gz/{commit}"
        with urlopen(url, timeout=60) as response, tarfile.open(fileobj=response, mode="r|gz") as archive:
            for member in archive:
                name = PurePosixPath(*PurePosixPath(member.name).parts[1:])
                if name in files and member.isfile() and 0 <= member.size <= MAX_FILE:
                    content = archive.extractfile(member).read()
                    if hashlib.sha256(content).hexdigest() == files[name]:
                        data[name] = content
                    if len(data) == len(files):
                        break
    for name, digest in files.items():
        if name in data:
            continue
        if cache is not None:
            with (cache / ident / name).open("rb") as stream:
                content = stream.read(MAX_FILE + 1)
        else:
            url = f"https://raw.githubusercontent.com/{repo}/{commit}/{quote(str(name))}"
            with urlopen(url, timeout=60) as response:
                content = response.read(MAX_FILE + 1)
        if len(content) > MAX_FILE:
            raise ValueError(f"Harvest file exceeds the size limit: {ident}/{name}")
        data[name] = checked(content, digest, f"{ident}/{name}")
    return {PurePosixPath(ident) / name: content for name, content in data.items()}


def restore(manifest, dest, cache=None):
    if manifest["format"] != 1:
        raise ValueError("Unknown harvest lock format")
    historical = manifest["historical"]
    index = manifest["index"]
    pins = historical["sources"] + manifest["supplements"]
    with ThreadPoolExecutor(max_workers=5) as pool:
        sources = list(pool.map(
            lambda source: source_contents(source, cache),
            pins,
        ))
    files = {}
    for source in sources:
        for name, content in source.items():
            if name in files:
                raise ValueError(f"Duplicate harvest path: {name}")
            files[name] = content
    if len({row["path"] for row in index}) != len(index):
        raise ValueError("Duplicate historical skill path")
    for row in index:
        path = safe_path(row["path"])
        if path.name != "SKILL.md" or len(files[path]) != row["bytes"]:
            raise ValueError(f"Historical skill index differs: {path}")
    metadata = {
        **historical,
        "sources": [
            {key: value for key, value in source.items() if key != "sha256"}
            for source in historical["sources"]
        ],
    }
    for name, values in (("_skill-index.json", index), ("_sources.lock.json", metadata)):
        files[PurePosixPath(name)] = json.dumps(values, indent=2, ensure_ascii=False).encode("utf-8")
    inventory = ["SOURCE\tCLASS\tCOMMIT\tFILES\tSIZE_BYTES\tERROR"]
    inventory.extend(
        f"{s['id']}\t{s['class']}\t{s['commit'][:12]}\t{s['files']}\t{s['bytes']}\t{s.get('error', '')}"
        for s in historical["sources"]
    )
    files[PurePosixPath("_inventory.tsv")] = ("\n".join(inventory) + "\n").encode("utf-8")
    dest = dest.resolve()
    pending = {}
    for name, content in files.items():
        path = dest / name
        if path.resolve() != path:
            raise ValueError(f"Unexpected symlink in harvest destination: {name}")
        if path.exists():
            actual = path.read_bytes()
            if name.as_posix() in {"_sources.lock.json", "_skill-index.json"}:
                same = json.loads(actual.decode("utf-8")) == json.loads(content)
            elif name.name == "_inventory.tsv":
                same = actual.replace(b"\r\n", b"\n") == content
            else:
                same = actual == content
            if not same:
                raise ValueError(f"Existing harvest file differs: {name}. Use a separate --dest.")
        else:
            pending[path] = content
    for path, content in pending.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(content)
    return len(index), len({source["repo"].casefold() for source in pins}), len(files) - 3


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dest", type=Path, default=ROOT / ".jarvis/skill-fabric/packs")
    parser.add_argument("--from-cache", type=Path, help="Copy and verify a local harvest instead of fetching GitHub")
    args = parser.parse_args()
    lock = json.loads((ROOT / "skills/harvest-lock.json").read_text(encoding="utf-8"))
    indexed, sources, files = restore(lock, args.dest, args.from_cache)
    print(f"Verified {indexed} indexed skills and {files} pinned files from {sources} repositories.")


if __name__ == "__main__":
    main()
