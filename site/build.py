#!/usr/bin/env python3
"""Static generator for the 72915.ca public site (stdlib only).

Reads data/feed.json (produced by scripts/export_public_feed.py in the
main pilot repo), data/wom.json (scripts/export_word_of_mouth.py, from the
muse-data community corpus — front matter + topic links only) and
data/profiles.json (hand-curated directory) and data/events.json
(hand-curated, approved-only events listing) and data/feature.json
(the maintained story we're following), writes dist/index.html,
dist/about.html, dist/events.html, dist/feature.html, dist/who/ and
dist/tags/*.html.

Home is three columns: word of mouth (community discussion, left/primary),
district feed (news, secondary), directory (curated profiles, right).
Columns stack on narrow screens in that order. The events listing and the
story we're following get their own pages; the settled three-column home
is untouched.

Design language mirrors the admin dashboard (settled unslop pass):
warm stone neutrals, ink-blue civic accent used sparingly, serif page
title, timestamps in tabular mono, square status marks not pills.

Dark is the default palette (declared on :root); [data-theme="light"]
overrides it with the original warm-stone light palette. A small nav
button toggles and remembers the choice in localStorage — no cookies,
no tracking. The head script applies the saved choice before first paint.
"""
import html
import json
import re
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
DIST = HERE / "dist"

OTTAWA = ZoneInfo("America/Toronto")

