from __future__ import annotations

import html
import json
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
DIST = ROOT / "dist"
SITE_META_PATH = DATA / "site.json"

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from kit.python.analytics_loader import (  # noqa: E402
    ANALYTICS_MAX_AGE,
    render_analytics_loader as kit_render_analytics_loader,
)
from kit.python.analytics_registry import AnalyticsRegistry, load_analytics  # noqa: E402
from kit.python.asset_urls import versioned_href  # noqa: E402
from kit.python.shell import (  # noqa: E402
    NavItem,
    fleet_cross_link_items,
    render_back_to_top,
    render_footer as kit_render_footer,
    render_header as kit_render_header,
)

SECTION_FILTERS = (
    "Policy",
    "Public Services",
    "Education",
    "Workforce",
    "Research",
    "Infrastructure",
    "Business",
)

TRACKER_TITLE = "AI initiatives by Sarawak government agencies"
TRACKER_DECK = "Each initiative links to the ai.sarawak.news story it comes from."

SITE_URL = "https://ai.sarawak.news/"
SOCIAL_CARD_PATH = ROOT / "site" / "social-card.png"
LOGO_MARK_PATH = ROOT / "site" / "icons" / "nav-mark-transparent.svg"
LOGOS_DIR = ROOT / "site" / "logos"
FLEET_SITE_ID = "ai"
PUBLIC_ITEM_FIELDS = (
    "id",
    "title",
    "url",
    "source",
    "date",
    "section",
    "tags",
    "note",
    "why_it_matters",
)
# Site title, tagline, description, and About lead live only in data/site.json.
SITE_COPY_FIELDS = ("title", "tagline", "description", "about_lead")
SITE_INTRODUCTION = "Each card links to its source."
# Footer summary note: two sentences joined by kit FOOTER_NOTE_BREAK.
FOOTER_BRAND_NOTE_PARTS = (
    "AI news updates are sourced from public reports, news outlets, and official "
    "announcements.",
    "Each item links to its source and includes a concise editorial summary.",
)
FOOTER_CREDIT_HTML = (
    'Built by <a class="site-footer-link site-footer-credit-link" '
    'href="https://hafiy.my" target="_blank" rel="noopener noreferrer">hafiy.my</a>, '
    "an independent publication. Not affiliated with the Sarawak Government."
)
# Restrained BETA beside Hub footer Events/Bantuan only (kit fleet markup unchanged).
SITE_BETA_BADGE = '<span class="site-beta" aria-label="Beta">BETA</span>'
FOOTER_HUB_BETA_HREFS = (
    "https://events.sarawak.news/",
    "https://bantuan.sarawak.news/",
)
BRIEF_NET_SVG = (ROOT / "site" / "brief-net.svg").read_text(encoding="utf-8").strip()


def analytics_registry() -> AnalyticsRegistry:
    return load_analytics()


# Resolved once at import for tests that still read module-level names.
_ANALYTICS = analytics_registry()
GA_MEASUREMENT_ID = _ANALYTICS.primary_ga4_id()
CLOUDFLARE_WEB_ANALYTICS_TOKEN = _ANALYTICS.primary_cf_token()
GA_PRODUCTION_HOSTS = _ANALYTICS.hostnames
GA_INTERNAL_COOKIE = _ANALYTICS.internal_cookie
GA_INTERNAL_MAX_AGE_SECONDS = ANALYTICS_MAX_AGE


def render_analytics_loader(registry: AnalyticsRegistry | None = None) -> str:
    """Emit the shared kit analytics loader from ``data/analytics.json``."""
    return kit_render_analytics_loader(
        registry if registry is not None else analytics_registry()
    )


def social_card_url() -> str:
    """Absolute social-card URL with a content-hash query string."""
    return versioned_href(f"{SITE_URL}social-card.png", SOCIAL_CARD_PATH)


def organization_logo_url() -> str:
    """Absolute brand-mark URL with a content-hash query string."""
    return versioned_href(f"{SITE_URL}icons/nav-mark-transparent.svg", LOGO_MARK_PATH)


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_site(path: Path = SITE_META_PATH) -> dict[str, str]:
    """Load title/tagline/description/about_lead from data/site.json."""
    if not path.is_file():
        raise SystemExit(f"missing site copy file: {path.relative_to(ROOT)}")
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise SystemExit("data/site.json must be an object")
    site: dict[str, str] = {}
    for field in SITE_COPY_FIELDS:
        value = payload.get(field)
        if not isinstance(value, str) or not value.strip():
            raise SystemExit(f"data/site.json is missing {field}")
        site[field] = value.strip()
    return site


def seo_document_title(site: dict[str, str]) -> str:
    return f"Sarawak AI News | {site['title']}"


def about_document_title(site: dict[str, str]) -> str:
    return f"About {site['title']} | Sarawak AI News"


def about_meta_description(site: dict[str, str]) -> str:
    return (
        f"What {site['title']} covers and how each Sarawak AI story is checked "
        "against its original source."
    )


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def parse_datetime(value: str) -> datetime:
    return datetime.fromisoformat(value)


def format_story_date(value: str) -> str:
    date = datetime.strptime(value, "%Y-%m-%d")
    return f"{date.day} {date.strftime('%b %Y')}"


def format_tracker_date(value: str) -> str:
    """Full-month date for Tracker cards (matches v2 mockup)."""
    date = datetime.strptime(value, "%Y-%m-%d")
    return f"{date.day} {date.strftime('%B %Y')}"


def last_updated(items: list[dict]) -> tuple[str, str, str]:
    dates = [item["date"] for item in items if item.get("date")]
    if not dates:
        raise ValueError("Cannot derive last_updated without dated reviewed items")
    value = max(dates)
    updated = parse_datetime(value)
    time = updated.strftime("%I:%M %p").lstrip("0")
    current = f"{updated.strftime('%A, %B')} {updated.day}, {updated.year}, {time}".upper()
    compact = f"{updated.strftime('%A').upper()}, {updated.day} {updated.strftime('%b %Y').upper()}"
    return value, current, compact


def reviewed_items() -> list[dict]:
    items = load_json(DATA / "items.json")
    return [
        {
            "id": item["id"],
            "title": item["title"],
            "url": item["url"],
            "source": item["source"],
            "date": item["date"],
            "section": item["section"],
            "tags": item["tags"],
            "note": item["summary"],
            "why_it_matters": item["why_it_matters"],
        }
        for item in sorted(items, key=lambda row: row["date"], reverse=True)
        if item.get("date") and item.get("why_it_matters")
    ]


def public_feed_items(items: list[dict]) -> list[dict]:
    """Subset of reviewed items for dist/items.json (no internal review fields)."""
    return [{field: item[field] for field in PUBLIC_ITEM_FIELDS} for item in items]


def load_feed_items() -> list[dict]:
    # Public feed uses reviewed editorial items only. Raw ingestion candidates
    # stay internal until date, relevance, and source quality are checked.
    return reviewed_items()


def slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


def render_compact_signal(item: dict, index: int) -> str:
    return f"""
    <article class="story-card" id="{slug(item['id'])}" data-section="{slug(item['section'])}" tabindex="0" aria-label="Open story: {esc(item['title'])}">
      <div class="story-rank" aria-label="Chronological item {index}">{index}</div>
      <div class="story-body">
        <p class="story-meta-row">
          <time datetime="{esc(item['date'])}">{esc(format_story_date(item['date']))}</time>
          <span class="story-source"><span class="story-source-label">{esc(item['source'])}</span></span>
          <span class="story-section">{esc(item['section'])}</span>
        </p>
        <h2><a href="{esc(item['url'])}" target="_blank" rel="noopener noreferrer">{esc(item['title'])}</a></h2>
        <p class="story-summary">{esc(item['note'])}</p>
      </div>
    </article>
    """


def render_category_filter(items: list[dict]) -> str:
    counts = {section: sum(item["section"] == section for item in items) for section in SECTION_FILTERS}
    buttons = [
        f'<button type="button" class="category-filter-button is-active" data-section-filter="all" '
        f'data-filter-label="All stories" aria-pressed="true">All '
        f'<span class="category-filter-count" aria-hidden="true">{len(items)}</span></button>'
    ]
    buttons.extend(
        f'<button type="button" class="category-filter-button" data-section-filter="{slug(section)}" '
        f'data-filter-label="{esc(section)}" aria-pressed="false">{esc(section)} '
        f'<span class="category-filter-count" aria-hidden="true">{counts[section]}</span></button>'
        for section in SECTION_FILTERS
        if counts[section]
    )
    return f"""
    <section class="category-filter" aria-labelledby="category-filter-title" data-category-filter hidden>
      <p class="category-filter-title" id="category-filter-title">Browse by category</p>
      <div class="category-filter-scroll" data-category-scroll>
        <div class="category-filter-options">
          {' '.join(buttons)}
        </div>
        <span class="category-filter-hint category-filter-hint-start" aria-hidden="true"><span class="category-filter-chevron"></span></span>
        <span class="category-filter-hint category-filter-hint-end" aria-hidden="true"><span class="category-filter-chevron"></span></span>
      </div>
      <p class="visually-hidden" data-filter-status aria-live="polite">Showing all {len(items)} stories</p>
    </section>
    """


def primary_nav_items() -> tuple[NavItem, ...]:
    return (
        NavItem("home", "/", "Home"),
        NavItem("tracker", "tracker.html", "Tracker"),
        NavItem("about", "about.html", "About"),
    )


def absolute_nav_items() -> tuple[NavItem, ...]:
    """Root-absolute nav hrefs for pages that may be served under nested paths."""
    return (
        NavItem("home", "/", "Home"),
        NavItem("tracker", "/tracker.html", "Tracker"),
        NavItem("about", "/about.html", "About"),
    )


def render_site_header(
    active_page: str,
    site: dict[str, str] | None = None,
    *,
    absolute_assets: bool = False,
) -> str:
    site = load_site() if site is None else site
    if absolute_assets:
        return kit_render_header(
            brand_title=site["title"],
            brand_href="/",
            active=active_page,
            nav_items=absolute_nav_items(),
            mark_dir="/icons",
        )
    return kit_render_header(
        brand_title=site["title"],
        brand_href="/",
        active=active_page,
        nav_items=primary_nav_items(),
    )


def inject_footer_hub_beta(footer_html: str) -> str:
    """Append site-local BETA badges after Events and Bantuan Hub fleet links."""
    fleet_marker = 'class="site-footer-grid-fleet"'
    if fleet_marker not in footer_html:
        return footer_html
    before, rest = footer_html.split(fleet_marker, 1)
    # Fleet cell ends at the next sibling stack or footer bottom; keep scope tight.
    fleet_end = rest.find('class="site-footer-grid-stack-right"')
    if fleet_end < 0:
        fleet_end = rest.find('class="site-footer-bottom"')
    if fleet_end < 0:
        return footer_html
    fleet_chunk, after = rest[:fleet_end], rest[fleet_end:]
    for href in FOOTER_HUB_BETA_HREFS:
        needle = f'<a class="site-footer-link" href="{href}">'
        idx = fleet_chunk.find(needle)
        if idx < 0:
            continue
        close = fleet_chunk.find("</a>", idx)
        if close < 0:
            continue
        insert_at = close + len("</a>")
        if fleet_chunk.startswith(SITE_BETA_BADGE, insert_at):
            continue
        fleet_chunk = (
            fleet_chunk[:insert_at] + SITE_BETA_BADGE + fleet_chunk[insert_at:]
        )
    return before + fleet_marker + fleet_chunk + after


def render_site_footer(
    active_page: str,
    site: dict[str, str] | None = None,
    *,
    absolute_assets: bool = False,
) -> str:
    site = load_site() if site is None else site
    return inject_footer_hub_beta(
        kit_render_footer(
            brand_title=site["title"],
            brand_note_parts=FOOTER_BRAND_NOTE_PARTS,
            active=active_page,
            explore_items=absolute_nav_items() if absolute_assets else primary_nav_items(),
            credit_html=FOOTER_CREDIT_HTML,
            fleet_site="ai",
            layout="column_stacks",
            fleet_section_label="Hub",
        )
    )


def load_initiatives() -> list[dict]:
    path = DATA / "initiatives.json"
    if not path.is_file():
        raise SystemExit(f"missing initiatives file: {path.relative_to(ROOT)}")
    payload = load_json(path)
    if not isinstance(payload, list):
        raise SystemExit("data/initiatives.json must be a JSON array")
    return payload


def enrich_initiatives(initiatives: list[dict], items: list[dict]) -> list[dict]:
    """Join Tracker rows to reviewed stories for date, title, and source URL."""
    by_id = {item["id"]: item for item in items}
    enriched: list[dict] = []
    for row in initiatives:
        story_id = row.get("story_id")
        story = by_id.get(story_id) if isinstance(story_id, str) else None
        if story is None:
            raise SystemExit(
                f"initiative {row.get('initiative')!r} story_id {story_id!r} "
                "is missing from reviewed items"
            )
        agency = str(row["agency"])
        agency_short = str(row.get("agency_short") or agency)
        enriched.append(
            {
                "agency": agency,
                "agency_short": agency_short,
                "agency_slug": slug(agency_short),
                "initiative": str(row["initiative"]),
                "what": str(row["what"]),
                "status": str(row["status"]),
                "evidence": str(row["evidence"]),
                "story_id": story_id,
                "date": story["date"],
                "story_title": story["title"],
                "source": story["source"],
                "original_url": story["url"],
                "site_link": f"/#{story_id}",
                "logo": row.get("logo"),
            }
        )
    return enriched


def tracker_document_title(site: dict[str, str]) -> str:
    return f"Tracker | {site['title']}"


