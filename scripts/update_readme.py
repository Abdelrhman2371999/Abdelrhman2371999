#!/usr/bin/env python3
"""Refresh the automatic sections of the profile README.

Uses only public GitHub data and the Python standard library.
Test locally with:  python scripts/update_readme.py
"""

import json
import os
import re
import urllib.request
from collections import Counter
from pathlib import Path

USER = "Abdelrhman2371999"
README = Path(__file__).resolve().parent.parent / "README.md"
MAX_PROJECTS = 6
MAX_ACTIVITY = 6


def get(path):
    request = urllib.request.Request(f"https://api.github.com{path}")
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


def stats_section(repos):
    languages = Counter(r["language"] for r in repos if r["language"])
    top = ", ".join(f"{name} ({count})" for name, count in languages.most_common(6))
    stars = sum(r["stargazers_count"] for r in repos)
    return f"**Public projects:** {len(repos)} · **Stars:** {stars} · **Main languages:** {top}"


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
    content = README.read_text(encoding="utf-8")
    updated = replace_section(content, "projects", projects_section(repos))
    updated = replace_section(updated, "stats", stats_section(repos))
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