CSS = """
:root {
  color-scheme: dark;
  --bg: #171613; --panel: #211f1a; --hairline: #35312a;
  --ink: #f5f1e8; --body: #d8d1c3; --muted: #a49b89; --faint: #948c7c;
  --accent: #8fb6dd;
}
[data-theme="light"] {
  color-scheme: light;
  --bg: #fdfcf9; --panel: #f6f3ed; --hairline: #e5dfd3;
  --ink: #211d17; --body: #3a342b; --muted: #837b6d; --faint: #a39a89;
  --accent: #234a73;
}
* { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body {
  margin: 0; background: var(--bg); color: var(--body);
  font: 16px/1.6 -apple-system, "Segoe UI", system-ui, sans-serif;
  -webkit-font-smoothing: antialiased;
  transition: background-color 0.18s ease, color 0.18s ease;
}
.wrap { max-width: 680px; margin: 0 auto; padding: 3rem 1.25rem 4rem; }
.wrap.wide { max-width: 1260px; }
.masthead { margin-bottom: 0.4rem; }
.masthead a { text-decoration: none; color: inherit; }
h1 {
  font: 500 3.4rem/1 "Charter", "Bitstream Charter", Georgia, serif;
  letter-spacing: 0.04em; color: var(--ink); margin: 0;
}
/* The masthead is the district: highways 7, 29 and 15, each its own group.
   29 carries the accent; the others sit at opposite ends of the ink scale. */
h1 .hwy-7 { color: var(--ink); }
h1 .hwy-29 { color: var(--accent); }
h1 .hwy-15 { color: var(--muted); }
.tagline {
  font: 400 1.05rem/1.55 "Charter", "Bitstream Charter", Georgia, serif;
  color: var(--body); max-width: 44rem; margin-top: 0.95rem;
}
.tagline .sq { margin-right: 0.55em; }
.sub {
  font-family: ui-monospace, "SF Mono", "Cascadia Mono", Menlo, Consolas, monospace;
  font-size: 0.75rem; color: var(--muted);
  margin-top: 0.7rem;
}
/* front-page brief: one-sentence editorial synthesis, serif, no label or chrome */
.brief { margin: 1.2rem 0 0; max-width: 48rem; }
.brief p {
  font: 400 1.08rem/1.5 "Charter", "Bitstream Charter", Georgia, serif;
  color: var(--ink); margin: 0 0 0.5rem;
}
.brief p:last-child { margin-bottom: 0; }
.brief a {
  color: var(--accent); text-decoration: none;
  border-bottom: 1px solid var(--hairline);
}
.brief a:hover { border-bottom-color: var(--accent); }
.brief .bwhen {
  font-family: ui-monospace, "SF Mono", "Cascadia Mono", Menlo, Consolas, monospace;
  font-size: 0.7rem; line-height: 1.4; color: var(--faint);
  margin: 0.5rem 0 0;
}
nav {
  display: flex; align-items: center; flex-wrap: wrap;
  margin: 1.6rem 0 0; padding: 0.65rem 0; border-top: 1px solid var(--hairline);
  border-bottom: 1px solid var(--hairline);
}
nav a {
  color: var(--accent); text-decoration: none; font-size: 0.85rem;
  margin-right: 1.4rem;
}
nav a[aria-current] { color: var(--ink); font-weight: 600; }
nav a:hover { text-decoration: underline; }
.theme-toggle {
  margin-left: auto; display: inline-flex; align-items: center; gap: 0.45rem;
  padding: 0.32rem 0.6rem; border: 1px solid var(--hairline); border-radius: 0;
  background: var(--panel); color: var(--accent); cursor: pointer;
  font-family: ui-monospace, "SF Mono", "Cascadia Mono", Menlo, Consolas, monospace;
  font-size: 0.72rem; line-height: 1.3;
  transition: border-color 0.18s ease, background-color 0.18s ease;
}
.theme-toggle:hover { border-color: var(--accent); }
.theme-toggle:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.theme-toggle .swatch { width: 0.55em; height: 0.55em; background: var(--accent); }
.updated {
  font-family: ui-monospace, "SF Mono", "Cascadia Mono", Menlo, Consolas, monospace;
  font-size: 0.75rem; color: var(--faint); margin: 1.4rem 0 0;
}
/* home: three columns */
.grid {
  display: grid;
  grid-template-columns: minmax(0, 1.6fr) minmax(0, 1fr) minmax(0, 1fr);
  margin-top: 0.6rem;
}
.col { min-width: 0; padding: 0 1.6rem; }
.col-wom { padding-left: 0; }
.col-news { border-left: 1px solid var(--hairline); }
.col-dir { padding-right: 0; border-left: 1px solid var(--hairline); }
.colhead {
  font-family: ui-monospace, "SF Mono", "Cascadia Mono", Menlo, Consolas, monospace;
  font-size: 0.8rem; font-weight: 500; color: var(--ink);
  margin: 1.4rem 0 0.2rem;
}
.colid { font-size: 0.8rem; color: var(--faint); margin: 0 0 0.4rem; }
.colid a { color: var(--accent); text-decoration: none; }
.colid a:hover { text-decoration: underline; }
.colnote {
  font: 400 0.98rem/1.5 "Charter", "Bitstream Charter", Georgia, serif;
  color: var(--muted); margin: 0 0 0.9rem;
}
.item { padding: 1.15rem 0; border-bottom: 1px solid var(--hairline); }
.item:last-child { border-bottom: 0; }
.item.lead { padding: 1.5rem 0; }
.item.lead h2 { font-size: 1.2rem; line-height: 1.3; margin-bottom: 0.4rem; }
.item.lead p { font-size: 0.9rem; color: var(--body); }
.tag {
  font-family: ui-monospace, "SF Mono", "Cascadia Mono", Menlo, Consolas, monospace;
  font-size: 0.7rem; color: var(--accent); text-decoration: none;
  margin-left: 0.55rem;
}
.tag:hover { text-decoration: underline; }
.noted .tag { margin-left: 0.5rem; font-size: 0.66rem; }
.item .when {
  font-family: ui-monospace, "SF Mono", "Cascadia Mono", Menlo, Consolas, monospace;
  font-size: 0.72rem; color: var(--faint); letter-spacing: 0.03em;
  margin-bottom: 0.25rem;
}
.item h2 {
  font: 500 0.95rem/1.4 "Charter", "Bitstream Charter", Georgia, serif;
  margin: 0 0 0.3rem;
}
.item h2 a { color: var(--ink); text-decoration: none; }
.item h2 a:hover { color: var(--accent); text-decoration: underline; }
.item p { margin: 0; font-size: 0.92rem; color: var(--muted); }
/* word of mouth */
.thread { padding: 1.05rem 0; border-bottom: 1px solid var(--hairline); }
.thread:last-child { border-bottom: 0; }
.thread .twhen {
  font-family: ui-monospace, "SF Mono", "Cascadia Mono", Menlo, Consolas, monospace;
  font-size: 0.7rem; color: var(--faint); letter-spacing: 0.03em;
  margin-bottom: 0.25rem;
}
.thread h4 {
  font: 500 1.2rem/1.35 "Charter", "Bitstream Charter", Georgia, serif;
  margin: 0 0 0.3rem;
}
.thread h4 a { color: var(--ink); text-decoration: none; }
.thread h4 a:hover { color: var(--accent); text-decoration: underline; }
.thread .tgroup { font-size: 0.85rem; color: var(--muted); margin: 0; }
.thread .tnote {
  font-size: 0.92rem; line-height: 1.45; color: var(--muted); margin: 0 0 0.3rem;
}
.thread .tmeta {
  font-family: ui-monospace, "SF Mono", "Cascadia Mono", Menlo, Consolas, monospace;
  font-size: 0.68rem; color: var(--faint); margin: 0.3rem 0 0;
}
/* directory */
.profile { padding: 0.95rem 0; border-bottom: 1px solid var(--hairline); }
.profile:last-child { border-bottom: 0; }
.profile .ptype {
  font-family: ui-monospace, "SF Mono", "Cascadia Mono", Menlo, Consolas, monospace;
  font-size: 0.72rem; color: var(--accent); margin-bottom: 0.2rem;
}
.profile h4 {
  font: 500 1.02rem/1.35 "Charter", "Bitstream Charter", Georgia, serif;
  margin: 0 0 0.3rem;
}
.profile p { margin: 0; font-size: 0.85rem; color: var(--muted); }
.profile ul {
  list-style: none; margin: 0.55rem 0 0; padding: 0;
  font-size: 0.8rem; color: var(--body);
}
.profile li { padding: 0.3rem 0 0.3rem 0.9rem; position: relative; }
.profile li::before {
  content: ""; position: absolute; left: 0; top: 0.72em;
  width: 0.32em; height: 0.32em; background: var(--faint);
}
.profile .plink {
  display: inline-block; margin-top: 0.55rem;
  font-family: ui-monospace, "SF Mono", "Cascadia Mono", Menlo, Consolas, monospace;
  font-size: 0.72rem; color: var(--accent); text-decoration: none;
}
.profile .plink:hover { text-decoration: underline; }
/* /who/: full directory section, same cards at reading width */
.directory { max-width: 48rem; }
.directory .profile { padding: 1.3rem 0; }
.directory .profile h4 { font-size: 1.3rem; }
.directory .profile p { font-size: 0.95rem; }
.directory .profile ul { font-size: 0.85rem; }
/* /who/: expandable entries and a letter jump (2026-12-28) */
.dirindex {
  margin: 0.9rem 0 1.2rem;
  font-family: ui-monospace, "SF Mono", "Cascadia Mono", Menlo, Consolas, monospace;
  font-size: 0.78rem;
}
.dirindex a { color: var(--accent); text-decoration: none; margin-right: 0.55rem; }
.dirindex a:hover { text-decoration: underline; }
.dletter {
  font-family: ui-monospace, "SF Mono", "Cascadia Mono", Menlo, Consolas, monospace;
  font-size: 0.78rem; color: var(--faint);
  margin: 1.5rem 0 0.2rem; padding-bottom: 0.25rem;
  border-bottom: 1px solid var(--hairline);
}
.profile { scroll-margin-top: 1rem; }
.profile summary { list-style: none; cursor: pointer; }
.profile summary::-webkit-details-marker { display: none; }
.profile summary:focus-visible { outline: 2px solid var(--accent); outline-offset: 3px; }
.profile .pbody { padding-top: 0.3rem; }
.profile .pfold {
  display: inline-block; margin-top: 0.45rem;
  font-family: ui-monospace, "SF Mono", "Cascadia Mono", Menlo, Consolas, monospace;
  font-size: 0.72rem; color: var(--accent);
}
.profile .pless { display: none; }
.profile[open] .pmore { display: none; }
.profile[open] .pless { display: inline; }
.profile.teaser .more { font-size: 0.72rem; }
@media (max-width: 760px) {
  .directory .profile h4 { font-size: 1.12rem; }
}
.more {
  display: inline-block; margin: 0.5rem 0 0;
  font-family: ui-monospace, "SF Mono", "Cascadia Mono", Menlo, Consolas, monospace;
  font-size: 0.72rem; color: var(--accent); text-decoration: none;
}
.more:hover { text-decoration: underline; }
.quiet {
  font-size: 0.82rem; color: var(--faint); padding: 1rem 0;
  font-style: italic;
}
/* events: approved listing, ordered by how soon each one happens */
.event { padding: 1.4rem 0; border-bottom: 1px solid var(--hairline); }
.event:last-child { border-bottom: 0; }
.event .edate {
  font-family: ui-monospace, "SF Mono", "Cascadia Mono", Menlo, Consolas, monospace;
  font-size: 0.72rem; color: var(--faint); letter-spacing: 0.03em;
  margin-bottom: 0.25rem;
}
.event h3 {
  font: 500 1.45rem/1.3 "Charter", "Bitstream Charter", Georgia, serif;
  color: var(--ink); margin: 0 0 0.35rem;
}
.event h3 a { color: var(--ink); text-decoration: none; }
.event h3 a:hover { color: var(--accent); text-decoration: underline; }
.event .emeta {
  font-size: 0.85rem; color: var(--muted); margin: 0 0 0.6rem;
}
.event p { margin: 0; font-size: 0.95rem; color: var(--body); }
.event ul {
  list-style: none; margin: 0.7rem 0 0; padding: 0;
  font-size: 0.85rem; color: var(--body);
}
.event li { padding: 0.3rem 0 0.3rem 0.9rem; position: relative; }
.event li::before {
  content: ""; position: absolute; left: 0; top: 0.72em;
  width: 0.32em; height: 0.32em; background: var(--faint);
}
.event .elink {
  display: inline-block; margin: 0.65rem 1.1rem 0 0;
  font-family: ui-monospace, "SF Mono", "Cascadia Mono", Menlo, Consolas, monospace;
  font-size: 0.72rem; color: var(--accent); text-decoration: none;
}
.event .elink:hover { text-decoration: underline; }
footer {
  margin-top: 2.5rem; padding-top: 1rem; border-top: 1px solid var(--hairline);
  font-size: 0.8rem; color: var(--faint);
}
footer a { color: var(--accent); text-decoration: none; }
footer a:hover { text-decoration: underline; }
/* about */
.noted { margin-top: 2.6rem; }
.noted h3 {
  font-family: ui-monospace, "SF Mono", "Cascadia Mono", Menlo, Consolas, monospace;
  font-size: 0.8rem; font-weight: 500; color: var(--ink);
  margin: 0 0 0.3rem;
}
.noted ul { list-style: none; margin: 0; padding: 0; }
.noted li {
  padding: 0.55rem 0; border-bottom: 1px solid var(--hairline);
  font-size: 0.85rem;
}
.noted li:last-child { border-bottom: 0; }
.noted .nwhen {
  font-family: ui-monospace, "SF Mono", "Cascadia Mono", Menlo, Consolas, monospace;
  font-size: 0.68rem; color: var(--faint); margin-right: 0.7rem;
}
.noted a { color: var(--body); text-decoration: none; }
.noted a:hover { color: var(--accent); text-decoration: underline; }
.page h2 {
  font: 500 1.25rem/1.3 "Charter", "Bitstream Charter", Georgia, serif;
  color: var(--ink); margin: 2rem 0 0.5rem;
}
.page p, .page li { font-size: 0.95rem; }
.page ul { padding-left: 1.2rem; }
.page li { margin-bottom: 0.4rem; }
.page strong { color: var(--ink); }
.sq { display: inline-block; width: 0.5em; height: 0.5em; background: var(--accent); margin-right: 0.5em; }
@media (max-width: 1060px) {
  .grid { grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); }
  .col-dir {
    grid-column: 1 / -1; border-left: 0; padding: 0 0 1.6rem;
    border-top: 1px solid var(--hairline);
  }
}
@media (max-width: 760px) {
  .grid { grid-template-columns: minmax(0, 1fr); }
  .col { padding: 0; border-left: 0; }
  .col-news { border-top: 1px solid var(--hairline); }
  /* brief stays a single tight line of thought on small screens */
  .brief { margin: 0.9rem 0 0; }
  .brief p { font-size: 0.98rem; line-height: 1.45; }
  .brief .bwhen { margin: 0.4rem 0 0; }
}
@media (max-width: 480px) {
  h1 { font-size: 2.6rem; }
  .theme-toggle { margin-left: 0; }
}
@media (prefers-reduced-motion: reduce) {
  html { scroll-behavior: auto; }
  body, .theme-toggle { transition: none; }
}
"""