def tracker_meta_description() -> str:
    return (
        "Track Sarawak government AI initiatives with status, latest story dates, "
        "and source links from ai.sarawak.news."
    )


def tracker_beta_document_title(site: dict[str, str]) -> str:
    return f"Tracker beta | {site['title']}"


def tracker_agencies(initiatives: list[dict]) -> list[tuple[str, str]]:
    agencies: list[tuple[str, str]] = []
    seen: set[str] = set()
    for row in initiatives:
        slug_key = row["agency_slug"]
        if slug_key in seen:
            continue
        seen.add(slug_key)
        agencies.append((slug_key, row["agency_short"]))
    return agencies


def render_tracker_agency_logo(row: dict, *, absolute_assets: bool = False) -> str:
    logo = row.get("logo")
    prefix = "/logos/" if absolute_assets else "logos/"
    if isinstance(logo, str) and logo.strip():
        return (
            f'<span class="tv2-agency-logo">'
            f'<img src="{prefix}{esc(logo)}" alt="" width="56" height="20" decoding="async" />'
            f"</span>"
        )
    return '<span class="tv2-agency-logo is-missing">Logo<br />pending</span>'


def render_tracker_card(row: dict) -> str:
    logo = row.get("logo")
    if isinstance(logo, str) and logo.strip():
        logo_html = (
            f'<span class="tv2-agency-logo">'
            f'<img src="logos/{esc(logo)}" alt="" width="56" height="20" decoding="async" />'
            f"</span>"
        )
    else:
        logo_html = (
            '<span class="tv2-agency-logo is-missing">Logo<br />pending</span>'
        )
    date_label = format_tracker_date(row["date"])
    search_text = esc(f"{row['initiative']} {row['agency']} {row['agency_short']}".lower())
    return f"""<article class="tv2-card" data-agency="{esc(row['agency_slug'])}" data-text="{search_text}">
<button class="tv2-btn" type="button" aria-expanded="false">
<div class="tv2-top"><span class="tv2-agency" title="{esc(row['agency'])}">{logo_html}<span class="tv2-agency-name">{esc(row['agency_short'])}</span></span><span class="tv2-chev" aria-hidden="true"></span></div>
<h2>{esc(row['initiative'])}</h2>
<span class="tv2-status">{esc(row['status'])}</span>
<div class="tv2-facts"><div><span>Agency</span><b>{esc(row['agency'])}</b></div><div><span>Latest story</span><b>{esc(date_label)}</b></div></div>
<div class="tv2-box"><div class="tv2-box-head"><span>Latest update</span><span>{esc(date_label)}</span></div><p>{esc(row['evidence'])}</p></div>
</button>
<div class="tv2-more">
<p>{esc(row['what'])}</p>
<div class="tv2-src"><h3>Sources</h3>
<a href="{esc(row['original_url'])}" target="_blank" rel="noopener noreferrer"><i>1</i>{esc(row['source'])}, {esc(row['story_title'])}<em>↗</em></a>
</div>
</div>
</article>"""


def render_tracker_body(
    initiatives: list[dict],
    site: dict[str, str] | None = None,
) -> str:
    site = load_site() if site is None else site
    rows = sorted(initiatives, key=lambda row: row["initiative"].casefold())
    agencies: list[tuple[str, str]] = []
    seen: set[str] = set()
    for row in initiatives:
        slug_key = row["agency_slug"]
        if slug_key in seen:
            continue
        seen.add(slug_key)
        agencies.append((slug_key, row["agency_short"]))
    updated_iso, _, updated_compact = last_updated(
        [{"date": row["date"]} for row in initiatives]
    )
    filters = ['<button class="tv2-filter is-active" type="button" data-agency="all">All</button>']
    for agency_slug, agency_short in agencies:
        filters.append(
            f'<button class="tv2-filter" type="button" data-agency="{esc(agency_slug)}">'
            f"{esc(agency_short)}</button>"
        )
    cards = "\n".join(render_tracker_card(row) for row in rows)
    return f"""<body>
  <a class="skip-link" href="#content">Skip to content</a>

{render_site_header("tracker", site)}

  <main id="content" class="tracker-page">
    <header class="brief">
      <h1 id="brief-title">{esc(TRACKER_TITLE)}</h1>
      <p class="brief-deck">{esc(TRACKER_DECK)}</p>
      <p class="updated"><span class="updated-label">Last updated</span><time datetime="{esc(updated_iso)}">{esc(updated_compact)}</time></p>
    </header>

    <section class="tv2-controls" aria-label="Filter initiatives">
      <div class="tv2-filter-area">
        <div class="tv2-filters">{"".join(filters)}</div>
        <button class="tv2-more-btn" type="button" aria-label="Show more agencies">›</button>
      </div>
      <label class="tv2-search">
        <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7"/><line x1="16.5" y1="16.5" x2="21" y2="21"/></svg>
        <input type="search" aria-label="Search initiatives" />
      </label>
    </section>

    <section class="tv2-grid" aria-label="Initiatives">
      {cards}
    </section>
  </main>

{render_back_to_top()}

{render_site_footer("tracker", site)}
  <script>
    (() => {{
      let agency = "all";
      let query = "";
      const cards = [...document.querySelectorAll(".tv2-card")];
      const run = () => cards.forEach((card) => {{
        card.hidden = !(
          (agency === "all" || card.dataset.agency === agency) &&
          card.dataset.text.includes(query)
        );
      }});
      document.querySelectorAll(".tv2-filter").forEach((button) => {{
        button.addEventListener("click", () => {{
          agency = button.dataset.agency;
          document.querySelectorAll(".tv2-filter").forEach((other) => {{
            other.classList.toggle("is-active", other === button);
          }});
          run();
        }});
      }});
      const search = document.querySelector(".tv2-search input");
      if (search) {{
        search.addEventListener("input", (event) => {{
          query = event.target.value.toLowerCase();
          run();
        }});
      }}
      const more = document.querySelector(".tv2-more-btn");
      if (more) {{
        more.addEventListener("click", () => {{
          more.previousElementSibling.scrollBy({{ left: 200, behavior: "smooth" }});
        }});
      }}
      cards.forEach((card) => {{
        const button = card.querySelector(".tv2-btn");
        button.addEventListener("click", () => {{
          const open = card.classList.toggle("is-open");
          button.setAttribute("aria-expanded", open ? "true" : "false");
        }});
      }});
    }})();
  </script>
</body>"""


