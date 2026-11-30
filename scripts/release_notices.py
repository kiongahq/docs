"""Retitle "Available in a later release" notices whose features have shipped.

A notice says which releases lack a feature, for example "is not in platform
v0.2.2 or earlier". Once releases.json lists a newer release of every product a
notice names, its title becomes "Added in platform v0.2.3" (the body stays: it is
still true for older installs). A notice that also speaks of an unnamed future
release ("not in a released version yet", "until then", "a later release") is
left for a person to update.

    python scripts/release_notices.py           # rewrite stale titles
    python scripts/release_notices.py --check   # list them and exit 1 if any
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LATER = '!!! info "Available in a later release"'
PRODUCTS = {"platform": "platform", "deploy": "deploy", "chart": "deploy", "sdk": "sdk-python"}
NAMES = {"platform": "platform", "deploy": "deploy", "sdk-python": "SDK"}
VERSIONED = re.compile(r"\b(platform|deploy|chart|SDK)\s+v(\d+)\.(\d+)\.(\d+)\s+(?:or|and)\s+earlier", re.I)
OPEN_ENDED = re.compile(r"not in a released version|until then|until (?:a|it) |a later (?:platform |chart )?release"
                        r"|releases? after v|need the gateway and operator|come after", re.I)


def releases(path=ROOT / "releases.json"):
    data = json.loads(Path(path).read_text())["repositories"]
    out = {}
    for repository, items in data.items():
        out[repository] = sorted(
            tuple(int(x) for x in m.groups()) for item in items if not item.get("prerelease")
            for m in [re.fullmatch(r"v(\d+)\.(\d+)\.(\d+)", item["tag"])] if m)
    return out


def notices(text):
    """Yield (line index of the title, body text) for each later-release notice."""
    lines = text.split("\n")
    for i, line in enumerate(lines):
        if line.strip() != LATER:
            continue
        indent = len(line) - len(line.lstrip()) + 4
        body = []
        for following in lines[i + 1:]:
            if not following.strip():
                if body:
                    break
                continue
            if len(following) - len(following.lstrip()) < indent:
                break
            body.append(following.strip())
        yield i, " ".join(body)


def added_in(body, known):
    """The title for a notice whose features have all shipped, or None."""
    if OPEN_ENDED.search(body):
        return None
    first = {}
    for product, *version in VERSIONED.findall(body):
        repository = PRODUCTS[product.lower()]
        after = [v for v in known.get(repository, []) if v > tuple(int(x) for x in version)]
        if not after:
            return None
        first[repository] = max(first.get(repository, after[0]), after[0])
    if not first:
        return None
    parts = [f"{NAMES[r]} v{'.'.join(map(str, v))}" for r, v in sorted(first.items())]
    return "Added in " + " and ".join(parts)


def stale(docs=ROOT / "docs", known=None):
    known = known if known is not None else releases()
    for path in sorted(Path(docs).rglob("*.md")):
        text = path.read_text()
        for index, body in notices(text):
            title = added_in(body, known)
            if title:
                yield path, index, title


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    found = list(stale())
    for path, index, title in found:
        print(f"{path.relative_to(ROOT)}:{index + 1}: {title}")
    if args.check:
        return 1 if found else 0
    for path in {p for p, _, _ in found}:
        lines = path.read_text().split("\n")
        for p, index, title in found:
            if p == path:
                lines[index] = lines[index].replace(LATER, f'!!! info "{title}"')
        path.write_text("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