# Applied in <head> before the stylesheet, so a saved light choice never
# flashes the dark default. Dark requires no attribute: :root already is dark.
THEME_INIT = """(function () {
  try {
    if (localStorage.getItem("72915-theme") === "light") {
      document.documentElement.setAttribute("data-theme", "light");
      var m = document.querySelector('meta[name="theme-color"]');
      if (m) m.setAttribute("content", "#fdfcf9");
    }
  } catch (e) {}
})();"""

# A front-page "Read more" link lands on /who/#<slug>. Open that entry on
# arrival so the click actually reveals the full record (2026-12-28).
DIRECTORY_JS = """(function () {
  function openTarget() {
    var id;
    try { id = decodeURIComponent(location.hash.slice(1)); } catch (e) { return; }
    if (!id) return;
    var el = document.getElementById(id);
    if (el && el.tagName === "DETAILS") {
      el.open = true;
      el.scrollIntoView();
    }
  }
  openTarget();
  window.addEventListener("hashchange", openTarget);
})();"""

# Runs at the end of <body> once the button exists. Label names the theme
# you would switch TO, so the control reads as an action in plain language.
THEME_TOGGLE = """(function () {
  var root = document.documentElement;
  var btn = document.getElementById("theme-toggle");
  var label = btn.querySelector(".theme-label");
  var meta = document.querySelector('meta[name="theme-color"]');
  function sync(theme) {
    var light = theme === "light";
    label.textContent = light ? "Dark mode" : "Light mode";
    btn.setAttribute("aria-label", light ? "Switch to dark theme" : "Switch to light theme");
    if (meta) meta.setAttribute("content", light ? "#fdfcf9" : "#171613");
  }
  sync(root.getAttribute("data-theme") === "light" ? "light" : "dark");
  btn.addEventListener("click", function () {
    var next = root.getAttribute("data-theme") === "light" ? "dark" : "light";
    if (next === "light") root.setAttribute("data-theme", "light");
    else root.removeAttribute("data-theme");
    try { localStorage.setItem("72915-theme", next); } catch (e) {}
    sync(next);
  });
})();"""


