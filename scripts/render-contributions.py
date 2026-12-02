"""Render the public GitHub contribution calendar as an isometric SVG."""

import re
from collections import Counter
from datetime import date
from html.parser import HTMLParser
from math import cos, pi, sin
from pathlib import Path
from urllib.request import Request, urlopen


USERNAME = "Nabin0433"
OUTPUT = Path(__file__).resolve().parents[1] / "profile-3d-contrib/crimson-village.svg"
COLORS = ("#512632", "#87342f", "#bc493f", "#e56356", "#ff8d7a")
HEIGHTS = (0, 10, 22, 40, 65)


class ContributionCalendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.cells = {}
        self.counts = {}
        self.tooltip_id = None
        self.tooltip_text = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "td" and "ContributionCalendar-day" in attrs.get("class", "").split():
            self.cells[attrs["id"]] = (
                date.fromisoformat(attrs["data-date"]),
                int(attrs["data-level"]),
            )
        elif tag == "tool-tip" and attrs.get("for", "").startswith("contribution-day-component-"):
            self.tooltip_id = attrs["for"]
            self.tooltip_text = []

    def handle_data(self, data):
        if self.tooltip_id:
            self.tooltip_text.append(data)

    def handle_endtag(self, tag):
        if tag == "tool-tip" and self.tooltip_id:
            match = re.match(r"\s*(No|[\d,]+) contributions?\b", "".join(self.tooltip_text))
            if match:
                count = match[1]
                self.counts[self.tooltip_id] = 0 if count == "No" else int(count.replace(",", ""))
            self.tooltip_id = None

    def days(self):
        if not 350 <= len(self.cells) <= 378 or self.cells.keys() != self.counts.keys():
            raise ValueError("GitHub returned an incomplete contribution calendar.")
        days = sorted(
            (day, level, self.counts[cell_id])
            for cell_id, (day, level) in self.cells.items()
        )
        for offset, (day, level, count) in enumerate(days):
            if (day - days[0][0]).days != offset or not 0 <= level < len(COLORS):
                raise ValueError("GitHub returned invalid contribution dates or levels.")
            if (level == 0) != (count == 0):
                raise ValueError("GitHub returned inconsistent activity levels.")
        return days


def polygon(points, fill):
    coords = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
    return f'<polygon points="{coords}" fill="{fill}"/>'


def tower(x, y, day, level, count):
    height = HEIGHTS[level]
    far = (x, y - height)
    right = (x + 18.5, y + 10.6 - height)
    front = (x + 2, y + 20.4 - height)
    left = (x - 16.5, y + 9.8 - height)
    attributes = f' class="tower" style="animation-delay:{round(x / 2)}ms"' if height else ""
    yield f"<g{attributes}><title>{day.isoformat()} · {count} contributions</title>"
    if height:
        base_right = (right[0], right[1] + height)
        base_front = (front[0], front[1] + height)
        base_left = (left[0], left[1] + height)
        yield polygon((right, front, base_front, base_right), "#702828")
        yield polygon((left, front, base_front, base_left), "#4f2126")
    yield polygon((far, right, front, left), COLORS[level])
    yield "</g>"


def weekday_radar(days):
    center_x, center_y, radius = 1000, 262, 136
    totals = [0] * 7
    for day, _, count in days:
        totals[day.weekday()] += count

    def points(values):
        return [
            (center_x + value * radius * sin(index * 2 * pi / 7),
             center_y - value * radius * cos(index * 2 * pi / 7))
            for index, value in enumerate(values)
        ]

    yield '<g class="radar">'
    yield '<text x="1000" y="76" text-anchor="middle" class="label">CONTRIBUTIONS BY WEEKDAY</text>'
    for fraction in (.25, .50, .75, 1):
        coords = " ".join(f"{x:.1f},{y:.1f}" for x, y in points([fraction] * 7))
        yield f'<polygon points="{coords}" fill="none" stroke="#72505a" stroke-dasharray="3 5"/>'
    for x, y in points([1] * 7):
        yield f'<path d="M{center_x} {center_y}L{x:.1f} {y:.1f}" stroke="#53333d"/>'
    largest = max(1, *totals)
    for label, (x, y) in zip(("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"), points([1.18] * 7)):
        yield f'<text x="{x:.1f}" y="{y:.1f}" class="muted" dominant-baseline="middle" text-anchor="middle">{label}</text>'
    data = points([count / largest for count in totals])
    coords = " ".join(f"{x:.1f},{y:.1f}" for x, y in data)
    yield f'<polygon points="{coords}" fill="#e76766" fill-opacity=".35" stroke="#ff9b89" stroke-width="2"/>'
    for (x, y), count in zip(data, totals):
        yield f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" fill="#ffb2a3"><title>{count} contributions</title></circle>'
    yield "</g>"


