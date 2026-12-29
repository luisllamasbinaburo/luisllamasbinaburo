"""Refresh the marked sections of the two profile pages. Python 3.10+."""
import html
import json
import os
import re
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

OWNER = "luisllamasbinaburo"
GH = "https://github.com/" + OWNER + "/"
SITE = "https://www.luisllamas.es"
CHANNEL = "UChZqffTejJZRopS6ZBtqzeg"
INDEXES = {OWNER, "awesome-esp32-projects", "arduino-libraries", "maker-projects", "developer-tools"}


def fetch(url):
    headers = {"User-Agent": "LuisLlamas-Profile/1.0"}
    if url.startswith("https://api.github.com/") and os.getenv("GH_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GH_TOKEN"]
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=20) as response:
        return response.read().decode("utf-8")


def repositories():
    result = {}
    for page in range(1, 101):
        batch = json.loads(fetch(f"https://api.github.com/users/{OWNER}/repos?type=owner&per_page=100&page={page}"))
        for r in batch:
            if not (r["fork"] or r["archived"] or r["private"] or r["name"] in INDEXES):
                result[r["name"]] = r
        if len(batch) < 100:
            break
    if "ESP32-PixelCity" not in result or "Arduino-List" not in result:
        raise ValueError("Incomplete repository list")
    return result


def clean(text):
    return html.escape(" ".join(text.split())).replace("|", "&#124;").replace("[", "&#91;").replace("]", "&#93;")


def articles():
    page = fetch(SITE + "/articulos/")
    entries = re.findall(r'href="(/[\w-]+/)"[^>]*rel="bookmark"[^>]*>[^<]*<img[^>]*>\s*<h3 itemprop="headline">([^<]+)</h3>', page)
    return "\n".join(f"- [{clean(html.unescape(title))}]({SITE}{url})" for url, title in entries[:3])


def videos():
    feed = ET.fromstring(fetch("https://www.youtube.com/feeds/videos.xml?channel_id=" + CHANNEL))
    items = []
    for entry in feed.findall("{*}entry")[:3]:
        key = entry.findtext("{*}videoId", "")
        if re.fullmatch(r"[\w-]{11}", key):
            items.append(f"- [{clean(entry.findtext('{*}title'))}](https://www.youtube.com/watch?v={key})")
    return "\n".join(items)


def replace(text, key, value):
    start, end = f"<!-- {key} -->", f"<!-- /{key} -->"
    before, rest = text.split(start)
    _, after = rest.split(end)
    return before + start + "\n" + value + "\n" + end + after


def main():
    repos = repositories()
    recent = sorted(repos, key=lambda n: repos[n]["created_at"], reverse=True)[:3]
    blocks = {"recent": " · ".join(f"[{n}]({GH}{n})" for n in recent)}
    for source in (articles, videos):
        try:
            value = source()
            if not value:
                raise ValueError("empty feed")
            blocks[source.__name__] = value
        except Exception as error:
            print(f"::warning::Keeping previous {source.__name__} ({error})")
    for filename in ("README.md", "README.es.md"):
        path = Path(filename)
        text = path.read_text(encoding="utf-8")
        for key, value in blocks.items():
            text = replace(text, key, value)
        path.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
