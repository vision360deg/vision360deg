#!/usr/bin/env python3
"""Build the SVG cards embedded in the profile README.

The numbers come from the GitHub API through the `gh` CLI, so the cards count
private repositories and the organizations you administer while publishing
totals only: no private repository name ends up in an SVG or in assets/stats.json,
the snapshot of those totals that the next run compares against.

    gh auth login                    # needs the `repo` and `read:org` scopes
    python3 scripts/build_assets.py  # rewrites the cards (snake included), assets/tags/
                                     # and assets/stats.json

.github/workflows/cards.yml runs it on the 1st of each month with the PROFILE_TOKEN secret
as GH_TOKEN, and passes --message to get a commit message that names what changed.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
import urllib.request
from collections import Counter, deque
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from itertools import accumulate, count, islice
from pathlib import Path
from xml.sax.saxutils import escape

ASSETS = Path(__file__).resolve().parent.parent / "assets"
STATS = ASSETS / "stats.json"
EXCLUDE = {"vision360deg/resume"}  # outdated and archived

NAME = "Fred Pal"
HEADLINE = "I build stuff"
MOTTO = ("“Seeing the problem is already half the solution.", "Then you can code the other half out.”")
FOCUS = "RAG · agents · automation · iOS"

# Year -> (git ref, message). Only public projects, or private ones cleared for naming.
MILESTONES = {
    2015: ("tag: init", "joined GitHub · Objective-C prework"),
    2016: ("tag: thesis", "Haar-cascade classifier in an Obj-C app"),
    2017: (None, "work moves to private repos"),
    2018: (None, "busiest year, mostly private repos"),
    2019: (None, "quiet year"),
    2020: (None, "Imagine + SimpleNetwork, Swift frameworks"),
    2021: (None, "DullDailyDeets, a SwiftUI journal"),
    2022: (None, "BitlyClicksParser, a Swift CLI for macOS"),
    2023: (None, "private work"),
    2024: ("tag: ai", "pivot to AI: LLM scraper, Flutter tutor"),
    2025: (None, "Qdrant sparse search · n8n automations"),
    2026: (None, "legal-AI RAG platform · agent containers"),
}
AI_ERA = 2024

# Radar blips on the hero: (label, bearing in degrees clockwise from north, radius 0..1).
DOMAINS = [
    ("rag", 25, 0.70), ("agents", 75, 0.45), ("devops", 125, 0.78), ("ios", 180, 0.55),
    ("vision", 230, 0.80), ("legal-ai", 285, 0.60), ("automation", 330, 0.82),
]

SI = "https://cdn.jsdelivr.net/npm/simple-icons@16.39.0/icons/{}.svg"
DEVICON = "https://cdn.jsdelivr.net/npm/devicon@2.18.0/icons/{0}/{0}-plain.svg"
LOBE = "https://cdn.jsdelivr.net/npm/@lobehub/icons-static-svg@1.107.0/icons/{}.svg"


def si(label: str, slug: str, color: str) -> tuple[str, str, str]:
    return label, SI.format(slug), color


def dev(label: str, name: str, color: str) -> tuple[str, str, str]:
    return label, DEVICON.format(name), color


def lobe(label: str, slug: str, color: str) -> tuple[str, str, str]:
    return label, LOBE.format(slug), color


STACK = [
    ("ai/", [
        lobe("OpenAI", "openai", "000000"), si("Claude", "claude", "D97757"),
        si("LangChain", "langchain", "7FC8FF"), si("LangGraph", "langgraph", "7FC8FF"),
        si("Qdrant", "qdrant", "DC244C"), si("HuggingFace", "huggingface", "FFD21E"),
        si("Streamlit", "streamlit", "FF4B4B"), si("n8n", "n8n", "FF91AC"),
        si("ElevenLabs", "elevenlabs", "000000"),
    ]),
    ("lang/", [
        si("Python", "python", "3776AB"), si("Swift", "swift", "F05138"),
        si("TypeScript", "typescript", "3178C6"), si("JavaScript", "javascript", "F7DF1E"),
        si("Dart", "dart", "0175C2"), si("Lua", "lua", "000080"), si("C++", "cplusplus", "00599C"),
        si("C", "c", "A8B9CC"), dev("Obj-C", "objectivec", "438EFF"), si("Bash", "gnubash", "4EAA25"),
    ]),
    ("mobile/", [
        si("iOS", "apple", "000000"), si("Xcode", "xcode", "147EFB"), si("Flutter", "flutter", "02569B"),
        si("Firebase", "firebase", "DD2C00"), dev("Realm", "realm", "39477F"),
        si("CocoaPods", "cocoapods", "EE3322"), si("fastlane", "fastlane", "00F200"),
    ]),
    ("backend/", [
        si("FastAPI", "fastapi", "009688"), si("Node.js", "nodedotjs", "5FA04E"),
        si("Express", "express", "000000"), si("PostgreSQL", "postgresql", "4169E1"),
        si("SQLite", "sqlite", "003B57"), si("MongoDB", "mongodb", "47A248"),
        si("MySQL", "mysql", "4479A1"), si("Supabase", "supabase", "3FCF8E"),
        si("pandas", "pandas", "150458"), si("Hive", "apachehive", "FDEE21"),
    ]),
    ("web/", [
        si("React", "react", "61DAFB"), si("Angular", "angular", "DD0031"), si("Vite", "vite", "9135FF"),
        si("Tailwind", "tailwindcss", "06B6D4"), si("HTML5", "html5", "E34F26"), si("CSS", "css", "663399"),
        si("Sass", "sass", "CC6699"), si("Netlify", "netlify", "00C7B7"),
    ]),
    ("infra/", [
        si("Docker", "docker", "2496ED"), si("GH Actions", "githubactions", "2088FF"),
        si("Caddy", "caddy", "1F88C0"), si("NGINX", "nginx", "009639"), si("Git", "git", "F03C2E"),
        dev("AWS", "amazonwebservices", "FF9900"), dev("Azure", "azure", "0089D6"),
        si("Linux", "linux", "FCC624"), si("Homebrew", "homebrew", "FBB040"),
    ]),
    ("ml+qa/", [
        si("OpenCV", "opencv", "5C3EE8"), si("PyTorch", "pytorch", "EE4C2C"),
        si("TensorFlow", "tensorflow", "FF6F00"), si("pytest", "pytest", "0A9EDC"),
        dev("Playwright", "playwright", "2EAD33"), si("Selenium", "selenium", "43B02A"),
        si("Jasmine", "jasmine", "8A4182"), dev("Karma", "karma", "56C5A8"),
    ]),
]

# Tag chips under each project in the README, drawn with the stack card's icons.
PROJECT_TAGS = {
    "legal-rag": ["Python", "FastAPI", "Streamlit", "Qdrant", "LangChain", "OpenAI", "Docker", "Caddy"],
    "agent-containers": ["Bash", "Docker Compose", "Node.js", "Chromium"],
    "sketchybar": ["Lua", "C", "Swift", "AppKit", "yabai"],
    "autozones": ["n8n", "OpenAI", "LangChain", "Notion", "Telegram"],
    "qdrant-search": ["Python", "Qdrant", "LangChain", "FastEmbed", "OpenAI"],
    "mialingua": ["Flutter", "Dart", "Supabase", "OpenAI"],
    "ios": ["Swift", "SwiftUI", "UIKit", "Objective-C", "CocoaPods"],
    "thesis": ["C++", "Objective-C++", "OpenCV"],
}

# Label -> (icon url, brand color): every stack tile, plus the tags that are not tiles.
ICONS = {label: (url, color) for _, items in STACK for label, url, color in items} | {
    label: (url, color) for label, url, color in (
        si("Docker Compose", "docker", "2496ED"), si("Chromium", "googlechrome", "4285F4"),
        si("AppKit", "apple", "000000"), si("UIKit", "apple", "000000"), si("SwiftUI", "swift", "147EFB"),
        si("yabai", "yabai", "00364B"), si("FastEmbed", "qdrant", "DC244C"), si("Notion", "notion", "000000"),
        si("Telegram", "telegram", "26A5E4"), dev("Objective-C", "objectivec", "438EFF"),
        dev("Objective-C++", "objectivec", "438EFF"),
    )
}

W = 880
FONT = "ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,'Liberation Mono',monospace"
CHAR = 0.6  # monospace advance width in em
DOTS = ("#ff5f56", "#ffbd2e", "#27c93f")

THEMES = {
    "dark": {
        "bg": "#0d1117", "bar": "#161b22", "border": "#30363d", "tile": "#161b22",
        "fg": "#e6edf3", "muted": "#8b949e", "faint": "#6e7681",
        "prompt": "#3fb950", "accent": "#58a6ff", "tag": "#d29922", "swift": "#f0883e",
        "cells": ("#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"),
        "snake": ("#79c0ff", "#1f6feb"),  # the snake darkens from the first colour to the second as it grows
        "pupil": "#010409", "shine": "#e6edf3", "min_contrast": 3.0,
        # eye cells: (outline, white of the eye, iris rim, iris)
        "eye": ("#006d32", "#26a641", "#0e4429", "#006d32"),
        "ansi": ("#ff7b72", "#d29922", "#3fb950", "#58a6ff", "#bc8cff", "#39c5cf", "#b1bac4", "#6e7681"),
    },
    "light": {
        "bg": "#ffffff", "bar": "#f6f8fa", "border": "#d0d7de", "tile": "#f6f8fa",
        "fg": "#1f2328", "muted": "#59636e", "faint": "#818b98",
        "prompt": "#1a7f37", "accent": "#0969da", "tag": "#9a6700", "swift": "#bc4c00",
        "cells": ("#ebedf0", "#9be9a8", "#40c463", "#30a14e", "#216e39"),
        "snake": ("#218bff", "#0550ae"),
        "pupil": "#1f2328", "shine": "#ffffff", "min_contrast": 2.3,
        "eye": ("#40c463", "#9be9a8", "#216e39", "#30a14e"),
        "ansi": ("#cf222e", "#9a6700", "#1a7f37", "#0969da", "#8250df", "#1b7c83", "#6e7781", "#24292f"),
    },
}

# --------------------------------------------------------------------------- data

REPO_QUERY = """
query($owner: String!, $name: String!, $author: ID!) {
  repository(owner: $owner, name: $name) {
    languages(first: 25, orderBy: {field: SIZE, direction: DESC}) {
      totalSize
      edges { size node { name color } }
    }
    defaultBranchRef { target { ... on Commit {
      all: history { totalCount }
      mine: history(author: {id: $author}) { totalCount }
    } } }
  }
}"""

YEAR_QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) { contributionCalendar { totalContributions } }
  }
}"""

