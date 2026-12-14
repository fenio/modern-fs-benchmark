#!/usr/bin/env python3
"""Metadata-tree workload: create, stat, rename and delete a directory tree.

fio cannot create directories, rename files or set extended attributes, so
this profile runs in Python. It reports per-operation wall time as JSON on
stdout. Usage: metadata-tree.py <dir> [--dirs N] [--files-per-dir N]
"""
import argparse
import errno
import json
import os
import time


def timed(fn):
    t0 = time.monotonic()
    fn()
    return (time.monotonic() - t0) * 1000.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("base")
    ap.add_argument("--dirs", type=int, default=200)
    ap.add_argument("--files-per-dir", type=int, default=50)
    args = ap.parse_args()

    root = os.path.join(args.base, "mdtree")
    files = []

    def create():
        for d in range(args.dirs):
            path = os.path.join(root, "d%d" % d)
            os.makedirs(path, exist_ok=True)
            for f in range(args.files_per_dir):
                fp = os.path.join(path, "f%d" % f)
                with open(fp, "wb") as fh:
                    fh.write(b"x" * 512)
                files.append(fp)

    def stat_all():
        for fp in files:
            os.stat(fp)

    def rename_all():
        for fp in files:
            os.rename(fp, fp + ".r")
        for fp in files:
            os.rename(fp + ".r", fp)

    def xattr_all():
        for fp in files:
            os.setxattr(fp, "user.bench", b"1")

    def delete_all():
        for fp in files:
            os.unlink(fp)
        for d in range(args.dirs):
            os.rmdir(os.path.join(root, "d%d" % d))
        os.rmdir(root)

    os.makedirs(root, exist_ok=True)
    result = {
        "entries": args.dirs * args.files_per_dir,
        "create_ms": timed(create),
    }
    result["stat_ms"] = timed(stat_all)
    result["rename_ms"] = timed(rename_all)
    try:
        result["xattr_ms"] = timed(xattr_all)
    except OSError as exc:
        if exc.errno not in (errno.ENOTSUP, errno.ENOSYS):
            raise
        result["xattr_ms"] = None
    result["delete_ms"] = timed(delete_all)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
