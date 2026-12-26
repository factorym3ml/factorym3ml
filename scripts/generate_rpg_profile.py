#!/usr/bin/env python3
"""Generate dynamic Retro RPG SVG cards for factorym3ml's GitHub profile."""

from __future__ import annotations

import datetime as dt
import html
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USER", "factorym3ml")
ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"

DAILY_QUESTS = [
    (
        "Baghdad Guild Oracle",
        "Ship small, craft with soul. Every clean commit builds a digital monument.",
        "حجر على حجر.. يرتفع الصرح الرقمي.",
    ),
    (
        "Side Quest: Token Alchemy",
        "Trim wasted context, index the signal, and let your agents fly faster.",
        "الذكاء مو بكثرة الكلام، الذكاء بدقة الإشارة.",
    ),
    (
        "Design Tavern Tip",
        "Great engineering without UX is a dungeon without a map. Design both.",
        "الكود القوي يحتاج واجهة تحچي ويه المستخدم.",
    ),
    (
        "Main Quest: YABAH Mobility",
        "Solve real problems in your own city — local impact scales globally.",
        "أفضل كود هو اللي يسهّل حياة الناس بالشارع.",
    ),
    (
        "Retro Arcade Law #42",
        "Believe. Refactor the boss level before adding new stages.",
        "نظّف الكود قبل لا تبني المرحلة الجاية.",
    ),
    (
        "Tigris Night Shift",
        "Coffee, dark mode, Kotlin & Python — Baghdad builds while the world sleeps.",
        "قهوة وليل بغداد.. وكتابة مستقبل جديد.",
    ),
    (
        "Pixel Craftsmanship",
        "Zero broken third-party widgets: own your SVGs, own your uptime.",
        "لا تعتمد على سيرفر خارجي يوكف بروفايلك.",
    ),
]

GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    createdAt
    followers { totalCount }
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            contributionCount
            date
          }
        }
      }
    }
    repositories(first: 30, ownerAffiliations: OWNER, isFork: false) {
      totalCount
      nodes {
        name
        stargazerCount
        primaryLanguage { name color }
        languages(first: 8, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node { name color }
          }
        }
      }
    }
  }
}
"""


def fetch_json(url: str, token: str | None = None, payload: dict | None = None) -> dict:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": f"{USERNAME}-rpg-profile-generator",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def compute_streaks(weeks: list[dict]) -> tuple[int, int]:
    days = []
    for week in weeks:
        for day in week.get("contributionDays", []):
            days.append((day["date"], int(day["contributionCount"])))
    days.sort(key=lambda item: item[0])

    longest = 0
    running = 0
    for _, count in days:
        if count > 0:
            running += 1
            longest = max(longest, running)
        else:
            running = 0

    current = 0
    for _, count in reversed(days):
        if count > 0:
            current += 1
        elif current == 0:
            # Allow today to still be 0 before a commit is pushed
            continue
        else:
            break
    return current, longest


def gather_stats() -> dict:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    now = dt.datetime.now(dt.timezone.utc)

    if token:
        try:
            res = fetch_json(
                "https://api.github.com/graphql",
                token=token,
                payload={"query": GRAPHQL_QUERY, "variables": {"login": USERNAME}},
            )
            user = res["data"]["user"]
            created_at = dt.datetime.fromisoformat(user["createdAt"].replace("Z", "+00:00"))
            years_active = max(1, round((now - created_at).days / 365.25, 1))
            contribs = user["contributionsCollection"]
            cal = contribs["contributionCalendar"]
            current_streak, longest_streak = compute_streaks(cal.get("weeks", []))

            repos = user["repositories"]
            total_stars = sum(r.get("stargazerCount", 0) for r in repos.get("nodes", []))

            lang_totals: dict[str, dict] = {}
            for repo in repos.get("nodes", []):
                for edge in repo.get("languages", {}).get("edges", []):
                    name = edge["node"]["name"]
                    color = edge["node"].get("color") or "#38bdf8"
                    size = int(edge.get("size", 0))
                    if name not in lang_totals:
                        lang_totals[name] = {"size": 0, "color": color}
                    lang_totals[name]["size"] += size

            return {
                "years_active": years_active,
                "followers": int(user["followers"]["totalCount"]),
                "repo_count": int(repos["totalCount"]),
                "total_stars": total_stars,
                "commits_1y": int(contribs["totalCommitContributions"])
                + int(contribs["restrictedContributionsCount"]),
                "prs_1y": int(contribs["totalPullRequestContributions"]),
                "total_contribs": int(cal["totalContributions"]),
                "current_streak": current_streak,
                "longest_streak": longest_streak,
                "languages": lang_totals,
                "synced_at": now.strftime("%Y-%m-%d %H:%M UTC"),
            }
        except (urllib.error.URLError, KeyError, ValueError):
            pass

    # Fallback: public REST API (works without token)
    user = fetch_json(f"https://api.github.com/users/{USERNAME}", token=token)
    repos = fetch_json(
        f"https://api.github.com/users/{USERNAME}/repos?per_page=100&type=owner",
        token=token,
    )
    created_at = dt.datetime.fromisoformat(user["created_at"].replace("Z", "+00:00"))
    years_active = max(1, round((now - created_at).days / 365.25, 1))
    total_stars = sum(int(r.get("stargazers_count", 0)) for r in repos if not r.get("fork"))

    lang_colors = {
        "Python": "#ffd166",
        "HTML": "#ff4d6d",
        "Kotlin": "#a78bfa",
        "Swift": "#fb923c",
        "TypeScript": "#38bdf8",
        "JavaScript": "#fde047",
        "CSS": "#38bdf8",
    }
    lang_totals: dict[str, dict] = {}
    for repo in repos:
        if repo.get("fork"):
            continue
        lang = repo.get("language")
        if lang:
            lang_totals[lang] = {
                "size": lang_totals.get(lang, {}).get("size", 0) + max(1, int(repo.get("size", 1))),
                "color": lang_colors.get(lang, "#00f5d4"),
            }

    return {
        "years_active": years_active,
        "followers": int(user.get("followers", 0)),
        "repo_count": int(user.get("public_repos", len(repos))),
        "total_stars": total_stars,
        "commits_1y": 0,
        "prs_1y": 0,
        "total_contribs": 0,
        "current_streak": 0,
        "longest_streak": 0,
        "languages": lang_totals,
        "synced_at": now.strftime("%Y-%m-%d %H:%M UTC"),
    }


def rank_for_level(level: int) -> str:
    if level >= 40:
        return "GRANDMASTER ARCHITECT"
    if level >= 25:
        return "ARCANE COMMANDER"
    if level >= 15:
        return "PIXEL ARCHITECT"
    if level >= 8:
        return "CODE RANGER"
    return "GUILD APPRENTICE"


def pixel_segments(x: int, y: int, width: int, height: int, pct: float, color: str, count: int = 14) -> str:
    """Render chunky 16-bit segmented pixel blocks inside a bar."""
    gap = 3
    seg_w = max(4, (width - (count - 1) * gap) // count)
    filled = max(1, round((pct / 100.0) * count)) if pct > 0 else 0
    blocks = []
    for i in range(count):
        bx = x + i * (seg_w + gap)
        opacity = "1" if i < filled else "0.18"
        blocks.append(f'<rect x="{bx}" y="{y}" width="{seg_w}" height="{height}" rx="1" fill="{color}" fill-opacity="{opacity}" />')
    return "\n    ".join(blocks)


def build_rpg_stats_svg(stats: dict) -> str:
    xp = (
        stats["total_contribs"] * 25
        + stats["repo_count"] * 120
        + stats["total_stars"] * 80
        + stats["followers"] * 40
        + int(stats["years_active"] * 250)
    )
    xp_per_level = 250
    level = max(1, 1 + xp // xp_per_level)
    xp_into_level = xp % xp_per_level
    xp_pct = max(8, min(100, round((xp_into_level / xp_per_level) * 100)))
    rank_title = rank_for_level(level)

    str_val = min(99, 62 + stats["total_contribs"] // 3 + stats["repo_count"] * 3)
    int_val = min(99, 76 + int(stats["years_active"] * 3) + stats["prs_1y"] * 2)
    dex_val = min(99, 78 + stats["longest_streak"] * 2 + stats["repo_count"] * 2)
    cha_val = min(99, 68 + stats["followers"] * 2 + stats["total_stars"] * 4)

    lang_items = sorted(
        stats["languages"].items(), key=lambda kv: kv[1]["size"], reverse=True
    )[:4]
    total_lang_size = sum(item[1]["size"] for item in lang_items) or 1

    lang_rows = []
    for idx, (name, meta) in enumerate(lang_items):
        pct = round((meta["size"] / total_lang_size) * 100, 1)
        y = 172 + idx * 36
        color = html.escape(meta["color"] or "#00f5d4")
        safe_name = html.escape(name)
        segs = pixel_segments(470, y + 6, 392, 10, pct, color, count=20)
        lang_rows.append(
            f"""
    <text x="470" y="{y}" class="mono" font-size="13" font-weight="900" fill="#ffffff">{safe_name}</text>
    <text x="862" y="{y}" text-anchor="end" class="mono" font-size="13" font-weight="900" fill="{color}">{pct}%</text>
    {segs}"""
        )

    if not lang_rows:
        lang_rows.append(
            '<text x="470" y="190" class="mono" font-size="13" font-weight="700" fill="#cbd5e1">No public language telemetry yet.</text>'
        )

    def attr_bar(label: str, val: int, y: int, color: str) -> str:
        segs = pixel_segments(148, y - 11, 204, 12, float(val), color, count=12)
        return f"""
    <text x="32" y="{y}" class="mono" font-size="12.5" font-weight="900" fill="#ffffff">{label}</text>
    {segs}
    <text x="414" y="{y}" text-anchor="end" class="mono" font-size="13" font-weight="900" fill="{color}">{val}/99</text>"""

    xp_segs = pixel_segments(34, 114, 378, 12, float(xp_pct), "#ffd166", count=18)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 340" width="100%" role="img" aria-label="RPG Character Sheet and Live GitHub Stats">
  <defs>
    <linearGradient id="bgStats" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#070b14" />
      <stop offset="100%" stop-color="#0f172a" />
    </linearGradient>
    <style>
      .mono {{ font-family: "Cascadia Mono", "JetBrains Mono", Consolas, "Courier New", monospace; }}
    </style>
  </defs>

  <rect x="0" y="0" width="900" height="340" rx="8" fill="url(#bgStats)" stroke="#00f5d4" stroke-width="2" />
  <rect x="8" y="8" width="884" height="34" rx="4" fill="#0b132b" stroke="#334155" stroke-width="1" />
  <text x="22" y="30" class="mono" font-size="14" font-weight="900" fill="#00f5d4">⚔️ CHARACTER SHEET &amp; LIVE TELEMETRY</text>
  <text x="876" y="30" text-anchor="end" class="mono" font-size="11.5" font-weight="800" fill="#cbd5e1">SYNCED: {html.escape(stats["synced_at"])}</text>

  <!-- Left Panel: RPG Character Stats -->
  <rect x="14" y="52" width="420" height="274" rx="6" fill="#0b132b" stroke="#ffd166" stroke-width="2" />
  <text x="32" y="78" class="mono" font-size="15" font-weight="900" fill="#ffd166">RANK: {html.escape(rank_title)}</text>
  <text x="414" y="78" text-anchor="end" class="mono" font-size="16" font-weight="900" fill="#00f5d4">LVL {level}</text>

  <!-- Chunky XP Bar -->
  <text x="32" y="104" class="mono" font-size="11.5" font-weight="900" fill="#cbd5e1">EXPERIENCE (XP)</text>
  <text x="414" y="104" text-anchor="end" class="mono" font-size="12" font-weight="900" fill="#ffd166">{xp:,} XP ({xp_into_level}/{xp_per_level})</text>
  <rect x="30" y="110" width="386" height="20" rx="3" fill="#040712" stroke="#475569" stroke-width="1.2" />
  {xp_segs}

  <line x1="32" y1="146" x2="414" y2="146" stroke="#1e293b" stroke-width="1.5" />
  <text x="32" y="168" class="mono" font-size="12.5" font-weight="900" fill="#38bdf8">BASE ATTRIBUTES</text>

  {attr_bar("STR · CODE", str_val, 198, "#ff4d6d")}
  {attr_bar("INT · AI/SYS", int_val, 234, "#00f5d4")}
  {attr_bar("DEX · UI/APP", dex_val, 270, "#38bdf8")}
  {attr_bar("CHA · GUILD", cha_val, 306, "#ffd166")}

  <!-- Right Panel: Live GitHub Telemetry & Language Mastery -->
  <rect x="448" y="52" width="438" height="274" rx="6" fill="#0b132b" stroke="#38bdf8" stroke-width="2" />
  <text x="466" y="78" class="mono" font-size="14" font-weight="900" fill="#38bdf8">📊 GITHUB REALM STATS</text>

  <!-- 4 Bold Stat Tiles -->
  <rect x="466" y="90" width="96" height="52" rx="5" fill="#111c36" stroke="#334155" stroke-width="1.2" />
  <text x="514" y="116" text-anchor="middle" class="mono" font-size="20" font-weight="900" fill="#ffd166">{stats["total_contribs"]}</text>
  <text x="514" y="134" text-anchor="middle" class="mono" font-size="10.5" font-weight="800" fill="#e2e8f0">CONTRIBS</text>

  <rect x="569" y="90" width="96" height="52" rx="5" fill="#111c36" stroke="#334155" stroke-width="1.2" />
  <text x="617" y="116" text-anchor="middle" class="mono" font-size="20" font-weight="900" fill="#00f5d4">{stats["repo_count"]}</text>
  <text x="617" y="134" text-anchor="middle" class="mono" font-size="10.5" font-weight="800" fill="#e2e8f0">REPOS</text>

  <rect x="672" y="90" width="96" height="52" rx="5" fill="#111c36" stroke="#334155" stroke-width="1.2" />
  <text x="720" y="116" text-anchor="middle" class="mono" font-size="20" font-weight="900" fill="#ff4d6d">{stats["total_stars"]}</text>
  <text x="720" y="134" text-anchor="middle" class="mono" font-size="10.5" font-weight="800" fill="#e2e8f0">STARS</text>

  <rect x="775" y="90" width="95" height="52" rx="5" fill="#111c36" stroke="#334155" stroke-width="1.2" />
  <text x="822" y="116" text-anchor="middle" class="mono" font-size="20" font-weight="900" fill="#38bdf8">{stats["followers"]}</text>
  <text x="822" y="134" text-anchor="middle" class="mono" font-size="10.5" font-weight="800" fill="#e2e8f0">FOLLOWERS</text>

  {"".join(lang_rows)}

  <text x="470" y="312" class="mono" font-size="11.5" font-weight="800" fill="#cbd5e1">STREAK: {stats["current_streak"]}d (MAX {stats["longest_streak"]}d)  ·  ACTIVE {stats["years_active"]} YRS</text>
</svg>
"""


