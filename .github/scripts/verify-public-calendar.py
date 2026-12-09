"""Check the stock template's date range and total against signed-out GitHub."""

import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from html.parser import HTMLParser


class PublicCalendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.heading = []
        self.dates = []
        self.in_heading = False

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if tag == "h2" and attrs.get("id") == "js-contribution-activity-description":
            self.in_heading = True
        if (
            tag == "td"
            and "ContributionCalendar-day" in attrs.get("class", "").split()
            and re.fullmatch(r"\d{4}-\d{2}-\d{2}", attrs.get("data-date", ""))
        ):
            self.dates.append(attrs["data-date"])

    def handle_endtag(self, tag):
        if tag == "h2":
            self.in_heading = False

    def handle_data(self, data):
        if self.in_heading:
            self.heading.append(data)


def main():
    owner, image = sys.argv[1:]
    if not re.fullmatch(r"[a-zA-Z0-9-]+", owner):
        raise SystemExit("Invalid GitHub profile name")

    request = urllib.request.Request(
        f"https://github.com/users/{owner}/contributions",
        headers={"User-Agent": "GitHub-Profile-Calendar", "Accept-Language": "en"},
    )
    calendar = PublicCalendar()
    with urllib.request.urlopen(request, timeout=25) as response:
        calendar.feed(response.read().decode("utf-8"))

    heading = " ".join("".join(calendar.heading).split())
    match = re.fullmatch(r"([\d,]+) contributions? in the last year", heading)
    if not match or not calendar.dates:
        raise SystemExit("Couldn't verify the signed-out GitHub contribution calendar")

    expected_count = int(match[1].replace(",", ""))
    expected_range = f"{min(calendar.dates)} / {max(calendar.dates)}"
    text = [
        (element.text or "").strip()
        for element in ET.parse(image).iter("{http://www.w3.org/2000/svg}text")
    ]
    index = next((index for index, value in enumerate(text) if value == "contributions"), None)
    if (
        index is None
        or index == 0
        or text[index - 1].replace(",", "") != str(expected_count)
        or expected_range not in text
    ):
        raise SystemExit("Generated calendar doesn't match the signed-out GitHub calendar")

    print(f"Verified {expected_count} contributions for {expected_range}")


if __name__ == "__main__":
    main()
