"""Refresh the GitHub totals and repository chart in the profile artwork."""

import json
import os
from pathlib import Path
from urllib.request import Request, urlopen
from xml.etree import ElementTree


ROOT = Path(__file__).resolve().parents[1]
API = "https://api.github.com/users/Nabin0433"
SVG = "{http://www.w3.org/2000/svg}"
ElementTree.register_namespace("", SVG[1:-1])


def fetch(url):
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "Nabin0433-Profile-README",
    }
    if token := os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"
    with urlopen(Request(url, headers=headers), timeout=30) as response:
        return json.load(response)


def repositories():
    results = []
    page = 1
    while True:
        batch = fetch(f"{API}/repos?per_page=100&page={page}")
        results.extend(batch)
        if len(batch) < 100:
            return results
        page += 1


def refresh_svg(path, totals, ranked):
    source = path.read_text()
    root = ElementTree.fromstring(source, ElementTree.XMLParser(
        target=ElementTree.TreeBuilder(insert_comments=True),
    ))
    for node in root.iter():
        if key := node.get("data-stat"):
            step = int(node.get("data-step", 4))
            node.text = f"{round(totals[key] * (0, .22, .50, .81, 1)[step]):,}"
        if index := node.get("data-rank-name"):
            name, _ = ranked[int(index)]
            node.text = name if len(name) <= 21 else f"{name[:20]}…"
        if index := node.get("data-rank-count"):
            node.text = f"{ranked[int(index)][1]:,}"
        if index := node.get("data-rank-bar"):
            stars = ranked[int(index)][1]
            width = round(196 * stars / max(1, ranked[0][1]), 1)
            node.set("width", str(width))
            node.find(SVG + "animate").set("values", f"0;{width}")

    before_svg = source.partition("<svg")[0]
    output = before_svg + ElementTree.tostring(root, encoding="unicode") + "\n"
    if output != source:
        path.write_text(output)


def main():
    profile = fetch(API)
    repos = repositories()
    totals = {
        "repos": profile["public_repos"],
        "stars": sum(repo["stargazers_count"] for repo in repos),
        "forks": sum(repo["forks_count"] for repo in repos),
        "followers": profile["followers"],
    }
    ranked = sorted(
        ((repo["name"], repo["stargazers_count"]) for repo in repos if not repo["fork"]),
        key=lambda repo: (-repo[1], repo[0].casefold()),
    )[:6]
    ranked.extend([("—", 0)] * (6 - len(ranked)))
    for name in ("nabin-madara-hero.svg", "nabin-madara-ninja-id.svg"):
        refresh_svg(ROOT / "assets" / name, totals, ranked)


if __name__ == "__main__":
    main()
