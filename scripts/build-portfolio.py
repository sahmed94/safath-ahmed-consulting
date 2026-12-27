#!/usr/bin/env python3
"""Render the front page from data/portfolio.json.

Every entry is one line: glyph, name, a short descriptor, and -- for a page that
lives in this repo -- the date of the last commit touching it, read from git so
it can't drift. Nothing here is hand-written HTML; add an entry to the JSON and
re-run this.

    scripts/build-portfolio.py              # write portfolio-preview.html
    scripts/build-portfolio.py --out F      # write somewhere else
    scripts/build-portfolio.py --check      # exit 1 if the file is stale

Layout sizes itself to the counts. A group of four or fewer takes a third of the
width in one column; five to eight takes two thirds in two columns; nine or more
takes the full width in three. So a group can grow from two entries to fifty
without anyone touching the CSS, and the page stays a few rows deep rather than
a scroll.
"""

import argparse
import html
import datetime
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "portfolio.json"

# 24x24 stroke glyphs. One per entry; no two entries on the page should share.
# Sections that have been renamed. A row saved under an old id still belongs to
# the section it was renamed to, so nothing has to be migrated by hand. The page
# and the editor both read this, so they cannot disagree about where a row goes.
MOVED_GROUPS = {
    "linkedin": "nonprofit",
    "programs": "nonprofit",
}

GLYPHS = {
 "shield": '<path d="M12 3l7 3v6c0 5-3 7.5-7 9-4-1.5-7-4-7-9V6z"/><path d="M9 12l2 2 4-4"/>',
 "users":  '<circle cx="9" cy="8" r="3"/><path d="M3 20a6 6 0 0 1 12 0"/><path d="M16 6.2a3 3 0 0 1 0 5.6M17 14.5a5.5 5.5 0 0 1 4 5.5"/>',
 "car":    '<path d="M5 16v-3l2-5h10l2 5v3"/><rect x="4" y="15" width="16" height="4" rx="1"/><path d="M8 19v2M16 19v2"/>',
 "chart":  '<rect x="4" y="4" width="16" height="16" rx="2"/><path d="M8 16v-4M12 16V8M16 16v-6"/>',
 "book":   '<path d="M5 4h9a3 3 0 0 1 3 3v13H8a3 3 0 0 1-3-3z"/><path d="M8 20a3 3 0 0 1 3-3h6"/>',
 "flame":  '<path d="M12 3s1 3-1 5-3 3-3 6a4 4 0 0 0 8 0c0-2-1-3-1-3s3 1 3 4a6 6 0 0 1-12 0c0-5 6-7 6-12z"/>',
 "dumbbell":'<path d="M4 9v6M7 7v10M17 7v10M20 9v6M7 12h10"/>',
 "bulb":   '<path d="M9 18h6M10 21h4"/><path d="M12 3a6 6 0 0 1 3.5 10.9c-.3.3-.5.7-.5 1.1v1H9v-1c0-.4-.2-.8-.5-1.1A6 6 0 0 1 12 3z"/>',
 "chef":   '<path d="M7 20h10v-7H7z"/><path d="M7 13a4 4 0 0 1-.5-7.9A3.5 3.5 0 0 1 12 3a3.5 3.5 0 0 1 5.5 2.1A4 4 0 0 1 17 13"/>',
 "pot":    '<rect x="5" y="9" width="14" height="10" rx="2"/><path d="M3 11h2M19 11h2M12 6V4"/>',
 "hammer": '<path d="M14 4l6 6-3 3-6-6z"/><path d="M11 7L4 14v4h4l7-7"/>',
 "drop":   '<path d="M12 3s6 6.5 6 10a6 6 0 0 1-12 0c0-3.5 6-10 6-10z"/>',
 "wrench": '<path d="M20 5.5a4.5 4.5 0 0 1-6 5.6L7 18a2 2 0 0 1-3-3l6.9-7a4.5 4.5 0 0 1 5.6-6l-2.9 2.9.9 3 3 .9z"/>',
 "key":    '<circle cx="8" cy="12" r="4"/><path d="M12 12h9M18 12v3M15 12v2"/>',
 "clipboard":'<rect x="6" y="4" width="12" height="17" rx="2"/><path d="M9 3h6v4H9z"/><path d="M9 12h6M9 16h4"/>',
 "doc":    '<path d="M7 3h7l4 4v14H7z"/><path d="M14 3v4h4"/><path d="M10 12h7M10 16h5"/>',
 "gift":   '<rect x="4" y="9" width="16" height="12" rx="1"/><path d="M4 13h16M12 9v12"/>',
 "link":   '<rect x="4" y="4" width="16" height="16" rx="2"/><path d="M8 11v6M8 8v.01M12 17v-4a2 2 0 0 1 4 0v4"/>',
 "dot":    '<circle cx="12" cy="12" r="7"/>',
}
MONTHS = ("Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec")