def md_inline(text: str) -> str:
    text = html.escape(text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"\*(.+?)\*", r"<em>\1</em>", text)
    text = re.sub(r"\[(.+?)\]\((.+?)\)", r'<a href="\2">\1</a>', text)
    return text


def brief_html() -> str:
    """Front-page synthesis, generated by the publisher into data/brief.json.

    Absent (or empty) on every other page and when generation is switched off,
    so the masthead simply runs straight into the nav. Paragraph text is
    escaped by md_inline; only the validated [label](url) citations become
    links.
    """
    path = HERE / "data" / "brief.json"
    if not path.exists():
        return ""
    brief = json.loads(path.read_text())
    paras = brief.get("paragraphs") or []
    if not paras:
        return ""
    body = "\n".join(f"  <p>{md_inline(str(p))}</p>" for p in paras[:1])
    stamp = html.escape(str(brief.get("generated_at", "")))
    # Freshness only, no attribution: regular regeneration is automatic, and
    # public copy states what something is, never how it was chosen or by whom
    # (initiator 2026-12-19, "no hands in public copy").
    when = (f'\n  <p class="bwhen">Updated {stamp} Eastern</p>'
            if stamp else "")
    return f'<div class="brief">\n{body}{when}\n</div>'


def md_to_html(md: str) -> str:
    out, in_list = [], False
    for raw in md.splitlines():
        line = raw.rstrip()
        if line.startswith("## "):
            if in_list:
                out.append("</ul>")
                in_list = False
            out.append(f"<h2><span class='sq'></span>{md_inline(line[3:])}</h2>")
        elif line.startswith("# "):
            continue  # page title handled by the masthead
        elif line.startswith("- "):
            if not in_list:
                out.append("<ul>")
                in_list = True
            out.append(f"<li>{md_inline(line[2:])}</li>")
        elif not line:
            if in_list:
                out.append("</ul>")
                in_list = False
        else:
            if in_list:
                out.append("</ul>")
                in_list = False
            out.append(f"<p>{md_inline(line)}</p>")
    if in_list:
        out.append("</ul>")
    return "\n".join(out)


