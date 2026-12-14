"""The words of home-alert emails: plain HTML and a text part, no images but the homes' own photos,
no tracking. Each returns (subject, html, text)."""

from __future__ import annotations

from datetime import datetime, timezone
from html import escape

from .models import Filters, Listing

SYMBOLS = {"USD": "$", "CAD": "CA$", "GBP": "£", "EUR": "€", "AUD": "A$", "NZD": "NZ$", "HKD": "HK$", "SGD": "S$",
           "BRL": "R$", "MXN": "MX$", "CLP": "CLP$"}

STYLE = (
    "font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;font-size:16px;line-height:1.5;"
    "color:#1f2430;max-width:560px;margin:0 auto;padding:16px"
)
BUTTON = (
    "display:inline-block;background:#4338f0;color:#ffffff;text-decoration:none;padding:12px 20px;"
    "border-radius:8px;font-weight:600"
)
MUTED = "color:#5b6170;font-size:14px"


def date_words(ts: float) -> str:
    """12 January 2027."""
    d = datetime.fromtimestamp(ts, timezone.utc)
    return f"{d.day} {d.strftime('%B %Y')}"


def channel_words(channel: str) -> str:
    return "to rent" if channel == "rent" else "for sale"


def price_words(h: Listing) -> str | None:
    lo = h.units.minPrice if h.units and h.units.minPrice is not None else h.price
    hi = h.units.maxPrice if h.units and h.units.maxPrice is not None else None
    if lo is None:
        return None
    sym = SYMBOLS.get(h.currency or "", (h.currency + " ") if h.currency else "")
    text = f"{sym}{lo:,.0f}" + (f"–{sym}{hi:,.0f}" if hi is not None and hi != lo else "")
    if h.pricePeriod == "week":
        text += " a week"
    elif h.pricePeriod == "month":
        text += " a month"
    return text


def home_line(h: Listing) -> str:
    """One line about a home: price · beds · address."""
    beds = None
    if h.beds is not None:
        beds = "Studio" if h.beds == 0 else f"{h.beds:g} bed" + ("" if h.beds == 1 else "s")
    return " · ".join(x for x in (price_words(h), beds, h.address) if x)


def search_words(channel: str, f: Filters, currency: str | None) -> str:
    """To rent · up to $1,400 · 2+ beds."""
    sym = SYMBOLS.get(currency or "", "")
    parts = [channel_words(channel).capitalize()]
    if f.minPrice is not None and f.maxPrice is not None:
        parts.append(f"{sym}{f.minPrice:,.0f}–{sym}{f.maxPrice:,.0f}")
    elif f.maxPrice is not None:
        parts.append(f"up to {sym}{f.maxPrice:,.0f}")
    elif f.minPrice is not None:
        parts.append(f"from {sym}{f.minPrice:,.0f}")
    if f.minBeds:
        parts.append(f"{f.minBeds}+ beds")
    if f.type and f.type != "any":
        parts.append(f.type)
    if f.more:
        n = sum(1 for v in f.more.values() if v not in ("either", "hide"))  # "hide": how the defaults read
        if n:
            parts.append(f"{n} more filter" + ("" if n == 1 else "s"))
    return " · ".join(parts)


def _page(body_html: str, footer_html: str) -> str:
    return (
        f'<!doctype html><html><body style="margin:0;background:#ffffff"><div style="{STYLE}">'
        f"{body_html}"
        f'<hr style="border:none;border-top:1px solid #e3e5ea;margin:24px 0">'
        f'<div style="{MUTED}">{footer_html}</div></div></body></html>'
    )


def _footer(manage: str, ends: float) -> tuple[str, str]:
    html = (
        f"You asked homearea.info to email you new homes in an area you chose. This alert ends on "
        f"{date_words(ends)} unless you keep it.<br>"
        f'<a href="{escape(manage)}:keep">Keep it for 30 more days</a> · '
        f'<a href="{escape(manage)}:stop">Stop and delete it</a>'
    )
    text = (
        f"You asked homearea.info to email you new homes in an area you chose. This alert ends on "
        f"{date_words(ends)} unless you keep it.\n"
        f"Keep it for 30 more days: {manage}:keep\nStop and delete it: {manage}:stop\n"
    )
    return html, text


