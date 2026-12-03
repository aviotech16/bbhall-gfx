"""Read bbhall.ca events and write site/events.json."""
import json, re, sys, time, urllib.request
import segno
from datetime import datetime, timezone

LIST = "https://www.bbhall.ca/eventsbracebridgehall"

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (BBHall signage)"})
    for attempt in range(3):
        try:
            return urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
        except Exception:
            if attempt == 2: raise
            time.sleep(5)

def qr(url):
    return segno.make(url, error="m").svg_data_uri(scale=8, border=3, dark="#000000", light="#ffffff")

def parse(html):
    for block in re.findall(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', html, re.S):
        data = json.loads(block)
        for d in data if isinstance(data, list) else [data]:
            if d.get("@type") != "Event": continue
            if str(d.get("eventStatus", "")).endswith(("Cancelled", "Postponed")): return None
            img = d.get("image")
            if isinstance(img, list): img = img[0] if img else None
            if isinstance(img, dict): img = img.get("url")
            og = re.search(r'<meta[^>]+property="og:image"[^>]+content="([^"]+)"', html)
            if og: img = og.group(1)
            offers = d.get("offers") or {}
            tickets = offers.get("offers", [])
            open_ = [float(o["price"]) for o in tickets
                     if str(o.get("availability", "")).endswith("InStock") and o.get("price")]
            price = f"Tickets from ${min(open_):.2f}" if open_ and min(open_) > 0 else ""
            if tickets and all(str(o.get("availability", "")).endswith("SoldOut") for o in tickets):
                price = "SOLD OUT"
            return {"name": d["name"], "start": d["startDate"], "end": d.get("endDate"),
                    "image": img, "price": price}
    raise ValueError("no event data found")

def main():
    links = sorted(set(re.findall(r'https://www\.bbhall\.ca/events/[a-z0-9\-]+', get(LIST))))
    events, failed = [], []
    for url in links:
        try:
            ev = parse(get(url))
            if ev:
                ev["url"] = url
                ev["qr"] = qr(url)
                events.append(ev)
        except Exception as e:
            failed.append(f"{url}: {e}")
    # Fail loudly so the last good page stays online.
    if failed or not events:
        sys.exit("Build aborted:\n" + "\n".join(failed or ["no events found"]))
    events.sort(key=lambda e: datetime.fromisoformat(e["start"]))
    with open("site/events.json", "w") as f:
        json.dump({"updated": datetime.now(timezone.utc).isoformat(), "events": events}, f, indent=1)
    print(len(events), "events written")

if __name__ == "__main__":
    main()
