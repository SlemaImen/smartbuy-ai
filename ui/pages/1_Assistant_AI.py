"""AI Shopping Assistant — translated, paginated, responsive."""

import sys
import os
import time
import logging
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from graph.shopping_workflow import run_pipeline
from ui.translations import (
    t, LANGUAGES, init_session, lang_selector, SHARED_CSS, apply_rtl,
)

logging.basicConfig(level=logging.INFO)

st.set_page_config(page_title="Assistant AI — SmartBuy", page_icon="🤖", layout="wide")
lang = init_session()

st.markdown(SHARED_CSS, unsafe_allow_html=True)
st.markdown("""
<style>
.chat-bubble {
    padding: 0.9rem 1.1rem; border-radius: 14px;
    margin-bottom: 0.7rem; line-height: 1.55; font-size: 0.93rem;
    word-wrap: break-word;
}
.chat-user {
    background: linear-gradient(135deg, #1a365d, #2b6cb0);
    color: white; margin-left: 10%; border-bottom-right-radius: 4px;
}
.chat-assistant {
    background: #edf2f7; color: #1a202c;
    margin-right: 10%; border-bottom-left-radius: 4px;
}
.rank-badge {
    display: inline-flex; align-items: center; justify-content: center;
    width: 32px; height: 32px; border-radius: 50%;
    font-weight: 700; font-size: 0.85rem; color: white;
}
.rank-1 { background: linear-gradient(135deg, #d69e2e, #ecc94b); }
.rank-2 { background: linear-gradient(135deg, #a0aec0, #718096); }
.rank-3 { background: linear-gradient(135deg, #c05621, #dd6b20); }
.rank-other { background: linear-gradient(135deg, #2b6cb0, #1a365d); }
.bar-bg { background: #e2e8f0; border-radius: 6px; height: 6px; width: 100%; margin: 2px 0; overflow: hidden; }
.bar-fill { height: 100%; border-radius: 6px; }
.bar-g { background: linear-gradient(90deg, #38a169, #68d391); }
.bar-b { background: linear-gradient(90deg, #2b6cb0, #63b3ed); }
.bar-y { background: linear-gradient(90deg, #d69e2e, #ecc94b); }
.bar-r { background: linear-gradient(90deg, #e53e3e, #fc8181); }
.pag-info { text-align: center; padding: 0.5rem; color: #718096; font-size: 0.85rem; }
.badge-ok   { display:inline-block;padding:1px 7px;border-radius:8px;font-size:0.7rem;font-weight:500;background:#c6f6d5;color:#22543d;margin:1px; }
.badge-miss { display:inline-block;padding:1px 7px;border-radius:8px;font-size:0.7rem;font-weight:500;background:#fed7d7;color:#742a2a;margin:1px; }
@media (max-width: 768px) {
    .chat-user   { margin-left: 2%; }
    .chat-assistant { margin-right: 2%; }
}
</style>
""", unsafe_allow_html=True)
apply_rtl(lang)


def score_bar(label, value):
    pct = min(value, 100)
    cls = "bar-g" if value >= 70 else "bar-b" if value >= 50 else "bar-y" if value >= 30 else "bar-r"
    return (
        f'<div style="display:flex;justify-content:space-between;font-size:0.75rem;color:#4a5568;">'
        f'<span>{label}</span><span style="font-weight:600;">{value:.0f}</span></div>'
        f'<div class="bar-bg"><div class="bar-fill {cls}" style="width:{pct:.0f}%;"></div></div>'
    )


def rank_html(rank):
    cls = f"rank-{rank}" if rank <= 3 else "rank-other"
    return f'<span class="rank-badge {cls}">#{rank}</span>'


