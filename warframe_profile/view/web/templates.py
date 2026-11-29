"""HTML templates for the web view — renders model data as HTML pages.

Each ``render_*`` function takes the same model dataclasses as the CLI
view (:mod:`warframe_profile.view.report`) but returns an HTML string
wrapped in the shared dark-theme page layout (:func:`_page`).

The page layout includes:
    - GitHub-dark inspired CSS theme.
    - Navigation tabs (Home, Ducats, Relics, Craft, Weapon Chains, Mastery,
      Mods, Cleanup).
    - Refresh Inventory button (POSTs to /refresh).
    - Subtab bars for views with multiple sub-sections (relics, mastery,
      cleanup).

This module is the **web view** in the MVP pattern.
"""

import html
from collections import defaultdict
from urllib.parse import quote_plus

from warframe_profile.view.report import part_label

GREEN = "#27ae60"
RED = "#e74c3c"
YELLOW = "#f1c40f"
CYAN = "#22d3ee"
DIM = "#7f8c8d"


def _esc(value: object) -> str:
    """Escape game-derived text before interpolating it into HTML.

    Item, part, and recipe names come from the DE/WFCD datasets rather than
    from user input, but they are still external data and may contain
    characters (``&``, ``<``) that would break markup.  Escaping every value
    keeps the view consistent with :func:`render_mods`.
    """
    return html.escape(str(value), quote=False)


#: Shared stylesheet for all pages (GitHub-dark theme), built once at import.
_PAGE_STYLES = f"""<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
          background: #0d1117; color: #c9d1d9; padding: 20px; }}
  h1 {{ font-size: 1.6rem; margin-bottom: 16px; color: #58a6ff; }}
  h2 {{ font-size: 1.2rem; margin: 20px 0 10px; color: #8b949e; }}
  h3 {{ font-size: 1rem; margin: 14px 0 6px; color: #c9d1d9; }}
  nav {{ display: flex; gap: 4px; flex-wrap: wrap; margin-bottom: 24px;
         border-bottom: 1px solid #30363d; padding-bottom: 8px; align-items: center; }}
  nav a {{ padding: 6px 14px; border-radius: 6px; text-decoration: none;
           color: #8b949e; font-size: 0.9rem; }}
  nav a:hover {{ background: #161b22; color: #c9d1d9; }}
  nav a.active {{ background: #1f6feb; color: #fff; }}
  table {{ width: 100%; max-width: 960px; border-collapse: collapse; margin: 8px 0 16px;
           font-size: 0.85rem; }}
  th, td {{ text-align: left; padding: 6px 10px; border-bottom: 1px solid #21262d; }}
  th {{ background: #161b22; color: #8b949e; font-weight: 600;
        position: sticky; top: 0; }}
  tbody tr:nth-child(odd) {{ background: transparent; }}
  tbody tr:nth-child(even) {{ background: #111920; }}
  tbody tr:hover {{ background: #161b22; }}
  .num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  td a {{ color: #58a6ff; text-decoration: none; }}
  td a:hover {{ text-decoration: underline; }}
  .green {{ color: {GREEN}; }} .red {{ color: {RED}; }} .yellow {{ color: {YELLOW}; }}
  .cyan {{ color: {CYAN}; }}
  .dim {{ color: {DIM}; }}
  summary {{ cursor: pointer; padding: 4px 0; font-weight: 600; color: #58a6ff; }}
  details {{ margin: 4px 0; }}
  details[open] > summary {{ margin-bottom: 6px; }}
  .tree {{ margin-left: 16px; border-left: 1px solid #30363d; padding-left: 12px; }}
  .tree-item {{ padding: 2px 0; }}
  .tag {{ display: inline-block; padding: 1px 6px; border-radius: 3px;
          font-size: 0.75rem; font-weight: 600; }}
  .tag-green {{ background: {GREEN}22; color: {GREEN}; }}
  .tag-red {{ background: {RED}22; color: {RED}; }}
  .tag-yellow {{ background: {YELLOW}22; color: {YELLOW}; }}
  .tab-bar {{ display: flex; gap: 6px; margin-bottom: 16px; }}
  .tab-bar a {{ padding: 4px 12px; border-radius: 4px; text-decoration: none;
               background: #161b22; color: #8b949e; font-size: 0.85rem; }}
  .tab-bar a.active {{ background: #1f6feb; color: #fff; }}
  .wishlist-toggle {{ min-width: 32px; padding: 2px 10px; font-size: 1rem; line-height: 1; }}
  .wishlist-column {{ width: 1%; white-space: nowrap; text-align: center; }}
  .craft-result {{ margin: 4px 0; }}
  .craft-result details {{ margin: 0; }}
  .craft-wishlist-toggle {{ position: static; margin-left: 8px; vertical-align: middle; }}
  input, select, button {{ background: #161b22; border: 1px solid #30363d;
          color: #c9d1d9; padding: 6px 12px; border-radius: 6px; font-size: 0.85rem; }}
  button {{ cursor: pointer; }}
  button:hover {{ background: #1f6feb; }}
  .flash {{ padding: 10px 14px; border-radius: 6px; margin: 12px 0;
           background: #1f6feb22; border: 1px solid #1f6feb; color: #58a6ff; }}
  .flash-error {{ background: {RED}22; border-color: {RED}; color: {RED}; }}
  .notice-stack {{ position: fixed; bottom: 16px; right: 16px; z-index: 1000;
                   display: flex; flex-direction: column; gap: 8px;
                   max-width: 380px; }}
  .notice {{ margin: 0; display: flex; gap: 12px; align-items: flex-start;
             box-shadow: 0 8px 24px #0008; }}
  .notice button {{ background: transparent; border: none; color: inherit;
                   padding: 0 2px; font-size: 1.1rem; line-height: 1; }}
  .notice button:hover {{ background: transparent; color: #fff; }}
  @media (max-width: 600px) {{ table {{ font-size: 0.75rem; }}
    th, td {{ padding: 4px 6px; }} }}
</style>"""