TRACKER_UPDATE_PREFIX = re.compile(
    r"^(?P<day>\d{1,2})\s+(?P<month>[A-Za-z]{3,9})\.?(?:\s+(?P<year>\d{4}))?"
    r"(?:\s+(?P<noun>story|report|article|update))?"
    r"(?:(?P<sep>\s*:\s*|\s+[—–-]\s*)|(?P<space>\s+))",
    re.IGNORECASE,
)
TRACKER_UPDATE_LABEL = re.compile(r"^[A-Za-z][\w'-]*\s*:")
TRACKER_FORMAT_LABEL = re.compile(
    r"^(?:interview|report|story|article|update)\s*:\s*",
    re.IGNORECASE,
)
TRACKER_REPORT_OF_REMARKS = re.compile(
    r"^report of \d{1,2}\s+[A-Za-z]{3,9}\.?(?:\s+\d{4})?\s+remarks\s*:\s*",
    re.IGNORECASE,
)
TRACKER_STORY_LEAD = re.compile(
    r"^story (?:describes|reports)\s+",
    re.IGNORECASE,
)


def _tracker_month_names(date: datetime) -> set[str]:
    full_month = date.strftime("%B").casefold()
    months = {full_month, full_month[:3]}
    if full_month == "september":
        months.add("sept")
    return months


def _drop_leading_header_date(evidence: str, story_date: str) -> str:
    """Drop a leading repeat of the story date shown in the Latest update header."""
    match = TRACKER_UPDATE_PREFIX.match(evidence)
    if not match:
        return evidence
    date = datetime.strptime(story_date, "%Y-%m-%d")
    month = match["month"].casefold()
    if int(match["day"]) != date.day or month not in _tracker_month_names(date):
        return evidence
    if match["year"] and int(match["year"]) != date.year:
        return evidence
    rest = evidence[match.end():].strip()
    if not rest:
        return evidence
    if match["space"]:
        # Without a separator, a matching date is a repeat when the next token
        # is a known source noun ("21 Oct story reports …") or a labelled
        # prefix such as "7 Nov interview: …". A date used as the sentence
        # subject ("21 Oct is the launch date.") stays as written.
        if match["noun"]:
            rest = f"{match['noun']} {rest}"
        elif not TRACKER_UPDATE_LABEL.match(rest):
            return evidence
    return rest[0].upper() + rest[1:]


def _strip_format_label(text: str) -> str:
    stripped = TRACKER_REPORT_OF_REMARKS.sub("", text, count=1)
    stripped = TRACKER_FORMAT_LABEL.sub("", stripped, count=1)
    stripped = TRACKER_STORY_LEAD.sub("", stripped, count=1)
    stripped = stripped.strip()
    if not stripped:
        return text
    return stripped[0].upper() + stripped[1:]


def _drop_repeated_header_date(text: str, story_date: str) -> str:
    """Drop a later repeat of the header date when the line still reads without it."""
    date = datetime.strptime(story_date, "%Y-%m-%d")
    months = "|".join(sorted(_tracker_month_names(date), key=len, reverse=True))
    stamp = rf"{date.day}\s+(?:{months})\.?(?:\s+{date.year})?(?!\s+\d{{4}})"
    # Keep a header date when it is the sentence subject ("21 Oct is the
    # launch date."). Drop it when it is a repeated stamp.
    pattern = re.compile(
        rf"(?:(?<=\w)\s+|\A|(?<=\.\s)){stamp}(?!\s+(?:is|was|are|were)\b)\s*:?\s*",
        re.IGNORECASE,
    )
    cleaned = pattern.sub(lambda m: " " if m.group(0)[:1].isspace() else "", text)
    cleaned = re.sub(r"\s{2,}", " ", cleaned)
    cleaned = re.sub(r"\s+([,.;:])", r"\1", cleaned)
    cleaned = cleaned.strip()
    if not cleaned or re.fullmatch(r"[A-Za-z][\w'-]*:?", cleaned):
        return text
    parts = re.split(r"(?<=\.)\s+", cleaned)
    parts = [part[0].upper() + part[1:] if part else part for part in parts]
    return " ".join(parts)


def _plain_clauses(text: str) -> str:
    """Turn note-style semicolons and 'date:' stamps into short sentences."""
    rewritten = re.sub(
        r"(^|(?<=\.\s))(\d{1,2}\s+[A-Za-z]{3,9}\.?):\s*",
        r"\1On \2, ",
        text,
    )
    rewritten = re.sub(
        r"(^|(?<=\.\s))(\d{1,2}\s+[A-Za-z]{3,9})(?!\s+\d{4})\s+(?!(?:is|was|are|were)\b)",
        r"\1On \2, ",
        rewritten,
    )
    if text.endswith(":") and ";" not in text:
        return text
    if ";" not in rewritten and rewritten == text:
        return text
    parts = [part.strip() for part in rewritten.split(";") if part.strip()]
    sentences = []
    for part in parts:
        if not part.endswith((".", "?", "!")):
            part += "."
        sentences.append(part[0].upper() + part[1:])
    plain = " ".join(sentences)
    # Keep stored facts; only add the small words a glanceable sentence needs.
    plain = plain.replace(
        "On 7 Nov, January start after the budget, Petros developer, area more than 2,000 hectares.",
        "On 7 Nov, a January start after the budget, Petros as developer, and an area of more than 2,000 hectares.",
    )
    plain = plain.replace(
        "On 9 Nov, joint development agreement.",
        "On 9 Nov, a joint development agreement.",
    )
    plain = plain.replace(
        "On 24 Dec, official message places",
        "On 24 Dec, an official message places",
    )
    return plain


AI_GRID_BETA_UPDATE = (
    "January is the planned start for the Tanjung Embang AI grid campus, "
    "once the state budget is passed, with Petros as developer. "
    "The AI grid itself is five to seven years away. "
    "No live statewide rollout date has been announced."
)


def tracker_beta_update(evidence: str, story_date: str, initiative: str = "") -> str:
    """Plain beta update: no header-date repeat and no interview/report label."""
    if initiative == "Sarawak AI Grid":
        return AI_GRID_BETA_UPDATE
    text = _drop_leading_header_date(evidence, story_date)
    text = _strip_format_label(text)
    text = _drop_repeated_header_date(text, story_date)
    return _plain_clauses(text)


def render_tracker_org_initiative(row: dict) -> str:
    date_label = format_tracker_date(row["date"])
    update = tracker_beta_update(row["evidence"], row["date"], row["initiative"])
    search_text = esc(f"{row['initiative']} {row['agency']} {row['agency_short']}".lower())
    return f"""<div class="tv2-initiative" data-text="{search_text}">
<button class="tv2-btn" type="button" aria-expanded="false">
<div class="tv2-initiative-top"><h2>{esc(row['initiative'])}</h2><span class="tv2-chev" aria-hidden="true"></span></div>
<span class="tv2-status">{esc(row['status'])}</span>
<div class="tv2-box"><div class="tv2-box-head"><span>Latest update</span><span>{esc(date_label)}</span></div><p>{esc(update)}</p></div>
</button>
<div class="tv2-more">
<p>{esc(row['what'])}</p>
<div class="tv2-src"><h3>Sources</h3>
<a href="{esc(row['original_url'])}" target="_blank" rel="noopener noreferrer"><i>1</i>{esc(row['source'])}, {esc(row['story_title'])}<em>↗</em></a>
</div>
</div>
</div>"""