def build_radar(recs):
    cats = [t("price", lang), t("performance", lang), t("reviews", lang),
            t("battery", lang), t("warranty", lang)]
    colors = ["#2b6cb0", "#d69e2e", "#38a169", "#e53e3e", "#805ad5"]
    fig = go.Figure()
    for i, r in enumerate(recs[:5]):
        bd = r["breakdown"]
        vals = [bd["price"], bd["performance"], bd["reviews"], bd["battery"], bd["warranty"], bd["price"]]
        fig.add_trace(go.Scatterpolar(
            r=vals, theta=cats + [cats[0]], fill="toself",
            name=f"#{r['rank']} {r['name'][:20]}",
            line=dict(color=colors[i % len(colors)], width=2), opacity=0.2,
        ))
    fig.update_layout(
        polar=dict(radialaxis=dict(visible=True, range=[0, 100])),
        showlegend=True,
        legend=dict(orientation="h", y=-0.25, x=0.5, xanchor="center", font=dict(size=9)),
        margin=dict(l=40, r=40, t=20, b=70), height=360,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
    )
    return fig


# ── Sidebar ─────────────────────────────────────────────────────────────────

with st.sidebar:
    lang = lang_selector("lang_assist")

    st.markdown("---")
    st.markdown(f"**{t('examples', lang)}**")
    examples = {
        "fr": [
            "Laptop pour programmer, 16Go RAM, SSD 512Go, budget 1000 euros, Belgique",
            "Smartphone pas cher, bonne batterie, max 400 euros",
            "PC portable gaming, SSD 1To, livraison France",
        ],
        "en": [
            "Laptop for programming, 16GB RAM, 512GB SSD, budget 1000 EUR, Belgium",
            "Cheap smartphone with good battery, max 400 EUR",
            "Gaming laptop, 1TB SSD, delivery to France",
        ],
        "ar": [
            "حاسوب محمول للبرمجة، 16 جيجا رام، SSD 512 جيجا، ميزانية 1000 يورو",
            "هاتف ذكي رخيص مع بطارية جيدة، أقصى 400 يورو",
            "حاسوب محمول للألعاب، SSD 1 تيرا، توصيل لفرنسا",
        ],
        "de": [
            "Laptop zum Programmieren, 16GB RAM, 512GB SSD, Budget 1000 EUR, Belgien",
            "Günstiges Smartphone mit gutem Akku, max 400 EUR",
            "Gaming-Laptop, 1TB SSD, Lieferung nach Frankreich",
        ],
    }
    for ex in examples.get(lang, examples["fr"]):
        if st.button(ex[:42] + "...", key=f"ex_{hash(ex)}"):
            st.session_state.current_query = ex
            st.session_state.page_num = 0
            st.rerun()

    st.markdown("---")
    st.markdown(f"**{t('per_page', lang)}**")
    st.session_state.items_per_page = st.select_slider(
        t("per_page", lang), options=[3, 5, 10, 20],
        value=st.session_state.get("items_per_page", 5),
        label_visibility="collapsed",
    )

# ── Header ──────────────────────────────────────────────────────────────────

st.markdown(f"## 🤖 {t('assistant_title', lang)}")
st.caption(t("assistant_subtitle", lang))

# ── Input ───────────────────────────────────────────────────────────────────

query = st.text_area(
    t("assistant_title", lang),
    value=st.session_state.get("current_query", ""),
    placeholder=t("search_placeholder", lang),
    height=90,
    label_visibility="collapsed",
)

search_clicked = st.button(f"🔍 {t('btn_search', lang)}", type="primary")

# ── Pipeline ────────────────────────────────────────────────────────────────

if search_clicked and query.strip():
    st.session_state.current_query = query
    st.session_state.page_num = 0

    st.markdown(f'<div class="chat-bubble chat-user">{query}</div>', unsafe_allow_html=True)

    progress = st.progress(0)
    status_text = st.empty()
    steps = [
        (12, t("progress_analyze", lang)),
        (30, t("progress_search", lang)),
        (50, t("progress_normalize", lang)),
        (65, t("progress_filter", lang)),
        (78, t("progress_goals", lang)),
        (90, t("progress_scoring", lang)),
        (97, t("progress_recommend", lang)),
    ]

    for pct, msg in steps[:2]:
        progress.progress(pct)
        status_text.caption(msg)
        time.sleep(0.25)

    result = run_pipeline(query)

    for pct, msg in steps[2:]:
        progress.progress(pct)
        status_text.caption(msg)
        time.sleep(0.12)

    progress.progress(100)
    time.sleep(0.2)
    progress.empty()
    status_text.empty()

    st.session_state.current_result = result
    st.session_state.search_history.append({
        "query": query,
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"),
        "total_found": result.get("total_found", 0),
        "total_eligible": result.get("total_eligible", 0),
        "result": result,
    })