def confirm(manage: str, channel: str, f: Filters, currency: str | None) -> tuple[str, str, str]:
    subject = "Confirm your email alert for new homes"
    what = search_words(channel, f, currency)
    html = _page(
        f"<p>Someone, hopefully you, asked homearea.info to email this address when new homes that fit "
        f"their search are listed in the area they chose:</p><p><strong>{escape(what)}</strong></p>"
        f'<p><a style="{BUTTON}" href="{escape(manage)}:confirm">Confirm the alert</a></p>'
        f"<p>Nothing is sent until you confirm. The link works for 48 hours.</p>",
        "If this wasn't you, ignore this email: you won't hear from us again.",
    )
    text = (
        f"Someone, hopefully you, asked homearea.info to email this address when new homes that fit their "
        f"search are listed in the area they chose:\n\n  {what}\n\nConfirm the alert: {manage}:confirm\n\n"
        f"Nothing is sent until you confirm. The link works for 48 hours.\n\n"
        f"If this wasn't you, ignore this email: you won't hear from us again.\n"
    )
    return subject, html, text


def new_homes(homes: list[Listing], total: int, channel: str, manage: str, link: str | None, ends: float,
              credit: str | None) -> tuple[str, str, str]:
    subject = f"{total} new home{'' if total == 1 else 's'} {channel_words(channel)} in your area"
    items_html, items_text = [], []
    for h in homes:
        line = home_line(h) or "A new home"
        photo = (
            f'<img src="{escape(h.photo)}" alt="" width="160" style="width:160px;max-width:40%;height:auto;'
            f'border-radius:6px;float:left;margin:0 12px 8px 0">'
            if h.photo and h.photo.startswith("https://")
            else ""
        )
        items_html.append(
            f'<div style="overflow:hidden;margin:0 0 16px">{photo}'
            f'<a href="{escape(h.url)}" style="color:#4338f0;font-weight:600">{escape(line)}</a></div>'
        )
        items_text.append(f"- {line}\n  {h.url}")
    more = total - len(homes)
    more_html = f"<p>And {more} more.</p>" if more > 0 else ""
    more_text = f"And {more} more.\n" if more > 0 else ""
    see = (
        f'<p><a style="{BUTTON}" href="{escape(link)}">See them all on the map</a></p>' if link else ""
    )
    see_text = f"See them all on the map: {link}\n" if link else ""
    cred = f'<p style="{MUTED}">{escape(credit)}</p>' if credit else ""
    foot_html, foot_text = _footer(manage, ends)
    html = _page(
        f"<p>New since we last looked, {channel_words(channel)} in your area:</p>{''.join(items_html)}{more_html}{see}{cred}",
        foot_html,
    )
    text = (
        f"New since we last looked, {channel_words(channel)} in your area:\n\n" + "\n".join(items_text) + "\n\n"
        + more_text + see_text + (f"{credit}\n" if credit else "") + "\n" + foot_text
    )
    return subject, html, text


def ending(manage: str, ends: float) -> tuple[str, str, str]:
    subject = f"Your home alert ends on {date_words(ends)}"
    html = _page(
        f"<p>Your email alert for new homes ends on {date_words(ends)}. Alerts are few, so each runs for 30 days "
        f"at a time.</p>"
        f'<p><a style="{BUTTON}" href="{escape(manage)}:keep">Keep it for 30 more days</a></p>',
        f'Not needed any more? Do nothing and it ends by itself, or <a href="{escape(manage)}:stop">stop and delete it now</a>.',
    )
    text = (
        f"Your email alert for new homes ends on {date_words(ends)}. Alerts are few, so each runs for 30 days at a time.\n\n"
        f"Keep it for 30 more days: {manage}:keep\n\nNot needed any more? Do nothing and it ends by itself, "
        f"or stop and delete it now: {manage}:stop\n"
    )
    return subject, html, text


def ended(site: str) -> tuple[str, str, str]:
    subject = "Your home alert has ended"
    html = _page(
        "<p>Your email alert for new homes has ended, and we've deleted your email address and the search "
        "with it.</p>"
        f'<p>You can set a new one any time from the homes on <a href="{escape(site)}">homearea.info</a>.</p>',
        "This is the last email about this alert.",
    )
    text = (
        "Your email alert for new homes has ended, and we've deleted your email address and the search with it.\n\n"
        f"You can set a new one any time from the homes on homearea.info: {site}\n\nThis is the last email about this alert.\n"
    )
    return subject, html, text


def manage_link(manage: str) -> tuple[str, str, str]:
    subject = "Your home alert's link"
    html = _page(
        "<p>Here's the link to your email alert for new homes. From it you can confirm, keep or stop it.</p>"
        f'<p><a style="{BUTTON}" href="{escape(manage)}">Open your alert</a></p>',
        "You asked for this link on homearea.info. If you didn't, ignore this email.",
    )
    text = (
        f"Here's the link to your email alert for new homes. From it you can confirm, keep or stop it.\n\n{manage}\n\n"
        "You asked for this link on homearea.info. If you didn't, ignore this email.\n"
    )
    return subject, html, text