def when_label(item: dict) -> str:
    """Local (Eastern) timestamp, no location word — the masthead locates us."""
    ts = item.get("published") or item.get("discovered") or ""
    if not ts:
        return ""
    dt = datetime.strptime(ts, "%Y-%m-%d %H:%M")
    return f"{dt.strftime('%b %-d, %Y')} · {dt.strftime('%H:%M')}"


def tag_links(item: dict, base: str = "") -> str:
    return " ".join(
        f'<a class="tag" href="{base}tags/{html.escape(slug)}.html">#{html.escape(slug)}</a>'
        for slug in item.get("tags", [])
    )


def page(title_aria: str, body: str, updated: str = "", base: str = "",
         wide: bool = False, brief: str = "") -> str:
    current_page = title_aria.split(" — ")[0] if " — " in title_aria else "72915"
    current_about = ' aria-current="page"' if current_page == "About" else ""
    current_events = ' aria-current="page"' if current_page == "Events" else ""
    current_feature = ' aria-current="page"' if current_page == "The Cavanagh file" else ""
    current_who = ' aria-current="page"' if current_page == "Who's who" else ""
    wrap = "wrap wide" if wide else "wrap"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title_aria)}</title>
<meta name="description" content="Talk around town, news up the valley, and the folks who make it home. Serving Carleton Place, Mississippi Mills, Beckwith and Lanark.">
<meta name="theme-color" content="#171613">
<script>{THEME_INIT}</script>
<noscript><style>.theme-toggle {{ display: none; }}</style></noscript>
<style>{CSS}</style>
</head>
<body>
<div class="{wrap}">
  <div class="masthead"><a href="{base}index.html"><h1><span class="hwy-7">7</span><span class="hwy-29">29</span><span class="hwy-15">15</span></h1></a></div>
  <div class="tagline"><span class="sq"></span>Talk around town, news up the valley, and the folks who make it home.</div>
  <div class="sub">Serving Carleton Place, Mississippi Mills, Beckwith and Lanark, on Highways 7, 29 and 15.</div>
  {brief}
  <nav>
    <a href="{base}index.html#word-of-mouth">Word of mouth</a>
    <a href="{base}index.html#in-the-news">In the news</a>
    <a href="{base}who/"{current_who}>Who's who</a>
    <a href="{base}events.html"{current_events}>Events</a>
    <a href="{base}feature.html"{current_feature}>The Cavanagh file</a>
    <a href="{base}about.html"{current_about}>About</a>
    <button type="button" id="theme-toggle" class="theme-toggle" aria-label="Switch to light theme"><span class="swatch" aria-hidden="true"></span><span class="theme-label">Light mode</span></button>
  </nav>
  {updated}
  {body}
  <footer>Made by Metaviews in Carleton Place · <a href="{base}about.html">About</a></footer>
</div>
<script>{DIRECTORY_JS}</script>
<script>{THEME_TOGGLE}</script>
</body>
</html>
"""


LEAD_MIN = 60.0        # lead display tier — on the recency-weighted rank
STANDARD_MIN = 20.0    # standard feed tier; below this -> compact "Also noted"
HOME_PROFILES = 8      # short directory teasers on the front page; /who/ has all
# Ranks arrive from the exporter (score * exp(-age/24h)); they degrade as
# items age, so typography follows newness: a stale high-score item slides
# out of lead instead of squatting there (initiator direction 2026-11-25:
# far more heavily weight what is new — it is news).


def rank_of(item: dict) -> float:
    return item.get("rank", item.get("score", 0.0))  # old feeds: score fallback


def sort_key(item: dict):
    return (-rank_of(item), item.get("published") or item.get("discovered") or "")


def colhead(title: str, intro: str = "") -> str:
    intro_html = f'\n  <p class="colid">{intro}</p>' if intro else ""
    return (f'<h3 class="colhead"><span class="sq"></span>'
            f'{html.escape(title)}</h3>{intro_html}')


def wom_thread(t: dict) -> str:
    place = ", ".join(p for p in (t.get("group"), t.get("organization"),
                                  t.get("town")) if p)
    meta = ", ".join(
        f"{t[k]} {k}" for k in ("comments", "reactions") if t.get(k))
    meta_html = (f'\n  <p class="tmeta">{html.escape(meta)}</p>'
                 if meta else "")
    # The corpus's raw topic label is evidence, not the published line:
    # wom.json carries an editorial headline and an optional grounded note.
    headline = t.get("headline") or t.get("topic", "")
    note = t.get("note") or ""
    note_html = (f'\n  <p class="tnote">{html.escape(note)}</p>'
                 if note else "")
    return f"""<article class="thread">
  <div class="twhen">{html.escape(t.get('date', ''))}</div>
  <h4><a href="{html.escape(t['link'])}" rel="noopener">{html.escape(headline)}</a></h4>{note_html}
  <p class="tgroup">{html.escape(place)}</p>{meta_html}
