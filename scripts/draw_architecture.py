"""Draw project architecture, data lineage, and technology logos as self-contained SVG assets."""
from html import escape
from pathlib import Path
import re
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "docs/assets"
ICONS = ASSETS / "icons"
NS = "{http://www.w3.org/2000/svg}"
# Serialize icon children with the SVG default namespace (no `ns0:` prefixes),
# otherwise the paths turn into inert unknown elements when the SVG is inlined.
ET.register_namespace("", "http://www.w3.org/2000/svg")


def logo(name, x, y, size=58, suffix=""):
    root = ET.fromstring((ICONS / (name + ".svg")).read_text(encoding="utf-8"))
    vb = [float(v) for v in root.attrib.get("viewBox", "0 0 128 128").split()]
    scale = size / max(vb[2], vb[3])
    prefix = name + suffix + "_"
    for element in root.iter():
        if "id" in element.attrib:
            element.attrib["id"] = prefix + element.attrib["id"]
        for key, value in list(element.attrib.items()):
            value = re.sub(r"url\(#([^)]*)\)", lambda m: "url(#" + prefix + m.group(1) + ")", value)
            if key.endswith("href") and value.startswith("#"):
                value = "#" + prefix + value[1:]
            element.attrib[key] = value
    children = "".join(
        ET.tostring(e, encoding="unicode")
        for e in root
        if e.tag not in (NS + "metadata", NS + "title")
    )
    color = {"dbt": "#FF694B", "binance": "#E4AE00"}.get(name, "none")
    dx = x + (size - vb[2] * scale) / 2
    dy = y + (size - vb[3] * scale) / 2
    return (
        f'<g fill="{color}" transform="translate({dx:.3f} {dy:.3f}) '
        f'scale({scale:.5f}) translate({-vb[0]} {-vb[1]})">{children}</g>'
    )


def text(x, y, value, size=20, color="#15324D", weight=400, anchor="start"):
    return (
        f'<text x="{x}" y="{y}" fill="{color}" '
        f'font-family="Segoe UI,Arial,sans-serif" font-size="{size}" '
        f'font-weight="{weight}" text-anchor="{anchor}">{escape(value)}</text>'
    )


def rect(x, y, w, h, color="white", stroke="#DCE5EE", radius=18):
    return (
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" '
        f'rx="{radius}" fill="{color}" stroke="{stroke}" stroke-width="1.5"/>'
    )


def pill(x, y, w, h, label, bg="#EAF0F7", color="#15324D", stroke="none", size=14):
    return (
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{h // 2}" '
        f'fill="{bg}" stroke="{stroke}" stroke-width="1"/>'
        + text(x + w / 2, y + h / 2 + size * 0.34, label, size=size, color=color, weight=700, anchor="middle")
    )


def arrow(x1, y1, x2, y2, dashed=False, color="#71869B"):
    dash = 'stroke-dasharray="7 7"' if dashed else ""
    return (
        f'<path d="M{x1},{y1} L{x2},{y2}" fill="none" stroke="{color}" '
        f'stroke-width="2.5" {dash} marker-end="url(#arrow)"/>'
    )


def poly_arrow(points, dashed=False, color="#71869B"):
    dash = 'stroke-dasharray="7 7"' if dashed else ""
    d = "M" + " L".join(f"{px},{py}" for px, py in points)
    return (
        f'<path d="{d}" fill="none" stroke="{color}" '
        f'stroke-width="2.2" {dash} marker-end="url(#arrow)"/>'
    )


def header(width, height, title, description):
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
        f'<title>{escape(title)}</title><desc>{escape(description)}</desc>',
        '<defs><marker id="arrow" markerWidth="9" markerHeight="9" refX="8" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8" fill="none" stroke="#71869B" stroke-width="1.4"/></marker></defs>',
        f'<rect width="{width}" height="{height}" fill="#F4F7FB"/>',
    ]