def esc(t: str) -> str:
    """Escape text for HTML.

    The data file holds plain text. Escaping belongs here, where both the page
    and the seeded rows are produced from the same source; a data file that is
    pre-escaped quietly double-escapes anything read back through the browser,
    which renders "&amp;" to the reader.
    """
    return html.escape("" if t is None else str(t), quote=True)


def last_touched(path: str) -> str:
    """Date of the last commit touching `path`, or "" if git doesn't know it.

    A path is asked about as a whole directory, so replacing an image counts as
    updating the page -- same rule scripts/update-master-dates.py uses.
    """
    target = ROOT / path
    if not target.exists():
        raise SystemExit("portfolio.json points at %s, which is not in the repo" % path)
    out = subprocess.run(
        ["git", "log", "-1", "--format=%ad", "--date=format:%d %b %Y", "--", path],
        cwd=ROOT, capture_output=True, text=True)
    return out.stdout.strip()


def glyph(name: str) -> str:
    body = GLYPHS.get(name)
    if body is None:
        raise SystemExit("unknown icon %r -- add it to GLYPHS in this script" % name)
    return ('<svg class="g" viewBox="0 0 24 24" aria-hidden="true" focusable="false">'
            '<g fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
            'stroke-linejoin="round">%s</g></svg>' % body)


DASHES = re.compile(r"\s*(?:--|[-\u2010-\u2015]|\bto\b)\s*", re.I)
MONTHS = {m: i + 1 for i, m in enumerate(
    "jan feb mar apr may jun jul aug sep oct nov dec".split())}
# "25 Dec 26", "Dec 2026" or "2026", in any case, with the day and the month
# each optional.
WRITTEN = re.compile(r"^(?:(\d{1,2})\s+)?(?:([A-Za-z]{3,})\s+)?(\d{2,4})$")
YEAR_IN = re.compile(r"\d{2,4}")


def four_digit(year: str) -> str:
    """A written year to four digits. "26" is this century, "98" the last.

    Dates on the page are written by hand, and a two-digit year is how most
    people write one; reading it as the year 26 AD would sort the entry to the
    bottom of the page instead.
    """
    if len(year) == 4:
        return year
    n = int(year)
    return str(2000 + n) if n <= 69 else str(1900 + n)


def one_date(text: str, year: str = "") -> str:
    """One written date to a sortable key.

    `year` supplies a missing one, so the end of "22 Dec - 3 Jan 27" knows which
    year it is in. A month with no day reads as its first and a year with no
    month as its January, which only matters against another date in the same
    month; the Order field settles those.
    """
    t = " ".join((text or "").split())
    if not t:
        return ""
    if year and not YEAR_IN.search(t):
        t = "%s %s" % (t, year)
    m = WRITTEN.match(t)
    if not m:
        return ""
    day, month, yr = m.group(1), m.group(2), m.group(3)
    mo = MONTHS.get(month[:3].lower()) if month else 1
    if mo is None:
        return ""
    return "%s%02d%02d" % (four_digit(yr), mo, int(day or 1))


def date_key(text: str) -> str:
    """A sortable key from a date written for a reader.

    A range sorts on where it ends, so work spanning Sep to Dec 2026 ranks as
    Dec 2026 rather than as Sep. Anything unparseable returns "" and sorts
    after the dated entries rather than being guessed at.
    """
    t = " ".join((text or "").split())
    if not t:
        return ""
    parts = [p for p in DASHES.split(t) if p.strip()]
    if len(parts) >= 2:
        years = YEAR_IN.findall(parts[-1]) or YEAR_IN.findall(parts[0])
        end = one_date(parts[-1], years[-1] if years else "")
        if end:
            return end
    return one_date(t)


def entry_date(e: dict) -> str:
    """The date shown for an entry: the given one, or git's for a repo page."""
    return e.get("date") or (last_touched(e["path"]) if e.get("path") else "")


