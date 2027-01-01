#!/usr/bin/env python3
"""Refresh the automatic sections of the profile README.

Also draws two cards: assets/stats.svg and assets/languages.svg.
Uses only public GitHub data and the Python standard library.
Test locally with:  GITHUB_TOKEN=... python scripts/update_readme.py
"""

import html
import json
import os
import re
import urllib.request
from collections import Counter
from pathlib import Path

USER = "Abdelrhman2371999"
ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
ASSETS = ROOT / "assets"
MAX_PROJECTS = 6
MAX_ACTIVITY = 6


# Card colors
BACKGROUND, TITLE, TEXT, VALUE = "#141321", "#fe428e", "#a9fef7", "#f8d847"
LANGUAGE_COLORS = {
    "Python": "#3572A5", "Shell": "#89e051", "HTML": "#e34c26", "C": "#8a8a8a",
    "CSS": "#8a63d2", "JavaScript": "#f1e05a", "Java": "#b07219", "Kotlin": "#A97BFF",
    "Makefile": "#427819", "C++": "#f34b7d", "TypeScript": "#3178c6",
}
STATS_QUERY = """
query($login: String!) {
  user(login: $login) {
    followers { totalCount }
    pullRequests { totalCount }
    contributionsCollection {
      totalCommitContributions
      contributionCalendar { totalContributions }
    }
  }
}"""


def get(path, body=None):
    data = json.dumps(body).encode() if body else None
    request = urllib.request.Request(f"https://api.github.com{path}", data=data)
    request.add_header("Accept", "application/vnd.github+json")
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def get_repos():
    """Public, original repositories, most recently updated first."""
    repos = get(f"/users/{USER}/repos?per_page=100&sort=pushed")
    return [r for r in repos
            if not (r["private"] or r["fork"] or r["archived"] or r["name"] == USER)]


def cell(text):
    return " ".join((text or "-").split()).replace("|", "\\|")


def projects_section(repos):
    lines = ["| Project | Language | Description | Updated |", "|---|---|---|---|"]
    for repo in repos[:MAX_PROJECTS]:
        lines.append(f"| [{repo['name']}]({repo['html_url']}) | {repo['language'] or '-'} "
                     f"| {cell(repo['description'])} | {repo['pushed_at'][:10]} |")
    return "\n".join(lines)


def svg_card(title, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="420" height="215" '
            f'viewBox="0 0 420 215" role="img" aria-label="{html.escape(title)}">\n'
            f'<style>text{{font-family:"Segoe UI",Ubuntu,Arial,sans-serif;font-size:14px;'
            f'fill:{TEXT}}}.t{{font-size:18px;font-weight:600;fill:{TITLE}}}'
            f'.v{{font-weight:700;fill:{VALUE}}}</style>\n'
            f'<rect width="420" height="215" rx="6" fill="{BACKGROUND}"/>\n'
            f'<text class="t" x="25" y="36">{html.escape(title)}</text>\n{body}\n</svg>\n')


def stats_card(repos):
    result = get("/graphql", {"query": STATS_QUERY, "variables": {"login": USER}})
    if result.get("errors"):
        raise SystemExit(f"GitHub GraphQL error: {result['errors']}")
    user = result["data"]["user"]
    year = user["contributionsCollection"]
    rows = [
        ("Contributions (last year)", year["contributionCalendar"]["totalContributions"]),
        ("Commits (last year)", year["totalCommitContributions"]),
        ("Pull requests", user["pullRequests"]["totalCount"]),
        ("Public projects", len(repos)),
        ("Stars earned", sum(r["stargazers_count"] for r in repos)),
        ("Followers", user["followers"]["totalCount"]),
    ]
    body = "\n".join(
        f'<text x="25" y="{68 + i * 25}">{label}</text>'
        f'<text class="v" x="395" y="{68 + i * 25}" text-anchor="end">{value}</text>'
        for i, (label, value) in enumerate(rows))
    return svg_card("GitHub Stats", body)


def languages_card(repos):
    """Share of code per language, counted in bytes by GitHub."""
    sizes = Counter()
    for repo in repos:
        sizes.update(get(f"/repos/{USER}/{repo['name']}/languages"))
    top, total = sizes.most_common(6), sum(sizes.values())
    if not total:
        raise SystemExit("GitHub returned no language data")
    shown, x, parts = sum(size for _, size in top), 25.0, []
    for i, (name, size) in enumerate(top):
        color = LANGUAGE_COLORS.get(name, "#9aa4b2")
        width = 370 * size / shown
        parts.append(f'<rect x="{x:.1f}" y="55" width="{width:.1f}" height="10" fill="{color}"/>')
        x += width
        left, top_y = 25 + (i % 2) * 190, 100 + (i // 2) * 35
        parts.append(f'<circle cx="{left + 5}" cy="{top_y - 5}" r="5" fill="{color}"/>'
                     f'<text x="{left + 18}" y="{top_y}">{html.escape(name)} '
                     f'<tspan class="v">{100 * size / total:.1f}%</tspan></text>')
    return svg_card("Most Used Languages", "\n".join(parts))


def describe(event):
    """One line for an event, or None for events that are not interesting."""
    kind, payload = event["type"], event["payload"]
    name = event["repo"]["name"]
    repo = f"[{name.split('/')[-1]}](https://github.com/{name})"
    if kind == "PushEvent":
        return f"Updated {repo}"
    if kind == "CreateEvent" and payload.get("ref_type") == "repository":
        return f"Created {repo}"
    if kind == "ReleaseEvent" and payload.get("action") == "published":
        return f"Released {payload['release']['tag_name']} of {repo}"
    if kind == "PullRequestEvent" and payload.get("action") == "opened":
        return f"Opened a pull request in {repo}"
    if kind == "IssuesEvent" and payload.get("action") == "opened":
        return f"Opened an issue in {repo}"
    return None


def activity_section():
    lines, seen = [], set()
    for event in get(f"/users/{USER}/events/public?per_page=100"):
        text = describe(event)
        # Show each action once, and skip this README's own updates
        if text is None or text in seen or event["repo"]["name"] == f"{USER}/{USER}":
            continue
        seen.add(text)
        lines.append(f"- {event['created_at'][:10]}: {text}")
        if len(lines) == MAX_ACTIVITY:
            break
    return "\n".join(lines)


def replace_section(content, name, body):
    pattern = re.compile(rf"(<!--START_SECTION:{name}-->).*?(<!--END_SECTION:{name}-->)", re.S)
    if not pattern.search(content):
        raise SystemExit(f"README.md has no '{name}' section markers")
    return pattern.sub(lambda m: f"{m.group(1)}\n{body}\n{m.group(2)}", content)


def main():
    repos = get_repos()
    if not repos:
        raise SystemExit("GitHub returned no repositories, README.md was not changed")
    cards = {"stats.svg": stats_card(repos), "languages.svg": languages_card(repos)}
    ASSETS.mkdir(exist_ok=True)
    for name, card in cards.items():
        (ASSETS / name).write_text(card, encoding="utf-8")
    content = README.read_text(encoding="utf-8")
    updated = replace_section(content, "projects", projects_section(repos))
    activity = activity_section()
    if activity:  # GitHub keeps only recent events, so keep the old list if it is empty
        updated = replace_section(updated, "activity", activity)
    if updated == content:
        print("README.md is already up to date")
    else:
        README.write_text(updated, encoding="utf-8")
        print("README.md updated")


if __name__ == "__main__":
    main()
