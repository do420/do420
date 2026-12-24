"""Render do420's public GitHub contribution graph as an isometric SVG."""

from datetime import date, timedelta
from html.parser import HTMLParser
from pathlib import Path
import re
from random import Random
from urllib.request import Request, urlopen

SOURCE = "https://github.com/users/do420/contributions"
COLORS = ("#ebedf0", "#9be9a8", "#40c463", "#30a14e", "#216e39")


class ContributionGraph(HTMLParser):
    def __init__(self):
        super().__init__()
        self.cells = {}
        self.counts = {}
        self.active_tooltip = None

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if tag == "td" and {"id", "data-date", "data-level"} <= attrs.keys():
            self.cells[attrs["id"]] = (
                date.fromisoformat(attrs["data-date"]), int(attrs["data-level"])
            )
        elif tag == "tool-tip":
            self.active_tooltip = attrs.get("for")

    def handle_endtag(self, tag):
        if tag == "tool-tip":
            self.active_tooltip = None

    def handle_data(self, text):
        if self.active_tooltip:
            match = re.search(r"\b(No|[\d,]+) contributions?\b", text)
            if match:
                count = match[1].replace(",", "")
                self.counts[self.active_tooltip] = 0 if count == "No" else int(count)

    def days(self):
        if not self.cells.keys() <= self.counts.keys():
            raise ValueError("GitHub returned calendar cells without contribution counts")
        days = sorted((day, level, self.counts[key]) for key, (day, level) in self.cells.items())
        if not 365 <= len(days) <= 372:
            raise ValueError(f"Expected one year of contributions, found {len(days)} days")
        starts = days[0][0]
        if any(day != starts + timedelta(days=i) for i, (day, _, _) in enumerate(days)):
            raise ValueError("GitHub returned a non-contiguous contribution calendar")
        return days


def shade(color, factor):
    return "#" + "".join(f"{round(int(color[i:i + 2], 16) * factor):02x}" for i in (1, 3, 5))


LIGHT_COLORS = ("#f3364d", "#ffac14", "#25bd43", "#1d91f4", "#ab56ec", "#f8499e")
LIGHT_STYLES = """
  .wire { fill: none; stroke: #446855; stroke-width: .95; stroke-linecap: round; }
  .socket { fill: #345544; }
  .lamp { animation: color-fade var(--time) var(--delay) linear infinite; }
  @keyframes color-fade {
    0%, 100% { color: #f3364d; }
    16.667% { color: #ffac14; }
    33.333% { color: #25bd43; }
    50% { color: #1d91f4; }
    66.667% { color: #ab56ec; }
    83.333% { color: #f8499e; }
  }
  @media (prefers-color-scheme: dark) {
    .wire { stroke: #8fa99b; }
    .socket { fill: #577768; }
  }
  @media (prefers-reduced-motion: reduce) { .lamp { animation: none; } }
"""
LIGHT_DEFS = """
  <defs>
    <filter id="bulb-halo" x="-100%" y="-100%" width="300%" height="300%">
      <feGaussianBlur stdDeviation="2.15"/>
    </filter>
  </defs>
"""


def light_string(start, end, count, sag, scale=1, phase=0):
    """Drape uneven strands on a curved cord with independently fading bulbs."""
    rng = Random(420 + phase)
    x1, y1 = start
    x2, y2 = end
    mounts = []
    for index in range(count):
        t = (index + rng.uniform(.19, .81)) / count
        x = x1 + (x2 - x1) * t
        y = y1 + (y2 - y1) * t + 4 * sag * t * (1 - t) + rng.uniform(-6, 6)
        mounts.append((x, y))

    wire = [f"M{x1} {y1}"]
    previous_x, previous_y = start
    for index, (x, y) in enumerate([*mounts, end]):
        gap = x - previous_x
        bend_a = previous_y + rng.uniform(-6, 9)
        bend_b = y + rng.uniform(-6, 9)
        wire.append(f"C{previous_x + .34 * gap:.2f} {bend_a:.2f} {x - .32 * gap:.2f} {bend_b:.2f} {x:.2f} {y:.2f}")
        if index in (4 + phase % 3, count - 5):
            wire.append("c-7 -7 8 -12 6 -3c-1 3 -4 4 -6 3")
        previous_x, previous_y = x, y

    parts = [f'<g aria-hidden="true"><path class="wire" d="{" ".join(wire)}"/>']
    for index, (x, y) in enumerate(mounts):
        hue_index = (index * 5 + phase) % len(LIGHT_COLORS)
        hue = LIGHT_COLORS[hue_index]
        tilt = rng.uniform(-39, 39)
        drop = rng.uniform(0, 5.5)
        size = scale * rng.uniform(.88, 1.11)
        time = rng.uniform(8, 13)
        delay = time * ((hue_index + rng.uniform(-.15, .15)) / len(LIGHT_COLORS) % 1)
        parts.append(
            f'<g transform="translate({x:.2f} {y:.2f}) rotate({tilt:.1f})">'
            f'<path class="wire" d="M0 0v{drop:.2f}"/>'
            f'<g transform="translate(0 {drop:.2f}) scale({size:.2f})" color="{hue}">'
            '<rect class="socket" x="-2.35" y="-.6" width="4.7" height="3.7" rx="1"/>'
            f'<g class="lamp" style="--time:{time:.2f}s;--delay:-{delay:.2f}s">'
            '<ellipse cy="7" rx="4.7" ry="5.2" fill="currentColor" opacity=".56" filter="url(#bulb-halo)"/>'
            '<path d="M-1.95 2.35C-3.7 3.7-3.95 6.2-2.8 8.3Q-1.2 11.2 0 11.5Q1.2 11.2 2.8 8.3C3.95 6.2 3.7 3.7 1.95 2.35Z"'
            ' fill="currentColor" stroke="#392b32" stroke-opacity=".22" stroke-width=".5"/>'
            '<path d="M-1.4 4.2Q-2.55 5.7-2.05 7.3" fill="none" stroke="#fff" stroke-opacity=".8" stroke-width=".85" stroke-linecap="round"/>'
            '</g></g></g>'
        )
    return "\n".join(parts) + "</g>"