def draw_architecture():
    s = header(
        1920,
        1020,
        "Crypto Market ELT architecture",
        "All Binance Spot tickers to immutable Bronze, typed Silver, Gold star schema, tested GA and Streamlit.",
    )
    s += [
        text(60, 82, "CRYPTO MARKET / DATA PLATFORM", 38, weight=700),
        text(60, 125, "All Binance Spot tickers · Immutable batches · Tested analytics · Streamlit", 22, "#60778D"),
    ]
    s += [
        rect(310, 170, 1240, 108, "#FFFFFF"),
        logo("airflow", 334, 191, 60),
        text(414, 215, "Apache Airflow", 25, weight=700),
        text(414, 249, "Hourly schedule · retries · one active run", 19, "#60778D"),
        logo("dbt", 1117, 195, 50),
        text(1185, 215, "dbt", 25, weight=700),
        text(1185, 249, "Build + quality checks", 19, "#60778D"),
        arrow(415, 278, 415, 386, True),
        arrow(1170, 278, 1170, 345, True),
    ]
    s += [
        rect(565, 317, 985, 397, "#EAF0F7", "#D4DFEA"),
        logo("postgresql", 589, 335, 38),
        text(640, 364, "POSTGRESQL WAREHOUSE", 20, weight=700),
        text(1523, 364, "Medallion + GA", 18, "#60778D", anchor="end"),
    ]
    s += [
        rect(60, 386, 210, 268),
        logo("binance", 134, 411, 62),
        text(165, 512, "BINANCE SPOT", 22, weight=700, anchor="middle"),
        text(165, 550, "24h ticker / all", 18, "#60778D", anchor="middle"),
        text(165, 582, "exchangeInfo", 18, "#60778D", anchor="middle"),
        text(165, 619, "Public REST API", 16, "#60778D", anchor="middle"),
        rect(310, 386, 210, 268),
        logo("python", 384, 411, 62),
        text(415, 512, "INGESTION", 22, weight=700, anchor="middle"),
        text(415, 550, "Capture all rows", 18, "#60778D", anchor="middle"),
        text(415, 582, "Batch transaction", 18, "#60778D", anchor="middle"),
        text(415, 619, "requests + psycopg2", 16, "#60778D", anchor="middle"),
        arrow(270, 520, 305, 520),
        arrow(520, 520, 585, 520),
    ]
    stages = [
        (590, 190, "01", "BRONZE", "#B67437", "#FFF8EF", ["Raw ticker JSON", "Exchange metadata", "Batch manifest"]),
        (820, 190, "02", "SILVER", "#76899B", "#F8FAFC", ["Typed all-ticker rows", "Eligibility + reasons", "Millisecond time"]),
        (1050, 190, "03", "GOLD", "#B88C13", "#FFFBEB", ["Pair dimension", "Snapshot fact", "Stable batch keys"]),
        (1280, 245, "04", "GA / ANALYTICS", "#0D9488", "#EDFCF8", ["Market overview", "Latest tickers", "Symbol history"]),
    ]
    for x, w, number, title, color, bg, lines in stages:
        s += [
            rect(x, 386, w, 268, bg, "#D6E1EA"),
            text(x + 20, 426, number, 19, color, 700),
            text(x + 20, 468, title, 20 if w == 190 else 22, color, 700),
        ]
        for i, line in enumerate(lines):
            s.append(text(x + 20, 515 + i * 34, line, 16, "#526B80"))
    for start, end in [(780, 815), (1010, 1045), (1240, 1275)]:
        s.append(arrow(start, 520, end, 520))
    s += [
        text(
            604,
            689,
            "GA candidate → tests pass → atomic publish; failed runs preserve the last successful GA release.",
            17,
            "#526B80",
        )
    ]
    s += [
        rect(1600, 386, 260, 268),
        logo("streamlit", 1699, 411, 62),
        text(1730, 512, "STREAMLIT", 23, "#15324D", weight=700, anchor="middle"),
        text(1730, 550, "Market snapshot", 18, "#60778D", anchor="middle"),
        text(1730, 582, "History + coverage", 18, "#60778D", anchor="middle"),
        text(1730, 619, "Reads published GA", 16, "#60778D", anchor="middle"),
        arrow(1550, 520, 1595, 520),
    ]
    s += [
        rect(60, 768, 1800, 160),
        logo("docker", 87, 802, 69),
        text(178, 818, "Docker Compose", 23, weight=700),
        text(178, 857, "Airflow services + PostgreSQL", 19, "#60778D"),
        logo("githubactions", 690, 808, 58),
        text(770, 818, "GitHub Actions", 23, weight=700),
        text(770, 857, "Lint + unit tests + PostgreSQL integration", 19, "#60778D"),
        rect(1325, 798, 505, 100, "#F0FAF7", "#CFEDE2"),
        text(1350, 830, "QUALITY CONTRACT", 17, "#0D9488", 700),
        text(1350, 864, "Coverage · grain · ranges · freshness", 18, "#526B80"),
        text(60, 977, "24h metrics are rolling windows. Do not sum them across time or mix quote currencies.", 19, "#60778D"),
        "</svg>",
    ]
    (ASSETS / "architecture.svg").write_text("\n".join(s), encoding="utf-8")