#: Shows a dismissible notification when the page was reached after a failed
#: inventory refresh (``?refresh_error=…``) or a completed item-database
#: refresh (``?notice=…``).  The parameter is stripped from the address bar
#: once the message has been picked up, so a later manual reload does not
#: repeat it.
_NOTICE_JS = """<script>
(() => {
  const params = new URLSearchParams(location.search);
  const error = params.get("refresh_error");
  const info = params.get("notice");
  const message = error || info;
  if (!message) return;
  params.delete("refresh_error");
  params.delete("notice");
  const query = params.toString();
  history.replaceState(
    null, "", location.pathname + (query ? "?" + query : "") + location.hash
  );

  const notice = document.createElement("div");
  notice.className = error ? "flash flash-error notice" : "flash notice";
  notice.setAttribute("role", error ? "alert" : "status");
  notice.textContent = message;

  const close = document.createElement("button");
  close.type = "button";
  close.setAttribute("aria-label", "Dismiss notification");
  close.textContent = "\\u00d7";
  close.addEventListener("click", () => notice.remove());
  notice.appendChild(close);

  let stack = document.querySelector(".notice-stack");
  if (!stack) {
    stack = document.createElement("div");
    stack.className = "notice-stack";
    document.body.appendChild(stack);
  }
  stack.appendChild(notice);
  setTimeout(() => {
    notice.remove();
    if (!stack.hasChildNodes()) stack.remove();
  }, 5000);
})();
</script>"""


#: Restores open ``<details>`` sections after the Refresh Inventory reload.
#:
#: The refresh form stores the open/closed state in ``sessionStorage`` keyed
#: by the current path and query, then the reloaded page restores it.  This
#: keeps expanded crafting results (and other detail sections) open.
_REFRESH_PROGRESS_JS = """<script>
(() => {
  document.querySelectorAll('form[action^="/refresh"]').forEach((form) => {
    form.addEventListener("submit", () => {
      const button = form.querySelector("button[type=submit]");
      if (!button) return;
      button.disabled = true;
      button.textContent = "Refreshing...";

      let status = document.getElementById("refresh-status");
      if (!status) {
        status = document.createElement("div");
        status.id = "refresh-status";
        status.className = "dim";
        status.setAttribute("role", "status");
        status.setAttribute("aria-live", "polite");
        status.style.margin = "-12px 0 16px";
        const nav = document.querySelector("nav");
        if (nav) nav.after(status);
        else document.body.prepend(status);
      }
      status.textContent =
        "Refreshing data - this can take a few seconds while the game is scanned...";
    });
  });
})();
</script>"""

_DETAILS_STATE_JS = """<script>
(() => {
  const key = "wf-open-details:" + location.pathname + location.search;

  document.querySelectorAll('form[action^="/refresh"]').forEach((form) => {
    form.addEventListener("submit", () => {
      const open = Array.from(document.querySelectorAll("details")).map((d) => d.open);
      try {
        sessionStorage.setItem(key, JSON.stringify(open));
      } catch (e) {
        /* sessionStorage may be unavailable */
      }
    });
  });

  let saved = null;
  try {
    saved = JSON.parse(sessionStorage.getItem(key) || "null");
  } catch (e) {
    return;
  }
  if (Array.isArray(saved)) {
    document.querySelectorAll("details").forEach((details, index) => {
      if (saved[index]) details.open = true;
    });
    try {
      sessionStorage.removeItem(key);
    } catch (e) {
      /* ignore */
    }
  }
})();
</script>"""


def _nav_link(key: str, label: str, url: str, active: str) -> str:
    """Return a single nav link, marked active if *key* matches *active*."""
    active_cls = ' class="active"' if key == active else ""
    return f'<a href="{url}"{active_cls}>{label}</a>'


def _refresh_actions() -> str:
    """Return the POST forms that refresh the inventory and the item database."""
    return (
        '<div style="margin-left:auto;display:flex;gap:6px">'
        '<form method="post" action="/refresh">'
        '<button type="submit" title="Re-scan the running game for your inventory" '
        'style="padding:4px 12px;font-size:0.85rem">'
        "Refresh Inventory</button></form>"
        '<form method="post" action="/refresh-items">'
        '<button type="submit" title="Re-download the merged item database '
        '(same as `warframe update`)" '
        'style="padding:4px 12px;font-size:0.85rem">'
        "Refresh Item DB</button></form>"
        "</div>"
    )