def activity_donut(days):
    levels = Counter(level for _, level, _ in days)
    yield '<g class="activity-levels">'
    yield '<text x="66" y="508" class="label">DAYS BY ACTIVITY LEVEL</text>'
    offset = 0
    for level, (color, label) in enumerate(zip(COLORS, ("None", "Low", "Medium", "High", "Very high"))):
        count = levels[level]
        portion = 100 * count / len(days)
        if count:
            yield (
                '<circle cx="161" cy="648" r="79" pathLength="100" fill="none" stroke-width="35" '
                f'stroke="{color}" stroke-dasharray="{portion:.5f} 100" stroke-dashoffset="{-offset:.5f}" '
                'transform="rotate(-90 161 648)"/>'
            )
        offset += portion
        y = 590 + level * 28
        yield f'<rect x="279" y="{y-12}" width="14" height="14" rx="2" fill="{color}"/>'
        yield f'<text x="302" y="{y}" class="muted">{label}</text>'
        yield f'<text x="431" y="{y}" text-anchor="end" class="muted">{count}</text>'
    yield f'<text x="161" y="645" text-anchor="middle" class="total" font-size="35">{len(days)}</text>'
    yield '<text x="161" y="670" text-anchor="middle" class="muted">DAYS</text>'
    yield "</g>"


def render(days):
    first_day, last_day = days[0][0], days[-1][0]
    first_weekday = (first_day.weekday() + 1) % 7
    total = sum(count for _, _, count in days)
    period = f"{first_day.isoformat()} to {last_day.isoformat()}"
    marked_days = []
    for offset, activity in enumerate(days, start=first_weekday):
        week, weekday = divmod(offset, 7)
        x = 166 + week * 20 - weekday * 18
        y = 136 + week * 11.5 + weekday * 10.5
        marked_days.append((y, x, activity))

    lines = [f"""<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="850" viewBox="0 0 1280 850" role="img" aria-labelledby="title description">
  <title id="title">Crimson contribution village</title>
  <desc id="description">{USERNAME}'s public GitHub calendar shows {total:,} contributions from {period}. Taller towers show more activity. A radar chart shows activity by weekday, and a donut chart shows the distribution of days by activity level.</desc>
  <defs>
    <style>
      .label, .muted {{ font-family: Menlo, Consolas, monospace; }}
      .label {{ font-size:17px; fill:#ffd0bd; letter-spacing:1.4px; }}
      .muted {{ font-size:16px; fill:#e0bdb7; }}
      .total {{ font-family:system-ui,sans-serif; font-weight:700; fill:#fff0e8; }}
      @media (prefers-reduced-motion: no-preference) {{
        .tower {{ transform-box:fill-box; transform-origin:center bottom; animation:rise .65s ease-out both; }}
      }}
      @keyframes rise {{ from {{ transform:scaleY(.28); }} to {{ transform:scaleY(1); }} }}
    </style>
    <radialGradient id="background" cx=".8" cy=".25" r=".85">
      <stop stop-color="#2b1420"/>
      <stop offset="1" stop-color="#110e15"/>
    </radialGradient>
  </defs>
  <rect x=".75" y=".75" width="1278.5" height="848.5" rx="23.25" fill="url(#background)" stroke="#733a43" stroke-width="1.5"/>
  <text x="42" y="45" class="label">// CRIMSON CONTRIBUTION VILLAGE</text>
  <text x="1238" y="45" text-anchor="end" class="muted">{period}</text>"""]
    for y, x, activity in sorted(marked_days):
        lines.extend(tower(x, y, *activity))
    lines.extend(weekday_radar(days))
    lines.extend(activity_donut(days))
    lines.append(f'  <text x="381" y="817" text-anchor="end" class="total" font-size="36">{total:,}</text>')
    lines.append('  <text x="395" y="817" class="label">GITHUB CONTRIBUTIONS</text>')
    lines.append("</svg>")
    return "\n".join(lines) + "\n"


def main():
    request = Request(
        f"https://github.com/users/{USERNAME}/contributions",
        headers={"Accept-Language": "en-US", "User-Agent": "GitHub-Profile-Calendar"},
    )
    with urlopen(request, timeout=30) as response:
        calendar = ContributionCalendar()
        calendar.feed(response.read().decode("utf-8"))
        calendar.close()

    svg = render(calendar.days())
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(svg, encoding="utf-8")


if __name__ == "__main__":
    main()
