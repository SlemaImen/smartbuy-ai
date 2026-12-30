"""The conversation with the shopping agent."""

import time
from uuid import uuid4

import streamlit as st

from qavyn.application.services.shopping_service import ConversationState, Reply, ShoppingAssistant
from qavyn.config.settings import SUPPORTED_COUNTRIES
from qavyn.config.translations import EXAMPLES, t
from qavyn.infrastructure import demo
from qavyn.presentation.streamlit import session
from qavyn.presentation.streamlit.components.agent_view import LiveWork, ai_available, identity, understood, work_html
from qavyn.presentation.streamlit.components.explanations import CRITERIA
from qavyn.presentation.streamlit.components.insights import CHART_COLORS, price_view, trust_view
from qavyn.presentation.streamlit.components.mascot import avatar
from qavyn.presentation.streamlit.components.products import comparison_view, details_view, plain, product_grid, rejected_list
from qavyn.presentation.streamlit.components.purchase import order_head_html
from qavyn.presentation.streamlit.components.search import load_past_search, understood_criteria
from qavyn.presentation.streamlit.components.voice import heard, voice_bar
from qavyn.presentation.streamlit.layout import how_it_works, init_session
from qavyn.presentation.streamlit.navigation import go_to
from qavyn.security.access_control import Permission, allowed

CARDS_SHOWN = 3
RECENT_SHOWN = 3
AVATARS = {"user": ":material/person:", "assistant": avatar()}
WORD_DELAY = 0.018

lang = init_session()
store = st.session_state.store


# ── Actions ─────────────────────────────────────────────────────────────

def reset_chat() -> None:
    if "chat_state" in st.session_state:
        ShoppingAssistant(store).drop(st.session_state.chat_state)
    st.session_state.chat_state = ConversationState()
    st.session_state.chat_log = []
    for key in ("home_budget", "home_country"):
        st.session_state.pop(key, None)


def ask(text: str) -> None:
    st.session_state.pending_prompt = text


def ask_aloud() -> None:
    text = heard()
    if text:
        ask(text)
        st.session_state.pending_voice = True


def continue_turn() -> None:
    st.session_state.pending_resume = True


def give_up() -> None:
    ShoppingAssistant(store).drop(st.session_state.chat_state)
    if st.session_state.chat_log[-1]["role"] == "user":
        st.session_state.chat_log.append({"role": "assistant", "reply": Reply(text=t("gave_up", lang))})


def reopen_saved() -> None:
    """Take up the conversation an earlier session left unfinished."""
    saved = st.session_state.pop("saved_turn")
    state = st.session_state.chat_state
    ShoppingAssistant(store).restore(saved, state)
    log = [
        {"role": "user", "text": m["text"]} if m["role"] == "user"
        else {"role": "assistant", "reply": Reply(text=m["text"])}
        for m in saved.context.history
    ]
    log.append({"role": "user", "text": saved.context.query})
    if saved.pause:
        log.append({"role": "assistant", "reply": Reply(
            text=saved.pause.text, options=saved.pause.options, pause=saved.pause, reports=saved.context.reports,
        )})
    if saved.pause is None or saved.pause.kind == "failed":
        continue_turn()
    st.session_state.chat_log = log


def forget_saved() -> None:
    ShoppingAssistant(store).orchestrator.forget(st.session_state.pop("saved_turn").thread)


# ── Messages ────────────────────────────────────────────────────────────

def message(role: str, key: str):
    """A chat bubble; its key lets the stylesheet tell the person from the agent."""
    return st.container(key=f"msg-{role}-{key}").chat_message(role, avatar=AVATARS[role])


def chips(labels: list[str], key: str, primary: bool = False) -> None:
    with st.container(horizontal=True, gap="small", key=f"chips-{key}"):
        for i, label in enumerate(labels):
            st.button(
                label, key=f"{key}_{i}", on_click=ask, args=(label,),
                type="primary" if primary and i == 0 else "secondary",
            )


def suggestions(result: dict) -> list[str]:
    products = result["recommendations"]
    if not products:
        return []
    labels = [t("sug_cheaper", lang), t("sug_reviews", lang)]
    if any(p["specs"].get("ram_gb") for p in products):
        labels.append(t("sug_ram", lang))
    if len(products) >= 2:
        labels.append(t("sug_compare", lang))
    labels += [t("sug_trust", lang), t("sug_buy", lang)]
    return labels