def render_tracker_org_card(rows: list[dict]) -> str:
    head = rows[0]
    logo_html = render_tracker_agency_logo(head, absolute_assets=True)
    initiatives = "\n".join(
        render_tracker_org_initiative(row)
        for row in sorted(rows, key=lambda row: row["initiative"].casefold())
    )
    return f"""<article class="tv2-org" data-agency="{esc(head['agency_slug'])}">
<div class="tv2-org-head"><span class="tv2-agency" title="{esc(head['agency'])}">{logo_html}<span class="tv2-agency-name">{esc(head['agency_short'])}</span></span></div>
{initiatives}
</article>"""


def render_tracker_beta_body(
    initiatives: list[dict],
    site: dict[str, str] | None = None,
) -> str:
    site = load_site() if site is None else site
    grouped: dict[str, list[dict]] = {}
    for row in initiatives:
        grouped.setdefault(row["agency_slug"], []).append(row)
    agencies = tracker_agencies(initiatives)
    updated_iso, _, updated_compact = last_updated(
        [{"date": row["date"]} for row in initiatives]
    )
    filters = ['<button class="tv2-filter is-active" type="button" data-agency="all">All</button>']
    for agency_slug, agency_short in agencies:
        filters.append(
            f'<button class="tv2-filter" type="button" data-agency="{esc(agency_slug)}">'
            f"{esc(agency_short)}</button>"
        )
    cards = "\n".join(
        render_tracker_org_card(grouped[agency_slug]) for agency_slug, _ in agencies
    )
    return f"""<body>
  <a class="skip-link" href="#content">Skip to content</a>

{render_site_header("tracker", site, absolute_assets=True)}

  <main id="content" class="tracker-page tracker-page-beta">
    <header class="brief">
      <h1 id="brief-title">{esc(TRACKER_TITLE)}</h1>
      <p class="brief-deck">{esc(TRACKER_DECK)}</p>
      <p class="updated"><span class="updated-label">Last updated</span><time datetime="{esc(updated_iso)}">{esc(updated_compact)}</time></p>
    </header>

    <section class="tv2-controls" aria-label="Filter initiatives">
      <div class="tv2-filter-area">
        <div class="tv2-filters">{"".join(filters)}</div>
        <button class="tv2-more-btn" type="button" aria-label="Show more agencies">›</button>
      </div>
      <label class="tv2-search">
        <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7"/><line x1="16.5" y1="16.5" x2="21" y2="21"/></svg>
        <input type="search" aria-label="Search initiatives" />
      </label>
    </section>

    <section class="tv2-grid tv2-org-grid" aria-label="Initiatives by organisation">
      {cards}
    </section>
  </main>

{render_back_to_top()}

{render_site_footer("tracker", site, absolute_assets=True)}
  <script>
    (() => {{
      let agency = "all";
      let query = "";
      const cards = [...document.querySelectorAll(".tv2-org")];
      const run = () => cards.forEach((card) => {{
        const agencyMatch = agency === "all" || card.dataset.agency === agency;
        let visible = 0;
        card.querySelectorAll(".tv2-initiative").forEach((row) => {{
          const show = agencyMatch && row.dataset.text.includes(query);
          row.hidden = !show;
          if (show) visible += 1;
        }});
        card.hidden = visible === 0;
      }});
      document.querySelectorAll(".tv2-filter").forEach((button) => {{
        button.addEventListener("click", () => {{
          agency = button.dataset.agency;
          document.querySelectorAll(".tv2-filter").forEach((other) => {{
            other.classList.toggle("is-active", other === button);
          }});
          run();
        }});
      }});
      const search = document.querySelector(".tv2-search input");
      if (search) {{
        search.addEventListener("input", (event) => {{
          query = event.target.value.toLowerCase();
          run();
        }});
      }}
      const more = document.querySelector(".tv2-more-btn");
      if (more) {{
        more.addEventListener("click", () => {{
          more.previousElementSibling.scrollBy({{ left: 200, behavior: "smooth" }});
        }});
      }}
      cards.forEach((card) => {{
        card.querySelectorAll(".tv2-initiative").forEach((row) => {{
          const button = row.querySelector(".tv2-btn");
          button.addEventListener("click", () => {{
            const open = row.classList.toggle("is-open");
            button.setAttribute("aria-expanded", open ? "true" : "false");
          }});
        }});
      }});
    }})();
  </script>
</body>"""


def render_tracker_beta(
    initiatives: list[dict],
    site: dict[str, str] | None = None,
) -> str:
    site = load_site() if site is None else site
    tracker_url = f"{SITE_URL}tracker/beta"
    page_title = tracker_beta_document_title(site)
    description = tracker_meta_description()
    structured_data = json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "CollectionPage",
            "@id": f"{tracker_url}#tracker-beta",
            "url": tracker_url,
            "name": page_title,
            "description": description,
            "isPartOf": {"@id": f"{SITE_URL}#website"},
            "inLanguage": "en",
        },
        ensure_ascii=False,
        separators=(",", ":"),
    ).replace("</", "<\\/")
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <meta name="description" content="{esc(description)}" />
  <meta name="google-site-verification" content="5Ro7_ZjEKgT00hwHzOx0paD1Cme1tLYEGdttr_CwHvo" />
  <meta name="robots" content="noindex,follow" />
  <meta property="og:type" content="website" />
  <meta property="og:title" content="{esc(page_title)}" />
  <meta property="og:description" content="{esc(description)}" />
  <meta property="og:url" content="{esc(tracker_url)}" />
  <meta property="og:site_name" content="{esc(site["title"])}" />
  <meta property="og:image" content="{esc(social_card_url())}" />
  <meta property="og:image:width" content="1200" />
  <meta property="og:image:height" content="630" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="{esc(page_title)}" />
  <meta name="twitter:description" content="{esc(description)}" />
  <meta name="twitter:image" content="{esc(social_card_url())}" />
  <link rel="canonical" href="{esc(tracker_url)}" />
  <title>{esc(page_title)}</title>
  <script type="application/ld+json">{structured_data}</script>
  <script>
    document.documentElement.classList.add("js");
    try {{
      const storedTheme = localStorage.getItem("sarawak-theme");
      if (storedTheme === "dark" || (storedTheme !== "light" && window.matchMedia("(prefers-color-scheme: dark)").matches)) {{
        document.documentElement.dataset.theme = "dark";
      }}
    }} catch (error) {{}}
  </script>
  <link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><text y='.9em' font-size='90'>🧠</text></svg>" />
  <link rel="preload" href="/fonts/Geist-Variable.woff2" as="font" type="font/woff2" crossorigin />
  <link rel="stylesheet" href="/style.css" />
  <script src="/app.js" defer></script>
  {render_analytics_loader()}
