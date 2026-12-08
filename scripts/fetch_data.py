#!/usr/bin/env python3
"""개인 대시보드용 시세/뉴스 수집기.

GitHub Actions에서 30분마다 실행되어 data.json 을 만든다.

시세는 두 곳을 순서대로 시도한다.
  1) Yahoo Finance chart API (스파크라인 포함)
  2) 네이버 금융 실시간 API (한국·미국 지수/종목 모두 커버)
환율은 Yahoo → exchangerate-api 순서.
뉴스는 구글뉴스 RSS.

일부가 실패하면 기존 data.json 값을 유지하고 계속 진행한다.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime

KST = timezone(timedelta(hours=9))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data.json")

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")

# sym, 한국어 이름, 통화, 네이버 경로/코드
SYMBOLS = [
    ("^KS11",     "코스피",       "KRW", "domestic/index", "KOSPI"),
    ("^KQ11",     "코스닥",       "KRW", "domestic/index", "KOSDAQ"),
    ("^GSPC",     "S&P 500",      "USD", "worldstock/index", ".INX"),
    ("^IXIC",     "나스닥",       "USD", "worldstock/index", ".IXIC"),
    ("^DJI",      "다우존스",     "USD", "worldstock/index", ".DJI"),
    ("KRW=X",     "원/달러",      "KRW", None, None),
    ("005930.KS", "삼성전자",     "KRW", "domestic/stock", "005930"),
    ("000660.KS", "SK하이닉스",   "KRW", "domestic/stock", "000660"),
    ("TSLA",      "테슬라",       "USD", "worldstock/stock", "TSLA.O"),
    ("NVDA",      "엔비디아",     "USD", "worldstock/stock", "NVDA.O"),
    ("AAPL",      "애플",         "USD", "worldstock/stock", "AAPL.O"),
    ("MSFT",      "마이크로소프트", "USD", "worldstock/stock", "MSFT.O"),
    ("GOOGL",     "구글(알파벳)", "USD", "worldstock/stock", "GOOGL.O"),
    ("AMZN",      "아마존",       "USD", "worldstock/stock", "AMZN.O"),
    ("META",      "메타",         "USD", "worldstock/stock", "META.O"),
    ("TQQQ",      "TQQQ",         "USD", "worldstock/stock", "TQQQ.O"),
    ("SOXL",      "SOXL",         "USD", "worldstock/stock", "SOXL.K"),
    ("BTC-USD",   "비트코인",      "USD", "crypto", "bitcoin"),
]

NEWS_QUERIES = [
    "미국 증시 나스닥 테슬라",
    "미국 주식 시장",
]


# --------------------------------------------------------------------------
# HTTP
# --------------------------------------------------------------------------
def _curl(url: str, timeout: int) -> bytes:
    cmd = [
        "curl", "-sS", "--max-time", str(timeout), "-L", "--http2",
        "-A", UA,
        "-H", "Accept: application/json, text/xml, */*",
        "-H", "Accept-Language: ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
        url,
    ]
    p = subprocess.run(cmd, capture_output=True, timeout=timeout + 8)
    if p.returncode != 0 or not p.stdout:
        raise RuntimeError((p.stderr or b"curl failed").decode("utf-8", "replace").strip()[:160])
    return p.stdout


def _urllib(url: str, timeout: int) -> bytes:
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "application/json, text/xml, */*",
        "Accept-Language": "ko-KR,ko;q=0.9,en;q=0.8",
    })
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def get_bytes(url: str, timeout: int = 20, tries: int = 3) -> bytes:
    last: Exception | None = None
    for i in range(tries):
        for fn in (_curl, _urllib):
            try:
                return fn(url, timeout)
            except Exception as e:  # noqa: BLE001
                last = e
        time.sleep(1.2 * (i + 1))
    raise last  # type: ignore[misc]


def num(v):
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    try:
        return float(str(v).replace(",", "").replace("%", "").strip())
    except ValueError:
        return None


# --------------------------------------------------------------------------
# 시세 1: Yahoo Finance
# --------------------------------------------------------------------------
def yahoo_quote(symbol: str) -> dict | None:
    q = urllib.parse.quote(symbol, safe="")
    for host in ("query1.finance.yahoo.com", "query2.finance.yahoo.com"):
        url = f"https://{host}/v8/finance/chart/{q}?interval=1d&range=1mo&includePrePost=false"
        try:
            payload = json.loads(get_bytes(url, tries=2).decode("utf-8", "replace"))
            res = (payload.get("chart") or {}).get("result") or []
            if not res:
                continue
            res = res[0]
            meta = res.get("meta", {})
            closes = [c for c in res["indicators"]["quote"][0].get("close", []) if c is not None]
            price = meta.get("regularMarketPrice")
            if price is None and closes:
                price = closes[-1]
            if price is None:
                continue
            prev = closes[-2] if len(closes) >= 2 else meta.get("previousClose") or price
            change = float(price) - float(prev)
            pct = (change / float(prev) * 100.0) if prev else 0.0
            return {
                "price": float(price),
                "prevClose": float(prev),
                "change": change,
                "changePercent": pct,
                "currency": meta.get("currency") or "",
                "marketTime": meta.get("regularMarketTime"),
                "dayHigh": meta.get("regularMarketDayHigh"),
                "dayLow": meta.get("regularMarketDayLow"),
                "spark": [float(c) for c in closes[-24:]],
                "provider": "yahoo",
            }
        except Exception as e:  # noqa: BLE001
            print(f"    · yahoo {symbol} {host}: {str(e)[:120]}", file=sys.stderr)
    return None


# --------------------------------------------------------------------------
# 시세 2: 네이버 금융 (한국/미국 모두)
# --------------------------------------------------------------------------
def naver_quote(symbol: str, name: str, currency: str, path: str, code: str) -> dict | None:
    if not path or not code:
        return None
    codes = [code]
    if path == "worldstock/stock":
        base = code.split(".")[0]
        codes += [base + sfx for sfx in (".O", ".N", ".K") if base + sfx != code]
    for cand in codes:
        q = _naver_one(path, cand, currency)
        if q:
            return q
    return None


def _naver_one(path: str, code: str, currency: str) -> dict | None:
    url = f"https://polling.finance.naver.com/api/realtime/{path}/{urllib.parse.quote(code, safe='.')}"
    try:
        j = json.loads(get_bytes(url, tries=2).decode("utf-8", "replace"))
        datas = j.get("datas") or []
        if not datas:
            return None
        d = datas[0]
        price = num(d.get("closePrice"))
        if price is None:
            return None
        chg = num(d.get("compareToPreviousClosePrice")) or 0.0
        direction = str((d.get("compareToPreviousPrice") or {}).get("name") or "")
        if "FALL" in direction:
            chg = -abs(chg)
        elif "RISING" in direction:
            chg = abs(chg)
        else:
            chg = 0.0
        pct = num(d.get("fluctuationsRatio")) or 0.0
        if chg < 0:
            pct = -abs(pct)
        return {
            "price": price,
            "prevClose": price - chg,
            "change": chg,
            "changePercent": pct,
            "currency": currency,
            "marketTime": None,
            "dayHigh": num(d.get("highPrice")),
            "dayLow": num(d.get("lowPrice")),
            "spark": [],
            "provider": "naver",
        }
    except Exception as e:  # noqa: BLE001
        print(f"    · naver {code}: {str(e)[:120]}", file=sys.stderr)
        return None


# --------------------------------------------------------------------------
# 비트코인 대체 소스 (네이버 금융에 없음)
# --------------------------------------------------------------------------
def crypto_fallback() -> dict | None:
    """CoinGecko에서 비트코인 시세와 24시간 변동률을 받는다."""
    try:
        url = ("https://api.coingecko.com/api/v3/simple/price?ids=bitcoin&vs_currencies=usd"
               "&include_24hr_change=true")
        j = json.loads(get_bytes(url, tries=2).decode("utf-8", "replace"))
        d = j.get("bitcoin") or {}
        price = num(d.get("usd"))
        if price is None:
            return None
        pct = num(d.get("usd_24h_change")) or 0.0
        prev = price / (1 + pct / 100.0) if pct > -100 else price
        return {
            "price": price, "prevClose": prev, "change": price - prev,
            "changePercent": pct, "currency": "USD", "marketTime": None,
            "dayHigh": None, "dayLow": None, "spark": [],
            "provider": "coingecko", "note": "24시간 기준",
        }
    except Exception as e:  # noqa: BLE001
        print(f"    · crypto fallback: {str(e)[:120]}", file=sys.stderr)
        return None


# --------------------------------------------------------------------------
# 환율 대체 소스
# --------------------------------------------------------------------------
def fx_fallback() -> dict | None:
    try:
        j = json.loads(get_bytes("https://open.er-api.com/v6/latest/USD", tries=2).decode("utf-8", "replace"))
        rate = num((j.get("rates") or {}).get("KRW"))
        if rate is None:
            return None
        return {
            "price": rate, "prevClose": rate, "change": None, "changePercent": None,
            "currency": "KRW", "marketTime": None, "dayHigh": None, "dayLow": None,
            "spark": [], "provider": "er-api", "note": "일일 고시 환율",
        }
    except Exception as e:  # noqa: BLE001
        print(f"    · fx fallback: {str(e)[:120]}", file=sys.stderr)
        return None


# --------------------------------------------------------------------------
# 뉴스: 구글뉴스 RSS
# --------------------------------------------------------------------------
def strip_source(title: str, source: str | None) -> tuple[str, str]:
    title = (title or "").strip()
    src = (source or "").strip()
    if src and title.endswith(" - " + src):
        title = title[:-(len(src) + 3)].strip()
    elif " - " in title:
        head, tail = title.rsplit(" - ", 1)
        if head and len(tail) <= 30:
            title, src = head.strip(), src or tail.strip()
    return title, src


def fetch_news(limit: int = 8) -> list[dict]:
    items: dict[str, dict] = {}
    for q in NEWS_QUERIES:
        url = ("https://news.google.com/rss/search?"
               + urllib.parse.urlencode({"q": q, "hl": "ko", "gl": "KR", "ceid": "KR:ko"}))
        try:
            root = ET.fromstring(get_bytes(url, timeout=25, tries=2))
        except Exception as e:  # noqa: BLE001
            print(f"  ! news '{q}': {str(e)[:120]}", file=sys.stderr)
            continue
        for item in root.iter("item"):
            title, link = item.findtext("title") or "", item.findtext("link") or ""
            src_el = item.find("source")
            title, source = strip_source(title, src_el.text if src_el is not None else "")
            if not title or not link:
                continue
            published = None
            pub = item.findtext("pubDate")
            if pub:
                try:
                    published = parsedate_to_datetime(pub).astimezone(timezone.utc).isoformat()
                except Exception:  # noqa: BLE001
                    published = None
            key = "".join(ch for ch in title.lower() if ch.isalnum())[:60]
            if key in items:
                continue
            items[key] = {"title": title[:180], "link": link, "source": source[:40], "published": published}
    ordered = sorted(items.values(), key=lambda x: x.get("published") or "", reverse=True)

    # 국내 주요 매체를 우선하고, 같은 출처가 목록을 독차지하지 않게 고른다.
    preferred = ("한국경제", "매일경제", "연합뉴스", "뉴시스", "이데일리", "서울경제", "머니투데이",
                 "조선비즈", "헤럴드경제", "아시아경제", "파이낸셜뉴스", "SBS", "MBN", "YTN", "KBS",
                 "Reuters", "Bloomberg", "CNBC", "MarketWatch")

    def score(pair):
        idx, it = pair
        s = 1000 - idx
        src = (it.get("source") or "").lower()
        if any(p.lower() in src for p in preferred):
            s += 500
        return s

    ranked = [it for _, it in sorted(enumerate(ordered), key=score, reverse=True)]
    picked: list[dict] = []
    seen: dict[str, int] = {}
    for it in ranked:
        src = it.get("source") or ""
        if seen.get(src, 0) >= 1:
            continue
        picked.append(it)
        seen[src] = 1
        if len(picked) == limit:
            break
    if len(picked) < limit:
        for it in ranked:
            if it in picked:
                continue
            picked.append(it)
            if len(picked) == limit:
                break
    picked.sort(key=lambda x: x.get("published") or "", reverse=True)
    return picked[:limit]


# --------------------------------------------------------------------------
def load_previous() -> dict:
    try:
        with open(OUT, encoding="utf-8") as f:
            return json.load(f)
    except Exception:  # noqa: BLE001
        return {}


def main() -> int:
    prev = load_previous()
    prev_quotes = prev.get("quotes") or {}
    now = datetime.now(timezone.utc)

    quotes: dict[str, dict] = {}
    failed: list[str] = []
    for sym, name, currency, path, code in SYMBOLS:
        q = yahoo_quote(sym)
        if q is None:
            if path == "crypto":
                q = crypto_fallback()
            elif path:
                q = naver_quote(sym, name, currency, path, code)
            else:
                q = fx_fallback()
        if q:
            quotes[sym] = {
                "symbol": sym, "name": name, "currency": q["currency"] or currency,
                "price": round(q["price"], 4),
                "prevClose": round(q["prevClose"], 4) if q["prevClose"] is not None else None,
                "change": round(q["change"], 4) if q["change"] is not None else None,
                "changePercent": round(q["changePercent"], 3) if q["changePercent"] is not None else None,
                "marketTime": q.get("marketTime"),
                "dayHigh": q.get("dayHigh"), "dayLow": q.get("dayLow"),
                "spark": [round(x, 4) for x in (q.get("spark") or [])],
                "provider": q.get("provider", ""),
            }
            if q.get("note"):
                quotes[sym]["note"] = q["note"]
            print(f"  ok {sym:10s} {q['price']:>12,.2f}  ({q.get('provider')})")
        else:
            old = prev_quotes.get(sym)
            if old:
                old = dict(old)
                old["stale"] = True
                quotes[sym] = old
            failed.append(sym)
            print(f"  !! {sym} 실패 — 이전 값 유지", file=sys.stderr)

    news = fetch_news(8)
    if not news:
        news = prev.get("news") or []

    if not quotes:
        print("모든 시세 수집 실패 — data.json 을 덮어쓰지 않습니다", file=sys.stderr)
        return 1

    providers = sorted({q.get("provider") for q in quotes.values() if q.get("provider")})
    data = {
        "generatedAt": now.isoformat(timespec="seconds"),
        "generatedAtKst": now.astimezone(KST).isoformat(timespec="seconds"),
        "source": "Yahoo Finance / 네이버 금융 + Google News RSS",
        "providers": providers,
        "failedSymbols": failed,
        "quotes": quotes,
        "news": news,
    }
    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")
    os.replace(tmp, OUT)
    print(f"data.json 갱신 완료: 시세 {len(quotes)}건, 뉴스 {len(news)}건, 실패 {len(failed)}건 {failed}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
