"""Verify the 3D calendar and render profile graphics from signed-out GitHub data."""

import math
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from html.parser import HTMLParser
from pathlib import Path


SURFACE = "#131d23"
BORDER = "#2b3c43"
TEXT = "#eaf2ef"
MUTED = "#a4b7b5"
LEVELS = ("#243339", "#30514e", "#44756a", "#609986", "#85b7a1")
FONT = "Segoe UI, Arial, sans-serif"


class PublicCalendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.heading = []
        self.cells = {}
        self.tooltips = {}
        self.in_heading = False
        self.tooltip_id = None

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if tag == "h2" and attrs.get("id") == "js-contribution-activity-description":
            self.in_heading = True
        if tag == "td" and "ContributionCalendar-day" in attrs.get("class", "").split():
            day, level, cell_id = (attrs.get(key, "") for key in ("data-date", "data-level", "id"))
            if re.fullmatch(r"\d{4}-\d{2}-\d{2}", day) and level in tuple("01234") and cell_id:
                self.cells[cell_id] = (date.fromisoformat(day), int(level))
        if tag == "tool-tip" and attrs.get("for", "").startswith("contribution-day-component-"):
            self.tooltip_id = attrs["for"]
            self.tooltips[self.tooltip_id] = []

    def handle_endtag(self, tag):
        if tag == "h2":
            self.in_heading = False
        if tag == "tool-tip":
            self.tooltip_id = None

    def handle_data(self, data):
        if self.in_heading:
            self.heading.append(data)
        if self.tooltip_id:
            self.tooltips[self.tooltip_id].append(data)

    def days(self):
        heading = " ".join("".join(self.heading).split())
        total = re.fullmatch(r"([\d,]+) contributions? in the last year", heading)
        if not total or not self.cells:
            raise SystemExit("Couldn't verify the signed-out GitHub contribution calendar")
        days = []
        for cell_id, (day, level) in self.cells.items():
            tooltip = " ".join("".join(self.tooltips.get(cell_id, [])).split())
            count = re.match(r"(No|[\d,]+) contributions? on ", tooltip)
            if not count:
                raise SystemExit(f"Couldn't read the public contribution count for {day}")
            days.append((day, level, 0 if count[1] == "No" else int(count[1].replace(",", ""))))
        days.sort()
        if (len(days) != (days[-1][0] - days[0][0]).days + 1
                or len(days) != len({day for day, _, _ in days})
                or sum(count for _, _, count in days) != int(total[1].replace(",", ""))):
            raise SystemExit("The signed-out contribution calendar is incomplete")
        return days


def verify_3d_calendar(image, days):
    expected_count = sum(count for _, _, count in days)
    expected_range = f"{days[0][0]} / {days[-1][0]}"
    text = [(node.text or "").strip() for node in ET.parse(image).iter("{http://www.w3.org/2000/svg}text")]
    index = next((index for index, value in enumerate(text) if value == "contributions"), None)
    if (index is None or index == 0 or text[index - 1].replace(",", "") != str(expected_count)
            or expected_range not in text):
        raise SystemExit("Generated 3D calendar doesn't match the signed-out GitHub calendar")
    print(f"Verified {expected_count} contributions for {expected_range}")


def frame(width, height, title):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="title">\n'
        f'<title id="title">{title}</title>\n'
        f'<rect x=".5" y=".5" width="{width - 1}" height="{height - 1}" rx="12" '
        f'fill="{SURFACE}" stroke="{BORDER}"/>\n'
    )


def stats_svg(days):
    active = sum(count > 0 for _, _, count in days)
    run = longest = 0
    for _, _, count in days:
        run = run + 1 if count else 0
        longest = max(longest, run)
    peak = max(count for _, _, count in days)
    stats = ((active, "Active days"), (longest, "Longest streak (days)"), (peak, "Busiest day (contributions)"))
    title = f"{active} active days, {longest}-day longest streak, {peak} contributions on the busiest day"
    parts = [frame(630, 77, title), f'<path d="M210 16v45m210-45v45" stroke="{BORDER}"/>\n']
    for i, (value, label) in enumerate(stats):
        x = i * 210 + 105
        parts.append(
            f'<g font-family="{FONT}" text-anchor="middle">'
            f'<text x="{x}" y="34" font-size="25" font-weight="650" fill="{TEXT}">{value:,}</text>'
            f'<text x="{x}" y="56" font-size="13" fill="{MUTED}">{label}</text></g>\n'
        )
    return "".join(parts) + "</svg>\n"