def analysis(result: dict) -> None:
    # Slow to import: the first page must not wait for them.
    import pandas as pd
    import plotly.graph_objects as go

    products = result["recommendations"]
    table_tab, charts_tab, rejected_tab = st.tabs(
        [t("tab_table", lang), t("tab_charts", lang), f"{t('tab_rejected', lang)} ({len(result['rejected'])})"]
    )
    with table_tab:
        rows = []
        for p in products:
            row = {
                "#": p["rank"], t("product", lang): p["name"],
                f"{t('total_price', lang)} (EUR)": p["total_price"], t("score", lang): p["score"],
            }
            for c in CRITERIA:
                row[f"{t(c, lang)} /100"] = None if c in p.get("unknown_criteria", []) else p["breakdown"][c]
            rows.append(row)
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    with charts_tab:
        left, right = st.columns(2)
        with left:
            st.markdown(f"**{t('multi_criteria_profile', lang)}**")
            known = [c for c in CRITERIA if any(c not in p.get("unknown_criteria", []) for p in products[:3])]
            bars = go.Figure()
            for p, color in zip(products[:3], CHART_COLORS):
                bars.add_trace(go.Bar(
                    x=[t(c, lang) for c in known],
                    y=[None if c in p.get("unknown_criteria", []) else p["breakdown"][c] for c in known],
                    name=f"#{p['rank']}", marker={"color": color},
                ))
            bars.update_layout(
                barmode="group", yaxis={"range": [0, 100]}, height=340,
                margin={"l": 40, "r": 20, "t": 20, "b": 40}, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            )
            st.plotly_chart(bars, key="profile")
        with right:
            st.markdown(f"**{t('price_vs_score', lang)}**")
            scatter = go.Figure(go.Scatter(
                x=[p["total_price"] for p in products], y=[p["score"] for p in products],
                mode="markers+text", text=[f"#{p['rank']}" for p in products],
                textposition="top center", marker={"size": 11, "color": CHART_COLORS[0]},
            ))
            scatter.update_layout(
                xaxis_title=f"{t('price', lang)} (EUR)", yaxis_title=t("score", lang), height=340,
                margin={"l": 40, "r": 20, "t": 20, "b": 40}, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            )
            st.plotly_chart(scatter, key="scatter")
    with rejected_tab:
        if not result["rejected"]:
            st.success(t("all_eligible", lang))
        rejected_list(result, lang)


def spoken(text: str) -> str:
    return text.replace("$", "\\$")


def render_reply(entry: dict, index: int, is_last: bool) -> None:
    reply: Reply = entry["reply"]
    # The page header already says when no model is configured; only a failure is news.
    if reply.offline_reason and reply.offline_reason != "no_credentials":
        st.caption(f":material/info: {t('offline_' + reply.offline_reason, lang)}")
    if reply.text:
        st.markdown(spoken(reply.text))
    if reply.products and reply.result:
        understood(understood_criteria(reply.result, lang), lang)
    if reply.comparison:
        comparison_view(reply.comparison, lang)
    elif reply.products:
        shown = len(reply.products) if entry.get("expanded") else CARDS_SHOWN
        product_grid(reply.products[:shown], lang, f"m{index}")
        hidden = len(reply.products) - shown
        if hidden > 0 and st.button(t("show_more", lang, n=hidden), key=f"more_{index}"):
            entry["expanded"] = True
            st.rerun()
    if reply.details_for:
        details_view(reply.details_for, lang)
    if reply.in_cart and is_last and st.button(t("see_cart", lang), key=f"cart_{index}", type="primary", icon=":material/shopping_cart:"):
        go_to("cart")
    for order in reply.orders:
        st.markdown(order_head_html(order, lang), unsafe_allow_html=True)
    if reply.trust:
        trust_view(reply.trust, lang)
    if reply.prices:
        history = store.price_history(reply.prices.offer_id, reply.seller)
        price_view(reply.prices, history, lang, f"m{index}")
    if is_last and reply.options:
        chips(reply.options, f"opt_{index}", primary=reply.pause is not None and reply.pause.kind != "question")
    if reply.reports:
        with st.expander(t("how_i_worked", lang), icon=":material/account_tree:"):
            st.markdown(work_html(reply.reports, lang), unsafe_allow_html=True)
    if not is_last or reply.options:
        return
    if reply.result and not reply.products and reply.result["rejected"]:
        with st.expander(t("rejected_products", lang)):
            rejected_list(reply.result, lang)
    result = st.session_state.chat_state.result
    if result and result["recommendations"]:
        if reply.products:
            with st.expander(t("analysis", lang), icon=":material/monitoring:"):
                analysis(result)
        st.markdown(t("what_next", lang))
        chips(suggestions(result), f"sug_{index}")


def starting_point() -> None:
    """Budget and country for this conversation; the saved preferences are only the starting values."""
    saved = store.preferences()
    with st.container(horizontal=True, gap="small", key="home-filters"):
        budget = st.number_input(
            t("filter_budget", lang), min_value=1.0, step=50.0, format="%.0f", key="home_budget",
            value=saved.get("max_budget"), placeholder=t("filter_any", lang), width=230,
        )
        usual = saved.get("country", "BE")
        country = st.selectbox(
            t("delivery_country", lang), SUPPORTED_COUNTRIES, index=SUPPORTED_COUNTRIES.index(usual),
            key="home_country", width=230,
        )
    # Only what differs, so that a country given in a message is not undone.
    chosen = {"max_budget": (budget, saved.get("max_budget")), "country": (country, usual)}
    state.defaults = {name: value for name, (value, before) in chosen.items() if value != before}