def draw_data_lineage():
    s = header(
        1920,
        1080,
        "Crypto ELT end-to-end data lineage",
        "Table, key, and quality-gate lineage from Binance Spot API through Bronze, Silver, Gold, GA candidate, and GA to Streamlit.",
    )
    s += [
        text(60, 74, "END-TO-END DATA LINEAGE", 36, weight=700),
        text(60, 112, "Table, grain, key derivation, and release gate from Binance Spot REST API to Streamlit", 20, "#60778D"),
    ]

    # Stage header badges
    cols = [
        (55, 250, "01 · SOURCE", "#9A6B00", "#FFF9E6"),
        (345, 275, "02 · BRONZE (RAW)", "#B67437", "#FFF5EA"),
        (660, 275, "03 · SILVER (STAGING)", "#5B7083", "#F1F5F9"),
        (975, 275, "04 · GOLD (STAR SCHEMA)", "#A1780A", "#FEF9E7"),
        (1290, 290, "05 · GA CANDIDATE + GATE", "#0F766E", "#E6FAF5"),
        (1620, 245, "06 · GA → STREAMLIT", "#0D9488", "#E6FAF5"),
    ]
    for x, w, label, fg, bg in cols:
        s.append(pill(x, 140, w, 34, label, bg=bg, color=fg, stroke="#D4DFEA", size=14))

    def table_card(x, y, w, h, title, grain, rows, accent="#15324D", bg="#FFFFFF", stroke="#D4DFEA"):
        out = [
            rect(x, y, w, h, color=bg, stroke=stroke, radius=14),
            rect(x, y, w, 40, color=accent, stroke=accent, radius=14),
            f'<rect x="{x}" y="{y + 24}" width="{w}" height="16" fill="{accent}"/>',
            text(x + 14, y + 27, title, size=15, color="#FFFFFF", weight=700),
            text(x + 14, y + 63, grain, size=13, color="#526B80", weight=700),
            f'<line x1="{x + 14}" y1="{y + 74}" x2="{x + w - 14}" y2="{y + 74}" stroke="#E5ECF3" stroke-width="1.2"/>',
        ]
        for i, line in enumerate(rows):
            out.append(text(x + 14, y + 98 + i * 24, line, size=13.5, color="#2C465E"))
        return out

    # 01 SOURCE
    s += [rect(55, 195, 250, 74, "#FFFFFF", "#D4DFEA", 14), logo("binance", 72, 212, 38),
          text(124, 228, "Binance Spot API", 17, weight=700),
          text(124, 251, "ingest_market_data.py", 13, "#60778D")]
    s += table_card(55, 295, 250, 235, "GET /api/v3/ticker/24hr", "Grain: all returned Spot pairs",
                    ["symbol, lastPrice, openPrice", "priceChange, changePercent", "highPrice, lowPrice, count", "volume, quoteVolume", "openTime, closeTime (ms)"],
                    accent="#C48B00")
    s += table_card(55, 560, 250, 185, "GET /api/v3/exchangeInfo", "Grain: Spot symbol metadata",
                    ["symbol (match key)", "baseAsset, quoteAsset", "status (TRADING / ...)", "isSpotTradingAllowed"],
                    accent="#C48B00")

    # 02 BRONZE
    s += [rect(345, 195, 275, 74, "#FFFFFF", "#D4DFEA", 14), logo("python", 362, 212, 38),
          text(414, 228, "Atomic Batch Load", 17, weight=700),
          text(414, 251, "Immutable per run_id", 13, "#60778D")]
    s += table_card(345, 295, 275, 240, "bronze.raw_crypto_tickers", "PK: (symbol, batch_id)",
                    ["raw_payload (JSONB)", "metadata_payload (JSONB)", "batch_timestamp (UTC)", "ingested_at (shared batch ts)", "ON CONFLICT DO NOTHING"],
                    accent="#B67437", bg="#FFFDF9")
    s += table_card(345, 565, 275, 180, "bronze.ingestion_batches", "PK: batch_id (manifest)",
                    ["batch_timestamp, captured_at", "ticker_count > 0", "Committed in same TX", "Freshness: 75m warn / 120m err"],
                    accent="#B67437", bg="#FFFDF9")

    # 03 SILVER
    s += [rect(660, 195, 275, 74, "#FFFFFF", "#D4DFEA", 14), logo("dbt", 677, 215, 34),
          text(725, 228, "dbt Staging Model", 17, weight=700),
          text(725, 251, "Typed + eligibility flag", 13, "#60778D")]
    s += table_card(660, 295, 275, 450, "silver.stg_crypto_tickers", "Grain: (symbol, batch_id)",
                    ["base_asset, quote_asset", "trading_status, is_spot_allowed", "numeric prices & 24h volumes", "bigint trade_count_24h", "window_open_ts, snapshot_ts (ms)", "------------------------------", "is_analytics_eligible (boolean)", "exclusion_reason:", "  missing_metadata | inactive", "  nonpositive_price | no_activity", "------------------------------", "Tests: grain=1, manifest match", "Tests: non-negative & bounds"],
                    accent="#5B7083", bg="#F8FAFC")

    # 04 GOLD
    s += [rect(975, 195, 275, 74, "#FFFFFF", "#D4DFEA", 14), logo("postgresql", 992, 212, 38),
          text(1044, 228, "dbt Star Schema", 17, weight=700),
          text(1044, 251, "Dimension + Snapshot Fact", 13, "#60778D")]
    s += table_card(975, 295, 275, 200, "gold.dim_tokens", "PK: token_key = md5(symbol)",
                    ["symbol (unique, not null)", "base_asset, quote_asset", "latest_trading_status", "Prefers latest known metadata"],
                    accent="#B88C13", bg="#FFFDF4")
    s += table_card(975, 520, 275, 225, "gold.fact_market_metrics", "PK: md5(len:symbol:batch_id)",
                    ["FK: token_key -> dim_tokens", "All typed ticker measures", "is_analytics_eligible + reason", "Tests: gold coverage = silver", "Tests: FK relationship, not_null"],
                    accent="#B88C13", bg="#FFFDF4")

    # 05 GA CANDIDATE
    s += [rect(1290, 195, 285, 74, "#FFFFFF", "#D4DFEA", 14), logo("airflow", 1307, 212, 38),
          text(1359, 228, "dbt Build & Test Gate", 17, weight=700),
          text(1359, 251, "Blocks publish_ga on failure", 13, "#60778D")]
    s += table_card(1290, 295, 285, 145, "ga_candidate.latest_tickers", "Grain: symbol (requested batch)",
                    ["Eligible · gain/loss/vol rank", "Test: check_requested_batch"],
                    accent="#0F766E", bg="#F4FBF9")
    s += table_card(1290, 455, 285, 140, "ga_candidate.market_overview", "Grain: (batch_id, quote_asset)",
                    ["returned / active / excluded", "breadth + quote rolling volume"],
                    accent="#0F766E", bg="#F4FBF9")
    s += table_card(1290, 610, 285, 135, "ga_candidate.symbol_history", "Grain: (symbol, batch_id)",
                    ["Eligible rows <= captured_at", "Powers batch trend charts"],
                    accent="#0F766E", bg="#F4FBF9")

    # 06 GA + STREAMLIT
    s += [rect(1610, 195, 255, 74, "#FFFFFF", "#D4DFEA", 14), logo("streamlit", 1625, 212, 38),
          text(1675, 228, "Streamlit Serving", 17, weight=700),
          text(1675, 251, "Reads ga.* (MVCC safe)", 13, "#60778D")]
    s += table_card(1610, 295, 255, 220, "ga.* (Published Release)", "Atomic TX: publish_ga.py",
                    ["ga.latest_tickers", "ga.market_overview", "ga.symbol_history", "ga.publication_status", "Rollback keeps valid release"],
                    accent="#0D9488", bg="#EDFCF8")
    s += table_card(1610, 535, 255, 210, "dashboard/app.py", "3 Views from ga.* only",
                    ["1. Tổng quan thị trường", "   KPI, Hist, Movers, Top 10", "2. Lịch sử theo batch", "   symbol_history price & 24h%", "3. Bảng số liệu & Coverage"],
                    accent="#E11D48", bg="#FFF5F7")

    # Arrows between stages
    s += [
        arrow(305, 410, 340, 410),
        poly_arrow([(305, 650), (325, 650), (325, 460), (340, 460)]),
        arrow(620, 415, 655, 415),
        arrow(620, 655, 655, 655, dashed=True),
        poly_arrow([(935, 395), (955, 395), (955, 395), (970, 395)]),
        poly_arrow([(935, 600), (955, 600), (955, 630), (970, 630)]),
        poly_arrow([(1112, 495), (1112, 515)]),
        poly_arrow([(1250, 595), (1270, 595), (1270, 365), (1285, 365)]),
        arrow(1250, 525, 1285, 525),
        poly_arrow([(1250, 675), (1285, 675)]),
        arrow(1575, 365, 1605, 365),
        arrow(1575, 525, 1605, 450),
        poly_arrow([(1575, 675), (1592, 675), (1592, 480), (1605, 480)]),
        arrow(1737, 515, 1737, 530),
    ]

    # Bottom reliability & governance bar
    s += [
        rect(55, 780, 1810, 240, "#FFFFFF", "#D4DFEA", 16),
        text(85, 822, "LINEAGE GUARANTEES & DATA CONTRACTS", 20, "#15324D", weight=700),
        rect(85, 845, 415, 145, "#FFFDF9", "#EED7BC", 12),
        text(103, 878, "1. Batch Immutability & Retry", 15.5, "#B67437", 700),
        text(103, 908, "• Airflow run_id = batch_id", 13.5, "#475569"),
        text(103, 934, "• Retry checks manifest; skips API", 13.5, "#475569"),
        text(103, 960, "• Excluded rows stay in Silver/Gold", 13.5, "#475569"),
        rect(520, 845, 430, 145, "#F8FAFC", "#CBD5E1", 12),
        text(538, 878, "2. Analytical Eligibility & Grain", 15.5, "#475569", 700),
        text(538, 908, "• TRADING + Spot + price/vol/count > 0", 13.5, "#475569"),
        text(538, 934, "• dim_tokens keeps latest metadata", 13.5, "#475569"),
        text(538, 960, "• Never sum across quotes or windows", 13.5, "#475569"),
        rect(970, 845, 435, 145, "#F4FBF9", "#BFE8DD", 12),
        text(988, 878, "3. Atomic GA Publish & Guardrails", 15.5, "#0F766E", 700),
        text(988, 908, "• Verifies manifest + 3 candidate marts", 13.5, "#475569"),
        text(988, 934, "• Rejects backward captured_at", 13.5, "#475569"),
        text(988, 960, "• DELETE + INSERT in 1 PostgreSQL TX", 13.5, "#475569"),
        rect(1425, 845, 410, 145, "#FFF5F7", "#F7C6D0", 12),
        text(1443, 878, "4. Serving Isolation (Streamlit)", 15.5, "#BE123C", 700),
        text(1443, 908, "• Reads ga.* only (no Binance API)", 13.5, "#475569"),
        text(1443, 934, "• Warns if snapshot age > 120 min", 13.5, "#475569"),
        text(1443, 960, "• Failed run preserves prior GA release", 13.5, "#475569"),
        text(60, 1052, "Generated by scripts/draw_architecture.py — aligned with dbt_project/models/*, scripts/init_warehouse.sql, and dashboard/app.py.", 15, "#60778D"),
        "</svg>",
    ]
    (ASSETS / "data-lineage.svg").write_text("\n".join(s), encoding="utf-8")