CALENDAR_QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      startedAt endedAt
      contributionCalendar { weeks { contributionDays { weekday date contributionCount contributionLevel } } }
    }
  }
}"""
LEVELS = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}

DAY_QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      commitContributionsByRepository(maxRepositories: 100) {
        repository { ...repo }
        contributions(first: 100) { nodes { occurredAt commitCount } }
      }
      pullRequestContributions(first: 100) { nodes { occurredAt pullRequest { repository { ...repo } } } }
      issueContributions(first: 100) { nodes { occurredAt issue { repository { ...repo } } } }
      pullRequestReviewContributions(first: 100) { nodes { occurredAt pullRequestReview { repository { ...repo } } } }
      repositoryContributions(first: 100) { nodes { occurredAt repository { ...repo } } }
    }
  }
}
fragment repo on Repository { name isFork isPrivate owner { login } }"""
KINDS = ("commit", "PR", "issue", "review", "repo", "fork", "private")  # the order a day's log lists them in

HISTORY_QUERY = """
query($owner: String!, $name: String!, $author: ID!, $since: GitTimestamp!, $until: GitTimestamp!, $after: String) {
  repository(owner: $owner, name: $name) {
    defaultBranchRef { target { ... on Commit {
      history(author: {id: $author}, since: $since, until: $until, first: 100, after: $after) {
        pageInfo { hasNextPage endCursor }
        nodes { authoredDate }
      }
    } } }
  }
}"""


def gh(*args: str) -> str:
    return subprocess.run(["gh", *args], check=True, capture_output=True, text=True).stdout


def graphql(query: str, **variables: str) -> dict:
    args = ["api", "graphql", "-f", f"query={query}"]
    for key, value in variables.items():
        args += ["-f", f"{key}={value}"]
    return json.loads(gh(*args))["data"]


def uptime(created: datetime, now: datetime) -> str:
    """Whole years and months on GitHub: "11 years, 1 month", or "11 years, exactly" in the
    month after an anniversary.

    The cards are redrawn monthly, so months is the finest unit that never shows a stale count.
    """
    months = (now.year - created.year) * 12 + now.month - created.month
    months -= (now.day, now.time()) < (created.day, created.time())
    years, months = divmod(months, 12)
    text = f"{years} year{'s' * (years != 1)}, "
    return text + (f"{months} month{'s' * (months != 1)}" if months else "exactly")


def local(stamp: str) -> datetime:
    """A UTC timestamp in my time zone, Central European Time: an hour ahead of UTC, two in summer time,
    which runs from 01:00 UTC on the last Sunday of March to the same on the last Sunday of October.
    Spelled out because the runners' time zone database lacks the old CET name."""
    moment = datetime.fromisoformat(stamp.replace("Z", "+00:00"))

    def last_sunday(month: int) -> datetime:
        end = datetime(moment.year, month + 1, 1, 1, tzinfo=timezone.utc) - timedelta(days=1)
        return end - timedelta(days=(end.weekday() + 1) % 7)

    return moment.astimezone(timezone(timedelta(hours=2 if last_sunday(3) <= moment < last_sunday(10) else 1)))


def day_log(login: str, started: str, ended: str, squares: dict[str, tuple[int, int, int]], commits: list[str]) -> dict:
    """What went into each square of the contribution grid: {(column, row): (date, count, items, time)}.

    squares maps each date to its (column, row, contributions); commits are when I authored commits over
    the same year. items are (kind, count, repository), kind one of KINDS, and time is when the day's
    last contribution I can see a time for was made, or None. Only my public repositories that aren't
    forks are named; forks, other people's repositories and private work are counted without names.
    """
    start, end = (datetime.fromisoformat(s.replace("Z", "+00:00")) for s in (started, ended))
    spans, step = [], timedelta(days=28)  # four weeks at a time, so no list runs past its first 100 items
    while start <= end:
        spans.append({"from": start.isoformat(), "to": min(start + step - timedelta(seconds=1), end).isoformat()})
        start += step
    with ThreadPoolExecutor(8) as pool:
        windows = list(pool.map(lambda span: graphql(DAY_QUERY, login=login, **span)["user"]["contributionsCollection"], spans))

    tallies: dict[str, Counter] = {}
    last: dict[str, str] = {}  # the time of each day's last contribution

    def seen(stamp: str) -> str:
        """The day of a contribution made at stamp, noting its time of day."""
        moment = local(stamp)
        date = moment.date().isoformat()
        last[date] = max(last.get(date, ""), moment.strftime("%H:%M"))
        return date

    def add(date: str, kind: str, repo: dict, count: int = 1) -> None:
        if date not in squares or repo["isPrivate"]:  # private work is what the public items leave over
            return
        named = repo["owner"]["login"] == login and not repo["isFork"]
        if kind == "repo" and repo["isFork"]:
            kind = "fork"
        tallies.setdefault(date, Counter())[kind, repo["name"] if named else None] += count

    for stamp in commits:
        seen(stamp)
    for window in windows:
        for entry in window["commitContributionsByRepository"]:
            for node in entry["contributions"]["nodes"]:  # commits come dated by day already
                add(node["occurredAt"][:10], "commit", entry["repository"], node["commitCount"])
        for field, kind, key in (("pullRequestContributions", "PR", "pullRequest"), ("issueContributions", "issue", "issue"),
                                 ("pullRequestReviewContributions", "review", "pullRequestReview")):
            for node in window[field]["nodes"]:
                add(seen(node["occurredAt"]), kind, node[key]["repository"])
        for node in window["repositoryContributions"]["nodes"]:
            add(seen(node["occurredAt"]), "repo", node["repository"])

    log = {}
    for date, (column, row, count) in squares.items():
        if count:
            items = [(kind, n, name) for (kind, name), n in tallies.get(date, Counter()).items()]
            private = count - sum(n for _, n, _ in items)
            items += [("private", private, None)] * (private > 0)
            items.sort(key=lambda item: (KINDS.index(item[0]), -item[1], item[2] or ""))
            log[column, row] = (date, count, items, last.get(date))
    return log


