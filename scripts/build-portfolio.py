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
import json
import math
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "portfolio.json"

# 24x24 stroke glyphs. One per entry; no two entries on the page should share.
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


def entry_html(e: dict) -> str:
    """One line: glyph and name link out, attachments sit beside them, date last."""
    external = "url" in e
    href = e["url"] if external else "/%s/" % e["path"].strip("/")
    date = e.get("date") or (last_touched(e["path"]) if "path" in e else "")
    rel = ' target="_blank" rel="noopener"' if external else ''
    arrow = '<span class="x">&#8599;</span>' if external else ''
    bits = ['<a class="m" href="%s"%s>%s<span class="n">%s</span>%s</a>'
            % (href, rel, glyph(e.get("icon", "dot")), e["name"], arrow)]
    bits.append('<span class="d">%s</span>' % (e.get("desc") or ""))
    for x in e.get("extras", []):
        bits.append('<a class="f" href="%s" target="_blank" rel="noopener">%s</a>'
                    % (x["url"], x["label"]))
    for t in (e.get("tag"), e.get("kind")):
        if t:
            bits.append('<span class="t">%s</span>' % t)
    bits.append('<span class="w">%s</span>' % date)
    return '      <div class="row">%s</div>\n' % "".join(bits)


def span_for(entries: list) -> int:
    """How many of the page's three tracks a group needs.

    Width first: a row carrying a LinkedIn link, a deck and a zip will not fit a
    third of the page, so a group holding attachments gets more room whatever
    its length. Then count, so a long list spreads out instead of running down
    one side of the page.
    """
    n = len(entries)
    widest = max((len(e.get("extras", [])) for e in entries), default=0)
    by_count = max(1, min(3, math.ceil(n / 4)))
    if widest >= 2:
        return 3 if n > 2 else 2
    if widest == 1:
        return max(by_count, 2) if n > 2 else by_count
    return by_count


def cols_for(entries: list, span: int) -> int:
    """Columns inside the group. A row with attachments needs width; cap at two."""
    if max((len(e.get("extras", [])) for e in entries), default=0) >= 1:
        return min(span, 2)
    return span