def build_daily_quest_svg() -> str:
    baghdad_tz = dt.timezone(dt.timedelta(hours=3))
    now_baghdad = dt.datetime.now(baghdad_tz)
    day_index = now_baghdad.timetuple().tm_yday % len(DAILY_QUESTS)
    speaker, quote_en, quote_ar = DAILY_QUESTS[day_index]
    date_label = now_baghdad.strftime("%Y-%m-%d · BAGHDAD TIME")

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 155" width="100%" role="img" aria-label="Daily RPG Dialogue Box">
  <defs>
    <style>
      .mono {{ font-family: "Cascadia Mono", "JetBrains Mono", Consolas, "Courier New", monospace; }}
      .ar {{ font-family: "Segoe UI", Tahoma, Arial, sans-serif; }}
      .bob {{ animation: bobAnim 0.85s steps(2, start) infinite; }}
      @keyframes bobAnim {{ 0% {{ transform: translateY(0); }} 100% {{ transform: translateY(5px); }} }}
    </style>
  </defs>

  <rect x="0" y="0" width="900" height="155" rx="8" fill="#040712" stroke="#ffffff" stroke-width="2.5" />
  <rect x="6" y="6" width="888" height="143" rx="5" fill="#0b132b" stroke="#38bdf8" stroke-width="1.8" />

  <g transform="translate(20, 24)">
    <rect x="0" y="0" width="106" height="106" rx="6" fill="#050814" stroke="#ffd166" stroke-width="2" />
    <rect x="34" y="22" width="10" height="14" fill="#00f5d4" />
    <rect x="52" y="16" width="10" height="18" fill="#ffd166" />
    <rect x="26" y="42" width="46" height="38" fill="#38bdf8" />
    <rect x="31" y="47" width="36" height="28" fill="#0f172a" />
    <rect x="72" y="50" width="11" height="20" fill="#38bdf8" />
    <rect x="72" y="54" width="6" height="12" fill="#050814" />
    <rect x="22" y="80" width="54" height="7" fill="#ffd166" />
  </g>

  <text x="146" y="40" class="mono" font-size="15" font-weight="900" fill="#ffd166">💬 {html.escape(speaker.upper())}</text>
  <text x="872" y="40" text-anchor="end" class="mono" font-size="12" font-weight="800" fill="#cbd5e1">{html.escape(date_label)}</text>

  <text x="146" y="76" class="mono" font-size="15" font-weight="800" fill="#ffffff">"{html.escape(quote_en)}"</text>

  <text x="844" y="118" text-anchor="start" class="ar" font-size="17" font-weight="700" fill="#00f5d4" direction="rtl">{html.escape(quote_ar)}</text>

  <polygon class="bob" points="862,118 876,118 869,129" fill="#ffd166" />
</svg>
"""


def main() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    stats = gather_stats()
    (ASSETS_DIR / "rpg-stats.svg").write_text(build_rpg_stats_svg(stats), encoding="utf-8")
    (ASSETS_DIR / "daily-quest.svg").write_text(build_daily_quest_svg(), encoding="utf-8")
    print(f"Generated RPG SVGs for @{USERNAME} (repos={stats['repo_count']}, stars={stats['total_stars']}).")


if __name__ == "__main__":
    main()