def collect() -> dict:
    user = json.loads(gh("api", "user"))
    login = user["login"]
    memberships = json.loads(gh("api", "user/memberships/orgs?per_page=100"))
    orgs = [m["organization"]["login"] for m in memberships if m["role"] == "admin" and m["state"] == "active"]

    repos = []
    for owner in (login, *orgs):
        listing = json.loads(gh("repo", "list", owner, "--source", "--limit", "1000", "--json", "nameWithOwner,isPrivate"))
        repos += [r for r in listing if r["nameWithOwner"] not in EXCLUDE]

    def repo_stats(full_name: str) -> dict:
        owner, name = full_name.split("/")
        return graphql(REPO_QUERY, owner=owner, name=name, author=user["node_id"])["repository"]

    created = datetime.fromisoformat(user["created_at"].replace("Z", "+00:00"))
    now = datetime.now(timezone.utc)

    # Last year's contribution grid, one column per week. The first and last weeks are partial,
    # so days outside the year stay at level 0 and the grid is always a full rectangle.
    grid = graphql(CALENDAR_QUERY, login=login)["user"]["contributionsCollection"]
    weeks = grid["contributionCalendar"]["weeks"]
    calendar, squares = [[0] * 7 for _ in weeks], {}
    for c, (column, week) in enumerate(zip(calendar, weeks)):
        for day in week["contributionDays"]:
            column[day["weekday"]] = LEVELS[day["contributionLevel"]]
            squares[day["date"]] = (c, day["weekday"], day["contributionCount"])

    def year_total(year: int) -> tuple[int, int]:
        span = {"from": f"{year}-01-01T00:00:00Z", "to": f"{year}-12-31T23:59:59Z"}
        data = graphql(YEAR_QUERY, login=login, **span)
        return year, data["user"]["contributionsCollection"]["contributionCalendar"]["totalContributions"]

    def commit_times(full_name: str) -> list[str]:
        """When I authored each commit on the repository's default branch during the grid's year."""
        owner, name = full_name.split("/")
        stamps, page = [], {}
        while True:
            repo = graphql(HISTORY_QUERY, owner=owner, name=name, author=user["node_id"],
                           since=grid["startedAt"], until=grid["endedAt"], **page)["repository"]
            history = ((repo["defaultBranchRef"] or {}).get("target") or {}).get("history")
            if not history:
                return stamps
            stamps += [node["authoredDate"] for node in history["nodes"]]
            if not history["pageInfo"]["hasNextPage"]:
                return stamps
            page = {"after": history["pageInfo"]["endCursor"]}

    names = [r["nameWithOwner"] for r in repos]
    with ThreadPoolExecutor(8) as pool:
        stats = list(pool.map(repo_stats, names))
        years = dict(pool.map(year_total, range(created.year, now.year + 1)))
        stamps = [stamp for found in pool.map(commit_times, names) for stamp in found]

    # Each repo weighs log10(bytes) times the share of its commits I authored, so
    # vendored code and template history do not drown out what I actually wrote.
    weights: dict[str, float] = {}
    colors: dict[str, str] = {}
    commits = 0
    for repo in stats:
        target = (repo["defaultBranchRef"] or {}).get("target") or {}
        total = target.get("all", {}).get("totalCount", 0)
        mine = target.get("mine", {}).get("totalCount", 0)
        commits += mine
        size = repo["languages"]["totalSize"]
        if not size or not total:
            continue
        weight = math.log10(max(size, 10)) * mine / total
        for edge in repo["languages"]["edges"]:
            lang = edge["node"]["name"]
            colors[lang] = edge["node"]["color"] or "#8b949e"
            weights[lang] = weights.get(lang, 0.0) + weight * edge["size"] / size
    weight_sum = sum(weights.values()) or 1.0
    languages = sorted(((lang, w / weight_sum, colors[lang]) for lang, w in weights.items()), key=lambda x: -x[1])

    log = day_log(login, grid["startedAt"], grid["endedAt"], squares, stamps)

    return {
        "login": login,
        "location": user["location"] or "",
        "created": created,
        "uptime": uptime(created, now),
        "years": years,
        "calendar": calendar,
        "log": log,
        "repos": len(repos),
        "private": sum(r["isPrivate"] for r in repos),
        "orgs": len(orgs),
        "commits": commits,
        "languages": languages,
    }


def fetch(url: str) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": "build_assets.py"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read().decode()


SHAPE = re.compile(r"<(path|circle|ellipse|rect|polygon)\b([^>]*)>")
GEOMETRY = re.compile(r'(?<=\s)(d|cx|cy|r|rx|ry|x|y|width|height|points|transform|fill-rule|clip-rule)="[^"]*"')


def glyph(svg_text: str) -> tuple[str, str, str]:
    """Reduce an icon SVG to (viewBox, root fill-rule, bare shapes) so it can be recolored."""
    root = re.search(r"<svg\b[^>]*>", svg_text).group(0)
    view_box = re.search(r'viewBox="([^"]+)"', root).group(1)
    rule = re.search(r'fill-rule="([^"]+)"', root)
    shapes = "".join(
        f"<{tag} {' '.join(m.group(0) for m in GEOMETRY.finditer(attrs))}/>" for tag, attrs in SHAPE.findall(svg_text)
    )
    return view_box, rule.group(1) if rule else "nonzero", shapes


# --------------------------------------------------------------------------- drawing helpers


def esc(text: str) -> str:
    return escape(text, {'"': "&quot;"})


def num(value: float) -> str:
    return f"{value:.2f}".rstrip("0").rstrip(".")