# ── Results ─────────────────────────────────────────────────────────────────

result = st.session_state.get("current_result")
if not result:
    st.stop()

if result.get("search_notice"):
    st.info(result["search_notice"])
if result.get("message") and result["message"] != result.get("search_notice"):
    st.warning(result["message"])

recs = result.get("recommendations", [])

if not recs:
    rejected = result.get("rejected", [])
    if rejected:
        st.error(t("no_eligible", lang, n=len(rejected)))
        with st.expander(t("rejected_products", lang)):
            for rej in rejected:
                st.markdown(f"**{rej['name'][:60]}**")
                for reason in rej["reasons"]:
                    st.markdown(f"- {reason}")
    st.stop()

top = recs[0]
st.markdown(
    f'<div class="chat-bubble chat-assistant">'
    f'{t("found", lang)}: <b>{result["total_found"]}</b> | '
    f'{t("eligible", lang)}: <b>{result["total_eligible"]}</b> | '
    f'#1: <b>{top["name"][:45]}</b> — '
    f'<b>{top["total_price"]:.2f} EUR</b> '
    f'({t("score", lang)} {top["score"]:.0f}/100)'
    f'</div>', unsafe_allow_html=True,
)

sc = st.columns(4)
for col, (v, l) in zip(sc, [
    (str(result["total_found"]), t("found", lang)),
    (str(result["total_eligible"]), t("eligible", lang)),
    (f"{top['score']:.0f}", t("best_score", lang)),
    (f"{top['total_price']:.0f} EUR", t("price_1", lang)),
]):
    with col:
        st.markdown(
            f'<div class="stat-card"><div class="stat-value">{v}</div>'
            f'<div class="stat-label">{l}</div></div>',
            unsafe_allow_html=True,
        )

st.markdown("")

tab_recs, tab_table, tab_charts, tab_rejected = st.tabs([
    t("tab_recommendations", lang),
    t("tab_table", lang),
    t("tab_charts", lang),
    t("tab_rejected", lang),
])

# ── Tab 1: Paginated cards ──────────────────────────────────────────────────

