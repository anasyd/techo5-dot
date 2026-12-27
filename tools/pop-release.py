"""Build a signed Echo Pop update from verified public release artifacts only."""

import argparse
import base64
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import tarfile
from cryptography.hazmat.primitives import serialization as ser
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

UPSTREAM = "KVUuQUbhyKwPBbIneqFEvXYSI+3Hkfu/heCTy5YNVMk="
CHANNEL = "https://github.com/anasyd/techo5-dot/releases"
ARCH = "arm64-churro"
DOMAIN = b"TECHO5 custom manifest v1\n"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(content):
    return hashlib.sha256(content).hexdigest()


def run():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("official", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("version")
    p.add_argument("--key", type=Path, required=True)
    a = p.parse_args()
    raw = (a.official / "manifest.json").read_bytes()
    Ed25519PublicKey.from_public_bytes(base64.b64decode(UPSTREAM)).verify(
        base64.b64decode((a.official / "manifest.json.sig").read_bytes()), raw
    )
    ref = json.loads(raw)
    base = ref["version"]
    require(
        re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", base)
        and re.fullmatch(re.escape(base) + r"-pop\.[1-9][0-9]*", a.version),
        "unexpected version",
    )
    root = a.official / f"techo5-churro-rootfs-{base}.tar.gz"
    require(sha(root.read_bytes()) == ref["rootfs"][ARCH]["sha256"], "wrong base image")

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=a.source, text=True).strip()

    require(not git("status", "--porcelain"), "build from a clean, reviewed checkout")
    commit = git("rev-parse", "HEAD")
    require(a.key.stat().st_mode & 0o077 == 0, "private key must be owner-only")
    key = ser.load_pem_private_key(a.key.read_bytes(), password=None)
    pub = base64.b64encode(
        key.public_key().public_bytes(ser.Encoding.Raw, ser.PublicFormat.Raw)
    ).decode()
    feed = (a.source / "echod/internal/update/releases_popfork.go").read_text()
    require(pub in feed and CHANNEL in feed, "wrong signing key or repo")
    out = a.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    binary = out / ("echod-" + ARCH)
    pkg = "github.com/HuskerMinion/techo5/echod/internal/layout"
    flags = f"-s -w -X {pkg}.Version={a.version} -X {pkg}.GitCommit={git('rev-parse', '--short', 'HEAD')} -X {pkg}.BuildDate={git('show', '-s', '--format=%cI', 'HEAD')}"
    subprocess.run(
        [
            "go",
            "build",
            "-buildvcs=false",
            "-trimpath",
            "-tags",
            "dot,cannoli,churro,popfork",
            "-ldflags",
            flags,
            "-o",
            str(binary),
            "./cmd/echod",
        ],
        cwd=a.source / "echod",
        env=dict(os.environ, GOOS="linux", GOARCH="arm64", CGO_ENABLED="0"),
        check=True,
    )
    daemon = binary.read_bytes()
    require(
        daemon[:4] == b"\x7fELF"
        and daemon[18:20] == b"\xb7\x00"
        and pub.encode() in daemon
        and CHANNEL.encode() in daemon,
        "wrong binary",
    )
    image = out / f"techo5-churro-rootfs-{a.version}.tar.gz"
    changes = {
        "usr/local/bin/echod": daemon,
        "etc/techo5-release": f"techo5-churro {a.version} ({commit[:8]})\n".encode(),
    }
    remaining = set(changes)
    with (
        tarfile.open(root, "r:gz") as src,
        image.open("wb") as dst,
        gzip.GzipFile(filename="", fileobj=dst, mode="wb", mtime=0) as zipped,
        tarfile.open(fileobj=zipped, mode="w|", format=tarfile.GNU_FORMAT) as tar,
    ):
        for member in src:
            stream = src.extractfile(member) if member.isfile() else None
            if member.name in changes:
                if member.name == "usr/local/bin/echod":
                    require(
                        sha(stream.read()) == ref["binaries"][ARCH]["sha256"],
                        "upstream daemon mismatch",
                    )
                remaining.remove(member.name)
                stream = io.BytesIO(changes[member.name])
                member.size = len(changes[member.name])
            tar.addfile(member, stream)
    require(not remaining, "base layout changed")
    with tarfile.open(root) as before, tarfile.open(image) as after:
        for old, new in zip(before, after, strict=True):
            require(
                all(
                    getattr(old, f) == getattr(new, f)
                    for f in ("name", "type", "linkname", "mode", "uid", "gid", "mtime")
                ),
                "metadata mismatch " + old.name,
            )
            if old.isfile():
                expected = (
                    changes[old.name]
                    if old.name in changes
                    else before.extractfile(old).read()
                )
                require(
                    after.extractfile(new).read() == expected,
                    "content mismatch " + old.name,
                )
    tag = "dot-" + a.version

    def asset(path):
        return {
            "url": f"{CHANNEL}/download/{tag}/{path.name}",
            "size": path.stat().st_size,
            "sha256": sha(path.read_bytes()),
        }

    manifest = dict(
        version=a.version,
        binaries={ARCH: asset(binary)},
        rootfs={ARCH: asset(image)},
        title="Echo Pop community build with optional doorbell talkback",
        notes=f"Experimental two-way doorbell audio, disabled by default. Requires a compatible camera and encrypted Home Assistant connection. Uses the official {base} root filesystem with a newer community daemon and signed fork updates. Setup https://github.com/anasyd/techo5/blob/{commit}/docs/pop-door-talk.md",
        release_url=f"{CHANNEL}/tag/{tag}",
    )
    data = (json.dumps(manifest, indent=2) + "\n").encode()
    signature = key.sign(DOMAIN + data)
    key.public_key().verify(signature, DOMAIN + data)
    (out / "manifest.json").write_bytes(data)
    (out / "manifest.json.sig").write_bytes(base64.b64encode(signature) + b"\n")
    subprocess.run(
        [Path(__file__).resolve().parent / "pop/check.sh", a.source, a.version, out],
        check=True,
    )
    print("Verified", a.version, commit, sha(daemon), sha(image.read_bytes()))


if __name__ == "__main__":
    run()