def draw_tech_stack():
    s = header(
        1920,
        560,
        "Crypto ELT technology stack",
        "Logos and roles of Binance, Python, Airflow, PostgreSQL, dbt, Docker, GitHub Actions and Streamlit.",
    )
    s += [
        text(60, 72, "TECHNOLOGY STACK", 32, weight=700),
        text(60, 110, "One clear responsibility for each component", 20, "#60778D"),
    ]
    cards = [
        ("binance", "Binance Spot", "Market data source"),
        ("python", "Python", "Capture + publish"),
        ("airflow", "Apache Airflow", "Orchestration"),
        ("postgresql", "PostgreSQL", "Medallion warehouse"),
        ("dbt", "dbt", "Transform + test"),
        ("docker", "Docker Compose", "Local infrastructure"),
        ("githubactions", "GitHub Actions", "Continuous integration"),
        ("streamlit", "Streamlit", "Serving dashboard"),
    ]
    for i, (name, title, desc) in enumerate(cards):
        x = 60 + (i % 4) * 455
        y = 156 + (i // 4) * 180
        s += [
            rect(x, y, 430, 152),
            logo(name, x + 24, y + 40, 65, str(i)),
            text(x + 112, y + 66, title, 24, weight=700),
            text(x + 112, y + 102, desc, 18, "#60778D"),
        ]
    s.append("</svg>")
    (ASSETS / "tech-stack.svg").write_text("\n".join(s), encoding="utf-8")


def main():
    ASSETS.mkdir(parents=True, exist_ok=True)
    draw_architecture()
    draw_data_lineage()
    draw_tech_stack()
    print("Wrote architecture.svg, data-lineage.svg, and tech-stack.svg")


if __name__ == "__main__":
    main()
