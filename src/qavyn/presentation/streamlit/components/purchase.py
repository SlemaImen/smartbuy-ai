"""How a purchase is shown: checks, amounts, statuses. No rule is decided here."""

from html import escape
from typing import Any

import streamlit as st

from qavyn.config.translations import t
from qavyn.domain.entities.order import Check, CheckoutSession, Order
from qavyn.presentation.streamlit.components.products import safe_url

MARKS = {"ok": "✓", "warning": "!", "blocked": "✕"}
TONES = {
    "confirmed": "good", "declared": "neutral", "awaiting_payment": "caution", "redirected": "caution",
    "processing": "caution", "unknown": "caution", "failed": "bad", "cancelled": "neutral", "refunded": "neutral",
}


def tiles(values: list[tuple[str, str]]) -> None:
    st.markdown('<div class="tiles wide">' + "".join(
        f"<div><span>{escape(label)}</span><strong>{escape(value)}</strong></div>" for label, value in values
    ) + "</div>", unsafe_allow_html=True)


def eur(amount: float) -> str:
    return f"{amount:.2f} EUR"


def mode_banner(mode: str, lang: str) -> None:
    kind = "sandbox" if mode == "sandbox" else "real"
    st.markdown(
        f'<div class="mode {kind}" role="note"><strong>{escape(t(f"mode_{mode}", lang))}</strong>'
        f'<span>{escape(t(f"mode_{mode}_help", lang))}</span></div>', unsafe_allow_html=True,
    )


def checks_html(checks: list[Check], lang: str) -> str:
    order = {"blocked": 0, "warning": 1, "ok": 2}
    rows = "".join(
        f'<li class="check-{c.status}"><b aria-label="{escape(t(f"status_{c.status}", lang))}">{MARKS[c.status]}</b>'
        f'<span>{escape(t(f"check_{c.key}", lang, **c.values))}</span></li>' for c in sorted(checks, key=lambda c: order[c.status])
    )
    return f'<ul class="checks">{rows}</ul>'


def amounts_html(checkout: CheckoutSession, lang: str) -> str:
    rows = [(f"{i.quantity} × {i.name}", eur(i.subtotal)) for i in checkout.items]
    rows.append((t("shipping", lang), t("not_provided", lang) if checkout.shipping is None else eur(checkout.shipping)))
    total = t("total_known" if checkout.shipping is None else "total_final", lang)
    lines = "".join(f"<div><dt>{escape(name)}</dt><dd>{escape(value)}</dd></div>" for name, value in rows)
    return f'<dl class="amounts">{lines}<div class="total"><dt>{escape(total)}</dt><dd>{eur(checkout.total)}</dd></div></dl>'


def order_head_html(order: Order, lang: str) -> str:
    test = f'<span class="badge badge-sandbox">{escape(t("test_order" if order.test else "sandbox", lang))}</span>' if order.simulated else ""
    names = ", ".join(f"{i.quantity} × {i.name}" for i in order.items)
    reference = f' · {escape(t("reference", lang))} {escape(order.reference)}' if order.reference else ""
    return (
        f'<div class="order-head"><div><div class="product-badges">{test}<span class="badge status-{TONES[order.status]}">'
        f'{escape(t(f"order_{order.status}", lang))}</span></div><strong>{escape(order.merchant)}</strong>'
        f'<p>{escape(names)}</p><p>{order.created_at:%Y-%m-%d %H:%M} UTC{reference}</p></div>'
        f'<div class="product-price">{eur(order.spent)}</div></div>'
    )


def order_message(order: Order, lang: str) -> None:
    """What the status means, without ever overstating it."""
    text = t(f"order_{order.status}_help", lang)
    if order.reason:
        text += " " + t(f"reason_{order.reason}", lang)
    if order.mode == "sandbox":
        text += " " + t("chat_order_sandbox", lang)
    show = st.success if order.status == "confirmed" and not order.simulated else st.error if order.status == "failed" else st.info
    show(text)
    if order.paid_amount is not None and round(order.paid_amount, 2) != round(order.amount, 2):
        st.caption(t("paid_differs", lang, paid=f"{order.paid_amount:.2f}", agreed=f"{order.amount:.2f}"))


def order_links(order: Order, lang: str) -> None:
    label = "pay_shopify" if order.status == "awaiting_payment" else "open_seller"
    for link in order.links:
        if safe_url(link.url):
            suffix = f" · {link.name[:40]}" if len(order.links) > 1 else ""
            st.link_button(t(label, lang) + suffix, link.url, type="primary", icon=":material/open_in_new:")


def audit_lines(events: list[dict[str, Any]], lang: str) -> str:
    return "\n".join(
        f"- {e['at'][:19].replace('T', ' ')} · {t('audit_' + e['event'], lang)}"
        + (f" · {t('order_' + e['data']['status'], lang)}" if e["data"].get("status") else "")
        + (f" · {t('reason_' + e['data']['reason'], lang)}" if e["data"].get("reason") else "")
        for e in events
    )
