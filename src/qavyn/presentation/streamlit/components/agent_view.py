"""How the agent shows itself: who it is, what it understood and what its team is doing."""

from html import escape
from typing import Any

import streamlit as st

from qavyn.application.dto.agent_result import AgentEvent, AgentReport
from qavyn.config.translations import t
from qavyn.domain.value_objects.shopping_criteria import CustomerRequest, HardConstraints
from qavyn.infrastructure.external.llm.llm_client import LLMUnavailable, get_model
from qavyn.presentation.streamlit.brand import BRAND
from qavyn.presentation.streamlit.components.mascot import FACE, robot_html
from qavyn.presentation.streamlit.components.search import request_labels


def ai_available() -> bool:
    """Whether a language model is configured. Checked once per session, without calling it."""
    if "ai_available" not in st.session_state:
        try:
            get_model()
            st.session_state.ai_available = True
        except LLMUnavailable:
            st.session_state.ai_available = False
    return st.session_state.ai_available


def identity(lang: str) -> None:
    active = ai_available()
    status = t("status_ai" if active else "status_simple", lang)
    st.markdown(
        f'<div class="agent-head">{FACE}<div><h1>{BRAND}</h1>'
        f'<p>{escape(t("tagline", lang))}<span class="agent-status{"" if active else " simple"}">'
        f"{escape(status)}</span></p></div></div>",
        unsafe_allow_html=True,
    )


def understood(labels: list[str], lang: str) -> None:
    if labels:
        chips = "".join(f'<span class="badge badge-ai">{escape(label)}</span>' for label in labels)
        st.markdown(
            f'<div class="understood"><span>{escape(t("understood", lang))}</span>{chips}</div>',
            unsafe_allow_html=True,
        )


# ── Work of the agents ──────────────────────────────────────────────────

def _criteria(mandatory: dict[str, Any], lang: str) -> list[str]:
    limits = {k: v for k, v in mandatory.items() if k in HardConstraints.model_fields}
    others = {k: v for k, v in mandatory.items() if k not in limits}
    return request_labels(CustomerRequest(raw_query="", hard_constraints=HardConstraints(**limits), **others), lang)


def finding(report: AgentReport, lang: str) -> str:
    """What an agent found, in one short sentence."""
    data = report.data
    if report.status == "error":
        return t("did_error", lang)
    if report.agent == "preference_agent":
        labels = _criteria(data.get("mandatory", {}), lang)
        return ", ".join(labels) if labels else t("did_no_criteria", lang)
    if report.agent == "search_agent":
        text = t("did_search", lang, n=data.get("found", 0))
        named = [s for s in data.get("searches", []) if s["label"]]
        return text + (f" ({', '.join(f'{s['label']} : {s['found']}' for s in named)})" if named else "")
    if report.agent == "filtering_agent":
        text = t("did_filter", lang, kept=data["eligible"], out=data["excluded"])
        reasons = ", ".join(f"{t(f'rej_{kind}', lang)} : {n}" for kind, n in data["reasons"].items())
        return f"{text} ({reasons})" if reasons else text
    if report.agent == "evaluation_agent":
        return t("did_score", lang, n=data["ranked"], best=f"{data['best_score']:.0f}")
    if report.agent == "comparison_agent":
        return t("did_compare", lang, n=len(data.get("products", [])))
    if report.agent == "trust_agent":
        return t("did_trust_agent", lang, n=data["signals"], missing=data["missing"])
    if report.agent == "price_agent":
        return t("did_price_agent", lang, n=data["observations"])
    if report.agent == "checkout_agent":
        return t("did_checkout_agent", lang, n=data["checks"], alerts=data["alerts"])
    if report.agent == "order_agent":
        return t(f"order_{data['status']}", lang) if "status" in data else t("did_order_agent", lang, n=data["count"])
    return t(f"did_{report.agent}", lang)


def _row(name: str, text: str, done: bool) -> str:
    return (
        f'<li class="{"done" if done else "doing"}"><b aria-hidden="true">{"✓" if done else ""}</b>'
        f"<div><strong>{escape(name)}</strong><span>{escape(text)}</span></div></li>"
    )


def work_html(reports: list[AgentReport], lang: str) -> str:
    """The finished work, one line per agent."""
    return f'<ol class="work">{"".join(_row(t(r.agent, lang), finding(r, lang), True) for r in reports)}</ol>'


class LiveWork:
    """Shows each agent at work, as its events arrive."""

    def __init__(self, lang: str):
        self.lang = lang
        self.rows: dict[tuple[str, str | None], tuple[str, str, bool]] = {}
        self.place = st.empty()
        self._show([("orchestrator", t("doing_orchestrator", lang), False)])

    def on_event(self, event: AgentEvent) -> None:
        key = (event.agent, event.label)
        if event.agent == "orchestrator":
            return
        name = t(event.agent, self.lang) + (f" · {event.label}" if event.label else "")
        if event.state == "start":
            self.rows.pop(key, None)  # a second pass is shown last
            self.rows[key] = (name, t(f"doing_{event.agent}", self.lang), False)
        else:
            self.rows[key] = (name, finding(event.report, self.lang), True)
        self._show(list(self.rows.values()))

    def _show(self, rows: list[tuple[str, str, bool]]) -> None:
        body = "".join(_row(t(name, self.lang), text, done) for name, text, done in rows)
        self.place.markdown(
            f'<div class="with-robot">{robot_html("tiny", pose="analyze")}<div><div class="thinking"><span>{escape(t("thinking", self.lang))}</span><i></i><i></i><i></i></div>'
            f'<ol class="work live" role="status">{body}</ol></div></div>', unsafe_allow_html=True,
        )

    def clear(self) -> None:
        self.place.empty()
