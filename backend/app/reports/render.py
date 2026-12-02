"""HTML export. Self-contained (inline CSS, no scripts, no external requests). All text is escaped."""
from __future__ import annotations

from html import escape
from typing import Any

CSS = """
:root{color-scheme:light dark;--bg:#fff;--ink:#1a1d23;--muted:#5b6270;--line:#d9dde4;--accent:#1d4ed8;--warn:#fef3c7;--warn-ink:#78350f}
@media (prefers-color-scheme:dark){:root{--bg:#14171c;--ink:#e8eaee;--muted:#a3aab8;--line:#2e343e;--accent:#8ab4ff;--warn:#3a2f10;--warn-ink:#fde68a}}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 system-ui,sans-serif}
main{max-width:52rem;margin:0 auto;padding:1.5rem 1rem 3rem}
h1{font-size:1.6rem;margin:.2rem 0}h2{font-size:1.15rem;margin:2rem 0 .5rem;border-bottom:1px solid var(--line);padding-bottom:.25rem}
.banner{background:var(--warn);color:var(--warn-ink);padding:.75rem 1rem;border-radius:.5rem;margin:1rem 0}
ul{padding-left:1.2rem}li{margin:.35rem 0}
.kind{font-size:.75rem;color:var(--muted);border:1px solid var(--line);border-radius:.25rem;padding:0 .3rem;margin-right:.35rem}
.refs{font-size:.8rem;color:var(--muted)}.refs a{color:var(--accent)}
table{border-collapse:collapse;width:100%;font-size:.9rem}td,th{border-bottom:1px solid var(--line);padding:.3rem .4rem;text-align:left;vertical-align:top}
@media print{body{font-size:12pt}.banner{border:1px solid #000}}
"""


def _stmt(s: dict[str, Any]) -> str:
    refs = ""
    if s["evidence_ids"]:
        refs = ' <span class="refs">[' + ", ".join(f'<a href="#{escape(e)}">{escape(e)}</a>' for e in s["evidence_ids"]) + "]</span>"
    return f'<li><span class="kind">{escape(s["kind"])}</span>{escape(s["text"])}{refs}</li>'


def render_html(report: dict[str, Any]) -> str:
    n = report["narrative"]
    parts = [
        f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<title>Investigation report {escape(report["report_id"])}</title><style>{CSS}</style></head><body><main>',
        f'<h1>Investigation report {escape(report["report_id"])}</h1>',
        f'<p>Account {escape(report["account_id"])} &middot; generated {escape(report["created_at"])}</p>',
        f'<div class="banner" role="note"><strong>Human review required.</strong> {escape(report["notice"])}</div>',
        f'<h2>Summary ({"language-model narrative, validated against the evidence" if n["source"] == "llm" else "template"})</h2><ul>',
        *[_stmt(s) for s in n["statements"]], "</ul>",
    ]
    for sec in report["sections"]:
        parts.append(f'<h2>{sec["number"]}. {escape(sec["title"])}</h2>')
        if sec["key"] == "analyst":
            a = report["analyst_assessment"]
            parts.append("<ul>" + "".join(_stmt(s) for s in sec["statements"]) + "</ul>")
            parts.append("<table><tr><th>Decision</th><td>" + escape(str(a["decision"] or "—")) + "</td></tr><tr><th>Rationale</th><td>" + escape(str(a["rationale"] or "—"))
                         + "</td></tr><tr><th>Reviewed by</th><td>" + escape(str(a["reviewed_by"] or "—")) + "</td></tr></table>")
        else:
            parts.append("<ul>" + "".join(_stmt(s) for s in sec["statements"]) + "</ul>")
    parts.append("<h2>Evidence index</h2><table><tr><th>Id</th><th>Kind</th><th>Statement</th></tr>")
    for e in report["evidence"]:
        parts.append(f'<tr id="{escape(e["evidence_id"])}"><td>{escape(e["evidence_id"])}</td><td>{escape(e["kind"])}</td><td>{escape(e["statement"])}</td></tr>')
    parts.append("</table></main></body></html>")
    return "".join(parts)