</head>
{render_tracker_beta_body(initiatives, site)}
</html>
"""


def render_tracker(
    initiatives: list[dict],
    site: dict[str, str] | None = None,
) -> str:
    site = load_site() if site is None else site
    tracker_url = f"{SITE_URL}tracker.html"
    page_title = tracker_document_title(site)
    description = tracker_meta_description()
    structured_data = json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "CollectionPage",
            "@id": f"{tracker_url}#tracker",
            "url": tracker_url,
            "name": page_title,
            "description": description,
            "isPartOf": {"@id": f"{SITE_URL}#website"},
            "inLanguage": "en",
        },
        ensure_ascii=False,
        separators=(",", ":"),
    ).replace("</", "<\\/")
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <meta name="description" content="{esc(description)}" />
  <meta name="google-site-verification" content="5Ro7_ZjEKgT00hwHzOx0paD1Cme1tLYEGdttr_CwHvo" />
  <meta name="robots" content="index,follow" />
  <meta property="og:type" content="website" />
  <meta property="og:title" content="{esc(page_title)}" />
  <meta property="og:description" content="{esc(description)}" />
  <meta property="og:url" content="{esc(tracker_url)}" />
  <meta property="og:site_name" content="{esc(site["title"])}" />
  <meta property="og:image" content="{esc(social_card_url())}" />
  <meta property="og:image:width" content="1200" />
  <meta property="og:image:height" content="630" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="{esc(page_title)}" />
  <meta name="twitter:description" content="{esc(description)}" />
  <meta name="twitter:image" content="{esc(social_card_url())}" />
  <link rel="canonical" href="{esc(tracker_url)}" />
  <title>{esc(page_title)}</title>
  <script type="application/ld+json">{structured_data}</script>
  <script>
    document.documentElement.classList.add("js");
    try {{
      const storedTheme = localStorage.getItem("sarawak-theme");
      if (storedTheme === "dark" || (storedTheme !== "light" && window.matchMedia("(prefers-color-scheme: dark)").matches)) {{
        document.documentElement.dataset.theme = "dark";
      }}
    }} catch (error) {{}}
  </script>
  <link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><text y='.9em' font-size='90'>🧠</text></svg>" />
  <link rel="preload" href="fonts/Geist-Variable.woff2" as="font" type="font/woff2" crossorigin />
  <link rel="stylesheet" href="style.css" />
  <script src="app.js" defer></script>
  {render_analytics_loader()}
</head>
{render_tracker_body(initiatives, site)}
</html>
"""


def render_fleet_network_section(fleet_site: str = FLEET_SITE_ID) -> str:
    """Crawlable main-content links to other fleet sites (excludes self)."""
    items = []
    for link in fleet_cross_link_items(fleet_site):
        href = link.href if link.href.endswith("/") else f"{link.href}/"
        items.append(
            f'      <li><a href="{esc(href)}">{esc(link.label)}</a></li>'
        )
    return f"""    <section class="about-section" aria-labelledby="about-network">
      <h2 id="about-network">Related sites</h2>
      <p>Also on this network:</p>
      <ul>
{chr(10).join(items)}
      </ul>
    </section>"""


def render_compact_body(items: list[dict], site: dict[str, str] | None = None) -> str:
    site = load_site() if site is None else site
    feed = "\n".join(render_compact_signal(item, index) for index, item in enumerate(items, 1))
    category_filter = render_category_filter(items)
    updated_iso, _, updated_compact = last_updated(items)

    return f"""<body>
  <a class="skip-link" href="#content">Skip to content</a>

{render_site_header("home", site)}

  <main id="content">
    <header class="brief">
      {BRIEF_NET_SVG}
      <h1 id="brief-title">{esc(site["tagline"])}</h1>
      <p class="brief-deck">{esc(SITE_INTRODUCTION)}</p>
      <p class="updated"><span class="updated-label">Last updated</span><time datetime="{esc(updated_iso)}">{esc(updated_compact)}</time></p>
    </header>

    {category_filter}

    <section class="story-list" aria-label="Latest intelligence signals" data-story-list>
      {feed}
    </section>
  </main>

{render_back_to_top()}

{render_site_footer("home", site)}
</body>"""


def render_about_body(site: dict[str, str] | None = None) -> str:
    site = load_site() if site is None else site
    return f"""<body>
  <a class="skip-link" href="#content">Skip to content</a>

{render_site_header("about", site)}

  <main id="content" class="about-page">
    <header class="about-hero">
      <h1>About {esc(site["title"])}</h1>
      <p class="about-lede">{esc(site["about_lead"])}</p>
    </header>

    <section class="about-section" aria-labelledby="about-why-title">
      <h2 id="about-why-title">Why Sarawak AI</h2>
      <p>Sarawak has set a target to become Malaysia's leading AI hub by 2027, as part of its push toward a developed, high-income state by 2030. Announcements about plans, platforms, partnerships, training and investment now arrive almost every week. This brief helps Sarawakians in general to keep track of them.</p>
    </section>

    <section class="about-section" aria-labelledby="about-coverage-title">
      <h2 id="about-coverage-title">What we cover</h2>
      <p>Every story is tagged with one of seven categories:</p>
      <ul class="about-category-list">
        <li><strong>Policy:</strong> plans, laws, governance and public decisions about AI.</li>
        <li><strong>Public Services:</strong> AI used by agencies, councils and health services.</li>
        <li><strong>Education:</strong> AI in schools, colleges, universities and student projects.</li>
        <li><strong>Workforce:</strong> skills, training and talent programmes.</li>
        <li><strong>Research:</strong> university and industry research with a clear Sarawak link.</li>
        <li><strong>Infrastructure:</strong> compute, data centres, connectivity and sovereign AI projects.</li>
        <li><strong>Business:</strong> adoption, start-ups, investment and industry capability.</li>
      </ul>
    </section>

    <section class="about-section" aria-labelledby="about-method-title">
      <h2 id="about-method-title">How stories are picked and checked</h2>
      <p>Daily scan checks public news and official pages for Sarawak AI developments. Approved items get a short original summary and a link to the source.</p>
    </section>

{render_fleet_network_section()}

    <section class="about-section" aria-labelledby="about-contact-title">
      <h2 id="about-contact-title">Contact</h2>
      <p><a href="mailto:contact@sarawak.news">contact@sarawak.news</a></p>
    </section>

  </main>

{render_site_footer("about", site)}
</body>"""