with tab_recs:
    per_page = st.session_state.items_per_page
    total_items = len(recs)
    total_pages = max(1, -(-total_items // per_page))
    page = min(st.session_state.get("page_num", 0), total_pages - 1)
    si = page * per_page
    ei = min(si + per_page, total_items)
    page_recs = recs[si:ei]

    if total_pages > 1:
        pc = st.columns([1, 1, 2, 1, 1])
        with pc[0]:
            if st.button(f"⏮ {t('first', lang)}", disabled=(page == 0), key="pf"):
                st.session_state.page_num = 0; st.rerun()
        with pc[1]:
            if st.button(f"◀ {t('previous', lang)}", disabled=(page == 0), key="pp"):
                st.session_state.page_num = page - 1; st.rerun()
        with pc[2]:
            st.markdown(
                f'<div class="pag-info">'
                f'{t("page_of", lang, current=page+1, total=total_pages, start=si+1, end=ei, items=total_items)}'
                f'</div>', unsafe_allow_html=True,
            )
        with pc[3]:
            if st.button(f"{t('next', lang)} ▶", disabled=(page >= total_pages - 1), key="pn"):
                st.session_state.page_num = page + 1; st.rerun()
        with pc[4]:
            if st.button(f"{t('last', lang)} ⏭", disabled=(page >= total_pages - 1), key="pl"):
                st.session_state.page_num = total_pages - 1; st.rerun()

    for rec in page_recs:
        with st.container(border=True):
            r1c1, r1c2 = st.columns([4, 1.5])
            with r1c1:
                st.markdown(f'{rank_html(rec["rank"])} **{rec["name"][:70]}**', unsafe_allow_html=True)
                parts = []
                if rec.get("brand"):
                    parts.append(rec["brand"])
                seller = rec.get("seller_name") or rec.get("source")
                if seller:
                    parts.append(f"{t('seller', lang)} : {seller}")
                st.caption(" | ".join(parts) if parts else "—")

            with r1c2:
                sc_color = "#38a169" if rec["score"] >= 70 else "#d69e2e" if rec["score"] >= 50 else "#e53e3e"
                st.markdown(
                    f'<div style="text-align:right;">'
                    f'<div style="font-size:1.2rem;font-weight:700;">{rec["total_price"]:.2f} EUR</div>'
                    f'<div style="font-size:1.1rem;font-weight:700;color:{sc_color};">'
                    f'{t("score", lang)} {rec["score"]:.0f}/100</div></div>',
                    unsafe_allow_html=True,
                )

            c_bd, c_goal, c_info = st.columns([2, 1.3, 2])

            with c_bd:
                bd = rec["breakdown"]
                html = ""
                for lbl, val in [(t("price", lang), bd["price"]),
                                 (t("performance", lang), bd["performance"]),
                                 (t("reviews", lang), bd["reviews"]),
                                 (t("battery", lang), bd["battery"]),
                                 (t("warranty", lang), bd["warranty"])]:
                    html += score_bar(lbl, val)
                st.markdown(html, unsafe_allow_html=True)

            with c_goal:
                gd = rec.get("goal_detail", {})
                goal = rec.get("goal_score", 100)
                gc = "#38a169" if goal >= 80 else "#d69e2e" if goal >= 50 else "#e53e3e"
                st.markdown(
                    f'<div style="font-size:1.1rem;font-weight:700;color:{gc};">'
                    f'{t("goals_compliance", lang)} {goal:.0f}/100</div>',
                    unsafe_allow_html=True,
                )
                for lbl, ok_k, pen_k in [
                    (t("budget", lang), "meets_budget", "budget_penalty"),
                    (t("ram", lang), "meets_ram", "ram_penalty"),
                    (t("storage", lang), "meets_storage", "storage_penalty"),
                ]:
                    if gd.get(ok_k, True):
                        st.markdown(f"✅ {lbl}")
                    else:
                        st.markdown(f"❌ {lbl} (-{gd.get(pen_k, 0):.0f})")

            with c_info:
                if rec.get("positioning"):
                    st.info(rec["positioning"])
                st.markdown(f"*{rec['why'][:180]}*")
                missing = rec.get("missing_data", [])
                badges = ""
                for m in missing:
                    badges += f'<span class="badge-miss">{m} : {t("not_provided", lang)}</span> '
                if not missing:
                    badges = f'<span class="badge-ok">{t("data_complete", lang)}</span>'
                st.markdown(badges, unsafe_allow_html=True)
                if rec.get("url"):
                    st.link_button(f"🔗 {t('view_seller', lang)}", rec["url"])

            st.caption(
                f"{t('source', lang)} : {rec.get('source', 'Google Shopping')} | "
                f"{t('collected', lang)} {datetime.now(timezone.utc).strftime('%d/%m/%Y %H:%M UTC')} | "
                f"{t('verify_price', lang)}"
            )

    if total_pages > 1:
        bc = st.columns([1, 3, 1])
        with bc[0]:
            if st.button(f"◀ {t('previous', lang)}", disabled=(page == 0), key="ppb"):
                st.session_state.page_num = page - 1; st.rerun()
        with bc[1]:
            st.markdown(f'<div class="pag-info">Page {page + 1} / {total_pages}</div>', unsafe_allow_html=True)
        with bc[2]:
            if st.button(f"{t('next', lang)} ▶", disabled=(page >= total_pages - 1), key="pnb"):
                st.session_state.page_num = page + 1; st.rerun()

# ── Tab 2: Table ────────────────────────────────────────────────────────────

with tab_table:
    st.subheader(t("tab_table", lang))
    table = []
    for r in recs:
        bd = r["breakdown"]
        table.append({
            t("rank", lang): f"#{r['rank']}",
            t("product", lang): r["name"][:45],
            t("brand", lang): r.get("brand") or "—",
            f"{t('total_price', lang)} (EUR)": r["total_price"],
            t("score", lang): r["score"],
            "Goal": r.get("goal_score", 100),
            t("price", lang): bd["price"],
            "Perf": bd["performance"],
            t("reviews", lang): bd["reviews"],
            t("battery", lang): bd["battery"],
            t("warranty", lang): bd["warranty"],
        })
    df = pd.DataFrame(table)
    st.dataframe(df, hide_index=True, column_config={
        t("score", lang): st.column_config.ProgressColumn(min_value=0, max_value=100, format="%.0f"),
        "Goal": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%.0f"),
    })

# ── Tab 3: Charts ───────────────────────────────────────────────────────────

with tab_charts:
    ch1, ch2 = st.columns(2)
    with ch1:
        st.subheader(t("multi_criteria_profile", lang))
        st.plotly_chart(build_radar(recs), key="radar")
    with ch2:
        st.subheader(t("price_vs_score", lang))
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=[r["total_price"] for r in recs],
            y=[r["score"] for r in recs],
            mode="markers+text",
            text=[f"#{r['rank']}" for r in recs],
            textposition="top center",
            marker=dict(
                size=[max(10, r.get("goal_score", 100) / 5) for r in recs],
                color=[r.get("goal_score", 100) for r in recs],
                colorscale=[[0, "#e53e3e"], [0.5, "#ecc94b"], [1, "#38a169"]],
                showscale=True, colorbar=dict(title="Goal", thickness=12, len=0.5),
            ),
            hovertext=[f"#{r['rank']} {r['name'][:30]}" for r in recs],
        ))
        fig.update_layout(
            xaxis_title=f"{t('price', lang)} (EUR)", yaxis_title=t("score", lang),
            height=360, margin=dict(l=40, r=20, t=20, b=50),
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            xaxis=dict(gridcolor="#e2e8f0"), yaxis=dict(gridcolor="#e2e8f0", range=[0, 105]),
        )
        st.plotly_chart(fig, key="scatter")

    st.subheader(t("goals_detail", lang))
    gdf_rows = []
    for r in recs:
        gd = r.get("goal_detail", {})
        gdf_rows.append({
            t("product", lang): f"#{r['rank']} {r['name'][:28]}",
            t("budget", lang): 100 if gd.get("meets_budget", True) else max(0, 100 - gd.get("budget_penalty", 0)),
            t("ram", lang): 100 if gd.get("meets_ram", True) else max(0, 100 - gd.get("ram_penalty", 0)),
            t("storage", lang): 100 if gd.get("meets_storage", True) else max(0, 100 - gd.get("storage_penalty", 0)),
            "Total": r.get("goal_score", 100),
        })
    gdf = pd.DataFrame(gdf_rows)
    crit = [t("budget", lang), t("ram", lang), t("storage", lang), "Total"]
    fig_h = go.Figure(data=go.Heatmap(
        z=gdf[crit].values.tolist(), x=crit, y=gdf[t("product", lang)].tolist(),
        colorscale=[[0, "#e53e3e"], [0.5, "#ecc94b"], [1, "#38a169"]],
        zmin=0, zmax=100,
        text=[[f"{v:.0f}" for v in row] for row in gdf[crit].values],
        texttemplate="%{text}", textfont=dict(size=11),
    ))
    fig_h.update_layout(
        height=max(220, len(recs) * 40), margin=dict(l=180, r=20, t=10, b=30),
        yaxis=dict(autorange="reversed"), paper_bgcolor="rgba(0,0,0,0)",
    )
    st.plotly_chart(fig_h, key="heatmap")

# ── Tab 4: Rejected ─────────────────────────────────────────────────────────

with tab_rejected:
    rejected = result.get("rejected", [])
    if rejected:
        st.subheader(f"{t('rejected_products', lang)} ({len(rejected)})")
        st.caption(t("rejected_caption", lang))
        for rej in rejected:
            with st.container(border=True):
                rc1, rc2 = st.columns([3, 2])
                with rc1:
                    st.markdown(f"**{rej['name'][:55]}**")
                    st.caption(f"{t('seller', lang)} : {rej.get('seller_name') or rej.get('source', '—')}")
                with rc2:
                    for reason in rej["reasons"]:
                        st.markdown(f"- {reason}")
    else:
        st.success(t("all_eligible", lang))
