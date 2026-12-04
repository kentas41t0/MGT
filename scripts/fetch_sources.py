#!/usr/bin/env python3
"""Fetch structured, primary-source data for the morning brief.

Writes a markdown digest to briefs/.cache/digest-YYYY-MM-DD.md and prints its path.
Every source is best-effort: a failure is recorded in the digest, never fatal.
WSJ: only the PUBLIC RSS headlines/summaries are read. Paywalled article text is not fetched.
"""
import datetime as dt, email.utils, html, json, os, re, subprocess, sys
import xml.etree.ElementTree as ET
import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = yaml.safe_load(open(os.path.join(ROOT, "brief-config.yaml")))
SRC = CFG.get("sources", {})
UA = "MGT Brief research client"
NOW = dt.datetime.now(dt.timezone.utc)
out, problems = [], []


def get(url, ua=UA, timeout=25):
    r = subprocess.run(["curl", "-sS", "-L", "-m", str(timeout), "-A", ua, url],
                       capture_output=True, text=True)
    if r.returncode != 0 or not r.stdout.strip():
        raise RuntimeError(f"fetch failed ({r.returncode}): {r.stderr.strip()[:120]}")
    return r.stdout


def clean(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s or ""))).strip()


def rss(url, hours, limit=12):
    root = ET.fromstring(get(url).lstrip("\ufeff"))
    rows = []
    for it in root.iter("item"):
        d = it.findtext("pubDate")
        try:
            when = email.utils.parsedate_to_datetime(d.strip())
            if when.tzinfo is None:
                when = when.replace(tzinfo=dt.timezone.utc)
        except Exception:
            when = None
        if when and (NOW - when).total_seconds() > hours * 3600:
            continue
        rows.append((when, clean(it.findtext("title")), clean(it.findtext("description"))[:220],
                     (it.findtext("link") or "").strip()))
    return rows[:limit]


def section(title, fn):
    out.append(f"\n## {title}\n")
    try:
        fn()
    except Exception as e:  # noqa
        problems.append(f"{title}: {e}")
        out.append(f"_UNAVAILABLE: {e}_")


def lookback():
    # Monday (weekday 0) or Sunday: look back over the weekend
    return 72 if NOW.weekday() in (0, 6) else 30


def wsj():
    for name, url in SRC.get("wsj_rss", {}).items():
        out.append(f"### WSJ {name} (public headlines only; full text is paywalled)")
        try:
            rows = rss(url, lookback())
            for when, t, d, link in rows:
                out.append(f"- {when:%b %d %H:%MZ} **{t}**" + (f": {d}" if d else "") + f" <{link}>")
            if not rows:
                out.append("- (nothing in window)")
        except Exception as e:
            problems.append(f"WSJ {name}: {e}")
            out.append(f"- _UNAVAILABLE: {e}_")


def treasury():
    rows = []
    for back in (0, 1):
        m = (NOW.replace(day=1) - dt.timedelta(days=31 * back)).strftime("%Y%m")
        u = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml"
             f"?data=daily_treasury_yield_curve&field_tdr_date_value_month={m}")
        x = get(u)
        for e in re.findall(r"<m:properties>(.*?)</m:properties>", x, re.S):
            rec = dict(re.findall(r"<d:(\w+)[^>]*>(.*?)</d:\w+>", e))
            if rec.get("NEW_DATE"):
                rows.append(rec)
        if len(rows) >= 2:
            break
    rows.sort(key=lambda r: r["NEW_DATE"])
    last, prev = rows[-1], rows[-2]
    out.append(f"US Treasury par yield curve, as of {last['NEW_DATE'][:10]} (vs {prev['NEW_DATE'][:10]}):")
    for k, lab in [("BC_3MONTH", "3M"), ("BC_2YEAR", "2Y"), ("BC_5YEAR", "5Y"), ("BC_10YEAR", "10Y"), ("BC_30YEAR", "30Y")]:
        try:
            a, b = float(last[k]), float(prev[k])
            out.append(f"- {lab}: {a:.2f}% ({(a - b) * 100:+.0f} bp)")
        except Exception:
            pass
    try:
        s = (float(last["BC_10YEAR"]) - float(last["BC_2YEAR"])) * 100
        out.append(f"- 2s10s: {s:+.0f} bp")
    except Exception:
        pass
    out.append("Source: home.treasury.gov")


def feed_list(title, url, hours, limit=6):
    rows = rss(url, hours, limit)
    for when, t, d, link in rows:
        out.append(f"- {when:%b %d} **{t}**" + (f": {d}" if d else "") + f" <{link}>")
    if not rows:
        out.append("- (nothing in window)")


def fed():
    feed_list("Fed", "https://www.federalreserve.gov/feeds/press_monetary.xml", 24 * 14)
    out.append("Source: federalreserve.gov (last 14 days)")


def fda():
    feed_list("FDA", "https://www.fda.gov/about-fda/contact-fda/stay-informed/rss-feeds/press-releases/rss.xml", 24 * 5, 10)
    out.append("Source: fda.gov press releases (last 5 days)")


SKIP = {"3", "4", "5", "144", "SC 13G", "SCHEDULE 13G", "SCHEDULE 13G/A", "SC 13G/A", "SCHEDULE 13D", "SCHEDULE 13D/A"}


def sec():
    for f in SRC.get("sec_filers", []):
        out.append(f"### {f['name']} ({f['cik']})")
        d = json.loads(get(f"https://data.sec.gov/submissions/CIK{int(f['cik']):010d}.json"))
        r = d["filings"]["recent"]
        n = 0
        for form, date, items, acc, doc in zip(r["form"], r["filingDate"], r["items"], r["accessionNumber"], r["primaryDocument"]):
            if form in SKIP:
                continue
            if (NOW.date() - dt.date.fromisoformat(date)).days > 14:
                break
            url = f"https://www.sec.gov/Archives/edgar/data/{int(f['cik'])}/{acc.replace('-', '')}/{doc}"
            out.append(f"- {date} {form} {items} <{url}>")
            n += 1
        if not n:
            out.append("- (no material filings in last 14 days)")
    out.append("Source: SEC EDGAR")


def octus():
    html_ = get("https://octus.com/")
    seen, n = set(), 0
    for href, text in re.findall(r'<a[^>]+href="(https://octus\.com/resources/articles/[^"#?]+)"[^>]*>(.*?)</a>', html_, re.S):
        t = clean(text)
        if href in seen or len(t) < 15:
            continue
        seen.add(href)
        out.append(f"- {t} <{href}>")
        n += 1
        if n >= 10:
            break
    if not n:
        out.append("- (no parseable articles; use WebFetch on https://octus.com/resources/articles/ )")
    out.append("Source: octus.com (dates may be absent; check each before use)")


section("WSJ public headlines", wsj)
section("Rates: Treasury yield curve", treasury)
section("Fed: monetary policy releases", fed)
section("FDA press releases", fda)
section("SEC filings: watchlist issuers", sec)
section("Octus: leveraged finance headlines (homepage)", octus)

path = os.path.join(ROOT, "briefs", ".cache")
os.makedirs(path, exist_ok=True)
p = os.path.join(path, f"digest-{NOW:%Y-%m-%d}.md")
head = f"# Source digest, generated {NOW:%Y-%m-%d %H:%MZ}\n"
if problems:
    head += "\nSources that failed: " + "; ".join(problems) + "\n"
open(p, "w").write(head + "\n".join(out) + "\n")
print(p)