def home_structured_data(items: list[dict], site: dict[str, str]) -> dict:
    page_title = seo_document_title(site)
    description = site["description"]
    logo_url = organization_logo_url()
    return {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "Organization",
                "@id": f"{SITE_URL}#organization",
                "name": site["title"],
                "url": SITE_URL,
                "logo": {
                    "@type": "ImageObject",
                    "url": logo_url,
                    "contentUrl": logo_url,
                },
            },
            {
                "@type": "WebSite",
                "@id": f"{SITE_URL}#website",
                "url": SITE_URL,
                "name": site["title"],
                "description": description,
                "publisher": {"@id": f"{SITE_URL}#organization"},
                "inLanguage": "en",
            },
            {
                "@type": "CollectionPage",
                "@id": f"{SITE_URL}#collection",
                "url": SITE_URL,
                "name": page_title,
                "description": description,
                "isPartOf": {"@id": f"{SITE_URL}#website"},
                "inLanguage": "en",
            },
            {
                "@type": "ItemList",
                "@id": f"{SITE_URL}#itemlist",
                "name": page_title,
                "numberOfItems": len(items),
                "itemListElement": [
                    {
                        "@type": "ListItem",
                        "position": index,
                        "url": item["url"],
                        "name": item["title"],
                    }
                    for index, item in enumerate(items, 1)
                ],
            },
        ],
    }


def render_index(items: list[dict], site: dict[str, str] | None = None) -> str:
    site = load_site() if site is None else site
    page_title = seo_document_title(site)
    description = site["description"]
    structured_data = json.dumps(
        home_structured_data(items, site),
        ensure_ascii=False,
        separators=(",", ":"),
    ).replace("</", "<\\/")
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <meta name="description" content="{esc(description)}" />
  <meta name="google-site-verification" content="5Ro7_ZjEKgT00hwHzOx0paD1Cme1tLYEGdttr_CwHvo" />
  <meta name="robots" content="index,follow" />
  <meta property="og:type" content="website" />
  <meta property="og:title" content="{esc(site["title"])}" />
  <meta property="og:description" content="{esc(description)}" />
  <meta property="og:url" content="{esc(SITE_URL)}" />
  <meta property="og:site_name" content="{esc(site["title"])}" />
  <meta property="og:image" content="{esc(social_card_url())}" />
  <meta property="og:image:width" content="1200" />
  <meta property="og:image:height" content="630" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="{esc(site["title"])}" />
  <meta name="twitter:description" content="{esc(description)}" />
  <meta name="twitter:image" content="{esc(social_card_url())}" />
  <link rel="canonical" href="{esc(SITE_URL)}" />
  <link rel="alternate" type="application/rss+xml" title="{esc(site["title"])}" href="{esc(f"{SITE_URL}feed.xml")}" />
  <title>{esc(page_title)}</title>
  <script type="application/ld+json">{structured_data}</script>
  <script>
    document.documentElement.classList.add("js");
    try {{
      const storedTheme = localStorage.getItem("sarawak-theme");
      if (storedTheme === "dark" || (storedTheme !== "light" && window.matchMedia("(prefers-color-scheme: dark)").matches)) {{
        document.documentElement.dataset.theme = "dark";
      }}
    }} catch (error) {{}}
  </script>
  <link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><text y='.9em' font-size='90'>🧠</text></svg>" />
  <link rel="preload" href="fonts/Geist-Variable.woff2" as="font" type="font/woff2" crossorigin />
  <link rel="stylesheet" href="style.css" />
  <script src="app.js" defer></script>
  {render_analytics_loader()}
</head>
{render_compact_body(items, site)}
</html>
"""


def render_about(site: dict[str, str] | None = None) -> str:
    site = load_site() if site is None else site
    about_url = f"{SITE_URL}about.html"
    page_title = about_document_title(site)
    description = about_meta_description(site)
    structured_data = json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "AboutPage",
            "@id": f"{about_url}#about",
            "url": about_url,
            "name": page_title,
            "description": description,
            "isPartOf": {"@id": f"{SITE_URL}#website"},
            "inLanguage": "en",
        },
        ensure_ascii=False,
        separators=(",", ":"),
    ).replace("</", "<\\/")
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <meta name="description" content="{esc(description)}" />
  <meta name="google-site-verification" content="5Ro7_ZjEKgT00hwHzOx0paD1Cme1tLYEGdttr_CwHvo" />
  <meta name="robots" content="index,follow" />
  <meta property="og:type" content="website" />
  <meta property="og:title" content="{esc(page_title)}" />
  <meta property="og:description" content="{esc(description)}" />
  <meta property="og:url" content="{esc(about_url)}" />
  <meta property="og:site_name" content="{esc(site["title"])}" />
  <meta property="og:image" content="{esc(social_card_url())}" />
  <meta property="og:image:width" content="1200" />
  <meta property="og:image:height" content="630" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="{esc(page_title)}" />
  <meta name="twitter:description" content="{esc(description)}" />
  <meta name="twitter:image" content="{esc(social_card_url())}" />
  <link rel="canonical" href="{esc(about_url)}" />
  <title>{esc(page_title)}</title>
  <script type="application/ld+json">{structured_data}</script>
  <script>
    document.documentElement.classList.add("js");
    try {{
      const storedTheme = localStorage.getItem("sarawak-theme");
      if (storedTheme === "dark" || (storedTheme !== "light" && window.matchMedia("(prefers-color-scheme: dark)").matches)) {{
        document.documentElement.dataset.theme = "dark";
      }}
    }} catch (error) {{}}
  </script>
  <link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><text y='.9em' font-size='90'>🧠</text></svg>" />
  <link rel="preload" href="fonts/Geist-Variable.woff2" as="font" type="font/woff2" crossorigin />
  <link rel="stylesheet" href="style.css" />
  <script src="app.js" defer></script>
  {render_analytics_loader()}
</head>
{render_about_body(site)}
</html>
"""


NOT_FOUND_HEADING = "Page not found"
NOT_FOUND_MESSAGE = "The page you're looking for doesn't exist or has moved."


def not_found_document_title(site: dict[str, str]) -> str:
    return f"{NOT_FOUND_HEADING} | {site['title']}"


def render_not_found_body(site: dict[str, str] | None = None) -> str:
    site = load_site() if site is None else site
    return f"""<body>
  <a class="skip-link" href="#content">Skip to content</a>

{render_site_header("404", site, absolute_assets=True)}

  <main id="content" class="about-page not-found-page">
    <header class="about-hero">
      <h1>{esc(NOT_FOUND_HEADING)}</h1>
      <p class="about-lede">{esc(NOT_FOUND_MESSAGE)}</p>
      <p class="category-return"><a href="/">Home</a></p>
    </header>
  </main>

{render_site_footer("404", site, absolute_assets=True)}
</body>"""


def render_not_found(site: dict[str, str] | None = None) -> str:
    """GitHub Pages 404 page with root-absolute asset and nav URLs for nested paths."""
    site = load_site() if site is None else site
    page_title = not_found_document_title(site)
    description = NOT_FOUND_MESSAGE
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <meta name="description" content="{esc(description)}" />
  <meta name="robots" content="noindex" />
  <title>{esc(page_title)}</title>
  <script>
    document.documentElement.classList.add("js");
    try {{
      const storedTheme = localStorage.getItem("sarawak-theme");
      if (storedTheme === "dark" || (storedTheme !== "light" && window.matchMedia("(prefers-color-scheme: dark)").matches)) {{
        document.documentElement.dataset.theme = "dark";
      }}
    }} catch (error) {{}}
  </script>
  <link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><text y='.9em' font-size='90'>🧠</text></svg>" />
  <link rel="preload" href="/fonts/Geist-Variable.woff2" as="font" type="font/woff2" crossorigin />
  <link rel="stylesheet" href="/style.css" />
  <script src="/app.js" defer></script>
  {render_analytics_loader()}