</article>"""


ABBREVIATIONS = ("St.", "Mr.", "Mrs.", "Ms.", "Dr.", "a.m.", "p.m.",
                 "Inc.", "Ltd.", "Co.", "No.")


def first_sentence(text: str) -> str:
    """First real sentence; don't break on 'St. James' or 'a.m. Hot'."""
    for match in re.finditer(r"[.!?](?=\s|$)", text):
        prefix = text[:match.end()]
        if any(prefix.endswith(abbr) for abbr in ABBREVIATIONS):
            continue
        rest = text[match.end():].lstrip()
        if not rest or rest[0].isupper() or rest[0] in "\"“'":
            return prefix.strip()
    return text.strip()


def profile_summary(p: dict, limit: int = 165) -> str:
    """A short, honest summary of a profile, clipped on a word edge."""
    text = first_sentence((p.get("blurb") or "").strip())
    if len(text) > limit:
        cut = text[:limit].rsplit(" ", 1)[0].rstrip(",;:")
        # don't leave a dangling fragment after a dash or comma ("— eggs…")
        for sep in (" — ", ", "):
            pos = cut.rfind(sep)
            if pos > limit - 45:
                cut = cut[:pos].rstrip(",;:")
                break
        text = cut + "…"
    return text


def profile_slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "entry"


def profile_card(p: dict, mode: str = "full") -> str:
    """A directory entry. 'teaser' is the short front-page form with a link
    to the full entry; 'full' is the expandable /who/ form."""
    name = p["name"]
    slug = profile_slug(name)
    meta = f"{p.get('type', '')}, {p.get('place', '')}"
    summary = profile_summary(p)
    if mode == "teaser":
        return f"""<article class="profile teaser">
  <div class="ptype">{html.escape(meta)}</div>
  <h4>{html.escape(name)}</h4>
  <p>{html.escape(summary)}</p>
  <a class="more" href="who/#{slug}">Read more →</a>
</article>"""

    blurb = (p.get("blurb") or "").strip()
    # the summary is already visible in <summary>; the body shows only the
    # remaining sentences (or the whole blurb when the summary was clipped)
    first = first_sentence(blurb)
    if summary.endswith("…"):
        rest = blurb
    else:
        rest = blurb[len(first):].strip() if blurb.startswith(first) else blurb
    blurb_html = f'\n  <p class="pfull">{html.escape(rest)}</p>' if rest else ""
    facts = ""
    if p.get("facts"):
        lis = "\n".join(f"  <li>{html.escape(f)}</li>" for f in p["facts"])
        facts = f"\n<ul>\n{lis}\n</ul>"
    links = " ".join(
        f'<a class="plink" href="{html.escape(l["url"])}" rel="noopener">{html.escape(l["label"])} ↗</a>'
        for l in p.get("links", []))
    links_html = f"\n  <div>{links}</div>" if links else ""
    return f"""<details class="profile" id="{slug}">
  <summary>
    <div class="ptype">{html.escape(meta)}</div>
    <h4>{html.escape(name)}</h4>
    <p>{html.escape(summary)}</p>
    <span class="pfold"><span class="pmore">Read more +</span><span class="pless">Show less −</span></span>
  </summary>
  <div class="pbody">{blurb_html}{facts}{links_html}</div>
</details>"""


def event_card(e: dict) -> str:
    """One hand-picked event, in the same plain-spoken card language."""
    raw_date = str(e.get("date", ""))
    try:
        date_label = datetime.strptime(raw_date, "%Y-%m-%d").strftime("%b %-d, %Y")
    except ValueError:
        date_label = raw_date
    meta = ", ".join(
        str(e[k]) for k in ("when", "venue", "organizer", "cost") if e.get(k))
    meta_html = f'\n  <p class="emeta">{html.escape(meta)}</p>' if meta else ""
    facts = ""
    if e.get("facts"):
        lis = "\n".join(f"  <li>{html.escape(f)}</li>" for f in e["facts"])
        facts = f"\n<ul>\n{lis}\n</ul>"
    links = "\n  <div>" + " ".join(
        f'<a class="elink" href="{html.escape(l["url"])}" rel="noopener">'
        f'{html.escape(l["label"])} ↗</a>'
        for l in e.get("links", [])) + "</div>"
    links_html = links if e.get("links") else ""
    return f"""<article class="event">
  <div class="edate">{html.escape(date_label)}</div>
  <h3><span class="sq"></span>{html.escape(e['name'])}</h3>{meta_html}
  <p>{html.escape(e.get('blurb', ''))}</p>{facts}{links_html}
</article>"""


