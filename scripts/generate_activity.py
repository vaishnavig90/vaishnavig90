
"""Generate a 30-day GitHub contribution activity chart."""

from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path
import json
import math
import os
import urllib.request


QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar {
        weeks {
          contributionDays {
            date
            contributionCount
          }
        }
      }
    }
  }
}
"""


def fetch_calendar():
    token = os.environ.get("GH_TOKEN")
    username = os.environ.get("GITHUB_REPOSITORY_OWNER", "vaishnavig90")

    if not token:
        raise RuntimeError("GH_TOKEN environment variable is missing")

    now = datetime.now(timezone.utc)
    start = (now - timedelta(days=29)).replace(
        hour=0, minute=0, second=0, microsecond=0
    )

    payload = json.dumps({
        "query": QUERY,
        "variables": {
            "login": username,
            "from": start.isoformat(),
            "to": now.isoformat()
        }
    }).encode("utf-8")

    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "vaishnavig90-profile-activity"
        }
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.load(response)

    if result.get("errors"):
        raise RuntimeError(f"GitHub GraphQL error: {result['errors']}")

    user = result.get("data", {}).get("user")
    if not user:
        raise RuntimeError(f"Could not find GitHub user: {username}")

    weeks = user["contributionsCollection"]["contributionCalendar"]["weeks"]

    counts = {
        day["date"]: day["contributionCount"]
        for week in weeks
        for day in week["contributionDays"]
    }

    dates = [
        (start.date() + timedelta(days=i)).isoformat()
        for i in range(30)
    ]

    missing = [date for date in dates if date not in counts]
    if missing:
        raise RuntimeError(f"Missing contribution dates: {missing}")

    return [(date, int(counts[date])) for date in dates]


def render(days):
    if len(days) != 30:
        raise ValueError("Expected exactly 30 days of data")

    total = sum(value for _, value in days)
    maximum = max(value for _, value in days)
    step = max(1, math.ceil(maximum / 4))
    ymax = step * 4

    left, right = 76, 944
    top, bottom = 88, 220

    points = [
        (
            left + i * (right - left) / 29,
            bottom - value * (bottom - top) / ymax
        )
        for i, (_, value) in enumerate(days)
    ]

    coordinates = " ".join(
        f"{x:.2f},{y:.2f}" for x, y in points
    )

    area = (
        f"M{left},{bottom} L"
        + " L".join(f"{x:.2f},{y:.2f}" for x, y in points)
        + f" L{right},{bottom} Z"
    )

    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" '
        'width="980" height="292" viewBox="0 0 980 292" '
        'role="img" aria-labelledby="title desc">',

        '<title id="title">Vaishnavi Gade - GitHub activity</title>',
        f'<desc id="desc">Last 30 days. Total contributions: {total}</desc>',

        """
        <defs>
          <linearGradient id="area" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stop-color="#2563eb" stop-opacity=".5"/>
            <stop offset="1" stop-color="#7c3aed" stop-opacity=".03"/>
          </linearGradient>
        </defs>
        """,

        '<rect x="1" y="1" width="978" height="290" rx="16" '
        'fill="#071122" stroke="#253952"/>',

        '<g font-family="Segoe UI, Arial, sans-serif">',
        '<text x="30" y="32" fill="#22d3ee" font-size="12" '
        'letter-spacing="2">VAISHNAVI GADE / ACTIVITY</text>',

        '<text x="30" y="58" fill="#e2e8f0" '
        'font-size="18" font-weight="bold">Last 30 days</text>',

        f'<text x="944" y="42" text-anchor="end" fill="#38bdf8" '
        f'font-size="25" font-weight="bold">{total:,}</text>',

        '<text x="944" y="59" text-anchor="end" '
        'fill="#94a3b8" font-size="11">CONTRIBUTIONS</text>'
    ]

    for i in range(5):
        y = bottom - i * (bottom - top) / 4

        svg.append(
            f'<path d="M{left} {y:.2f}H{right}" '
            'stroke="#233650" stroke-width="1"/>'
        )
        svg.append(
            f'<text x="{left - 14}" y="{y + 4:.2f}" '
            f'text-anchor="end" fill="#94a3b8" '
            f'font-size="11">{i * step}</text>'
        )

    svg.append(f'<path d="{area}" fill="url(#area)"/>')
    svg.append(
        f'<polyline points="{coordinates}" fill="none" '
        'stroke="#38bdf8" stroke-width="3" '
        'stroke-linecap="round" stroke-linejoin="round"/>'
    )

    for (date, value), (x, y) in zip(days, points):
        svg.append(
            f'<circle cx="{x:.2f}" cy="{y:.2f}" r="3" '
            f'fill="#22d3ee"><title>{escape(date)}: '
            f'{value} contributions</title></circle>'
        )

    for i in (0, 6, 12, 18, 24, 29):
        date = datetime.strptime(days[i][0], "%Y-%m-%d")
        x = points[i][0]
        anchor = "start" if i == 0 else ("end" if i == 29 else "middle")

        svg.append(
            f'<text x="{x:.2f}" y="244" text-anchor="{anchor}" '
            f'font-size="11" fill="#94a3b8">'
            f'{date.strftime("%b %d")}</text>'
        )

    svg.append(
        '<text x="30" y="273" font-size="11" fill="#94a3b8">'
        'Source: GitHub contribution calendar · Automatically updated'
        '</text></g></svg>'
    )

    return "\n".join(svg)


if __name__ == "__main__":
    output = Path("assets/activity.svg")
    output.parent.mkdir(parents=True, exist_ok=True)

    days = fetch_calendar()
    output.write_text(render(days), encoding="utf-8")

    print(f"Activity chart generated: {output}")