def luminance(hex_color: str) -> float:
    channels = [int(hex_color.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(a: str, b: str) -> float:
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def legible(color: str, background: str, ink: str, minimum: float) -> str:
    """Blend a brand color toward the theme ink until it reads on the background.

    Black and gray marks are meant to be inverted on dark backgrounds, so they take the ink as is.
    """
    src = [int(color[i:i + 2], 16) for i in (0, 2, 4)]
    dst = [int(ink[i:i + 2], 16) for i in (1, 3, 5)]
    if max(src) - min(src) < 24:
        return ink
    for step in range(11):
        mix = "#" + "".join(f"{round(s + (d - s) * step / 10):02x}" for s, d in zip(src, dst))
        if contrast(mix, background) >= minimum:
            return mix
    return ink


def fade(start: float, duration: float = 0.4) -> str:
    """Hold an element hidden until `start`, then fade it in. Static renderers show it."""
    end = start + duration
    return (f'<animate attributeName="opacity" values="0;0;1" keyTimes="0;{start / end:.4f};1" '
            f'dur="{num(end)}s" fill="freeze"/>')


def typed(uid: str, x: float, y: float, size: float, text_svg: str, chars: int, start: float, cps: float = 14) -> str:
    """Reveal `text_svg` one character at a time through an animated clip."""
    step = size * CHAR
    full = chars * step + size
    end = start + chars / cps
    widths = [num(i * step) for i in range(chars)] + [num(full)]
    key_times = ["0"] + [f"{(start + i / cps) / end:.4f}" for i in range(1, chars + 1)]
    return (
        f'<clipPath id="{uid}"><rect x="{num(x - 2)}" y="{num(y - size)}" width="{num(full)}" height="{num(size * 1.6)}">'
        f'<animate attributeName="width" values="{";".join(widths)}" keyTimes="{";".join(key_times)}" '
        f'calcMode="discrete" dur="{num(end)}s" fill="freeze"/></rect></clipPath>'
        f'<g clip-path="url(#{uid})">{text_svg}</g>'
    )


def prompt(t: dict, x: float, y: float, command: str, size: float = 15, start: float | None = None, uid: str = "") -> str:
    arrow = f'<text x="{x}" y="{y}" font-size="{size}" font-weight="700" fill="{t["prompt"]}">❯</text>'
    cx = x + size * 1.3
    text = f'<text x="{num(cx)}" y="{y}" font-size="{size}" fill="{t["fg"]}">{esc(command)}</text>'
    if start is None:
        return arrow + text
    # The arrow appears just before its command starts typing, like a real shell prompt.
    return f'<g>{fade(max(start - 0.2, 0.05), 0.05)}{arrow}</g>' + typed(uid, cx, y, size, text, len(command), start)


def frame(t: dict, width: float, height: float, title: str) -> tuple[str, str]:
    """A terminal window: the background with its title bar, and the border to draw over the contents."""
    chrome = (
        f'<rect width="{num(width)}" height="{num(height)}" rx="12" fill="{t["bg"]}"/>'
        f'<path d="M0 36V12A12 12 0 0 1 12 0H{num(width - 12)}A12 12 0 0 1 {num(width)} 12V36Z" fill="{t["bar"]}"/>'
        f'<path d="M0 36.5H{num(width)}" stroke="{t["border"]}"/>'
        + "".join(f'<circle cx="{22 + 20 * i}" cy="18" r="6" fill="{c}"/>' for i, c in enumerate(DOTS))
        + f'<text x="{num(width / 2)}" y="22.5" font-size="12" text-anchor="middle" fill="{t["muted"]}">{esc(title)}</text>'
    )
    border = (f'<rect x=".5" y=".5" width="{num(width - 1)}" height="{num(height - 1)}" rx="11.5" fill="none" '
              f'stroke="{t["border"]}"/>')
    return chrome, border


def window(t: dict, height: int, title: str, label: str, body: str) -> str:
    chrome, border = frame(t, W, height, title)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{height}" viewBox="0 0 {W} {height}" role="img">'
        f'<title>{esc(label)}</title><style>text{{font-family:{FONT}}}</style>{chrome}{body}{border}</svg>\n'
    )


def polar(cx: float, cy: float, radius: float, bearing: float) -> tuple[float, float]:
    angle = math.radians(bearing)
    return cx + radius * math.sin(angle), cy - radius * math.cos(angle)


# --------------------------------------------------------------------------- cards


def hero(t: dict) -> str:
    ids = (f"h{i}" for i in count())
    x = 36
    body = [
        prompt(t, x, 84, "whoami", start=0.3, uid=next(ids)),
        f'<g>{fade(1.0)}<text x="{x}" y="138" font-size="46" font-weight="700" fill="{t["fg"]}">{esc(NAME)}</text></g>',
        f'<g>{fade(1.25)}<text x="{x}" y="172" font-size="20" fill="{t["prompt"]}">{esc(HEADLINE)}</text></g>',
        prompt(t, x, 222, "cat motto.txt", start=1.8, uid=next(ids)),
        f'<g>{fade(2.95)}<text x="{x}" y="252" font-size="15" fill="{t["muted"]}">{esc(MOTTO[0])}</text></g>',
        f'<g>{fade(3.15)}<text x="{x + 9}" y="274" font-size="15" fill="{t["muted"]}">{esc(MOTTO[1])}</text></g>',
        f'<g>{fade(3.6)}<text x="{x}" y="318" font-size="15" font-weight="700" fill="{t["prompt"]}">❯</text>'
        f'<rect x="{x + 20}" y="305" width="9" height="17" fill="{t["fg"]}">'
        f'<animate attributeName="opacity" values="1;1;0;0" keyTimes="0;.5;.5;1" dur="1.1s" repeatCount="indefinite"/>'
        f'</rect></g>',
    ]

    cx, cy, r, period = 716, 194, 112, 6
    green = t["prompt"]
    radar = [
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{green}" fill-opacity=".04" stroke="{green}" stroke-opacity=".55"/>',
        *(f'<circle cx="{cx}" cy="{cy}" r="{num(r * f)}" fill="none" stroke="{green}" stroke-opacity=".25"/>' for f in (1 / 3, 2 / 3)),
        f'<path d="M{cx - r} {cy}H{cx + r}M{cx} {cy - r}V{cy + r}" stroke="{green}" stroke-opacity=".18"/>',
    ]
    for bearing in range(0, 360, 10):
        inner = r * (0.93 if bearing % 30 == 0 else 0.965)
        (x1, y1), (x2, y2) = polar(cx, cy, inner, bearing), polar(cx, cy, r, bearing)
        radar.append(f'<path d="M{num(x1)} {num(y1)}L{num(x2)} {num(y2)}" stroke="{green}" stroke-opacity=".5"/>')
    for bearing, anchor, dx, dy in ((0, "middle", 0, -8), (90, "start", 7, 4), (180, "middle", 0, 17), (270, "end", -7, 4)):
        lx, ly = polar(cx, cy, r, bearing)
        radar.append(f'<text x="{num(lx + dx)}" y="{num(ly + dy)}" font-size="10" text-anchor="{anchor}" fill="{t["faint"]}">{bearing}°</text>')

    tail_x, tail_y = polar(cx, cy, r, -50)
    radar.append(
        f'<defs><linearGradient id="sweep" gradientUnits="userSpaceOnUse" x1="{num(tail_x)}" y1="0" x2="{cx}" y2="0">'
        f'<stop offset="0" stop-color="{green}" stop-opacity="0"/><stop offset="1" stop-color="{green}" stop-opacity=".45"/>'
        f'</linearGradient></defs>'
        f'<g><animateTransform attributeName="transform" type="rotate" from="0 {cx} {cy}" to="360 {cx} {cy}" '
        f'dur="{period}s" repeatCount="indefinite"/>'
        f'<path d="M{cx} {cy}L{num(tail_x)} {num(tail_y)}A{r} {r} 0 0 1 {cx} {cy - r}Z" fill="url(#sweep)"/>'
        f'<path d="M{cx} {cy}V{cy - r}" stroke="{green}" stroke-width="1.5"/></g>'
        f'<circle cx="{cx}" cy="{cy}" r="2.5" fill="{green}"/>'
    )
    for label, bearing, radius in DOMAINS:
        bx, by = polar(cx, cy, r * radius, bearing)
        begin = f'{num(bearing / 360 * period)}s'
        flash = (f'<animate attributeName="opacity" values="1;.35" dur="{period}s" begin="{begin}" '
                 f'repeatCount="indefinite"/>')
        right = bx >= cx
        radar.append(
            f'<g>{flash}<circle cx="{num(bx)}" cy="{num(by)}" r="4" fill="{green}"/>'
            f'<circle cx="{num(bx)}" cy="{num(by)}" r="8" fill="none" stroke="{green}" stroke-opacity=".4"/>'
            f'<text x="{num(bx + (11 if right else -11))}" y="{num(by + 4)}" font-size="11" '
            f'text-anchor="{"start" if right else "end"}" fill="{t["fg"]}">{label}</text></g>'
        )
    return window(t, 340, "fred@vision360deg: ~", f"{NAME}: {HEADLINE}", "".join(body + radar))


def eye(t: dict, x0: float, y0: float, cols: int = 19, rows: int = 13, pitch: float = 13) -> str:
    """Contribution-cell pixel eye that blinks and glances around."""
    size, cx, cy = pitch - 2, (cols - 1) / 2, (rows - 1) / 2
    cells = t["cells"]
    background, sclera, iris = [], [], []
    clip = []
    for j in range(rows):
        for i in range(cols):
            x, y = x0 + i * pitch, y0 + j * pitch
            rect = f'x="{num(x)}" y="{num(y)}" width="{size}" height="{size}" rx="2"'
            background.append(f'<rect {rect} fill="{cells[0]}"/>')
            dx, dy = i - cx, j - cy
            half = 6.6 * (1 - (dx / 9.6) ** 2)
            if abs(dy) <= half - 0.5:
                sclera.append(f'<rect {rect} fill="{t["eye"][0] if abs(dy) > half - 1.5 else t["eye"][1]}"/>')
                clip.append(f"<rect {rect}/>")
            distance = math.hypot(dx, dy)
            if distance <= 1.6:
                iris.append(f'<rect {rect} fill="{t["pupil"]}"/>')
            elif (dx, dy) == (-2, -2):
                iris.append(f'<rect {rect} fill="{t["shine"]}"/>')
            elif distance <= 3.6:
                iris.append(f'<rect {rect} fill="{t["eye"][2] if distance > 2.9 else t["eye"][3]}"/>')
    ex, ey = x0 + cx * pitch + size / 2, y0 + cy * pitch + size / 2
    glance = (f'<animateTransform attributeName="transform" type="translate" calcMode="discrete" '
              f'values="0 0;{pitch} 0;{pitch} 0;0 0;{-pitch} 0;0 0" keyTimes="0;.3;.45;.55;.75;.9" '
              f'dur="9s" repeatCount="indefinite"/>')
    blink = (f'<animateTransform attributeName="transform" type="scale" values="1 1;1 1;1 .08;1 1" '
             f'keyTimes="0;.9;.95;1" dur="5s" repeatCount="indefinite"/>')
    return (
        f'<clipPath id="lens">{"".join(clip)}</clipPath>{"".join(background)}'
        f'<g transform="translate({num(ex)} {num(ey)})"><g>{blink}<g transform="translate({num(-ex)} {num(-ey)})">'
        f'{"".join(sclera)}<g clip-path="url(#lens)"><g>{glance}{"".join(iris)}</g></g></g></g></g>'
    )


def neofetch(t: dict, d: dict) -> str:
    years = d["years"]
    peak = max(years, key=years.get)
    public = d["repos"] - d["private"]
    rows = [
        ("Uptime", d["uptime"]),
        ("Location", d["location"]),
        ("Repos", f"{d['repos']} original · {public} public · {d['private']} private"),
        ("Orgs", str(d["orgs"])),
        ("Commits", f"{d['commits']:,} authored"),
        ("Contribs", f"{sum(years.values()):,} since {d['created'].year}"),
        ("Busiest", f"{peak}, {years[peak]:,} contributions"),
        ("Focus", FOCUS),
    ]
    x, vx = 316, 440
    body = [
        prompt(t, 36, 70, "neofetch"),
        eye(t, 36, 104),
        f'<text x="{x}" y="104" font-size="16" font-weight="700" fill="{t["prompt"]}">fred<tspan fill="{t["fg"]}">@</tspan>vision360deg</text>',
        f'<path d="M{x} 116H{x + 17 * 16 * CHAR}" stroke="{t["muted"]}" stroke-dasharray="6 3"/>',
    ]
    for i, (key, value) in enumerate(rows):
        y = 142 + i * 24
        body.append(f'<text x="{x}" y="{y}" font-size="14" font-weight="700" fill="{t["accent"]}">{key}</text>'
                    f'<text x="{vx}" y="{y}" font-size="14" fill="{t["fg"]}">{esc(value)}</text>')

    y = 142 + len(rows) * 24
    body.append(f'<text x="{x}" y="{y}" font-size="14" font-weight="700" fill="{t["accent"]}">Languages</text>')
    top, rest = d["languages"][:6], sum(share for _, share, _ in d["languages"][6:])
    segments = [*top, ("Other", rest, t["faint"])]
    bar_x, bar_w = vx, W - vx - 36
    body.append(f'<clipPath id="bar"><rect x="{bar_x}" y="{y - 11}" width="{bar_w}" height="12" rx="6"/></clipPath><g clip-path="url(#bar)">')
    cursor = bar_x
    for _, share, color in segments:
        body.append(f'<rect x="{num(cursor)}" y="{y - 11}" width="{num(share * bar_w + 0.5)}" height="12" fill="{color}"/>')
        cursor += share * bar_w
    body.append("</g>")
    lx, ly = vx, y + 24
    for lang, share, color in segments:
        label = f"{lang} {share * 100:.0f}%"
        width = 14 + len(label) * 12 * CHAR + 16
        if lx + width > W - 30:
            lx, ly = vx, ly + 20
        body.append(f'<circle cx="{num(lx + 4)}" cy="{ly - 4}" r="4" fill="{color}"/>'
                    f'<text x="{num(lx + 14)}" y="{ly}" font-size="12" fill="{t["muted"]}">{esc(label)}</text>')
        lx += width

    blocks_y = 104 + 13 * 13 + 22
    for i, color in enumerate(t["ansi"]):
        body.append(f'<rect x="{36 + i * 31}" y="{blocks_y}" width="27" height="14" rx="2" fill="{color}"/>')
    height = max(ly, blocks_y + 14) + 30
    label = f"neofetch: {d['repos']} repositories, {sum(years.values()):,} contributions since {d['created'].year}"
    return window(t, height, "fred@vision360deg: ~ — neofetch", label, "".join(body))


def journey(t: dict, d: dict) -> str:
    years = sorted(d["years"].items(), reverse=True)
    peak = max(total for _, total in years)
    head = years[0][0]
    x_node, x_year, x_bar, bar_w, x_msg = 44, 64, 120, 240, 414
    top, step = 104, 30
    body = [prompt(t, 36, 70, "git log --graph --oneline"),
            f'<path d="M{x_node} {top - 5}V{top - 5 + (len(years) - 1) * step}" stroke="{t["border"]}" stroke-width="2"/>']
    for i, (year, total) in enumerate(years):
        y = top + i * step
        era = t["prompt"] if year >= AI_ERA else t["swift"]
        if year == head:
            body.append(f'<circle cx="{x_node}" cy="{y - 5}" r="9.5" fill="none" stroke="{t["accent"]}" stroke-width="1.5"/>')
        body.append(f'<circle cx="{x_node}" cy="{y - 5}" r="5.5" fill="{era}"/>'
                    f'<text x="{x_year}" y="{y}" font-size="14" font-weight="700" fill="{t["fg"]}">{year}</text>')
        width = max(3, total / peak * bar_w)
        level = 4 if total > peak * 0.66 else 3 if total > peak * 0.25 else 2
        start = 0.2 + i * 0.07
        body.append(
            f'<rect x="{x_bar}" y="{y - 13}" width="{num(width)}" height="12" rx="3" fill="{t["cells"][level]}">'
            f'<animate attributeName="width" values="0;0;{num(width)}" keyTimes="0;{start / (start + 0.6):.4f};1" '
            f'dur="{num(start + 0.6)}s" fill="freeze"/></rect>'
            f'<g>{fade(start + 0.45, 0.3)}<text x="{num(x_bar + width + 8)}" y="{y - 2}" font-size="12" fill="{t["muted"]}">{total:,}</text></g>'
        )
        ref, message = MILESTONES.get(year, (None, ""))
        if year == head:
            ref = "HEAD -> main"
        parts = []
        if ref == "HEAD -> main":
            parts.append(f'<tspan fill="{t["tag"]}">(</tspan><tspan fill="{t["accent"]}" font-weight="700">HEAD -&gt; </tspan>'
                         f'<tspan fill="{t["prompt"]}" font-weight="700">main</tspan><tspan fill="{t["tag"]}">) </tspan>')
        elif ref:
            parts.append(f'<tspan fill="{t["tag"]}" font-weight="700">({esc(ref)}) </tspan>')
        parts.append(f'<tspan fill="{t["fg"] if year >= AI_ERA or ref else t["muted"]}">{esc(message)}</tspan>')
        body.append(f'<text x="{x_msg}" y="{y}" font-size="13">{"".join(parts)}</text>')

    y = top + len(years) * step + 10
    body.append(
        f'<circle cx="{x_node}" cy="{y - 4}" r="5" fill="{t["swift"]}"/><text x="{x_node + 12}" y="{y}" font-size="12" fill="{t["muted"]}">swift era</text>'
        f'<circle cx="{x_node + 112}" cy="{y - 4}" r="5" fill="{t["prompt"]}"/><text x="{x_node + 124}" y="{y}" font-size="12" fill="{t["muted"]}">ai era</text>'
        f'<text x="{W - 36}" y="{y}" font-size="12" text-anchor="end" fill="{t["faint"]}">bars: contributions per year, public + private</text>'
    )
    label = "git log: contributions per year since " + str(years[-1][0])
    return window(t, y + 26, "fred@vision360deg: ~/journey — git log", label, "".join(body))


def stack(t: dict, icons: dict[str, tuple[str, str, str]]) -> str:
    tile_w, tile_h, pitch_x, pitch_y, x0, top = 68, 60, 72, 70, 118, 92
    body = [prompt(t, 36, 70, "ls ~/stack")]
    for row, (folder, items) in enumerate(STACK):
        y = top + row * pitch_y
        body.append(f'<text x="36" y="{y + tile_h / 2 + 5}" font-size="14" font-weight="700" fill="{t["prompt"]}">{folder}</text>')
        for col, (label, url, color) in enumerate(items):
            x = x0 + col * pitch_x
            view_box, rule, shapes = icons[url]
            ink = legible(color, t["tile"], t["fg"], t["min_contrast"])
            body.append(
                f'<rect x="{x + .5}" y="{y + .5}" width="{tile_w - 1}" height="{tile_h - 1}" rx="10" fill="{t["tile"]}" stroke="{t["border"]}"/>'
                f'<svg x="{x + tile_w / 2 - 13}" y="{y + 9}" width="26" height="26" viewBox="{view_box}">'
                f'<g fill="{ink}" fill-rule="{rule}">{shapes}</g></svg>'
                f'<text x="{x + tile_w / 2}" y="{y + 50}" font-size="10" text-anchor="middle" fill="{t["muted"]}">{esc(label)}</text>'
            )
    height = top + len(STACK) * pitch_y + 14
    label = "Tech stack: " + ", ".join(label for _, items in STACK for label, _, _ in items)
    return window(t, height, "fred@vision360deg: ~/stack — ls", label, "".join(body))


def tag_strip(t: dict, labels: list[str], icons: dict[str, tuple[str, str, str]], max_width: int = 390) -> str:
    """Icon-and-label chips for one project, in balanced rows that fit a README table cell."""
    chip_h, gap, size = 22, 6, 12
    widths = [31 + len(label) * size * CHAR for label in labels]  # 5 pad + 14 icon + 5 gap + text + 7 pad

    def rows(limit: float) -> list[list[int]]:
        lines, x = [[]], 0.0
        for i, w in enumerate(widths):
            if lines[-1] and x + w > limit:
                lines.append([])
                x = 0.0
            lines[-1].append(i)
            x += w + gap
        return lines

    # Narrow the limit while the row count holds, so the last row never ends up with one stray chip.
    limit, count = max_width, len(rows(max_width))
    while limit > max(widths) and len(rows(limit - 1)) == count:
        limit -= 1

    chips, width = [], 0.0
    lines = rows(limit)
    for r, line in enumerate(lines):
        x, y = 0.0, r * (chip_h + gap)
        for i in line:
            url, color = ICONS[labels[i]]
            view_box, rule, shapes = icons[url]
            chips.append(
                f'<rect x="{num(x + .5)}" y="{num(y + .5)}" width="{num(widths[i] - 1)}" height="{chip_h - 1}" rx="6" '
                f'fill="{t["tile"]}" stroke="{t["border"]}"/>'
                f'<svg x="{num(x + 5)}" y="{num(y + 4)}" width="14" height="14" viewBox="{view_box}">'
                f'<g fill="{legible(color, t["tile"], t["fg"], t["min_contrast"])}" fill-rule="{rule}">{shapes}</g></svg>'
                f'<text x="{num(x + 24)}" y="{num(y + 15)}" font-size="{size}" fill="{t["fg"]}">{esc(labels[i])}</text>'
            )
            width, x = max(width, x + widths[i]), x + widths[i] + gap
    height = len(lines) * (chip_h + gap) - gap
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{num(width)}" height="{height}" '
        f'viewBox="0 0 {num(width)} {height}" role="img"><title>{esc(" · ".join(labels))}</title>'
        f'<style>text{{font-family:{FONT}}}</style>{"".join(chips)}</svg>\n'
    )