def calendar_svg(days):
    start = days[0][0]
    first_sunday = start - timedelta(days=(start.weekday() + 1) % 7)
    peak = max(count for _, _, count in days)
    current = best = 0
    tiles = []
    for day, level, count in days:
        current = current + 1 if count else 0
        best = max(best, current)
        week, weekday = divmod((day - first_sunday).days, 7)
        x = 48 + 6.8 * (week - weekday)
        baseline = 60 + 4 * (week + weekday)
        height = 24 * count / max(peak, 1)
        color = COLORS[level]
        sides = ""
        if height:
            sides = (
                f'<path fill="{shade(color, 0.6)}" d="M0 4l6.8 4v{height:.2f}l-6.8 -4z"/>'
                f'<path fill="{shade(color, 0.2)}" d="M6.8 8l6.8 -4v{height:.2f}l-6.8 4z"/>'
            )
        tiles.append(
            f'<g transform="translate({x:.2f} {baseline - height:.2f})">'
            f'<path fill="{color}" d="M0 4l6.8 -4l6.8 4l-6.8 4z"/>{sides}</g>'
        )

    average = sum(count for _, _, count in days) / len(days)
    date_range = f"{start:%b %d, %Y} to {days[-1][0]:%b %d, %Y}"
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="480" height="330" viewBox="0 0 480 330" role="img" aria-labelledby="title desc">
  <title id="title">Contributions calendar</title>
  <desc id="desc">Isometric GitHub contributions for do420 from {date_range}. Current streak {current} days. Longest streak {best} days. Highest in a day {peak}. Daily average {average:.2f}.</desc>
  <style>
    svg {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; }}
    .heading {{ fill: #0969da; }}
    .detail {{ fill: #656d76; }}
    .icon {{ fill: none; stroke: #8c959f; stroke-width: 1.3; stroke-linecap: round; stroke-linejoin: round; }}
{LIGHT_STYLES}
    @media (prefers-color-scheme: dark) {{
      .heading {{ fill: #58a6ff; }}
      .detail {{ fill: #adbac7; }}
      .icon {{ stroke: #8b949e; }}
    }}
  </style>
  <g class="heading">
    <path d="M9 9h11a1 1 0 0 1 1 1v11a1 1 0 0 1-1 1H9a1 1 0 0 1-1-1V10a1 1 0 0 1 1-1zm0 4h11M11 7v4m7-4v4" fill="none" stroke="currentColor" color="#0969da" stroke-width="1.4" stroke-linecap="round"/>
    <text x="29" y="21" font-size="16">Contributions calendar</text>
    <text x="269" y="46" font-size="14">Contribution streaks</text>
    <text x="269" y="111" font-size="14">Contributions per day</text>
  </g>
  <g class="icon">
    <path d="M245 37h12m-12 4h12m-12 4h8m-2 9c4 3 4 8 0 10c-5-1-5-5-3-7c0 2 1 3 2 3c1-2 2-3 1-6zm0 22v12m-6-6h12m-10-4l8 8m0-8l-8 8m-3 20h5m4 0h5m-5 0a2 2 0 1 0-4 0a2 2 0 1 0 4 0z"/>
    <path transform="translate(244 118)" d="M1 11h12M3 11V8m4 3V2m4 9V6"/>
    <path transform="translate(244 137)" d="M1 7h12m-10 4v2m4-11v2m4 6v3"/>
  </g>
  <g class="detail" font-size="14">
    <text x="269" y="65">Current streak {current} days</text>
    <text x="269" y="84">Best streak {best} days</text>
    <text x="269" y="130">Highest in a day at {peak}</text>
    <text x="269" y="149">Average per day at ~{average:.2f}</text>
  </g>
{LIGHT_DEFS}
  {light_string((10, 103), (368, 304), 17, 4, 1.04, 2)}
  <g>
    {chr(10).join(tiles)}
  </g>
</svg>
'''


def main():
    parser = ContributionGraph()
    request = Request(SOURCE, headers={"User-Agent": "do420-profile-readme-calendar"})
    with urlopen(request, timeout=30) as response:
        parser.feed(response.read().decode("utf-8"))
    parser.close()
    output = Path(__file__).resolve().parents[1] / "assets" / "contributions.svg"
    output.write_text(calendar_svg(parser.days()), encoding="utf-8")


if __name__ == "__main__":
    main()