def build(data: dict) -> str:
    seen = {}
    blocks = []
    for g in data["groups"]:
        entries = g["entries"]
        if not entries:
            continue
        for e in entries:
            icon = e.get("icon", "dot")
            if icon in seen and seen[icon] != e["name"]:
                print("note: %s and %s share the %s glyph"
                      % (seen[icon], e["name"], icon), file=sys.stderr)
            seen[icon] = e["name"]
        span = span_for(entries)
        note = ('<span class="note">%s</span>' % g["note"]) if g.get("note") else ""
        blocks.append(
            '  <section class="grp c-%s" style="--span:%d;--cols:%d">\n'
            '    <h2>%s%s</h2>\n'
            '    <div class="list">\n%s    </div>\n'
            '  </section>\n'
            % (g["colour"], span, cols_for(entries, span), g["name"], note,
               "".join(entry_html(e) for e in entries)))
    # The loader needs the same group definitions and glyphs the build used,
    # so a row added in the admin screen renders identically to a built-in one.
    groups = [{"id": g["id"], "name": g["name"], "colour": g["colour"],
               "note": g.get("note", "")} for g in data["groups"] if g.get("entries")]
    return TEMPLATE % {
        "blocks": "".join(blocks),
        "anon": data.get("supabase_anon_key", ""),
        "groups": json.dumps(groups, separators=(",", ":")),
        "glyphs": json.dumps(GLYPHS, separators=(",", ":")),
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

/* The page is three tracks wide; each group claims as many as its count needs. */
.board{display:grid; grid-template-columns:repeat(3,1fr); gap:24px 30px; align-items:start;}
.grp{grid-column:span var(--span); border-top:3px solid currentColor; padding-top:5px;}
.c-navy{color:var(--navy);} .c-teal{color:var(--teal);} .c-blue{color:var(--blue);}
.c-green{color:var(--green);} .c-gold{color:var(--gold);}
h2{margin:0; display:flex; align-items:baseline; gap:10px; font-size:12.5px; font-weight:700;
   letter-spacing:.14em; text-transform:uppercase; padding:0 0 6px;}
h2 .note{font-family:var(--mono); font-size:10px; font-weight:400; letter-spacing:.05em;
         color:var(--faint); text-transform:none; margin-left:auto; white-space:nowrap;}

/* One line per entry, in as many columns as the group is tracks wide. */
.list{display:grid; grid-template-columns:repeat(var(--cols,1),1fr); gap:0 30px;}
.row{display:flex; align-items:baseline; gap:8px; min-width:0; overflow:hidden;
      padding:6px 0; border-bottom:1px solid var(--line);}
.row .m{display:flex; align-items:baseline; gap:8px; flex:0 0 auto; color:var(--ink);
        text-decoration:none; transition:transform .14s;}
.row:hover .m{transform:translateX(3px);}
.row .m:hover .n{color:currentColor;}
.f{flex:0 0 auto; font-family:var(--mono); font-size:9px; letter-spacing:.07em; text-transform:uppercase;
   color:currentColor; text-decoration:none; border:1px solid currentColor; padding:1px 5px; opacity:.75;}
.f:hover{background:currentColor; color:#fff; opacity:1;}
.g{flex:0 0 auto; width:14px; height:14px; color:currentColor; align-self:center;}
.row .m{min-width:0;}
.n{flex:0 1 auto; min-width:0; font-weight:600; font-size:14.5px; letter-spacing:-0.005em;
   color:var(--ink); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; transition:color .14s;}
.d{flex:1 1 auto; min-width:0; font-size:12.5px; color:var(--muted);
   white-space:nowrap; overflow:hidden; text-overflow:ellipsis;}
.t{flex:0 0 auto; font-family:var(--mono); font-size:8.5px; letter-spacing:.08em; text-transform:uppercase;
   color:var(--muted); border:1px solid var(--line); padding:1px 4px;}
.w{flex:0 0 auto; font-family:var(--mono); font-size:10px; color:var(--faint); white-space:nowrap;}
.x{flex:0 0 auto; font-family:var(--mono); font-size:10px; color:var(--faint);}

@media (max-width:1000px){
  .board{grid-template-columns:repeat(2,1fr);}
  .grp{grid-column:span min(var(--span),2);}
  .list{grid-template-columns:repeat(min(var(--cols,1),2),1fr);}
}
@media (max-width:620px){
  .wrap{padding:0 18px;}
  .top .me{margin-left:0; width:100%%;}
  .board{grid-template-columns:1fr;}
  .grp{grid-column:span 1;}
  .list{grid-template-columns:1fr;}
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
  function rowHtml(r) {
    var out = (r.url || "").indexOf("http") === 0;
    var rel = out ? ' target="_blank" rel="noopener"' : "";
    var h = '<a class="m" href="' + esc(r.url || "#") + '"' + rel + ">" + glyph(r.icon) +
            '<span class="n">' + esc(r.name) + "</span>" +
            (out ? '<span class="x">&#8599;</span>' : "") + "</a>";
    h += '<span class="d">' + esc(r.descr) + "</span>";
    var extras = Array.isArray(r.extras) ? r.extras : [];
    for (var i = 0; i < extras.length; i++) {
      if (!extras[i] || !extras[i].url) continue;
      h += '<a class="f" href="' + esc(extras[i].url) + '" target="_blank" rel="noopener">' +
           esc(extras[i].label || "File") + "</a>";
    }
    if (r.tag) h += '<span class="t">' + esc(r.tag) + "</span>";
    h += '<span class="w">' + esc(r.shown_date || "") + "</span>";
    return '<div class="row">' + h + "</div>";
  }
  function widest(rows) {
    return rows.reduce(function (m, r) {
      return Math.max(m, (Array.isArray(r.extras) ? r.extras : []).length); }, 0);
  }
  function span(rows) {
    var n = rows.length, w = widest(rows);
    var byCount = Math.max(1, Math.min(3, Math.ceil(n / 4)));
    if (w >= 2) return n > 2 ? 3 : 2;
    if (w === 1) return n > 2 ? Math.max(byCount, 2) : byCount;
    return byCount;
  }
  function cols(rows, sp) { return widest(rows) >= 1 ? Math.min(sp, 2) : sp; }

  db.from("site_links").select("*").order("sort").order("created_at")
    .then(function (res) {
      if (res.error || !res.data || !res.data.length) return;
      var by = {};
      res.data.forEach(function (r) { (by[r.group_id] = by[r.group_id] || []).push(r); });
      var board = document.querySelector(".board");
      if (!board) return;
      var html = "";
      GROUPS.forEach(function (g) {
        var rows = by[g.id];
        if (!rows || !rows.length) return;
        var sp = span(rows);
        html += '<section class="grp c-' + g.colour + '" style="--span:' + sp +
                ';--cols:' + cols(rows, sp) + '">' +
                "<h2>" + esc(g.name) + (g.note ? '<span class="note">' + g.note + "</span>" : "") +
                '</h2><div class="list">' + rows.map(rowHtml).join("") + "</div></section>";
      });
      if (html) board.innerHTML = html;
    })
    .catch(function () { /* page already shows the built-in list */ });
})();
</script>
</body>
</html>
"""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(ROOT / "portfolio-preview.html"))
    ap.add_argument("--data", default=str(DATA))
    ap.add_argument("--check", action="store_true",
                    help="exit 1 if the file on disk is not what this would write")
    args = ap.parse_args()

    html = build(json.loads(Path(args.data).read_text(encoding="utf-8")))
    out = Path(args.out)
    if args.check:
        current = out.read_text(encoding="utf-8") if out.exists() else ""
        if current != html:
            print("%s is stale -- run scripts/build-portfolio.py" % out.name, file=sys.stderr)
            return 1
        return 0
    out.write_text(html, encoding="utf-8")
    n = sum(len(g["entries"]) for g in json.loads(Path(args.data).read_text(encoding="utf-8"))["groups"])
    print("%s: %d entries" % (out.name, n))
    return 0


if __name__ == "__main__":
    sys.exit(main())