def feature_entry(e: dict) -> str:
    """One dated, attributed document in the story we're keeping up.

    Same plain-spoken card language as the events page; the file is a
    maintained record, newest first, with every entry linking back to the
    original. No internal scores, tags or discovery signals are rendered.
    """
    raw_date = str(e.get("date", ""))
    try:
        date_label = datetime.strptime(raw_date, "%Y-%m-%d").strftime("%b %-d, %Y")
    except ValueError:
        date_label = raw_date       # year-only or month labels stay as written
    source = str(e.get("source", ""))
    meta_html = f'\n  <p class="emeta">{html.escape(source)}</p>' if source else ""
    links = " ".join(
        f'<a class="elink" href="{html.escape(l["url"])}" rel="noopener">'
        f'{html.escape(l["label"])} ↗</a>'
        for l in e.get("links", []))
    links_html = f'\n  <div>{links}</div>' if links else ""
    return f"""<article class="event">
  <div class="edate">{html.escape(date_label)}</div>
  <h3><span class="sq"></span><a href="{html.escape(e['url'])}" rel="noopener">{html.escape(e['title'])}</a></h3>{meta_html}
  <p>{html.escape(e.get('note', ''))}</p>{links_html}
</article>"""


def main() -> None:
    DIST.mkdir(parents=True, exist_ok=True)
    feed = json.loads((HERE / "data" / "feed.json").read_text())
    items = feed["items"]

    lead = [i for i in items if rank_of(i) >= LEAD_MIN]
    standard = [i for i in items if STANDARD_MIN <= rank_of(i) < LEAD_MIN]
    noted = [i for i in items if rank_of(i) < STANDARD_MIN]

    def article(it: dict, cls: str = "", base: str = "") -> str:
        klass = f" class=\"{cls}\"" if cls else ""
        return (
            f"""<article{klass}>
  <div class="when">{html.escape(when_label(it))} {tag_links(it, base)}</div>
  <h2><a href="{html.escape(it['url'])}" rel="noopener">{html.escape(it['title'])}</a></h2>
  <p>{html.escape(it['excerpt'])}</p>
</article>"""
        )

    rows = [article(it, "item lead") for it in lead]
    rows += [article(it, "item") for it in standard]
    if noted:
        noted_rows = "\n".join(
            f"""<li>
  <span class="nwhen">{html.escape(when_label(it).split(' · ')[0])}</span>
  <a href="{html.escape(it['url'])}" rel="noopener">{html.escape(it['title'])}</a>
  {tag_links(it)}
</li>"""
            for it in noted
        )
        rows.append(
            f"""<section class="noted">
  <h3>Also noted</h3>
  <ul>
{noted_rows}
  </ul>
</section>"""
        )

    # --- word of mouth (primary column): community discussion watch ---
    wom_path = HERE / "data" / "wom.json"
    wom_body = colhead(
        "Word of mouth",
        "What folks are saying in the local groups — every thread links "
        "back to the original.")
    if wom_path.exists():
        wom = json.loads(wom_path.read_text())
        wom_body += (f'\n<p class="colid">as of {html.escape(wom["generated_at"])}</p>')
        # One sentence worked out of the current threads themselves.
        reading = (wom.get("reading") or "").strip()
        if reading:
            wom_body += f'\n<p class="colnote">{html.escape(reading)}</p>'
        if wom.get("items"):
            wom_body += "\n" + "\n".join(wom_thread(t) for t in wom["items"])
        else:
            wom_body += '\n<p class="quiet">Quiet today. Check back tomorrow.</p>'
    else:
        wom_body += '\n<p class="quiet">Just getting set up.</p>'

    # --- district feed (secondary column): news aggregation ---
    # (rows built above)

    # --- directory (right column): short summaries, link to the full /who/ ---
    dir_path = HERE / "data" / "profiles.json"
    dir_body = colhead(
        "Who's who",
        "The people, businesses and groups that make the district tick.")
    n_dir = 0
    profiles_all = []
    if dir_path.exists():
        profiles_all = json.loads(dir_path.read_text()).get("profiles", [])
        n_dir = len(profiles_all)
        if n_dir:
            dir_body += (f'\n<a class="more" href="who/">'
                         f'See all {n_dir} profiles →</a>')
            dir_body += '\n<p class="colid">Latest additions</p>'
            dir_body += "\n" + "\n".join(
                profile_card(p, "teaser") for p in profiles_all[:HOME_PROFILES])
        else:
            dir_body += '\n<p class="quiet">Still gathering names.</p>'
    else:
        dir_body += '\n<p class="quiet">Still gathering names.</p>'

    grid = (
        '<div class="grid">\n'
        f'<div class="col col-wom" id="word-of-mouth">{wom_body}</div>\n'
        f'<div class="col col-news" id="in-the-news">{colhead("In the news")}\n'
        + "\n".join(rows)
        + '</div>\n'
        f'<div class="col col-dir" id="whos-who">{dir_body}</div>\n'
        '</div>'
    )

    # front page carries no "Updated N items" line (initiator 2026-12-07);
    # freshness shows as the per-item dates and the WOM "as of" stamp
    (DIST / "index.html").write_text(page("72915", grid, wide=True, brief=brief_html()))

    # tag pages: every hashtag links to similar items on the site
    by_tag: dict = {}
    for it in items:
        for slug in it.get("tags", []):
            by_tag.setdefault(slug, []).append(it)
    tags_dir = DIST / "tags"
    tags_dir.mkdir(parents=True, exist_ok=True)
    for slug, tag_items in sorted(by_tag.items()):
        rows = [article(it, "item", base="../") for it in sorted(tag_items, key=sort_key, reverse=True)]
        updated = f'<div class="updated">{len(tag_items)} item{"s" if len(tag_items) != 1 else ""}</div>'
        (tags_dir / f"{slug}.html").write_text(page(f"#{slug} — 72915", "\n".join(rows), updated, base="../"))

    about_md = (HERE / "about.md").read_text()
    (DIST / "about.html").write_text(
        page("About — 72915", f'<div class="page">{md_to_html(about_md)}</div>')
    )

    # events page: approved entries only, soonest first, home columns untouched
    ev_path = HERE / "data" / "events.json"
    ev_body = colhead(
        "What's coming up",
        "A short list of things worth showing up for, "
        "checked against their own listings.")
    n_events = 0
    if ev_path.exists():
        events = sorted(json.loads(ev_path.read_text()).get("events", []),
                        key=lambda e: str(e.get("date", "")))
        n_events = len(events)
        if n_events:
            ev_body += "\n" + "\n".join(event_card(e) for e in events)
        else:
            ev_body += '\n<p class="quiet">Nothing on the list right now. Check back soon.</p>'
    else:
        ev_body += '\n<p class="quiet">Nothing on the list right now. Check back soon.</p>'
    (DIST / "events.html").write_text(
        page("Events — 72915", f'<div class="events">{ev_body}</div>')
    )

    # /who/: the full directory in its own subdirectory (initiator 2026-12-19),
    # linked from the nav on every page and from the home directory column
    who_dir = DIST / "who"
    who_dir.mkdir(parents=True, exist_ok=True)
    who_body = colhead(
        "Who's who",
        "The people, businesses and groups that make the district tick — "
        "the full directory.")
    if n_dir:
        who_body += (f'\n<p class="colid">{n_dir} profiles, A to Z</p>')
        ordered = sorted(profiles_all, key=lambda p: p["name"].lower())
        letters = []
        for p in ordered:
            letter = p["name"][0].upper()
            if letter not in letters:
                letters.append(letter)
        who_body += ('\n<nav class="dirindex" aria-label="Jump to a letter">'
                     + " ".join(f'<a href="#letter-{L}">{L}</a>' for L in letters)
                     + '</nav>')
        current = None
        for p in ordered:
            letter = p["name"][0].upper()
            if letter != current:
                who_body += (f'\n<div class="dletter" id="letter-{letter}">'
                             f'{letter}</div>')
                current = letter
            who_body += "\n" + profile_card(p)
    else:
        who_body += '\n<p class="quiet">Still gathering names.</p>'
    (who_dir / "index.html").write_text(
        page("Who's who — 72915",
             f'<div class="directory">{who_body}</div>',
             base="../", wide=True)
    )

    # the story we're following: a maintained, attributed record, newest
    # first. Always emitted, with a quiet empty state when the file is absent
    # or empty — a nav link must never point at a 404.
    f_path = HERE / "data" / "feature.json"
    f_body = colhead("The Cavanagh file", "One story we're following closely "
                     "and keeping up as it develops.")
    n_feature = 0
    if f_path.exists():
        feature = json.loads(f_path.read_text())
        f_body = colhead("The Cavanagh file", feature.get("intro", ""))
        if feature.get("updated"):
            f_body += f'\n<p class="colid">kept up {html.escape(str(feature["updated"]))}</p>'
        entries = sorted(feature.get("entries", []),
                         key=lambda e: str(e.get("date", "")), reverse=True)
        n_feature = len(entries)
        if n_feature:
            f_body += "\n" + "\n".join(feature_entry(e) for e in entries)
        else:
            f_body += '\n<p class="quiet">Nothing on the file yet. Check back soon.</p>'
    else:
        f_body += '\n<p class="quiet">Nothing on the file yet. Check back soon.</p>'
    (DIST / "feature.html").write_text(
        page("The Cavanagh file — 72915", f'<div class="events">{f_body}</div>')
    )

    n_wom = len(json.loads(wom_path.read_text())["items"]) if wom_path.exists() else 0
    print(f"dist/: index.html ({len(items)} items, {n_wom} threads, "
          f"{n_dir} profiles), about.html, events.html ({n_events} events), "
          f"feature.html ({n_feature} entries), who/index.html ({n_dir} profiles)")


if __name__ == "__main__":
    main()