</head>
{render_not_found_body(site)}
</html>
"""



def rss_pub_date(value: str) -> str:
    """RFC 822 date for RSS 2.0 (UTC midnight on the story date)."""
    parsed = datetime.strptime(value, "%Y-%m-%d")
    return parsed.strftime("%a, %d %b %Y %H:%M:%S +0000")


def render_feed_xml(items: list[dict], site: dict[str, str]) -> str:
    channel_updated = last_updated(items)[0] if items else ""
    channel_items = []
    for item in items:
        channel_items.append(
            f"""    <item>
      <title>{esc(item["title"])}</title>
      <link>{esc(item["url"])}</link>
      <guid isPermaLink="true">{esc(item["url"])}</guid>
      <pubDate>{esc(rss_pub_date(item["date"]))}</pubDate>
      <description>{esc(item["note"])}</description>
    </item>"""
        )
    items_block = "\n".join(channel_items)
    last_build_date = rss_pub_date(channel_updated) if channel_updated else ""
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>{esc(site["title"])}</title>
    <link>{esc(SITE_URL)}</link>
    <description>{esc(site["description"])}</description>
    <language>en</language>
    <lastBuildDate>{esc(last_build_date)}</lastBuildDate>
{items_block}
  </channel>
</rss>
"""


def render_category_redirect(section: str, site: dict[str, str] | None = None) -> str:
    """Legacy category URL stub. Main has no filter preselect, so stubs go home."""
    site = load_site() if site is None else site
    target = SITE_URL
    title = f"{section} stories moved | {site['title']}"
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <meta name="robots" content="noindex,follow" />
  <meta http-equiv="refresh" content="0;url={esc(target)}" />
  <link rel="canonical" href="{esc(target)}" />
  <title>{esc(title)}</title>
  <script>location.replace({json.dumps(target)});</script>
</head>
<body>
  <p>{esc(section)} stories now live on the homepage. <a href="{esc(target)}">Continue to {esc(site["title"])}</a>.</p>
</body>
</html>
"""


def copy_site_fonts() -> None:
    source = ROOT / "site" / "fonts"
    woff = source / "Geist-Variable.woff2"
    license_file = source / "OFL.txt"
    if not woff.is_file() or not license_file.is_file():
        raise SystemExit("site/fonts must contain Geist-Variable.woff2 and OFL.txt")
    target = DIST / "fonts"
    target.mkdir(exist_ok=True)
    shutil.copy2(woff, target / woff.name)
    shutil.copy2(license_file, target / license_file.name)


def copy_nav_marks() -> None:
    """Copy origami nav marks from the vendored kit (site/icons is the mirror)."""
    icons_dist = DIST / "icons"
    icons_dist.mkdir(exist_ok=True)
    for mark_name in ("nav-mark-transparent.svg", "nav-mark-transparent-dark.svg"):
        mark_src = ROOT / "kit" / "assets" / "icons" / mark_name
        if not mark_src.is_file():
            raise SystemExit(f"missing kit nav mark {mark_src.relative_to(ROOT)}")
        site_mirror = ROOT / "site" / "icons" / mark_name
        site_mirror.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(mark_src, site_mirror)
        shutil.copy2(mark_src, icons_dist / mark_name)


def copy_agency_logos() -> None:
    """Copy Tracker agency logos into dist/logos/."""
    if not LOGOS_DIR.is_dir():
        raise SystemExit(f"missing logos directory: {LOGOS_DIR.relative_to(ROOT)}")
    target = DIST / "logos"
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(LOGOS_DIR, target)


def build() -> None:
    items = load_feed_items()
    site = load_site()
    initiatives = enrich_initiatives(load_initiatives(), items)
    sitemap_lastmod = last_updated(items)[0]
    DIST.mkdir(exist_ok=True)
    alternative_dir = DIST / "alternative"
    if alternative_dir.exists():
        shutil.rmtree(alternative_dir)
    tracker_dir = DIST / "tracker"
    if tracker_dir.exists():
        shutil.rmtree(tracker_dir)
    (DIST / "index.html").write_text(render_index(items, site), encoding="utf-8")
    (DIST / "about.html").write_text(render_about(site), encoding="utf-8")
    (DIST / "tracker.html").write_text(
        render_tracker(initiatives, site), encoding="utf-8"
    )
    tracker_dir.mkdir(exist_ok=True)
    (tracker_dir / "beta.html").write_text(
        render_tracker_beta(initiatives, site), encoding="utf-8"
    )
    (DIST / "404.html").write_text(render_not_found(site), encoding="utf-8")
    for section in SECTION_FILTERS:
        (DIST / f"{slug(section)}.html").write_text(
            render_category_redirect(section, site), encoding="utf-8"
        )
    compact_css = (ROOT / "site" / "style.css").read_text(encoding="utf-8")
    (DIST / "style.css").write_text(compact_css, encoding="utf-8")
    (DIST / "app.js").write_text((ROOT / "site" / "app.js").read_text(encoding="utf-8"), encoding="utf-8")
    shutil.copy2(SOCIAL_CARD_PATH, DIST / "social-card.png")
    copy_site_fonts()
    copy_nav_marks()
    copy_agency_logos()
    (DIST / "items.json").write_text(
        json.dumps(public_feed_items(items), indent=2), encoding="utf-8"
    )
    (DIST / "feed.xml").write_text(render_feed_xml(items, site), encoding="utf-8")
    (DIST / "robots.txt").write_text("User-agent: *\nAllow: /\nSitemap: https://ai.sarawak.news/sitemap.xml\n", encoding="utf-8")
    sitemap_urls = [
        SITE_URL,
        f"{SITE_URL}tracker.html",
        f"{SITE_URL}about.html",
        f"{SITE_URL}feed.xml",
    ]
    sitemap_entries = "\n".join(
        f"  <url>\n    <loc>{esc(url)}</loc>\n    <lastmod>{sitemap_lastmod}</lastmod>\n  </url>"
        for url in sitemap_urls
    )
    (DIST / "sitemap.xml").write_text(f"""<?xml version='1.0' encoding='UTF-8'?>
<urlset xmlns='http://www.sitemaps.org/schemas/sitemap/0.9'>
{sitemap_entries}
</urlset>
""", encoding="utf-8")
    print(
        f"Built {DIST / 'index.html'} with {len(items)} feed items, "
        f"{len(initiatives)} tracker initiatives, and feed.xml"
    )


if __name__ == "__main__":
    build()