def in_order(entries: list) -> list:
    """Newest first; undated entries after them, in the order they are listed."""
    decorated = [(date_key(entry_date(e)), i, e) for i, e in enumerate(entries)]
    dated = sorted((d for d in decorated if d[0]), key=lambda d: (d[0], -d[1]), reverse=True)
    undated = sorted((d for d in decorated if not d[0]), key=lambda d: d[1])
    return [e for _, _, e in dated] + [e for _, _, e in undated]


def entry_html(e: dict) -> str:
    """Three lines: name and date, then the description, then the files.

    Giving each part its own line means nothing has to be shortened to fit,
    which is what spoiled the single-line version.
    """
    external = "url" in e
    href = e["url"] if external else "/%s/" % e["path"].strip("/")
    date = e.get("date") or (last_touched(e["path"]) if "path" in e else "")
    rel = ' target="_blank" rel="noopener"' if external else ''
    arrow = '<span class="x">&#8599;</span>' if external else ''
    head = ['<a class="n" href="%s"%s>%s%s</a>'
            % (esc(href), rel, esc(e["name"]), arrow)]
    for t in (e.get("tag"), e.get("kind")):
        if t:
            head.append('<span class="t">%s</span>' % esc(t))
    if date:
        head.append('<span class="w">%s</span>' % esc(date))
    files = "".join('<a class="f" href="%s" target="_blank" rel="noopener">%s</a>'
                    % (esc(x["url"]), esc(x["label"])) for x in e.get("extras", []))
    desc = e.get("desc") or ""
    return ('      <div class="row">\n'
            '        <div class="r1">%s%s</div>\n'
            '%s%s'
            '      </div>\n'
            % (glyph(e.get("icon", "dot")), "".join(head),
               '        <div class="r2">%s</div>\n' % esc(desc) if desc else "",
               '        <div class="r3">%s</div>\n' % files if files else ""))


def build(data: dict) -> str:
    seen = {}
    blocks = []
    for g in data["groups"]:
        entries = in_order(g["entries"])
        if not entries:
            continue
        for e in entries:
            icon = e.get("icon", "dot")
            if icon in seen and seen[icon] != e["name"]:
                print("note: %s and %s share the %s glyph"
                      % (seen[icon], e["name"], icon), file=sys.stderr)
            seen[icon] = e["name"]
        note = ('<span class="note">%s</span>' % g["note"]) if g.get("note") else ""
        blocks.append(
            '  <section class="grp c-%s">\n'
            '    <h2>%s%s</h2>\n'
            '    <div class="list">\n%s    </div>\n'
            '  </section>\n'
            % (g["colour"], g["name"], note, "".join(entry_html(e) for e in entries)))
    # The loader needs the same group definitions and glyphs the build used,
    # so a row added in the admin screen renders identically to a built-in one.
    groups = [{"id": g["id"], "name": g["name"], "colour": g["colour"],
               "note": g.get("note", "")} for g in data["groups"] if g.get("entries")]
    return TEMPLATE % {
        "blocks": "".join(blocks),
        "anon": data.get("supabase_anon_key", ""),
        "groups": json.dumps(groups, separators=(",", ":")),
        "glyphs": json.dumps(GLYPHS, separators=(",", ":")),
        "moved": json.dumps(MOVED_GROUPS, separators=(",", ":")),
    }


TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Safath Ahmed Consulting &mdash; Work &amp; Resources</title>
<meta name="description" content="Process consulting, custom apps and free resources for growing organizations.">
<!-- Generated by scripts/build-portfolio.py from data/portfolio.json. Do not edit by hand. -->
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500&display=swap');
:root{
  --navy:#1C3663; --teal:#1C6B68; --blue:#1457BF; --green:#2A7230; --gold:#A97E07;
  --ink:#16203A; --muted:#5E6679; --faint:#949BAA; --line:rgba(22,32,58,.11);
  --sans:'IBM Plex Sans',sans-serif; --mono:'IBM Plex Mono',monospace;
}
*{box-sizing:border-box;}
body{margin:0; background:#fff; color:var(--ink); font-family:var(--sans); font-size:16px; line-height:1.45; -webkit-font-smoothing:antialiased;}
@media (prefers-reduced-motion:reduce){ *{transition-duration:.01ms !important;} }
:focus-visible{outline:2px solid var(--gold); outline-offset:3px;}
.wrap{max-width:1200px; margin:0 auto; padding:0 32px;}

.top{display:flex; flex-wrap:wrap; align-items:baseline; gap:10px 22px; padding:30px 0 4px;}
.top h1{margin:0; font-size:clamp(24px,3.1vw,33px); font-weight:700; letter-spacing:-0.022em; color:var(--navy);}
.top .sub{font-weight:600; font-size:14.5px; color:var(--teal);}
.top .me{margin-left:auto; font-family:var(--mono); font-size:12px; color:var(--muted); display:flex; flex-wrap:wrap; gap:16px;}
.top .me a{color:inherit; text-decoration:none;}
.top .me a:hover{color:var(--gold);}
.freeline{margin:16px 0 20px; font-size:17px; color:var(--muted); letter-spacing:-0.005em;}
.freeline b{color:var(--gold); font-weight:700;}

/* Every group is the page wide and its rows run in two columns, whether it
   holds two entries or fifty, so adding one never reshapes the page. */
.board{display:flex; flex-direction:column; gap:24px;}
.grp{border-top:3px solid currentColor; padding-top:5px;}
.c-navy{color:var(--navy);} .c-teal{color:var(--teal);} .c-blue{color:var(--blue);}
.c-green{color:var(--green);} .c-gold{color:var(--gold);}
h2{margin:0; display:flex; align-items:baseline; gap:10px; font-size:12.5px; font-weight:700;
   letter-spacing:.14em; text-transform:uppercase; padding:0 0 6px;}
h2 .note{font-family:var(--mono); font-size:10px; font-weight:400; letter-spacing:.05em;
         color:var(--faint); text-transform:none; margin-left:auto; white-space:nowrap;}

/* Three lines per entry: name and date, the description, then the files.
   Nothing is shortened, because nothing has to share a line. */
.list{display:grid; grid-template-columns:repeat(2,1fr); gap:0 36px;}
.row{position:relative; padding:7px 6px 8px; margin:0 -6px;
     border-bottom:1px solid var(--line); border-radius:2px;}
.row:hover{background:rgba(22,32,58,.025);}
a.n::after{content:""; position:absolute; inset:0; z-index:0;}
.r1{display:flex; align-items:baseline; gap:8px;}
.g{flex:0 0 auto; width:14px; height:14px; color:currentColor; opacity:.9;
   align-self:center;}
.n{font-weight:600; font-size:14px; letter-spacing:-0.005em; color:var(--ink);
   text-decoration:none; transition:color .14s;}
a.n:hover{color:currentColor; text-decoration:underline; text-underline-offset:2px;}
.t{flex:0 0 auto; font-family:var(--mono); font-size:8.5px; letter-spacing:.08em;
   text-transform:uppercase; color:var(--muted); border:1px solid var(--line);
   padding:1px 4px;}
.w{margin-left:auto; flex:0 0 auto; font-family:var(--mono); font-size:10px;
   color:var(--faint); white-space:nowrap;}
.r2{margin:1px 0 0 22px; font-size:12.5px; line-height:1.35; color:var(--muted);}
.r3{position:relative; z-index:1; margin:4px 0 0 22px; display:flex;
    flex-wrap:wrap; gap:4px 5px;}
.f{font-family:var(--mono); font-size:9px; letter-spacing:.07em; text-transform:uppercase;
   color:currentColor; text-decoration:none; border:1px solid currentColor;
   padding:1px 5px; opacity:.8;}
.f:hover{background:currentColor; color:#fff; opacity:1;}
.f{position:relative; z-index:1;}
.x{flex:0 0 auto; font-family:var(--mono); font-size:10px; color:var(--faint);}

@media (max-width:860px){
  .list{grid-template-columns:1fr;}
}
@media (max-width:620px){
  .wrap{padding:0 18px;}
  .top .me{margin-left:0; width:100%%;}
  h2{flex-wrap:wrap; gap:2px 10px;}
  h2 .note{margin-left:0; white-space:normal;}
  .row{flex-wrap:wrap; row-gap:4px;}
  .row .m{flex:1 1 100%%;}
  .d{flex:1 1 100%%;}
}

.q{margin:26px 0 0; padding-bottom:14px; font-size:14.5px; color:var(--muted);}
.q b{color:var(--gold); font-size:11.5px; letter-spacing:.13em; text-transform:uppercase; margin-right:10px;}
.gold{height:4px; background:var(--gold);}
.bar{background:var(--navy); color:#fff;}
.bar .wrap{display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:10px; padding-top:12px; padding-bottom:12px;}
.bar b{font-size:13.5px; font-weight:600;}
.bar .mid{font-family:var(--mono); font-size:10.5px; letter-spacing:.07em; color:#E3C25C;}
.bar .me{font-family:var(--mono); font-size:11.5px; display:flex; flex-wrap:wrap; gap:14px;}
.bar a{color:#fff; text-decoration:none;}
.bar a:hover{color:#E3C25C;}
.end{display:flex; flex-wrap:wrap; justify-content:space-between; gap:10px; padding:12px 0 22px;
     font-family:var(--mono); font-size:10.5px; color:var(--faint);}
.end a{color:var(--gold); text-decoration:none;}
</style>
</head>
<body>

<div class="wrap top">
  <h1>Work &amp; Resources</h1>
  <span class="sub">Everything I've built, and everything I give away</span>
  <span class="me">
    <a href="mailto:Ahmed.Safath@gmail.com">Ahmed.Safath@gmail.com</a>
    <a href="tel:+15713097035">(571) 309-7035</a>
    <a href="https://www.linkedin.com/in/safath-ahmed/" target="_blank" rel="noopener">LinkedIn &#8599;</a>
  </span>
</div>

<div class="wrap">
  <p class="freeline"><b>It is all free.</b> The kits, the apps, the channels &mdash; nothing gated, nothing sold, nothing to fill in.</p>

  <div class="board">
%(blocks)s  </div>

  <p class="q"><b>The question</b>If one person left tomorrow, would you be fine? If the answer isn't yes, it's worth a conversation.</p>
</div>

<div class="gold"></div>
<div class="bar"><div class="wrap">
  <b>Safath Ahmed Consulting</b>
  <span class="mid">PMP CERTIFIED &#9733; 15 YEARS &#9733; $48M+ OVERSIGHT &#9733; DMV, NATIONWIDE</span>
  <span class="me">
    <a href="mailto:Ahmed.Safath@gmail.com">Ahmed.Safath@gmail.com</a>
    <a href="tel:+15713097035">(571) 309-7035</a>
    <a href="https://wa.me/15713097035" target="_blank" rel="noopener">WhatsApp &#8599;</a>
  </span>
</div></div>

<div class="wrap"><div class="end">
  <span>&copy; 2026 Safath Ahmed Consulting</span>
  <span><a href="/master/">Site directory</a></span>
</div></div>


<script src="https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2/dist/umd/supabase.js"></script>
<script>
// The list below was built into the page, so it renders with no network and
// survives the database being asleep. If the table answers, it wins.
(function () {
  var URL = "https://awtaswsjtzorwqknymtj.supabase.co";
  var KEY = "%(anon)s";
  var GROUPS = %(groups)s;
  var MOVED = %(moved)s;
  var GLYPHS = %(glyphs)s;
  if (!window.supabase) return;
  var db;
  try { db = window.supabase.createClient(URL, KEY); } catch (e) { return; }

  function esc(t) {
    return String(t == null ? "" : t).replace(/[&<>"]/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c];
    });
  }
  function glyph(name) {
    var body = GLYPHS[name] || GLYPHS.dot;
    return '<svg class="g" viewBox="0 0 24 24" aria-hidden="true" focusable="false">' +
      '<g fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" ' +
      'stroke-linejoin="round">' + body + "</g></svg>";
  }
  var MONTHS = { jan:1, feb:2, mar:3, apr:4, may:5, jun:6,
                 jul:7, aug:8, sep:9, oct:10, nov:11, dec:12 };
  var WRITTEN = /^(?:(\\d{1,2})\\s+)?(?:([A-Za-z]{3,})\\s+)?(\\d{2,4})$/;

  // "26" is this century, "98" the last. A two-digit year is how most people
  // write one, and reading it as the year 26 AD would sink the entry.
  function fourDigit(y) {
    if (y.length === 4) return y;
    var n = parseInt(y, 10);
    return String(n <= 69 ? 2000 + n : 1900 + n);
  }

  function oneDate(text, year) {
    var t = String(text == null ? "" : text).replace(/\\s+/g, " ").trim();
    if (!t) return "";
    if (year && !/\\d{2,4}/.test(t)) t = t + " " + year;
    var m = WRITTEN.exec(t);
    if (!m) return "";
    var mo = m[2] ? MONTHS[m[2].slice(0, 3).toLowerCase()] : 1;
    if (!mo) return "";
    var day = m[1] ? parseInt(m[1], 10) : 1;
    return fourDigit(m[3]) + ("0" + mo).slice(-2) + ("0" + day).slice(-2);
  }

  function dateKey(text) {
    var t = String(text == null ? "" : text).replace(/\\s+/g, " ").trim();
    if (!t) return "";
    // A range sorts on where it ends: Sep to Dec 2026 ranks as Dec 2026.
    var parts = t.split(/\\s*(?:--|[-\\u2010-\\u2015]|\\bto\\b)\\s*/i)
                 .filter(function (p) { return p.trim(); });
    if (parts.length >= 2) {
      var ys = parts[parts.length - 1].match(/\\d{2,4}/g) ||
               parts[0].match(/\\d{2,4}/g);
      var end = oneDate(parts[parts.length - 1], ys ? ys[ys.length - 1] : "");
      if (end) return end;
    }
    return oneDate(t, "");
  }

  function inOrder(rows) {
    function tie(a, b) {
      var sa = Number(a.sort) || 0, sb = Number(b.sort) || 0;
      if (sa !== sb) return sa - sb;
      return String(a.name || "").localeCompare(String(b.name || ""));
    }
    var dated = [], undated = [];
    rows.forEach(function (r) { (dateKey(r.shown_date) ? dated : undated).push(r); });
    // Newest first. A shared date, or no date, falls back to the Order field,
    // so the result does not depend on the order the rows arrived in.
    dated.sort(function (a, b) {
      var ka = dateKey(a.shown_date), kb = dateKey(b.shown_date);
      return ka === kb ? tie(a, b) : (ka < kb ? 1 : -1);
    });
    undated.sort(tie);
    return dated.concat(undated);
  }

  function rowHtml(r) {
    var url = r.url || "";
    var away = url.indexOf("http") === 0;
    var head = '<a class="n" href="' + esc(url) + '"' +
      (away ? ' target="_blank" rel="noopener"' : "") + ">" + esc(r.name) +
      (away ? '<span class="x">&#8599;</span>' : "") + "</a>" +
      (r.tag ? '<span class="t">' + esc(r.tag) + "</span>" : "") +
      (r.shown_date ? '<span class="w">' + esc(r.shown_date) + "</span>" : "");
    var files = (r.extras || []).map(function (x) {
      return '<a class="f" href="' + esc(x.url) + '" target="_blank" rel="noopener">' +
             esc(x.label) + "</a>";
    }).join("");
    return '<div class="row"><div class="r1">' + glyph(r.icon) + head + "</div>" +
           (r.descr ? '<div class="r2">' + esc(r.descr) + "</div>" : "") +
           (files ? '<div class="r3">' + files + "</div>" : "") + "</div>";
  }

  db.from("site_links").select("*").order("sort").order("created_at")
    .then(function (res) {
      if (res.error || !res.data) return;   // keep the built-in list only when the table cannot be read
      var by = {};
      res.data.forEach(function (r) {
        var id = MOVED[r.group_id] || r.group_id;
        (by[id] = by[id] || []).push(r);
      });
      var board = document.querySelector(".board");
      if (!board) return;
      var html = "";
      GROUPS.forEach(function (g) {
        var rows = by[g.id];
        if (!rows || !rows.length) return;
        html += '<section class="grp c-' + g.colour + '">' +
                "<h2>" + esc(g.name) + (g.note ? '<span class="note">' + g.note + "</span>" : "") +
                '</h2><div class="list">' + inOrder(rows).map(rowHtml).join("") + "</div></section>";
      });
      board.innerHTML = html;
    })
    .catch(function () { /* page already shows the built-in list */ });
})();
</script>
</body>
</html>
"""


def write_preview_assets(out_dir: Path) -> Path:
    """Emit the glyphs and row styles the admin preview reuses.

    Generated from the same constants the page is built from, so a row in the
    editor cannot look different from the row that ships.
    """
    css = re.search(r"/\* Three lines per entry.*?\n(\.list\{.*?)\n\n", TEMPLATE, re.S)
    if not css:
        raise SystemExit("could not find the row styles in TEMPLATE")
    body = css.group(1).replace("%%", "%")
    path = out_dir / "preview-assets.js"
    path.write_text(
        "/* Generated by scripts/build-portfolio.py. Do not edit by hand. */\n"
        "window.AAS_GLYPHS = %s;\n"
        "window.AAS_MOVED = %s;\n"
        "window.AAS_ROW_CSS = %s;\n" % (json.dumps(GLYPHS, separators=(",", ":")),
                                         json.dumps(MOVED_GROUPS, separators=(",", ":")),
                                         json.dumps(body)),
        encoding="utf-8")
    return path


def sq(t: str) -> str:
    """A single-quoted SQL literal."""
    return "'" + ("" if t is None else str(t)).replace("'", "''") + "'"


def write_install_sql(data: dict) -> Path:
    """Write the one-paste installer: the table, the rules and today's entries.

    Generated from the same data the page is, so the rows seeded can never
    drift from the rows shown. Plain text goes in: the browser escapes it when
    it draws it, and escaping it here too would show the reader "&amp;".
    """
    rows = []
    for g in data["groups"]:
        for i, e in enumerate(g["entries"]):
            url = e.get("url") or ("/%s/" % e["path"].strip("/") if e.get("path") else "")
            rows.append("      (%s, %s, %s, %s, %s, %s, %s, %d)" % (
                sq(g["id"]), sq(e["name"]), sq(e.get("desc", "")), sq(e.get("icon", "dot")),
                sq(url), sq(e.get("kind") or e.get("tag") or ""), sq(e.get("date", "")), i))
    body = (ROOT / "sql" / "portfolio-rules.sql").read_text(encoding="utf-8")
    out = body.rstrip() + """

-- ---------------------------------------------------------------------------
-- The entries the page starts with: exactly what it shows today. They go in
-- only when the table is empty, so running this again never duplicates them
-- and never overwrites anything you have changed since.
-- ---------------------------------------------------------------------------
do $seed$
begin
  if not exists (select 1 from public.site_links) then
    insert into public.site_links
      (group_id, name, descr, icon, url, tag, shown_date, sort) values
%s;
  end if;
end
$seed$;

-- Did it work? Run this next:
--
--   select count(*) from public.site_links;
--
-- It should say %d.
--
-- Do NOT test with "select public.is_site_admin()" here. This editor is not
-- signed in as anybody, so it has no email to compare and answers false even
-- when everything is right. The real test is signing in at /admin/.
""" % (",\n".join(rows), len(rows))
    path = ROOT / "sql" / "portfolio-install.sql"
    path.write_text(out, encoding="utf-8")
    return path


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(ROOT / "index.html"))
    ap.add_argument("--data", default=str(DATA))
    ap.add_argument("--check", action="store_true",
                    help="exit 1 if the file on disk is not what this would write")
    args = ap.parse_args()

    data = json.loads(Path(args.data).read_text(encoding="utf-8"))
    page = build(data)
    out = Path(args.out)
    if args.check:
        current = out.read_text(encoding="utf-8") if out.exists() else ""
        if current != page:
            print("%s is stale -- run scripts/build-portfolio.py" % out.name, file=sys.stderr)
            return 1
        install = ROOT / "sql" / "portfolio-install.sql"
        if install.exists() and (ROOT / "sql" / "portfolio-rules.sql").exists():
            before = install.read_text(encoding="utf-8")
            if before != write_install_sql(data).read_text(encoding="utf-8"):
                install.write_text(before, encoding="utf-8")
                print("sql/portfolio-install.sql is stale", file=sys.stderr)
                return 1
        admin = ROOT / "admin" / "preview-assets.js"
        if admin.exists():
            want = write_preview_assets(ROOT / "admin").read_text(encoding="utf-8")
            if admin.read_text(encoding="utf-8") != want:
                print("admin/preview-assets.js is stale", file=sys.stderr)
                return 1
        return 0
    out.write_text(page, encoding="utf-8")
    admin = ROOT / "admin"
    if admin.is_dir():
        write_preview_assets(admin)
    if (ROOT / "sql" / "portfolio-rules.sql").exists():
        write_install_sql(data)
    n = sum(len(g["entries"]) for g in data["groups"])
    print("%s: %d entries" % (out.name, n))
    return 0


if __name__ == "__main__":
    sys.exit(main())
