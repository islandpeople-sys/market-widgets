#!/usr/bin/env python3
"""raw 폴더의 커넥터 응답(JSON)을 data.json 하나로 합친다.

raw 파일 이름 규칙
  kr_<KOSPI|KOSDAQ>_quote.json / kr_<..>_hist.json   PlayMCP koreaStock-market_get_index (quote / history D 30)
  us_<GSPC|IXIC|DJI>_quote.json / us_<..>_hist.json  FMP indexes (index-quote / index-historical-price-eod-light)
  uw_<TICKER>.json                                   Unusual Whales get_ticker_candles_by_range (5m, 1m, 0d, regular)
사용: python3 tools/build_data.py <raw_dir> <out_json>
파일이 없거나 깨진 항목은 이전 data.json 값을 그대로 둔다.
"""
import json, os, sys
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
ET = timezone(timedelta(hours=-5))  # 겨울(EST). 3~11월은 아래 et_offset 사용

def et_tz(dt_utc):
    y = dt_utc.year
    # 미국 서머타임: 3월 둘째 일요일 ~ 11월 첫째 일요일
    m = datetime(y, 3, 8, 7, tzinfo=timezone.utc); m += timedelta(days=(6 - m.weekday()) % 7)
    n = datetime(y, 11, 1, 6, tzinfo=timezone.utc); n += timedelta(days=(6 - n.weekday()) % 7)
    return timezone(timedelta(hours=-4 if m <= dt_utc < n else -5))

ITEMS = [
    ("KOSPI",  "kr", "코스피",      "🇰🇷"),
    ("KOSDAQ", "kr", "코스닥",      "🇰🇷"),
    ("GSPC",   "us", "S&P 500",    "🇺🇸"),
    ("IXIC",   "us", "나스닥 종합", "🇺🇸"),
    ("DJI",    "us", "다우존스",    "🇺🇸"),
    ("SOXX",   "uw", "SOXX",       "🇺🇸"),
    ("MU",     "uw", "마이크론",    "🇺🇸"),
    ("ANT",    "uw", "앤트로픽",    "🇺🇸"),
]

def load(p):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None

def r2(x):
    return None if x is None else round(float(x), 2)

def build_kr(raw, key, now):
    q = load(os.path.join(raw, f"kr_{key}_quote.json")); h = load(os.path.join(raw, f"kr_{key}_hist.json"))
    if not q or not q.get("ok"): return None
    d = q["data"]
    rows = (h or {}).get("data", {}).get("rows", []) if h else []
    pts = [[r["date"], r["close"]] for r in reversed(rows)][-30:]
    last = rows[0]["date"] if rows else None
    sign = -1 if str(d.get("change_sign")) in ("4", "5") else 1
    chg = abs(d["change"]) * sign
    today = now.astimezone(KST)
    open_now = today.weekday() < 5 and (9, 0) <= (today.hour, today.minute) <= (15, 30) and last == today.strftime("%Y%m%d")
    status = f"장중 {today:%H:%M}" if open_now else (f"{last[4:6]}/{last[6:]} 종가" if last else "")
    return dict(price=r2(d["price"]), change=r2(chg), pct=r2(abs(d["change_rate"]) * sign),
                open=r2(d.get("open")), high=r2(d.get("high")), low=r2(d.get("low")),
                prev=r2(d["price"] - chg), yhigh=r2(d.get("year_high")), ylow=r2(d.get("year_low")),
                adv=d.get("advances"), unch=d.get("unchanged"), dec=d.get("declines"),
                chart={"type": "30d", "points": pts}, status=status)

def build_us(raw, key, now):
    q = load(os.path.join(raw, f"us_{key}_quote.json")); h = load(os.path.join(raw, f"us_{key}_hist.json"))
    if not q: return None
    d = q[0] if isinstance(q, list) else q
    pts = sorted([[r["date"].replace("-", ""), r["price"]] for r in (h or [])])[-30:]
    ts = datetime.fromtimestamp(d.get("timestamp", 0), tz=timezone.utc)
    et = ts.astimezone(et_tz(ts))
    live = (now - ts) < timedelta(minutes=30) and (9, 30) <= (et.hour, et.minute) < (16, 0)
    status = f"장중 {ts.astimezone(KST):%H:%M}" if live else f"{et:%m/%d} 종가"
    if pts and pts[-1][0] != et.strftime("%Y%m%d"):
        pts.append([et.strftime("%Y%m%d"), d["price"]]); pts = pts[-30:]
    return dict(price=r2(d["price"]), change=r2(d["change"]), pct=r2(d["changePercentage"]),
                open=r2(d.get("open")), high=r2(d.get("dayHigh")), low=r2(d.get("dayLow")),
                prev=r2(d.get("previousClose")), yhigh=r2(d.get("yearHigh")), ylow=r2(d.get("yearLow")),
                chart={"type": "30d", "points": pts}, status=status)

def build_uw(raw, key, now):
    q = load(os.path.join(raw, f"uw_{key}.json"))
    if not q or not q.get("data"): return None
    bars = []
    for b in q["data"]:
        if b.get("market", "r") != "r": continue
        t = datetime.fromisoformat(b["start"].replace("Z", "+00:00"))
        bars.append((t, b))
    bars.sort(key=lambda x: x[0])
    days = {}
    for t, b in bars:
        days.setdefault(t.astimezone(et_tz(t)).strftime("%Y%m%d"), []).append((t, b))
    keys = sorted(days)
    if not keys: return None
    cur = days[keys[-1]]; prev = days[keys[-2]][-1][1]["c"] if len(keys) > 1 else cur[0][1]["o"]
    price = cur[-1][1]["c"]
    last_t = cur[-1][0]
    et = last_t.astimezone(et_tz(last_t))
    live = (now - last_t) < timedelta(minutes=30)
    status = f"장중 {last_t.astimezone(KST):%H:%M}" if live else f"{et:%m/%d} 종가"
    closes = [days[k][-1][1]["c"] for k in keys]
    return dict(price=r2(price), change=r2(price - prev), pct=r2((price / prev - 1) * 100),
                open=r2(cur[0][1]["o"]), high=r2(max(b["h"] for _, b in cur)), low=r2(min(b["l"] for _, b in cur)),
                prev=r2(prev), mhigh=r2(max(closes[-21:])), mlow=r2(min(closes[-21:])),
                chart={"type": "intraday", "points": [[t.astimezone(KST).strftime("%H:%M"), b["c"]] for t, b in cur]},
                status=status)

def main():
    raw, out = sys.argv[1], sys.argv[2]
    now = datetime.now(timezone.utc)
    old = {i["key"]: i for i in (load(out) or {}).get("items", [])}
    items = []
    for key, src, name, flag in ITEMS:
        fn = {"kr": build_kr, "us": build_us, "uw": build_uw}[src]
        try:
            v = fn(raw, key, now)
        except Exception as e:
            print(f"[warn] {key}: {e}", file=sys.stderr); v = None
        if v is None:
            if key in old: items.append(old[key]); print(f"[keep] {key} 이전 값 유지", file=sys.stderr)
            continue
        items.append(dict(key=key, src=src, name=name, flag=flag, **v))
    data = {"updated": now.astimezone(KST).strftime("%Y-%m-%d %H:%M"), "items": items}
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    for i in items:
        print(f"{i['key']:7s} {i['price']:>12} {i['pct']:>7}%  {i['status']}  pts={len(i['chart']['points'])}")

if __name__ == "__main__":
    main()