def _page(title: str, content: str, active: str, scripts: str = "") -> str:
    """Wrap *content* in the full HTML page layout with nav, styles, and title."""
    tabs = [
        ("home", "Home", "/"),
        ("ducats", "Ducats", "/ducats"),
        ("relics", "Relics", "/relics"),
        ("craft", "Craft", "/craft"),
        ("weapon-chains", "Weapon Chains", "/weapon-chains"),
        ("mastery", "Mastery", "/mastery"),
        ("mods", "Mods", "/mods"),
        ("cleanup", "Cleanup", "/cleanup"),
    ]
    tab_links = "".join(_nav_link(key, label, url, active) for key, label, url in tabs)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)} — Warframe Profile</title>
{_PAGE_STYLES}
</head>
<body>
<h1>Warframe Profile</h1>
<nav>{tab_links}{_refresh_actions()}</nav>
{content}
{_NOTICE_JS}
{_REFRESH_PROGRESS_JS}
{_DETAILS_STATE_JS}
{scripts}
</body>
</html>"""


# ---------------------------------------------------------------------------
# Subtab navigation helpers
# ---------------------------------------------------------------------------


def _subtab_bar(subtabs: list[tuple[str, str, str]], active: str) -> str:
    """Render a horizontal subtab bar, marking the *active* tab."""

    def _link(key, label, url):
        active_cls = ' class="active"' if key == active else ""
        return f'<a href="{url}"{active_cls}>{label}</a>'

    links = "".join(_link(key, label, url) for key, label, url in subtabs)
    return f'<div class="tab-bar">{links}</div>'


_MASTERY_SUBTABS = [
    ("owned-items", "Unmastered Owned Items", "/mastery"),
    ("ready", "Ready to Build", "/mastery/ready"),
    ("missing-parts", "Missing Parts", "/mastery/missing-parts"),
]

_CRAFT_SUBTABS = [
    ("search", "Search & Craft", "/craft"),
    ("wishlist", "Wishlist", "/craft/wishlist"),
]

_WISHLIST_JS = """<script>
(() => {
  const storageKey = "warframe-profile:craft-wishlist";
  const readWishlist = () => {
    try {
      const value = JSON.parse(localStorage.getItem(storageKey) || "[]");
      return Array.isArray(value)
        ? [...new Set(value.filter((item) => typeof item === "string"))]
        : [];
    } catch (error) {
      return [];
    }
  };
  const saveWishlist = (items) => {
    try {
      localStorage.setItem(storageKey, JSON.stringify(items));
      return true;
    } catch (error) {
      return false;
    }
  };
  const updateButtons = () => {
    const saved = new Set(readWishlist());
    document.querySelectorAll("[data-wishlist-item]").forEach((button) => {
      const added = saved.has(button.dataset.wishlistItem);
      button.textContent = added ? "−" : "+";
      const name = button.dataset.wishlistName || "item";
      const label = added ? `Remove ${name} from wishlist` : `Add ${name} to wishlist`;
      button.title = label;
      button.setAttribute("aria-label", label);
      button.setAttribute("aria-pressed", String(added));
    });
  };
  document.addEventListener("click", (event) => {
    const button = event.target.closest("[data-wishlist-item]");
    if (!button) return;
    if (button.closest("summary")) event.preventDefault();
    const items = readWishlist();
    const id = button.dataset.wishlistItem;
    const next = items.includes(id) ? items.filter((item) => item !== id) : [...items, id];
    if (!saveWishlist(next)) {
      const status = document.getElementById("wishlist-status");
      if (status) status.textContent = "Could not save the wishlist in this browser.";
      return;
    }
    updateButtons();
    const status = document.getElementById("wishlist-status");
    if (status) {
      status.textContent = next.includes(id) ? "Added to wishlist." : "Removed from wishlist.";
    }
  });
  updateButtons();

  const root = document.getElementById("wishlist-content");
  if (!root) return;
  const status = document.getElementById("wishlist-status");
  const render = async () => {
    const ids = readWishlist();
    root.replaceChildren();
    if (!ids.length) {
      root.textContent = "Your wishlist is empty. Search for an item in Craft and add it here.";
      root.className = "flash";
      return;
    }
    root.className = "";
    status.textContent = "Loading current crafting requirements...";
    const params = new URLSearchParams();
    ids.forEach((id) => params.append("item", id));
    try {
      const response = await fetch("/craft/wishlist-data?" + params.toString());
      if (!response.ok) throw new Error("Could not load wishlist requirements.");
      const items = await response.json();
      const validIds = new Set(items.map((item) => item.uniqueName));
      const unavailable = ids.filter((id) => !validIds.has(id)).length;

      const itemHeading = document.createElement("h2");
      itemHeading.textContent = "Wishlist Items";
      root.append(itemHeading);
      const itemList = document.createElement("ul");
      itemList.style.cssText = "margin:0 0 16px 20px;line-height:1.8";
      items.forEach((item) => {
        const row = document.createElement("li");
        row.append(document.createTextNode(item.name + " "));
        const remove = document.createElement("button");
        remove.type = "button";
        remove.textContent = "Remove";
        remove.addEventListener("click", () => {
          saveWishlist(readWishlist().filter((id) => id !== item.uniqueName));
          render();
        });
        row.append(remove);
        itemList.append(row);
      });
      root.append(itemList);

      const totals = new Map();
      items.forEach((item) => item.entries.forEach((entry) => {
        const total = totals.get(entry.key) || {
          name: entry.name, kind: entry.kind, needed: 0, owned: entry.owned
        };
        total.needed += entry.quantity;
        total.owned = Math.max(total.owned, entry.owned);
        totals.set(entry.key, total);
      }));
      const rows = [...totals.values()]
        .sort((a, b) => a.name.localeCompare(b.name))
        .map((entry) => ({...entry, missing: Math.max(0, entry.needed - entry.owned)}));
      const toFarmCount = rows.filter((entry) => entry.missing > 0).length;
      const heading = document.createElement("h2");
      heading.textContent = "Blueprints & Materials";
      root.append(heading);
      if (!rows.length) {
        const empty = document.createElement("p");
        empty.className = "dim";
        empty.textContent = "No additional blueprints or materials are required.";
        root.append(empty);
      } else {
        const table = document.createElement("table");
        const head = document.createElement("thead");
        head.innerHTML =
          "<tr><th>Blueprint / Material</th><th>Type</th>" +
          "<th class=\\"num\\">Needed</th><th class=\\"num\\">Owned</th>" +
          "<th class=\\"num\\">To Farm</th></tr>";
        table.append(head);
        const body = document.createElement("tbody");
        rows.forEach((entry) => {
          const row = document.createElement("tr");
          [entry.name, entry.kind, entry.needed, entry.owned, entry.missing]
            .forEach((value, index) => {
            const cell = document.createElement("td");
            cell.textContent = String(value);
            if (index >= 2) {
              const farmClass = index === 4 ? (entry.missing === 0 ? " green" : " red") : "";
              cell.className = "num" + farmClass;
            }
            row.append(cell);
          });
          body.append(row);
        });
        table.append(body);
        root.append(table);
      }
      const itemStatus = unavailable
        ? `${unavailable} saved item${unavailable === 1 ? " is" : "s are"} no longer ` +
          "in the item database. "
        : "";
      status.textContent = itemStatus +
        `${items.length} item${items.length === 1 ? "" : "s"} in your wishlist; ` +
        `${toFarmCount} resource${toFarmCount === 1 ? "" : "s"} to farm.`;
    } catch (error) {
      status.textContent = error.message || "Could not load wishlist requirements.";
    }
  };
  render();
})();
</script>"""

#: Preferred tab order for needed-drop categories; unknown categories follow
#: alphabetically. Safe-to-Spam is always first.
_RELIC_CATEGORY_ORDER = (
    "Warframes",
    "Primary",
    "Secondary",
    "Melee",
    "Archwing",
    "Sentinels",
    "Arch-Gun",
)


def relic_category_slug(category: str) -> str:
    """Return the URL slug used for a needed-drop category tab."""
    return category.lower().replace(" ", "-")


def relic_category_tabs(needed) -> list[tuple[str, str, str]]:
    """Return the Relics subtabs: overviews first, then needed categories."""
    categories = {item.category for item in needed if item.category}
    tabs = [
        ("safe", "Safe to Spam", "/relics"),
        ("age", "By Relic Age", "/relics/age"),
        ("rarity", "By Rarity", "/relics/rarity"),
    ]
    for category in _ordered_group_keys(categories, _RELIC_CATEGORY_ORDER):
        slug = relic_category_slug(category)
        tabs.append((slug, category, f"/relics/needed/{slug}"))
    return tabs


_CLEANUP_SUBTABS = [
    ("rebuy", "Re-Buyable", "/cleanup"),
    ("sell", "Prime Variant", "/cleanup/sell"),
    ("excess", "Excess", "/cleanup/excess"),
]


# ---------------------------------------------------------------------------
# Home
# ---------------------------------------------------------------------------


def render_home() -> str:
    """Render the home page listing all available views."""
    return _page(
        "Home",
        """
<div class="flash">Select a tab above to explore your Warframe profile.</div>
<ul style="margin-left:20px;line-height:1.8">
  <li><strong>Ducats</strong> — Surplus Prime parts to sell at Baro Ki'Teer</li>
  <li><strong>Relics</strong> — Safe-to-spam relics and missing Prime parts by age or rarity</li>
  <li><strong>Craft</strong> — Look up crafting trees for any item</li>
  <li><strong>Weapon Chains</strong> — Weapon upgrade chains you haven't completed</li>
  <li><strong>Mastery</strong> — Unmastered owned items, ready to build, and missing parts</li>
  <li><strong>Mods</strong> — Missing mods grouped by in-game category</li>
  <li><strong>Cleanup</strong> — Equipment safe to sell (market-rebuyable or Prime-owned)</li>
