"""Feedback from the app's "Report a problem" form, as GitHub issues in the public repo (2026-12-13).

Andrew's decisions: an issue in beveradb/home-area-helper, labelled; context the person can see
before sending; search contents only when they choose to include them; the repo is public, so
anything that looks like an email address or a phone number is taken out of the message, and a
contact the person chooses to give never goes in the issue: it goes to Andrew alone (the ntfy push,
and the `feedback` table here for 90 days next to the issue's number).

Guards: Cloudflare Turnstile (a token is used once), per-address limits (3 an hour, 10 a day), a
cap for everyone (50 a day), and size limits on every field. The GitHub token is fine-grained,
issues-write on this one repo, and lives on hf2 only (`GITHUB_FEEDBACK_TOKEN`).
"""

from __future__ import annotations

import logging
import re
from typing import Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field, field_validator

from .config import Settings

log = logging.getLogger("hah_listings")

GITHUB_API = "https://api.github.com"
USER_AGENT = "homearea-feedback/1.0"
KIND_LABELS = {"broken": "broken", "idea": "idea", "other": None}
KIND_TITLES = {"broken": "Problem", "idea": "Idea", "other": "Feedback"}
CONTACT_KEEP_S = 90 * 86400

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# a run of 7+ digits, allowing spaces, dots, dashes, brackets and a leading +, as phone numbers are written
# (a full stop may end the sentence after it; a dot followed by a digit is a version or a decimal)
PHONE = re.compile(r"(?<![\w.])\+?\(?\d(?:[\s().-]*\d){6,}(?!\w|\.\d)")
CONTROL = re.compile(r"[\x00-\x1f\x7f]")
ZWSP = "​"  # after an @, so a handle in a cell mentions no one
_ID = r"^[a-z0-9-]{1,24}$"


class Context(BaseModel):
    """What the app says about where the person was; shown to them in the form before sending."""

    model_config = ConfigDict(extra="forbid")
    region: str | None = Field(default=None, pattern=_ID)
    version: str | None = Field(default=None, pattern=r"^[0-9a-z.+-]{1,20}$")
    page: str | None = Field(default=None, pattern=_ID)  # where the form was opened: homes, why, search, areas, info
    doing: str | None = Field(default=None, max_length=200)  # the app's own words, e.g. "Homes: none came back"
    userAgent: str | None = Field(default=None, max_length=300)


class Included(BaseModel):
    """Search contents, only when the person ticked to include them."""

    model_config = ConfigDict(extra="forbid")
    query: str | None = Field(default=None, max_length=200)  # what they typed into place search
    link: str | None = Field(default=None, max_length=4000, pattern=r"^https://homearea\.info/[^\s]*$")  # the search's link
    detail: str | None = Field(default=None, max_length=400)  # e.g. the "Why here?" line in question


class FeedbackRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    turnstileToken: str = Field(min_length=1, max_length=4096)
    kind: Literal["broken", "idea", "other"]
    message: str = Field(min_length=3, max_length=2000)
    contact: str | None = Field(default=None, max_length=200)
    context: Context = Field(default_factory=Context)
    include: Included | None = None

    @field_validator("message")
    @classmethod
    def _not_blank(cls, v: str) -> str:
        if len(v.strip()) < 3:
            raise ValueError("message")
        return v.strip()


def scrub(text: str) -> str:
    """Email addresses and phone numbers out: the issue is public."""
    return PHONE.sub("[number removed]", EMAIL.sub("[email removed]", text))


def _fence(text: str) -> str:
    """Text shown verbatim: no Markdown, links, @mentions or #references take effect inside."""
    body = text.replace("```", "ʼʼʼ")
    return f"```text\n{body}\n```"


def _cell(text: str, scrubbed: bool = True) -> str:
    """One table cell's text: one line (every kind of line break, a lone CR too), no pipes, backticks or live @mentions."""
    t = scrub(text) if scrubbed else EMAIL.sub("[email removed]", text)
    t = re.sub(r"\s+", " ", CONTROL.sub(" ", t)).strip()
    return t.replace("|", "/").replace("`", "'").replace("@", "@" + ZWSP)


def title_of(req: FeedbackRequest) -> str:
    first = scrub(req.message).splitlines()[0].strip()
    first = re.sub(r"[@#`<>]", "", first)
    if len(first) > 70:
        first = first[:69].rstrip() + "…"
    where = f" [{req.context.region}]" if req.context.region else ""
    return f"{KIND_TITLES[req.kind]}{where}: {first}"


def body_of(req: FeedbackRequest) -> str:
    c = req.context
    rows = [
        ("Region", c.region),
        ("App version", c.version),
        ("Opened from", c.page),
        ("What was happening", c.doing),
        ("Browser", c.userAgent),
    ]
    lines = [_fence(scrub(req.message)), "", "| | |", "|---|---|"]
    # a browser's name has version numbers that look like phone numbers to `scrub`: only emails come out of it
    lines += [f"| {k} | `{_cell(v, scrubbed=k != 'Browser')}` |" for k, v in rows if v]
    inc = req.include
    if inc and (inc.query or inc.link or inc.detail):
        lines += ["", "**Included by the person:**", ""]
        if inc.query:
            lines += ["Searched for:", _fence(scrub(inc.query))]
        if inc.detail:
            lines += ["About:", _fence(scrub(inc.detail))]
        if inc.link:
            lines += ["The search:", _fence(inc.link)]
    lines += [
        "",
        "_Sent from the form on homearea.info. A contact, if given, is kept private and isn't shown here._",
    ]
    return "\n".join(lines)


def labels_of(req: FeedbackRequest) -> list[str]:
    label = KIND_LABELS[req.kind]
    return ["feedback", label] if label else ["feedback"]


class GitHubUnavailable(Exception):
    pass


async def _github(s: Settings, client: httpx.AsyncClient, method: str, path: str, payload: dict, expect: int) -> dict:
    """One call on the repo's issues. Raises GitHubUnavailable unless it answers `expect`."""
    try:
        r = await client.request(
            method,
            f"{GITHUB_API}/repos/{s.feedback_repo}/issues{path}",
            json=payload,
            headers={
                "Authorization": f"Bearer {s.github_feedback_token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": USER_AGENT,
            },
            timeout=15,
        )
    except Exception as exc:
        log.warning("feedback: GitHub unreachable: %s", type(exc).__name__)
        raise GitHubUnavailable() from exc
    if r.status_code != expect:
        log.warning("feedback: GitHub answered HTTP %s", r.status_code)
        raise GitHubUnavailable()
    return r.json()


async def create_issue(s: Settings, client: httpx.AsyncClient, title: str, body: str, labels: list[str]) -> tuple[int, str]:
    """The new issue's number and address. Raises GitHubUnavailable."""
    data = await _github(s, client, "POST", "", {"title": title, "body": body, "labels": labels}, 201)
    return int(data["number"]), str(data["html_url"])


class GitHubIssues:
    """Issues the service opens and closes itself (health.py). Raises GitHubUnavailable."""

    def __init__(self, s: Settings, client: httpx.AsyncClient):
        self.s, self.client = s, client

    async def open(self, title: str, body: str, labels: list[str]) -> int:
        return (await create_issue(self.s, self.client, title, body, labels))[0]

    async def close(self, number: int, comment: str) -> None:
        # closed first: if the comment then fails, a retry closes again and comments once
        await _github(self.s, self.client, "PATCH", f"/{number}", {"state": "closed", "state_reason": "completed"}, 200)
        await _github(self.s, self.client, "POST", f"/{number}/comments", {"body": comment}, 201)