def snake_svg(days):
    first = days[0][0]
    sunday = first - timedelta(days=(first.weekday() + 1) % 7)
    columns = (days[-1][0] - sunday).days // 7 + 1
    step = 14
    left, top = 36, 49
    width = left * 2 + (columns - 1) * step
    right = width - left
    last_row = top + 6 * step
    bottom = last_row + 26
    duration = 32

    # A closed serpentine route visits the days, then returns along the outer edge.
    route = [f"M{left} {top}"]
    turn_length = math.pi * step / 2
    row_length = right - left
    for row in range(7):
        y = top + row * step
        edge = left if row % 2 else right
        route.append(f"H{edge}")
        if row < 6:
            route.append(f"a7 7 0 0 {int(row % 2 == 0)} 0 {step}")
    route.append(f"h13 a8 8 0 0 1 8 8 v{bottom - last_row - 16} a8 8 0 0 1 -8 8")
    route.append(f"H{left - 13} a8 8 0 0 1 -8 -8 V{top + 8} a8 8 0 0 1 8 -8 H{left} Z")
    return_length = 26 + 16 * math.pi + (bottom - last_row - 16) + row_length + 26 + bottom - top - 16
    length = 7 * row_length + 6 * turn_length + return_length
    path = " ".join(route)
    title = f"Contribution snake across my public GitHub calendar, {first} to {days[-1][0]}"
    parts = [frame(width, 199, title), '<style>@media (prefers-reduced-motion: reduce) {'
             '.snake, .food { display: none; } }</style>\n', f'<defs><path id="route" d="{path}"/></defs>\n']
    labels = {0: first.strftime("%b")}
    for day, _, _ in days:
        col = (day - sunday).days // 7
        if day.day == 1 and col >= 2:
            labels[col] = day.strftime("%b")
    parts.append(f'<g font-family="{FONT}" font-size="11" fill="{MUTED}">')
    parts.extend(f'<text x="{left + col * step - 4}" y="29">{month}</text>' for col, month in labels.items())
    parts.append("</g>\n")
    for day, level, count in days:
        offset = (day - sunday).days
        col, row = divmod(offset, 7)
        x, y = left + col * step, top + row * step
        tile = f'x="{x - 5}" y="{y - 5}" width="10" height="10" rx="2"'
        parts.append(f'<rect {tile} fill="{LEVELS[level]}"/>')
        if count:
            in_row = (columns - col - 1) if row % 2 else col
            progress = max(.001, (row * (row_length + turn_length) + in_row * step) / length)
            parts.append(f'<rect class="food" {tile} fill="{LEVELS[0]}" opacity="0">'
                         f'<animate attributeName="opacity" values="0;0;1;1;0" dur="{duration}s" '
                         f'keyTimes="0;{progress:.5f};{progress + .001:.5f};.986;1" repeatCount="indefinite"/></rect>')
        parts.append("\n")
    parts.append(
        f'<g class="snake"><path d="{path}" pathLength="1000" fill="none" stroke="#9bc9b6" '
        f'stroke-width="6" stroke-linecap="round" stroke-dasharray="12 988" stroke-dashoffset="12">'
        f'<animate attributeName="stroke-dashoffset" from="12" to="-988" dur="{duration}s" repeatCount="indefinite"/></path>'
        f'<g><animateMotion dur="{duration}s" repeatCount="indefinite" calcMode="paced" rotate="auto">'
        '<mpath href="#route"/></animateMotion><rect x="-4" y="-4.5" width="11" height="9" rx="4" fill="#c9e6d9"/>'
        '<circle cx="3.9" cy="-1.9" r=".9" fill="#203b34"/><circle cx="3.9" cy="1.9" r=".9" fill="#203b34"/>'
        '</g></g>\n'
        f'<text x="{left - 4}" y="182" fill="{MUTED}" font-family="{FONT}" font-size="11">Public activity · last 12 months</text>\n'
        f'<g fill="{MUTED}" font-family="{FONT}" font-size="11"><text x="{right-110}" y="182">Less</text>'
        + "".join(f'<rect x="{right-82+i*12}" y="173" width="9" height="9" rx="2" fill="{color}"/>' for i, color in enumerate(LEVELS))
        + f'<text x="{right-18}" y="182">More</text></g>\n</svg>\n'
    )
    return "".join(parts)


def main():
    owner, image_path = sys.argv[1:]
    if not re.fullmatch(r"[a-zA-Z0-9-]+", owner):
        raise SystemExit("Invalid GitHub profile name")
    request = urllib.request.Request(
        f"https://github.com/users/{owner}/contributions",
        headers={"User-Agent": "GitHub-Profile-Calendar", "Accept-Language": "en"},
    )
    calendar = PublicCalendar()
    with urllib.request.urlopen(request, timeout=25) as response:
        calendar.feed(response.read().decode("utf-8"))
    days = calendar.days()
    image = Path(image_path)
    verify_3d_calendar(image, days)
    image.with_name("contribution-snake.svg").write_text(snake_svg(days), encoding="utf-8")
    image.with_name("contribution-stats.svg").write_text(stats_svg(days), encoding="utf-8")


if __name__ == "__main__":
    main()