</ul>
<p class="dim" style="font-size:0.8rem">Use <strong>Refresh Inventory</strong> to re-scan the
game, or <strong>Refresh Item DB</strong> to re-download the item database.</p>""",
        "home",
    )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
# Shared rendering helpers used by multiple render_* functions.
# _status_tag — HTML span with colour-coded owned/partial/farm status.
# _tree_html  — recursive crafting tree HTML builder (mirrors print_craft_tree).
# _craft_summary_html — aggregated requirements and farming tables.
#


def _status_tag(owned: int, needed: int) -> str:
    """Return an HTML span showing owned/partial/farm status for *owned*/*needed*."""
    if owned >= needed:
        return '<span class="tag tag-green">owned</span>'
    elif owned > 0:
        return f'<span class="tag tag-yellow">partial {owned}/{needed}</span>'
    return f'<span class="tag tag-red">farm {needed - owned}</span>'


def _craft_color(owned: int, needed: int) -> str:
    """Return CSS colour name for crafting tree nodes (green/yellow/red)."""
    if owned >= needed:
        return "green"
    elif owned > 0:
        return "yellow"
    return "red"


def _node_html(node) -> str:
    """Render one display-ready craft node and its children."""
    label = f"{node.name} x{node.quantity}"
    if node.reusable:
        label += " (reusable)"
    # Foundry results count as owned for planning, but are not ready yet.
    cls = "cyan" if node.crafting_needed else _craft_color(node.owned, node.quantity)
    parts = [f'<div class="tree-item"><span class="{cls}">{_esc(label)}</span></div>']
    if node.children:
        inner = "".join(_node_html(child) for child in node.children)
        parts.append(f'<div class="tree">{inner}</div>')
    return "".join(parts)


def _tree_html(tree) -> str:
    """Render a display-ready :class:`CraftTree`."""
    return "".join(_node_html(node) for node in tree.nodes)


def _craft_summary_html(
    requirements: dict,
    craftables: dict,
    owned_relic_drops=None,
) -> str:
    """Render aggregated crafting list, raw materials, and farming tables."""
    parts = []

    def part_key(name: str) -> str:
        return name.casefold().removesuffix(" blueprint")

    relics_by_part = {}
    for reward_name, drops in (owned_relic_drops or {}).items():
        for name in {reward_name.casefold(), part_key(reward_name)}:
            relics_by_part.setdefault(name, []).extend(drops)

    def relic_cell(name: str) -> str:
        drops = relics_by_part.get(name.casefold()) or relics_by_part.get(part_key(name))
        if not drops:
            return '<span class="dim">—</span>'
        source_counts = {}
        for relic_name, count, _, _ in drops:
            source_counts[relic_name] = source_counts.get(relic_name, 0) + count
        sources = ", ".join(
            f"{relic_name} x{count}" for relic_name, count in sorted(source_counts.items())
        )
        return _esc(sources)

    craft_list = sorted(craftables.values(), key=lambda x: x["name"].casefold())
    craft_list = [c for c in craft_list if c["quantity"] > c["owned"]]
    if craft_list:
        rows = "".join(
            f"<tr><td>{_esc(c['name'])}</td>"
            f'<td class="num">{c["quantity"]}</td>'
            f'<td class="num">{c["owned"]}</td>'
            f'<td class="num">{c["num_crafts"]}</td>'
            f"<td>{relic_cell(c['name'])}</td></tr>"
            for c in craft_list
        )
        parts.append(f"""<h2>Crafting List</h2>
<table><thead><tr><th>Item</th><th class='num'>Needed</th><th class='num'>Owned</th>
<th class='num'>Crafts</th><th>Owned Relics</th></tr></thead>
<tbody>{rows}</tbody></table>""")

    mat_rows = "".join(
        f"<tr><td>{_esc(info['name'])}</td>"
        f'<td class="num">{info["quantity"]}</td>'
        f'<td class="num">{info["owned"]}</td>'
        f'<td class="num">{_status_tag(info["owned"], info["quantity"])}</td>'
        f"<td>{relic_cell(info['name'])}</td></tr>"
        for info in sorted(requirements.values(), key=lambda x: x["name"].casefold())
    )
    parts.append(f"""<h2>Raw Materials</h2>
<table><thead><tr><th>Material</th><th class='num'>Needed</th>
<th class='num'>Owned</th><th class='num'>Status</th><th>Owned Relics</th></tr></thead>
<tbody>{mat_rows}</tbody></table>""")

    farm_items = [
        {
            "name": info["name"],
            "needed": info["quantity"],
            "owned": info["owned"],
            "missing": max(0, info["quantity"] - info["owned"]),
        }
        for info in sorted(requirements.values(), key=lambda x: x["name"].casefold())
        if max(0, info["quantity"] - info["owned"]) > 0
    ]
    if farm_items:
        fr = "".join(
            f"<tr><td>{_esc(fi['name'])}</td>"
            f'<td class="num">{fi["needed"]}</td>'
            f'<td class="num">{fi["owned"]}</td>'
            f'<td class="num red">{fi["missing"]}</td>'
            f"<td>{relic_cell(fi['name'])}</td></tr>"
            for fi in farm_items
        )
        parts.append(f"""<h2>Farming List</h2>
<table><thead><tr><th>Material</th><th class='num'>Needed</th>
<th class='num'>Owned</th><th class='num'>To Farm</th><th>Owned Relics</th></tr></thead>
<tbody>{fr}</tbody></table>""")

    return "".join(parts)


# ---------------------------------------------------------------------------
# Ducats
# ---------------------------------------------------------------------------
# Single view: aggregated surplus parts with ducat values.
#


def render_ducats(data) -> str:
    """Render the Ducats tab (surplus parts with ducat values)."""
    total_safe = data.total_ducats_safe

    sell = data.surplus_parts()

    if not sell:
        return _page(
            "Ducats",
            '<div class="flash">Nothing to sell for ducats right now '
            "\u2014 surplus Prime parts will appear here.</div>",
            "ducats",
        )

    srows = "".join(
        f"<tr><td>{_esc(part_label(item, part))}</td>"
        f'<td class="num">x{info["count"]}</td>'
        f'<td class="num">{info["ducats"]}</td>'
        f'<td class="num">{info["count"] * info["ducats"]}</td></tr>'
        for (item, part), info in sorted(
            sell.items(), key=lambda entry: part_label(*entry[0]).casefold()
        )
    )
    content = f"""<h2>Sell for Ducats</h2>
<table><thead><tr><th>Part</th><th class='num'>Qty</th>
<th class='num'>Duc</th><th class='num'>Total</th></tr></thead>
<tbody>{srows}</tbody></table>
<p><strong>Total: {total_safe:,} ducats</strong></p>"""
    return _page("Ducats", content, "ducats")


# ---------------------------------------------------------------------------
# Relics — needed part overviews
# ---------------------------------------------------------------------------
# These views show only missing Prime parts, grouped by relic age or drop
# rarity. They are Relics subtabs; the per-category views follow below.
#

#: Relic ages in display order (the DE tier codes mapped by the model).
_RELIC_AGE_ORDER = ("Lith", "Meso", "Neo", "Axi")

#: Relic drop rarities in display order.
_RELIC_RARITY_ORDER = ("Common", "Uncommon", "Rare")

#: URL slugs for the second-level overview filters.
RELIC_AGE_SLUGS = ("lith", "meso", "neo", "axi")
RELIC_RARITY_SLUGS = ("common", "uncommon", "rare")

#: Final overview group for parts that no owned relic can drop.
_NO_OWNED_RELIC_DROPS = "No owned relic drops"


def _overview_filter_tabs(base: str, slugs: tuple[str, ...]) -> list[tuple[str, str, str]]:
    """Return ``All`` plus one second-level filter tab per slug."""
    tabs = [("all", "All", base)]
    tabs.extend((slug, slug.capitalize(), f"{base}/{slug}") for slug in slugs)
    return tabs


def _ordered_group_keys(keys, preferred) -> list[str]:
    """Order group *keys* by *preferred*, then alphabetically."""
    ordered = [k for k in preferred if k in keys]
    rest = sorted(set(keys) - set(ordered))
    return ordered + rest


def _needed_drops_cell(drops) -> str:
    """Render the owned-relic drop list for one part."""
    if not drops:
        return '<span class="dim">\u2014</span>'
    return _esc(", ".join(f"{name} x{count}" for name, count, _, _ in drops))


def _needed_parts_table(rows, *, show_type: bool = False) -> str:
    """Render a missing-part table from ``(NeededPart, drops)`` rows."""
    type_head = "<th>Type</th>" if show_type else ""
    body = "".join(
        f"<tr><td>{_esc(n.part_name)}</td><td>{_esc(n.item_name)}</td>"
        f"{f'<td>{_esc(n.category)}</td>' if show_type else ''}"
        f'<td class="num">x{n.missing}</td>'
        f'<td class="num">{n.ducats or ""}</td>'
        f"<td>{_needed_drops_cell(drops)}</td></tr>"
        for n, drops in sorted(rows, key=lambda row: row[0].part_name.casefold())
    )
    return f"""<table><thead><tr><th>Part</th><th>Item</th>{type_head}<th class='num'>Need</th>
<th class='num'>Duc</th><th>Owned Relic Drops</th></tr></thead>
<tbody>{body}</tbody></table>"""


def _needed_parts_grouped(
    needed,
    group_key,
    order,
    *,
    show_type: bool = True,
    ensure: tuple[str, ...] = (),
) -> str:
    """Group missing parts by a drop attribute, filtered to that group.

    A part is repeated under every age/rarity it can drop at. Parts that no
    owned relic can drop are kept in a dedicated final group so they do not
    pollute every age/rarity filter. Standard groups in *ensure* are always
    rendered, even when empty.
    """
    groups: dict[str, list] = defaultdict(list)
    for n in needed:
        buckets: dict[str, list] = defaultdict(list)
        for drop in n.drops:
            buckets[group_key(drop)].append(drop)
        if not buckets:
            groups[_NO_OWNED_RELIC_DROPS].append((n, n.drops))
        else:
            for key, drops in buckets.items():
                groups[key].append((n, drops))

    for key in ensure:
        groups.setdefault(key, [])

    keys = _ordered_group_keys(groups, order)
    if _NO_OWNED_RELIC_DROPS in keys:
        keys.remove(_NO_OWNED_RELIC_DROPS)
        keys.append(_NO_OWNED_RELIC_DROPS)

    parts = []
    for key in keys:
        parts.append(f"<h3>{_esc(key)}</h3>")
        if groups[key]:
            parts.append(_needed_parts_table(groups[key], show_type=show_type))
        else:
            parts.append('<p class="dim">No missing parts in this group.</p>')
    return "".join(parts)


def _needed_parts_intro(needed) -> str:
    """Render the missing-part count line shared by the overview views."""
    with_relics = sum(1 for n in needed if n.drops)
    return (
        f"<p>{len(needed)} missing Prime part{'s' if len(needed) != 1 else ''}"
        f" &middot; {with_relics} can drop from an owned relic.</p>"
    )


def _needed_parts_for_group(needed, group_key, group: str, *, show_type: bool = True) -> str:
    """Render one selected age/rarity group."""
    rows = []
    for n in needed:
        drops = [drop for drop in n.drops if group_key(drop) == group]
        if drops:
            rows.append((n, drops))
    if not rows:
        return '<p class="dim">No missing parts in this group.</p>'
    return _needed_parts_table(rows, show_type=show_type)


def _render_needed_overview(
    needed,
    active: str,
    title: str,
    body: str,
    note: str = "",
    *,
    filter_tabs: list[tuple[str, str, str]] | None = None,
    active_filter: str | None = None,
) -> str:
    """Wrap a grouped needed-parts overview in the Relics shell."""
    bar = _subtab_bar(relic_category_tabs(needed), active)
    if filter_tabs is not None and active_filter is not None:
        bar += _subtab_bar(filter_tabs, active_filter)

    if not needed:
        content = (
            bar + '<div class="flash">No Prime parts are missing \u2014 you have every part '
            "needed for the Prime items in your crafting plans.</div>"
        )
        return _page(title, content, "relics")
    content = bar + "<h2>Missing Prime Parts</h2>" + _needed_parts_intro(needed) + note + body
    return _page(title, content, "relics")


def render_relics_age(needed, group_slug: str | None = None) -> str:
    """Render missing Prime parts grouped by owned-relic age."""

    def group_key(drop) -> str:
        return drop[2] or "Unknown age"

    if group_slug:
        group = group_slug.capitalize()
        body = _needed_parts_for_group(needed, group_key, group)
        title = f"Relics \u2014 By Relic Age \u2014 {group}"
    else:
        body = _needed_parts_grouped(needed, group_key, _RELIC_AGE_ORDER)
        title = "Relics \u2014 By Relic Age"
    note = (
        '<p class="dim">Parts appear under every relic age that can drop them; '
        "each drop list is filtered to that age. Parts with no owned relic drop "
        "are listed separately at the end.</p>"
    )
    return _render_needed_overview(
        needed,
        "age",
        title,
        body,
        note,
        filter_tabs=_overview_filter_tabs("/relics/age", RELIC_AGE_SLUGS),
        active_filter=group_slug or "all",
    )


def render_relics_rarity(needed, group_slug: str | None = None) -> str:
    """Render missing Prime parts grouped by owned-relic drop rarity."""

    def group_key(drop) -> str:
        return drop[3] or "Unknown rarity"

    if group_slug:
        group = group_slug.capitalize()
        body = _needed_parts_for_group(needed, group_key, group)
        title = f"Relics \u2014 By Rarity \u2014 {group}"
    else:
        body = _needed_parts_grouped(
            needed,
            group_key,
            _RELIC_RARITY_ORDER,
            ensure=_RELIC_RARITY_ORDER,
        )
        title = "Relics \u2014 By Rarity"
    note = (
        '<p class="dim">Parts appear under every drop rarity across your owned '
        "relics; each drop list is filtered to that rarity. Parts with no owned "
        "relic drop are listed separately at the end.</p>"
    )
    return _render_needed_overview(
        needed,
        "rarity",
        title,
        body,
        note,
        filter_tabs=_overview_filter_tabs("/relics/rarity", RELIC_RARITY_SLUGS),
        active_filter=group_slug or "all",
    )


def render_relics_needed(needed, category_slug: str) -> str:
    """Render one needed-drops category (missing parts + owned relic drops)."""
    items = [n for n in needed if relic_category_slug(n.category) == category_slug]
    label = items[0].category if items else category_slug

    def _drops_cell(part) -> str:
        if not part.drops:
            return "—"
        return _esc(", ".join(f"{name} x{count}" for name, count, _, _ in part.drops))

    parts = []
    if items:
        rows = "".join(
            f"<tr><td>{_esc(n.part_name)}</td><td>{_esc(n.item_name)}</td>"
            f'<td class="num">x{n.missing}</td>'
            f'<td class="num">{n.ducats or ""}</td>'
            f"<td>{_drops_cell(n)}</td></tr>"
            for n in sorted(items, key=lambda part: part.part_name.casefold())
        )
        parts.append(f"""<h2>{_esc(label)} &mdash; Needed Prime Parts</h2>
<table><thead><tr><th>Part</th><th>Item</th><th class='num'>Need</th>
<th class='num'>Duc</th><th>Owned Relic Drops</th></tr></thead>
<tbody>{rows}</tbody></table>""")
    else:
        parts.append('<p class="green">No missing parts in this category.</p>')

    content = _subtab_bar(relic_category_tabs(needed), category_slug) + "".join(parts)
    return _page(f"Relics — {label}", content, "relics")


def render_relics_safe(needed, relics) -> str:
    """Render the Relics — Safe-to-Spam view (relics safe to crack)."""
    parts = []

    safe = sorted(
        (r for r in relics if r.safe and r.count > 0),
        key=lambda relic: relic.name.casefold(),
    )
    if safe:
        rows = "".join(
            f"<tr><td>{_esc(r.name)}</td><td>{_esc(r.tier)}</td>"
            f'<td class="num">{r.count}</td>'
            f"<td>{'Yes' if r.vaulted else 'No'}</td></tr>"
            for r in safe
        )
        parts.append(f"""<h2>Safe-to-Spam Relics</h2>
<table><thead><tr><th>Relic</th><th>Tier</th><th class='num'>Count</th>
<th>Vaulted</th></tr></thead>
<tbody>{rows}</tbody></table>
<p>{len(safe)} relic{"s" if len(safe) != 1 else ""} safe to spam.</p>""")
    else:
        parts.append('<div class="flash">No relics are safe to spam yet.</div>')

    content = _subtab_bar(relic_category_tabs(needed), "safe") + "".join(parts)
    return _page("Relics — Safe to Spam", content, "relics")


# ---------------------------------------------------------------------------
# Craft
# ---------------------------------------------------------------------------
# Item lookup with search form + expandable crafting trees per result.
#


def render_craft(query: str = "", error: str | None = None) -> str:
    """Render the Craft tab with the search form and an optional error message."""
    error_html = f'<p class="red">{html.escape(error)}</p>' if error else ""
    content = (
        _subtab_bar(_CRAFT_SUBTABS, "search")
        + f"""
<form method="get" action="/craft" style="margin-bottom:16px">
  <input type="text" name="q" placeholder="Search items..."
         value="{html.escape(query, quote=True)}" style="width:300px">
  <button type="submit">Search</button>
</form>{error_html}"""
    )
    return _page("Craft", content, "craft")


def render_craft_wishlist() -> str:
    """Render the localStorage-backed wishlist and its live materials table."""
    content = (
        _subtab_bar(_CRAFT_SUBTABS, "wishlist")
        + '<p id="wishlist-status" class="dim" role="status" aria-live="polite"></p>'
        + '<div id="wishlist-content"></div>'
    )
    return _page("Craft — Wishlist", content, "craft", _WISHLIST_JS)


def render_craft_result(
    query: str,
    plans: list,
    owned_relic_drops=None,
    item_unique_names: list[str] | None = None,
) -> str:
    """Render search results as expandable crafting trees with summaries."""
    lines = []
    query_norm = query.strip().lower()
    item_unique_names = item_unique_names or []
    for index, plan in enumerate(plans):
        exact = plan.name.lower() == query_norm
        tree = _tree_html(plan.tree)
        wishlist_button = ""
        if index < len(item_unique_names):
            item_id = html.escape(item_unique_names[index], quote=True)
            item_name = html.escape(plan.name, quote=True)
            label = f"Add {item_name} to wishlist"
            wishlist_button = (
                '<button type="button" class="wishlist-toggle craft-wishlist-toggle" '
                f'data-wishlist-item="{item_id}" data-wishlist-name="{item_name}" '
                f'aria-pressed="false" aria-label="{label}" title="{label}">+</button>'
            )
        summary = _craft_summary_html(
            plan.requirements,
            plan.craftables,
            owned_relic_drops,
        )
        lines.append(
            f"""<div class="craft-result">
<details{" open" if exact else ""}>
<summary style="font-size:1rem">{_esc(plan.name)}
<span class="dim">({_esc(plan.category)})</span>{wishlist_button}</summary>
<div class="tree">{tree}</div>
{summary}</details></div>"""
        )

    content = (
        _subtab_bar(_CRAFT_SUBTABS, "search")
        + f"""
<form method="get" action="/craft" style="margin-bottom:16px">
  <input type="text" name="q" placeholder="Search items..."
         value="{html.escape(query, quote=True)}" style="width:300px">
  <button type="submit">Search</button>
</form>
<p id="wishlist-status" class="dim" role="status" aria-live="polite"></p>
<div>{"".join(lines)}</div>"""
    )
    return _page(f"Craft: {query}", content, "craft", _WISHLIST_JS)


# ---------------------------------------------------------------------------
# Weapon Chains
# ---------------------------------------------------------------------------
# Lists weapon upgrade chains whose final weapon is not yet owned, with
# expandable crafting trees and aggregated requirements.
#


def render_weapon_chains(
    chain_views: list,
    all_requirements: dict,
    all_craftables: dict,
    shown: int,
    owned_relic_drops=None,
) -> str:
    """Render the Weapon Chains tab from prepared chain view models."""
    if shown == 0:
        return _page(
            "Weapon Chains",
            """
<div class="flash">No unowned weapon chains found!</div>""",
            "weapon-chains",
        )

    parts = [f"<p>{shown} chain{'s' if shown != 1 else ''} with unowned final weapons.</p>"]
    for names, plan in chain_views:
        tree = _tree_html(plan.tree)
        parts.append(
            f"""<details>
<summary>{_esc(" → ".join(names))}</summary>
<div class="tree">{tree}</div>
{_craft_summary_html(plan.requirements, plan.craftables, owned_relic_drops)}</details>"""
        )

    parts.append(_craft_summary_html(all_requirements, all_craftables, owned_relic_drops))
    return _page("Weapon Chains", "".join(parts), "weapon-chains")


# ---------------------------------------------------------------------------
# Mastery
# ---------------------------------------------------------------------------
# Mirrors the CLI mastery report, split into subtabs: Unmastered Owned Items
# (tiered), Ready to Build, and Missing Parts (tiered).
# All lists are derived from masterable items. The summary is shown below the
# subtab bar.
#


def _mastery_table(rows, link_craft: bool = False) -> str:
    """Render one Item / Category / MR / Source table.

    When *link_craft* is true each item name links to its crafting breakdown
    on the Craft tab.
    """

    def _name_cell(row) -> str:
        name = html.escape(row.name)
        if not link_craft:
            return name
        href = html.escape(f"/craft?q={quote_plus(row.name)}", quote=True)
        return f'<a href="{href}">{name}</a>'

    def _wishlist_cell(row) -> str:
        unique_name = getattr(row, "unique_name", "")
        if not unique_name:
            return '<td class="wishlist-column"></td>'
        item_id = html.escape(unique_name, quote=True)
        item_name = html.escape(row.name, quote=True)
        label = f"Add {item_name} to wishlist"
        return (
            '<td class="wishlist-column"><button type="button" class="wishlist-toggle" '
            f'data-wishlist-item="{item_id}" data-wishlist-name="{item_name}" '
            f'aria-pressed="false" aria-label="{label}" title="{label}">+</button></td>'
        )

    body = "".join(
        f"<tr><td>{_name_cell(row)}</td>"
        f"<td>{html.escape(row.category)}</td>"
        f'<td class="num">{row.mr:,}</td>'
        f"<td>{html.escape(row.source)}</td>{_wishlist_cell(row)}</tr>"
        for row in sorted(rows, key=lambda row: row.name.casefold())
    )
    return f"""<table><thead><tr><th>Item</th><th>Category</th>
<th class='num'>MR</th><th>Source</th><th class="wishlist-column">Wishlist</th></tr></thead>
<tbody>{body}</tbody></table>"""


def _mastery_summary(report) -> str:
    """Render the shared progression summary shown below every subtab."""
    owned_items, ready_to_build, missing_parts = report.sections
    blueprint_owned = len(report.blueprint_owned_rows)
    return f"""<h2>Summary</h2>
<p>{report.mastered:,} / {report.total:,} masterable items mastered
   ({report.percent}%)</p>
<p>{owned_items.count} unmastered owned
   &middot; {ready_to_build.count + blueprint_owned} blueprints owned
   &middot; {max(0, missing_parts.count - blueprint_owned)} missing parts
   &middot; {report.remaining} remaining</p>
<p>~{report.total_mr:,} MR available from unmastered items</p>"""


def _mastery_section_body(section, *, rows=None, description: str | None = None) -> str:
    """Render one mastery section, optionally grouped by farming tier."""
    display_rows = section.rows if rows is None else rows
    if not display_rows:
        return '<div class="flash">No items in this section.</div>'

    parts = []
    desc = section.desc if description is None else description
    if desc:
        parts.append(f'<p class="dim">{html.escape(desc)}</p>')
    parts.append(
        f"<p>{len(display_rows)} item{'s' if len(display_rows) != 1 else ''} "
        f"&mdash; ~{sum(row.mr for row in display_rows):,} MR</p>"
    )

    if not section.group_by_tier:
        parts.append(_mastery_table(display_rows, link_craft=section.link_craft))
        return "".join(parts)

    for group in section.tier_groups:
        group_rows = [row for row in group.rows if row in display_rows]
        if not group_rows:
            continue
        parts.append(f"<h3>{html.escape(group.label)}</h3>")
        if group.desc:
            parts.append(f'<p class="dim">{html.escape(group.desc)}</p>')
        parts.append(
            f"<p>{len(group_rows)} item{'s' if len(group_rows) != 1 else ''} "
            f"&mdash; ~{sum(row.mr for row in group_rows):,} MR</p>"
        )
        parts.append(_mastery_table(group_rows, link_craft=section.link_craft))
    return "".join(parts)


def _mastery_page(report, active: str, title: str, body: str) -> str:
    """Wrap a mastery subtab in the subtab bar and shared summary."""
    content = _subtab_bar(_MASTERY_SUBTABS, active) + _mastery_summary(report) + body
    return _page(title, content, "mastery", _WISHLIST_JS)


def render_mastery_owned_items(report) -> str:
    """Render the Unmastered Owned Items subtab."""
    body = f"<h2>Unmastered Owned Items</h2>{_mastery_section_body(report.sections[0])}"
    return _mastery_page(report, "owned-items", "Mastery — Unmastered Owned Items", body)


def render_mastery_ready(report) -> str:
    """Render items with owned blueprints and any materials still to farm."""
    section = report.sections[1]
    listed_rows = section.rows + report.blueprint_owned_rows
    if listed_rows:
        body = "<h2>Ready to Build</h2>" + _mastery_section_body(
            section,
            rows=listed_rows,
            description="All blueprints are owned; any missing materials are listed below.",
        )
    else:
        body = '<div class="flash">No items have all their blueprints yet.</div>'
    if report.material_totals:
        rows = "".join(
            f"<tr><td>{html.escape(row.material)}</td>"
            f'<td class="num">{row.needed}</td>'
            f'<td class="num">{row.owned}</td>'
            f'<td class="num red">{row.missing}</td></tr>'
            for row in sorted(report.material_totals, key=lambda row: row.material.casefold())
        )
        body += f"""<h2>Missing Materials to Farm</h2>
<p class="dim">Totals combine all items on this list; owned materials are counted once.</p>
<table><thead><tr><th>Material</th><th class='num'>Needed</th>
<th class='num'>Owned</th><th class='num'>To Farm</th></tr></thead><tbody>{rows}</tbody></table>"""
    return _mastery_page(report, "ready", "Mastery — Ready to Build", body)


def render_mastery_missing_parts(report) -> str:
    """Render the Missing Parts subtab (not ready to build)."""
    blueprint_owned_names = {row.name for row in report.blueprint_owned_rows}
    section = report.sections[2]
    remaining_rows = [row for row in section.rows if row.name not in blueprint_owned_names]
    body = f"<h2>Missing Parts</h2>{_mastery_section_body(section, rows=remaining_rows)}"
    return _mastery_page(report, "missing-parts", "Mastery — Missing Parts", body)


# ---------------------------------------------------------------------------
# Mods
# ---------------------------------------------------------------------------
# Mirrors the CLI missing-mods report: category summary plus per-category
# tables with rarity and acquisition hints.
#


def render_mods(report) -> str:
    """Render the Mods tab (category summary + missing mods per category)."""
    parts = [
        f"""<h2>Summary</h2>
<p>Owned: {report.owned_unique:,} unique mods
   ({report.total_copies:,} total copies)</p>
<p>Missing: {report.total_missing:,} mods
   <span class="dim">(excluding rivens, focus, transmutation)</span></p>"""
    ]

    if not report.categories:
        parts.append('<p class="green">You have all mods!</p>')
        return _page("Mods", "".join(parts), "mods")

    summary_rows = "".join(
        f"<tr><td>{html.escape(cat.name)}</td>"
        f'<td class="num">{cat.owned}</td>'
        f'<td class="num">{cat.missing}</td></tr>'
        for cat in sorted(report.categories, key=lambda c: c.name.casefold())
    )
    parts.append(f"""<h2>Missing Mods by Category</h2>
<table><thead><tr><th>Category</th><th class='num'>Owned</th>
<th class='num'>Missing</th></tr></thead><tbody>{summary_rows}</tbody></table>""")

    for cat in report.categories:
        rows = "".join(
            f"<tr><td>{html.escape(row.name)}</td>"
            f"<td>{html.escape(row.rarity)}</td>"
            f"<td>{html.escape(row.source)}</td></tr>"
            for row in sorted(cat.rows, key=lambda row: row.name.casefold())
        )
        parts.append(f"""<details>
<summary>{html.escape(cat.name)}
  <span class="dim">({cat.missing} missing)</span></summary>
<table><thead><tr><th>Mod</th><th>Rarity</th><th>Source</th></tr></thead>
<tbody>{rows}</tbody></table></details>""")

    return _page("Mods", "".join(parts), "mods")


# ---------------------------------------------------------------------------
# Cleanup
# ---------------------------------------------------------------------------
# Three sub-views:
#   Re-Buyable — market-rebuyable equipment safe to sell.
#   Prime Variant — non-Prime items whose Prime variant is already owned.
#   Excess — blueprints/components whose every crafting path is covered.
#


def render_cleanup_rebuy(sellable) -> str:
    """Render Cleanup — Re-Buyable sub-view (market-rebuyable equipment safe to sell)."""
    parts = []

    if sellable:
        rows = "".join(
            f"<tr><td>{_esc(s.name)}</td><td>{_esc(s.category)}</td>"
            f"<td>{_esc(s.buy_type)}</td>"
            f"<td>{_esc(s.rare_component) if s.rare_component else '—'}</td></tr>"
            for s in sorted(sellable, key=lambda item: item.name.casefold())
        )
        parts.append(f"""<h2>Market Re-Buyable Equipment (safe to sell)</h2>
<p class="dim" style="margin:-4px 0 8px;font-size:0.8rem">
Includes items that only craft into equipment you already own.</p>
<table><thead><tr><th>Name</th><th>Category</th><th>Buy Type</th>
<th>Rarest Material</th></tr></thead>
<tbody>{rows}</tbody></table>""")

    if not parts:
        parts.append('<p class="green">Nothing to clean up!</p>')

    content = _subtab_bar(_CLEANUP_SUBTABS, "rebuy") + "".join(parts)
    return _page("Cleanup — Re-Buyable", content, "cleanup")


def render_cleanup_sell(owned_prime_pairs) -> str:
    """Render Cleanup — Prime Variant sub-view (non-Prime items with owned Prime)."""
    parts = []

    if owned_prime_pairs:
        rows = "".join(
            f"<tr><td>{_esc(name)}</td><td>{_esc(cat)}</td><td>{_esc(prime_name)}</td></tr>"
            for name, cat, prime_name in sorted(owned_prime_pairs, key=lambda x: x[0].casefold())
        )
        parts.append(f"""<h2>Items to Sell (Own Prime Variant)</h2>
<table><thead><tr><th>Item</th><th>Category</th><th>Prime Variant</th></tr></thead>
<tbody>{rows}</tbody></table>""")

    if not parts:
        parts.append('<p class="green">Nothing to clean up!</p>')

    content = _subtab_bar(_CLEANUP_SUBTABS, "sell") + "".join(parts)
    return _page("Cleanup — Prime Variant", content, "cleanup")


def render_cleanup_excess(excess_items) -> str:
    """Render Cleanup — Excess sub-view (blueprints/components with all paths covered)."""
    parts = []

    if excess_items:
        rows = "".join(
            f"<tr><td>{_esc(e.name)}</td><td>{_esc(e.item_type)}</td>"
            f'<td class="num">{e.owned}</td>'
            f'<td class="num">{e.sell}</td>'
            f"<td>{_esc(e.builds)}</td></tr>"
            for e in sorted(excess_items, key=lambda item: item.name.casefold())
        )
        parts.append(f"""<h2>Excess Blueprints &amp; Components</h2>
<p class="dim" style="margin:-4px 0 8px;font-size:0.8rem">
These items only craft into equipment you already own — safe to sell.</p>
<table><thead><tr><th>Name</th><th>Type</th><th class='num'>Owned</th>
<th class='num'>Sell</th><th>Crafts Into</th></tr></thead>
<tbody>{rows}</tbody></table>""")

    if not parts:
        parts.append('<p class="green">No excess items found!</p>')

    content = _subtab_bar(_CLEANUP_SUBTABS, "excess") + "".join(parts)
    return _page("Cleanup — Excess", content, "cleanup")