def greeting() -> None:
    """First message: the agent introduces itself and shows what it remembers."""
    saved = st.session_state.get("saved_turn")
    alerts = store.alerts()
    with message("assistant", "hello"):
        st.markdown(t("agent_hello", lang))
        if log or busy:
            return  # the conversation has started: only the introduction stays
        if not ai_available():
            st.caption(f":material/info: {t('offline_no_credentials' if allowed(session.current_user(), Permission.CHANGE_SETTINGS) else 'demo_simple', lang)}")
        if saved:
            st.markdown(t("saved_turn", lang, query=plain(saved.context.query[:90])))
            with st.container(horizontal=True, gap="small", key="chips-saved"):
                st.button(t("resume", lang), type="primary", key="saved_resume", on_click=reopen_saved)
                st.button(t("start_over", lang), key="saved_forget", on_click=forget_saved)
            return
        for product in alerts:
            st.markdown(f":material/notifications_active: {t('alert_reached', lang, name=plain(product['name'][:70]))}")
        if alerts and st.button(t("nav_wishlist", lang), key="see_alerts", icon=":material/favorite:"):
            go_to("prices")
        notes = store.preferences().get("notes")
        if notes:
            st.markdown(t("i_remember", lang, note=plain(notes[-1])))
        st.markdown(t("try_example", lang))
        chips(EXAMPLES[lang], "example")
        starting_point()
        past = store.recent_searches(RECENT_SHOWN)
        if past:
            st.markdown(t("recent_searches", lang))
            with st.container(horizontal=True, gap="small", key="chips-past"):
                for i, search in enumerate(past):
                    st.button(
                        search["query"][:60], key=f"see_again_{i}", icon=":material/history:",
                        on_click=load_past_search, args=(search["result"], lang),
                    )


def typed_out(text: str):
    for word in spoken(text).split(" "):
        yield word + " "
        time.sleep(WORD_DELAY)


def answer(prompt: str | None, aloud: bool = False) -> None:
    """Let the agents work in plain sight, then write the reply; a spoken question gets a spoken answer."""
    with message("assistant", "live"):
        live = LiveWork(lang)
        assistant = ShoppingAssistant(store, live.on_event)
        reply = assistant.respond(prompt, state, lang) if prompt else assistant.resume(state, lang)
        reply = reply or Reply(text=t("resume_gone", lang))
        live.clear()
        st.write_stream(typed_out(reply.text))
    if reply.products:
        st.session_state.current_result = reply.result
    log.append({"role": "assistant", "reply": reply, "aloud": uuid4().hex if aloud else None})
    # The status in the header follows what really happened.
    st.session_state.pop("ai_available", None)
    if reply.offline_reason:
        st.session_state.ai_available = False
    st.rerun()


# ── Page ────────────────────────────────────────────────────────────────

if "chat_state" not in st.session_state:
    reset_chat()
    st.session_state.saved_turn = ShoppingAssistant(store).unfinished()
state: ConversationState = st.session_state.chat_state
log: list[dict] = st.session_state.chat_log
# Details opened from a card and those fetched by the assistant share one cache.
state.details = st.session_state.setdefault("details_cache", {})

with st.container(key="chat-head", horizontal=True, vertical_alignment="center", horizontal_alignment="distribute"):
    identity(lang)
    if log:
        st.button(t("new_chat", lang), icon=":material/add:", on_click=reset_chat, key="new_chat")

busy = bool(st.session_state.get("pending_prompt") or st.session_state.get("pending_resume"))
greeting()
if not log and not busy:
    if not demo.enabled():  # leaves room for the demo notice
        how_it_works(lang)

for i, entry in enumerate(log):
    with message(entry["role"], str(i)):
        if entry["role"] == "user":
            st.markdown(plain(entry["text"]))
        else:
            render_reply(entry, i, is_last=i == len(log) - 1 and not busy)

voice_slot = st.bottom.container()
prompt = st.chat_input(t("chat_input", lang)) or st.session_state.pop("pending_prompt", None)
aloud = st.session_state.pop("pending_voice", False)
resuming = st.session_state.pop("pending_resume", False)
last = log[-1] if log and log[-1]["role"] == "assistant" else {}
with voice_slot:
    voice_bar(lang, last["reply"].text if last else "", last.get("aloud"), bool(prompt or resuming), ask_aloud)
if prompt:
    log.append({"role": "user", "text": prompt})
    with message("user", "new"):
        st.markdown(plain(prompt))
    answer(prompt, aloud)
elif resuming:
    answer(None)
elif state.interrupted and log:
    # The page was left, or something else was clicked, while the agents were working.
    with message("assistant", "stopped"):
        st.markdown(t("was_stopped", lang))
        with st.container(horizontal=True, gap="small", key="chips-stopped"):
            st.button(t("resume", lang), type="primary", key="resume_turn", on_click=continue_turn)
            st.button(t("give_up", lang), key="give_up", on_click=give_up)
