"""Build calendar/data.json from the Notion DIARY DB.

Runs in GitHub Actions with the NOTION_TOKEN secret. Uses only the standard library.
"""
import json
import os
import sys
import urllib.error
import urllib.request

TOKEN = os.environ.get("NOTION_TOKEN", "").strip()
DATABASE_ID = "37176ff711144b20a14e917aac15b852"
DATA_SOURCE_ID = "0c4b8574-5fdc-4a09-bb8f-56022d0170e5"
TITLE_PROP = "제목"
DATE_PROP = "날짜"
OUT = os.path.join(os.path.dirname(__file__), "..", "calendar", "data.json")
MOODS = {"yellow", "orange", "green", "pink", "red", "purple", "blue", "gray", "brown", "plain"}


def call(url, body, version):
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode(),
        method="POST",
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Notion-Version": version,
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def query_all():
    # Newer API (data sources) first, then the classic database endpoint.
    targets = [
        (f"https://api.notion.com/v1/data_sources/{DATA_SOURCE_ID}/query", "2025-09-03"),
        (f"https://api.notion.com/v1/databases/{DATABASE_ID}/query", "2022-06-28"),
    ]
    last_err = None
    for url, version in targets:
        try:
            pages, cursor = [], None
            while True:
                body = {"page_size": 100}
                if cursor:
                    body["start_cursor"] = cursor
                res = call(url, body, version)
                pages += res.get("results", [])
                if not res.get("has_more"):
                    return pages
                cursor = res.get("next_cursor")
        except urllib.error.HTTPError as e:
            last_err = f"{e.code} {e.read().decode(errors='replace')[:300]}"
            print(f"{url} failed: {last_err}", file=sys.stderr)
    raise SystemExit(f"Notion query failed: {last_err}")


def mood_of(page):
    icon = page.get("icon") or {}
    name = ""
    if icon.get("type") == "custom_emoji":
        name = (icon.get("custom_emoji") or {}).get("name", "")
    name = name.replace("mood_", "")
    return name if name in MOODS else "plain"


def main():
    if not TOKEN:
        raise SystemExit("NOTION_TOKEN is not set")
    items = []
    for p in query_all():
        if p.get("in_trash") or p.get("archived"):
            continue
        props = p.get("properties", {})
        date = ((props.get(DATE_PROP) or {}).get("date") or {}).get("start")
        title = "".join(t.get("plain_text", "") for t in (props.get(TITLE_PROP) or {}).get("title", []))
        if not date or not title:
            continue
        items.append({
            "date": date[:10],
            "title": title,
            "mood": mood_of(p),
            "url": "https://www.notion.so/" + p["id"].replace("-", ""),
        })
    items.sort(key=lambda x: (x["date"], x["title"]))
    text = "[\n" + ",\n".join(json.dumps(i, ensure_ascii=False) for i in items) + "\n]\n"
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"wrote {len(items)} entries")


if __name__ == "__main__":
    main()
