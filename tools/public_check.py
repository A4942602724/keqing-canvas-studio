# SPDX-License-Identifier: GPL-3.0-or-later
"""Review the staged Git tree, not a recursive scan of an artist's private working folders.
Use from the repository root after git add. Never prints matching text or credential values.
"""

import ast
import io
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import tarfile
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
FILES = {
    ".gitattributes",
    ".gitignore",
    "README.md",
    "LICENSE",
    "NOTICE.md",
    "requirements.txt",
    "run.py",
    "sample/strokes.json",
    "tools/viewer.html",
}
IMAGES = {"docs/images/" + x + ".jpg" for x in ("acting", "scene", "materials", "hand", "rig")}
TEXT = re.compile(
    r"(?:(?:Source|Cloth|sample|tools|tests)/[a-z][a-z0-9_]*\.py|docs/[a-z][a-z0-9_-]*\.md)"
)
PATTERNS = {
    "absolute local path": r"(?i)(?<![a-z0-9])[a-z]:[\\/]|[\\/](?:users|home|appdata|documents and settings)[\\/]|[f]ile:///",
    "account-like number": r"(?<![\w.])\d{8,13}(?![\w.])",
    "personal email": r"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}",
    "access credential": r"(?:gh[pousr]_|github_pat_|sk-[A-Za-z])[a-zA-Z0-9_-]{19,}|AKIA[A-Z0-9]{16}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
    "inline media": r"data:(?:image|audio|video)/[a-z0-9.+-]+;base64,[a-z0-9+/]{72}",
    "private folder": r"(?i)[n]t_qq|[T]encent Files|[c]odex-clipboard|OneDrive[\\/]|\.codex[\\/]|\.ssh[\\/]|\.aws[\\/]",
}


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def check_data(blob):
    rows = json.loads(blob)
    if len(rows) != 41:
        raise ValueError("stroke count")
    for k, t, coords in rows:
        if not re.fullmatch("[VBYGR][1-9][0-9]?", k) or type(t) != int or not 1 <= t < 2670:
            raise ValueError("stroke label or timing")
        for x, y in coords:
            if not all(type(z) in (int, float) and 0 <= z < 2560 for z in (x, y)):
                raise ValueError("stroke coordinates")


def check(path, blob):
    if path not in FILES and path not in IMAGES and not TEXT.fullmatch(path):
        raise ValueError("path outside allowlist")
    if path in IMAGES:
        if len(blob) > 1500000 or not blob.endswith(b"\xff\xd9"):
            raise ValueError("unexpected JPEG size or trailer")
        with Image.open(io.BytesIO(blob)) as im:
            if (
                im.format != "JPEG"
                or im.getexif()
                or set(im.info)
                - {
                    "jfif",
                    "jfif_version",
                    "jfif_unit",
                    "jfif_density",
                    "dpi",
                    "progressive",
                    "progression",
                }
            ):
                raise ValueError("unexpected image metadata")
            im.verify()
        return
    if len(blob) > 300000 or b"\x00" in blob:
        raise ValueError("unexpected binary or file size")
    text = blob.decode("utf8")
    for name, pattern in PATTERNS.items():
        found = re.search(pattern, text)
        if found:
            raise ValueError(f"{name} at line {text[: found.start()].count(chr(10)) + 1}")
    if path.endswith(".py"):
        ast.parse(text)
    if path == "sample/strokes.json":
        check_data(blob)
    if path.endswith(".md"):
        for link in re.findall(r"\]\(([^)#\s]+)", text):
            if "://" in link:
                continue
            p = (ROOT / PurePosixPath(path).parent / link).resolve()
            if not p.is_relative_to(ROOT):
                raise ValueError("link outside repository")
            rel = p.relative_to(ROOT).as_posix()
            if rel not in tracked and not any(q.startswith(rel + "/") for q in tracked):
                raise ValueError("missing tracked Markdown target: " + link)


if __name__ == "__main__":
    tree = git("write-tree").decode("ascii").strip()
    tracked = {v.decode("utf8") for v in git("ls-files", "-z").split(b"\0") if v}
    data = git("archive", "--format=tar", tree)
    seen = set()
    bad = 0
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as t:
        for entry in t:
            if entry.isdir():
                continue
            try:
                if not entry.isfile():
                    raise ValueError("only ordinary files are allowed")
                seen.add(entry.name)
                check(entry.name, t.extractfile(entry).read())
            except (ValueError, SyntaxError, TypeError, OSError) as e:
                bad += 1
                print("Review", entry.name, str(e))
    if seen != tracked or not FILES.issubset(seen):
        raise SystemExit("Unexpected index or incomplete archive")
    if bad:
        raise SystemExit(f"{bad} staged files require attention")
    print(
        "Staged tree OK:",
        len(seen),
        "files including",
        len(IMAGES & seen),
        "JPEGs. Review the actual pictures and Git identity manually.",
    )