SNAKE_LENGTH = 4                       # segments at the start
SNAKE_SIZES = (13, 11)                 # head and body squares (px)
SNAKE_STEP, SNAKE_FASTEST = .25, .1    # seconds to cross one square at the start, and at most speed
SNAKE_SPEEDUP = (6, .93)               # every 6 squares eaten, a step takes 7% less time
SNAKE_TAIL = 6                         # segments over which the tail of a long snake fades out
SNAKE_RAMP = .08                       # seconds a segment takes to grow or fade, less than any step
SNAKE_INTRO, SNAKE_REST, SNAKE_FADE = .6, 1.5, .8  # seconds: fade in, rest after the last square, fade out


def snake_game(calendar: list[list[int]]) -> tuple[list[tuple[int, int]], list[tuple[int, int]]]:
    """Play Snake on the contribution grid; return the head's walk and the (step, level) of each square eaten.

    The walk starts with the squares the snake lies on: the straight run in the top rows with the fewest
    contributions under it (those are gone as the game starts). Every square eaten grows the snake by a
    quarter segment per contribution level, so only the brightest squares add a whole segment. The snake
    never leaves the grid, runs into itself or brings its head within a square of its tail. It goes for
    the nearest square it can eat and still fall in two squares behind its tail afterwards, follows its
    tail while no square is safe, and when it gets cornered anyway, takes back its last choices for others.
    """
    cols, rows = len(calendar), len(calendar[0])

    def neighbours(cell):
        c, r = cell
        return [(c + dc, r + dr) for dc, dr in ((0, 1), (1, 0), (0, -1), (-1, 0))
                if 0 <= c + dc < cols and 0 <= r + dr < rows]

    class Snake:
        """Its squares from tail to head, the two squares its tail left last, the squares left to eat
        with their levels, and the quarter segments it has grown."""

        def __init__(self, body, food, quarters=0, trail=()):
            self.body, self.food, self.quarters = deque(body), dict(food), quarters
            self.occupied, self.trail = set(self.body), deque(trail, maxlen=2)

        def copy(self):
            return Snake(self.body, self.food, self.quarters, self.trail)

        def move(self, cell) -> bool:
            """Move the head onto cell and eat what is there; False if the snake runs into itself or its
            head comes within a square of its tail, corners included."""
            level = self.food.pop(cell, 0)
            if -(-(self.quarters + level) // 4) == -(-self.quarters // 4):  # no new segment: the tail moves on
                self.trail.append(self.body.popleft())
                self.occupied.remove(self.trail[-1])
            self.quarters += level
            tail = self.body[0]
            if cell in self.occupied or max(abs(cell[0] - tail[0]), abs(cell[1] - tail[1])) < 2:
                return False
            self.body.append(cell)
            self.occupied.add(cell)
            return True

    def follow(snake, path):
        """The snake after moving along path, worked out on a copy; None if a move is not allowed."""
        snake = snake.copy()
        return snake if all(snake.move(cell) for cell in path) else None

    def paths(snake, goals, timed=False, walls=()):
        """Shortest paths from the head to the goal squares, nearest first, around the snake's body and
        never right next to where its tail will be by then (if it doesn't grow on the way).

        The tail's square is open, as the tail leaves it while the head moves; timed paths also cross
        squares the rest of the body will have left by the time the head gets there.
        """
        body = snake.body
        head, tail = body[-1], body[0]
        leaves = {cell: j + 1 for j, cell in enumerate(body)}  # moves until the body leaves a square
        prev, depth, queue, found = {head: None}, {head: 0}, deque([head]), []
        while queue:
            cell = queue.popleft()
            d = depth[cell] + 1
            for nxt in neighbours(cell):
                if nxt in prev or nxt in walls or nxt in snake.occupied and (d < leaves[nxt] if timed else nxt != tail):
                    continue
                if d < len(body) and nxt not in goals and max(abs(nxt[0] - body[d][0]), abs(nxt[1] - body[d][1])) < 2:
                    continue
                prev[nxt], depth[nxt] = cell, d
                queue.append(nxt)
                if nxt in goals:
                    found.append(nxt)
        for goal in found:
            steps = [goal]
            while prev[steps[-1]] != head:
                steps.append(prev[steps[-1]])
            yield steps[::-1]

    def tail_path(snake):
        """The head's path to two squares behind its tail, from where it can follow the tail around:
        [] if it is there already, None if it can't get there."""
        goal = snake.trail[0] if snake.trail else snake.body[0]
        if snake.body[-1] == goal:
            return []
        return next(paths(snake, {goal}, walls={*snake.trail, snake.body[0]} - {goal}), None)

    def choices(snake):
        """Ways forward, best first: paths to the nearest squares after which the head can still fall in
        behind the tail, then single moves, those that keep the tail in reach the long way round first."""
        for path in islice(paths(snake, snake.food, timed=True), 8):
            end = follow(snake, path)
            if end and (not end.food or tail_path(end) is not None):
                yield path
        moves = []
        for cell in neighbours(snake.body[-1]):
            if end := follow(snake, [cell]):
                to_tail = tail_path(end)
                moves.append((to_tail is not None, len(to_tail or ()), cell))
        for *_, cell in sorted(moves, reverse=True):
            yield [cell]

    food = {(c, r): level for c, column in enumerate(calendar) for r, level in enumerate(column) if level}
    spawn = min((sum((c + i, r) in food for i in range(SNAKE_LENGTH)), r, c)
                for r in range(rows) for c in range(cols - SNAKE_LENGTH + 1))
    walk = [(spawn[2] + i, spawn[1]) for i in range(SNAKE_LENGTH)]
    eats = [(k, food.pop(cell)) for k, cell in enumerate(walk) if cell in food]  # gone as the game starts
    snake, plan, decisions, retries = Snake(walk, food), [], [], 0
    while snake.food and len(walk) < 20 * cols * rows:
        if not plan:
            saved = snake.copy()
            decisions.append((saved, len(walk), len(eats), choices(saved)))
            while (plan := next(decisions[-1][3], None)) is None:  # cornered: take back the last choice
                decisions.pop()
                if not decisions or retries == 2000:
                    return walk, eats  # nowhere left to go: game over
                retries += 1
                saved, moved, eaten, _ = decisions[-1]
                snake = saved.copy()
                del walk[moved:], eats[eaten:]
            plan = list(plan)
        step = plan.pop(0)
        if step in snake.food:
            eats.append((len(walk), snake.food[step]))
        snake.move(step)
        walk.append(step)
    return walk, eats


def snake_card(t: dict, calendar: list[list[int]], log: dict) -> str:
    """Last year's contribution grid with a game of Snake that eats every square with contributions,
    over a terminal that logs what went into each square as the snake eats it."""
    walk, eats = snake_game(calendar)
    first, steps = SNAKE_LENGTH - 1, len(walk) - 1  # the head starts on walk[first]
    grown = [(k, level) for k, level in eats if k > first]  # the squares eaten during the game
    every, factor = SNAKE_SPEEDUP
    paces, bites, eaten = [0.0] * (first + 1), {k for k, _ in grown}, 0
    for k in range(first + 1, steps + 1):  # step k takes the head from walk[k - 1] to walk[k]
        eaten += k - 1 in bites
        paces.append(max(SNAKE_FASTEST, SNAKE_STEP * factor ** (eaten // every)))
    times = list(accumulate(paces[1:], initial=SNAKE_INTRO))  # when the head reaches each square
    rest = times[-1] + SNAKE_REST  # then the snake fades out and the squares come back
    cycle = round(rest + SNAKE_FADE, 2)
    loop, pitch, empty = f'dur="{num(cycle)}s" repeatCount="indefinite"', 16, t["cells"][0]
    width, height = len(calendar) * pitch, len(calendar[0]) * pitch

    def frac(value: float) -> str:
        return f"{value:.5f}".rstrip("0").rstrip(".")

    def at(seconds: float) -> str:
        return frac(seconds / cycle)

    # The snake's length in segments once it has eaten j squares, and when it eats the j-th.
    lengths = [SNAKE_LENGTH + q / 4 for q in accumulate((level for _, level in grown), initial=0)]
    changes = [0.0, *(times[k] for k, _ in grown)]

    def track(values: list[str]) -> str:
        """values and keyTimes for something that turns into values[j] when the j-th square is eaten."""
        frames = [(0.0, values[0])]
        for j in range(1, len(values)):
            if values[j] != values[j - 1]:
                frames += [(changes[j], values[j - 1]), (changes[j] + SNAKE_RAMP, values[j])]
        frames.append((cycle, values[-1]))
        return f'values="{";".join(v for _, v in frames)}" keyTimes="{";".join(at(s) for s, _ in frames)}"'

    bitten = {walk[k]: times[k] for k, _ in eats}
    cells = []
    for c, column in enumerate(calendar):
        for r, level in enumerate(column):
            color = t["cells"][level]
            cell = f'<rect x="{2 + c * pitch}" y="{2 + r * pitch}" width="12" height="12" rx="2" fill="{color}"'
            if (c, r) in bitten:
                bite = bitten[(c, r)]
                cell += (f'><animate attributeName="fill" {loop} values="{color};{color};{empty};{empty};{color}" '
                         f'keyTimes="0;{at(bite)};{at(bite + .05)};{at(rest)};1"/></rect>')
            else:
                cell += "/>"
            cells.append(cell)

    # Every segment follows the head along its walk, one square further behind, at the head's pace.
    turns = [0, *(k for k in range(1, steps)
                  if (walk[k][0] - walk[k - 1][0], walk[k][1] - walk[k - 1][1])
                  != (walk[k + 1][0] - walk[k][0], walk[k + 1][1] - walk[k][1])), steps]
    route = "M" + " L".join(f"{walk[k][0] * pitch} {walk[k][1] * pitch}" for k in turns)
    knots = {first, steps, *(k for k in range(first + 1, steps) if paces[k + 1] != paces[k])}
    segments = []
    for i in reversed(range(math.ceil(lengths[-1]))):  # the head is drawn last, on top
        moments = sorted(knots | {i} if first < i < steps else knots)
        points = [max(first - i, 0), *(max(k - i, 0) for k in moments), max(steps - i, 0)]
        side = SNAKE_SIZES[0] if i == 0 else SNAKE_SIZES[1]
        segment = (f'<rect x="{num(-side / 2)}" y="{num(-side / 2)}" width="{num(side)}" height="{num(side)}" '
                   f'rx="{num(side * .3)}"><animateMotion {loop} calcMode="linear" '
                   f'keyTimes="0;{";".join(at(times[k]) for k in moments)};1" '
                   f'keyPoints="{";".join(frac(p / steps) for p in points)}"><mpath xlink:href="#route"/></animateMotion>')
        grow = [min(max(length - i, 0), 1) for length in lengths]  # how much of the segment there is yet
        if min(grow) < 1:
            segment += f'<animateTransform attributeName="transform" type="scale" {loop} {track(list(map(frac, grow)))}/>'
        fade = [min(max((length - i) / min(SNAKE_TAIL, length / 2), 0), 1) for length in lengths]  # toward the tail
        if min(fade) < 1:
            segment += f'<animate attributeName="opacity" {loop} {track(list(map(frac, fade)))}/>'
        segments.append(segment + "</rect>")

    light, dark = ([int(color[i:i + 2], 16) for i in (1, 3, 5)] for color in t["snake"])
    growth = lengths[-1] - SNAKE_LENGTH or 1
    shades = ["#" + "".join(f"{round(a + (b - a) * (length - SNAKE_LENGTH) / growth):02x}" for a, b in zip(light, dark))
              for length in lengths]  # darker as the snake grows

    # One terminal window: the command, the grid with the snake, then a line per square eaten,
    # scrolling up as they come.
    inset, grid_top, rows, lead, char = (W - width) / 2, 76, 12, 18, 12 * CHAR
    log_top = grid_top + height + 16
    tall = log_top + rows * lead + 14
    x_clock = inset + 2  # lines up with the first column of squares
    x_date, x_day, x_square = x_clock + 7 * char, x_clock + 18 * char, x_clock + 22 * char
    x_count = x_square + 12 + 3 * char  # counts end here
    x_items = x_count + 2 * char
    room = int((W - x_clock - x_items) / char)  # characters left for what went into the square

    def describe(kind: str, n: int, name: str | None) -> list[tuple[str, str]]:
        if kind == "private":
            return [(f"{n} private", t["faint"])]
        if kind == "fork":
            return [(f"forked {n} repo{'s' * (n != 1)}", t["muted"])]
        lead_in = "new repo" if kind == "repo" else f"{n} {kind}{'s' * (n != 1)}"
        if name:
            return [(lead_in + " ", t["fg"]), (name, t["accent"])]
        return [(lead_in if kind == "repo" else lead_in + " elsewhere", t["muted"])]

    def entry(y: float, cell: tuple[int, int]) -> str:
        date, count, items, clock = log[cell]
        parts, used = [], 0
        for index, item in enumerate(items):
            piece = describe(*item)
            length = sum(len(text) for text, _ in piece) + 3 * bool(parts)
            if used + length > room - (len(f" · +{len(items)} more") if index < len(items) - 1 else 0):
                parts.append((f"{' · ' * bool(parts)}+{len(items) - index} more", t["faint"]))
                break
            parts += [(" · ", t["faint"])] * bool(parts) + piece
            used += length
        spans = "".join(f'<tspan fill="{color}">{esc(text)}</tspan>' for text, color in parts)
        return (
            f'<rect x="{num(x_square)}" y="{y - 9}" width="9" height="9" rx="2" fill="{t["cells"][calendar[cell[0]][cell[1]]]}"/>'
            f'<text y="{y}"><tspan x="{num(x_clock)}" fill="{t["faint"]}">{clock or "--:--"}</tspan>'
            f'<tspan x="{num(x_date)}" fill="{t["muted"]}">{date}</tspan>'
            f'<tspan x="{num(x_day)}" fill="{t["faint"]}">{datetime.fromisoformat(date).strftime("%a")}</tspan>'
            f'<tspan x="{num(x_count - len(str(count)) * char)}" font-weight="700" fill="{t["fg"]}">{count}</tspan>'
            f'<tspan x="{num(x_items)}">{spans}</tspan></text>'
        )

    baseline = log_top + 13
    shows = [times[k] for k, _ in eats] + [times[-1] + .3]  # when each line comes up; the summary last
    lines = []
    for index, (k, _) in enumerate(eats):
        lines.append(f'<g><animate attributeName="opacity" {loop} calcMode="discrete" values="0;1" '
                     f'keyTimes="0;{at(shows[index])}"/>{entry(baseline + index * lead, walk[k])}</g>')
    summary = (f"✓ {len(eats)} squares eaten · {sum(log[walk[k]][1] for k, _ in eats)} contributions · "
               f"snake grew to {num(lengths[-1])} segments")
    lines.append(f'<g><animate attributeName="opacity" {loop} calcMode="discrete" values="0;1" keyTimes="0;{at(shows[-1])}"/>'
                 f'<text x="{num(x_clock)}" y="{baseline + len(eats) * lead}" fill="{t["prompt"]}">{esc(summary)}</text></g>')
    frames, shift = [(0.0, 0)], 0
    for index, seconds in enumerate(shows):  # scroll once all the lines of a moment are up
        target = max(0, index - rows + 1) * lead
        if target != shift and (index == len(shows) - 1 or shows[index + 1] != seconds):
            frames += [(seconds, shift), (seconds + SNAKE_RAMP, target)]
            shift = target
    frames.append((cycle, shift))
    chrome, border = frame(t, W, tall, "fred@vision360deg: ~/contributions — snake")
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{W}" '
        f'height="{tall}" viewBox="0 0 {W} {tall}" role="img">'
        f'<title>A game of Snake eating my contributions of the last year, logging what went into each square</title>'
        f'<style>text{{font-family:{FONT}}}</style><defs><path id="route" d="{route}"/>'
        f'<clipPath id="screen"><rect y="{log_top}" width="{W}" height="{rows * lead}"/></clipPath></defs>{chrome}'
        f'{prompt(t, x_clock, 60, "snake --eat ~/contributions")}'
        f'<g transform="translate({num(inset)} {grid_top})">{"".join(cells)}'
        f'<g transform="translate(8 8)" fill="{shades[0]}"><animate attributeName="fill" {loop} {track(shades)}/>'
        f'<animate attributeName="opacity" {loop} values="0;1;1;0" keyTimes="0;{at(SNAKE_INTRO)};{at(rest)};1"/>'
        f'{"".join(segments)}</g></g>'
        f'<g clip-path="url(#screen)" font-size="12"><g><animate attributeName="opacity" {loop} values="1;1;0" '
        f'keyTimes="0;{at(rest)};1"/><g><animateTransform attributeName="transform" type="translate" {loop} '
        f'values="{";".join(f"0 {-y}" for _, y in frames)}" keyTimes="{";".join(at(s) for s, _ in frames)}"/>'
        f'{"".join(lines)}</g></g></g>{border}</svg>\n'
    )


def stats_of(d: dict) -> dict:
    """Totals worth comparing between runs: what the cards show, without the drawing."""
    return {
        "uptime": d["uptime"],
        "contributions": {str(year): total for year, total in sorted(d["years"].items())},
        "repos": {"total": d["repos"], "public": d["repos"] - d["private"], "private": d["private"]},
        "orgs": d["orgs"],
        "commits": d["commits"],
        "languages": {lang: round(share * 100) for lang, share, _ in d["languages"] if round(share * 100)},
    }


def change_message(old: dict | None, new: dict) -> str:
    """Commit message naming what moved since the previous snapshot."""
    if old is None:
        return "Update profile cards\n\n- First snapshot of the card totals\n"
    repos = "{total} ({public} public, {private} private)"
    body = [
        f"- Contributions in {year}: {old['contributions'].get(year, 0):,} → {total:,}"
        for year, total in new["contributions"].items()
        if total != old["contributions"].get(year, 0)
    ]
    if new["repos"] != old["repos"]:
        body.append(f"- Repos: {repos.format(**old['repos'])} → {repos.format(**new['repos'])}")
    if new["orgs"] != old["orgs"]:
        body.append(f"- Organizations: {old['orgs']} → {new['orgs']}")
    if new["commits"] != old["commits"]:
        body.append(f"- Commits authored: {old['commits']:,} → {new['commits']:,}")
    shifts = [
        f"{lang} {old['languages'].get(lang, 0)}% → {new['languages'].get(lang, 0)}%"
        for lang in dict.fromkeys([*new["languages"], *old["languages"]])
        if new["languages"].get(lang, 0) != old["languages"].get(lang, 0)
    ]
    if shifts:
        body.append("- Languages: " + ", ".join(shifts))
    body.append(f"- Uptime: {new['uptime']}")

    deltas = (
        (sum(new["contributions"].values()) - sum(old["contributions"].values()), "contribution"),
        (new["repos"]["total"] - old["repos"]["total"], "repo"),
        (new["commits"] - old["commits"], "commit"),
        (new["orgs"] - old["orgs"], "org"),
    )
    headline = ", ".join(f"{n:+,} {word}{'' if abs(n) == 1 else 's'}" for n, word in deltas if n)
    subject = headline or ("language mix" if shifts else "uptime")
    return f"Update profile cards: {subject}\n\n" + "\n".join(body) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--message", type=Path, metavar="FILE",
                        help="also write a commit message naming what changed since the last run")
    args = parser.parse_args()

    data = collect()
    urls = sorted({url for url, _ in ICONS.values()})
    with ThreadPoolExecutor(8) as pool:
        icons = dict(zip(urls, pool.map(lambda u: glyph(fetch(u)), urls)))
    (ASSETS / "tags").mkdir(parents=True, exist_ok=True)
    for theme, t in THEMES.items():
        cards = {"hero": hero(t), "neofetch": neofetch(t, data), "journey": journey(t, data), "stack": stack(t, icons),
                 "snake": snake_card(t, data["calendar"], data["log"])}
        for name, svg in cards.items():
            (ASSETS / f"{name}-{theme}.svg").write_text(svg, encoding="utf-8")
        for project, labels in PROJECT_TAGS.items():
            (ASSETS / "tags" / f"{project}-{theme}.svg").write_text(tag_strip(t, labels, icons), encoding="utf-8")

    stats = stats_of(data)
    previous = json.loads(STATS.read_text(encoding="utf-8")) if STATS.exists() else None
    STATS.write_text(json.dumps(stats, indent=2) + "\n", encoding="utf-8")
    if args.message:
        args.message.write_text(change_message(previous, stats), encoding="utf-8")
    print(f"wrote {len(THEMES) * 5} cards, {len(THEMES) * len(PROJECT_TAGS)} tag strips and {STATS.name} to {ASSETS}")


if __name__ == "__main__":
    main()
