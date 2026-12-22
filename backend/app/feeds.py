"""Bounded RSS/Atom fetching and metadata-only normalisation. No article-page requests."""

import re
import time
import unicodedata
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from xml.etree.ElementTree import ParseError

import httpx
from defusedxml.common import DefusedXmlException
from defusedxml.ElementTree import fromstring

MAX_BYTES = 2_000_000
MAX_ENTRIES = 100
DESCRIPTION_LIMIT = 500
TIMEOUT = httpx.Timeout(10, connect=5)
USER_AGENT = "UKNewsBiasChecker-UniversityPrototype/0.1 (metadata RSS reader)"
ATOM = "{http://www.w3.org/2005/Atom}"


@dataclass(frozen=True)
class FeedPolicy:
    url: str
    article_host: str
    article_path: str
    licence_url: str
    terms_url: str
    rights_notices: tuple[str, ...] = ()


# Changing an outlet row cannot turn the worker into an arbitrary URL fetcher.
# Add sources here only after feed, content and reuse-policy review.
POLICIES = {
    "lse": FeedPolicy(
        "https://blogs.lse.ac.uk/politicsandpolicy/feed/",
        "blogs.lse.ac.uk",
        "/politicsandpolicy/",
        "https://creativecommons.org/licenses/by/4.0/",
        "https://blogs.lse.ac.uk/republishing-policy/",
    ),
    "globalvoices": FeedPolicy(
        "https://globalvoices.org/-/world/western-europe/united-kingdom/feed/",
        "globalvoices.org",
        "/",
        "https://creativecommons.org/licenses/by/3.0/",
        "https://globalvoices.org/about/global-voices-attribution-policy/",
        ("Creative Commons Attribution, see our Attribution Policy for details.",),
    ),
}


class FeedError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


class ItemRejected(Exception):
    pass


def fetch_feed(policy: FeedPolicy, client: httpx.Client, sleep=time.sleep) -> bytes:
    """At most three attempts; redirects and publisher-requested delays are not followed."""
    for attempt in range(3):
        started = time.monotonic()
        retry = False
        try:
            with client.stream(
                "GET",
                policy.url,
                timeout=TIMEOUT,
                follow_redirects=False,
                headers={
                    "User-Agent": USER_AGENT,
                    "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml",
                },
            ) as response:
                if response.status_code == 429 or (
                    response.status_code >= 400 and response.headers.get("Retry-After")
                ):
                    raise FeedError("retry_later", "Publisher requested a later attempt")
                if response.status_code in {408, 500, 502, 503, 504}:
                    retry = True
                elif response.status_code != 200:
                    raise FeedError("http_error", f"Feed returned HTTP {response.status_code}")
                else:
                    content = bytearray()
                    for chunk in response.iter_bytes(chunk_size=65_536):
                        if time.monotonic() - started > 20:
                            raise FeedError(
                                "response_deadline", "Feed response exceeded time budget"
                            )
                        content.extend(chunk)
                        if len(content) > MAX_BYTES:
                            raise FeedError(
                                "response_too_large", "Feed exceeded the response size limit"
                            )
                    return bytes(content)
        except httpx.TransportError:
            retry = True
        if retry and attempt < 2:
            sleep(0.5 * (2**attempt))
    raise FeedError("fetch_failed", "Feed unavailable after three bounded attempts")


class PlainText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self.hidden += 1
        if tag in {"p", "div", "br", "li"}:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in {"script", "style"}:
            self.hidden = max(0, self.hidden - 1)
        if tag in {"p", "div", "li"}:
            self.parts.append(" ")

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def plain_text(value: str) -> str:
    parser = PlainText()
    parser.feed(value)
    result = "".join(parser.parts)
    return " ".join(
        "".join(
            char
            for char in result
            if not unicodedata.category(char).startswith("C") or char.isspace()
        ).split()
    )


def local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def field(node, name: str) -> str:
    for child in node:
        if local_name(child.tag) == name:
            return "".join(child.itertext()).strip()
    return ""


def canonical_url(value: str, policy: FeedPolicy) -> str:
    try:
        parts = urlsplit(value.strip())
        if (
            parts.scheme.lower() not in {"https", "http"}
            or parts.hostname != policy.article_host
            or parts.username
            or parts.password
            or parts.port not in {None, 80 if parts.scheme.lower() == "http" else 443}
            or not parts.path.startswith(policy.article_path)
            or re.search(r"[\s\x00-\x1f]", value)
        ):
            raise ValueError("Unsupported article URL")
        query = [
            (key, val)
            for key, val in parse_qsl(parts.query, keep_blank_values=True)
            if not key.lower().startswith("utm_")
            and key.lower() not in {"fbclid", "gclid", "mc_cid", "mc_eid"}
        ]
        result = urlunsplit(
            (parts.scheme.lower(), policy.article_host, parts.path or "/", urlencode(query), "")
        )
        if len(result) > 2048 or len(value) > 2048:
            raise ValueError("Article URL too long")
        return result
    except (ValueError, UnicodeError) as exc:
        raise ItemRejected("invalid_article_url") from exc


def publication_date(value: str) -> tuple[datetime | None, str | None]:
    if not value:
        return None, "publication_date_missing"
    try:
        try:
            result = datetime.fromisoformat(value)
        except ValueError:
            result = parsedate_to_datetime(value)
        if result.tzinfo is None:
            return None, "publication_timezone_missing"
        return result.astimezone(UTC), None
    except (ValueError, TypeError, OverflowError):
        return None, "publication_date_invalid"


def check_licence(node, policy: FeedPolicy) -> None:
    """Reject explicit conflicting/unrecognised rights; defaults come from reviewed policies."""
    for child in node:
        name = local_name(child.tag)
        value = "".join(child.itertext())
        if name in {"rights", "license", "licence", "copyright"} or (
            name == "link" and child.get("rel") == "license"
        ):
            value = " ".join(
                [
                    value,
                    child.get("href", ""),
                    child.get("resource", ""),
                    child.get("{http://www.w3.org/1999/02/22-rdf-syntax-ns#}resource", ""),
                ]
            )
            licences = re.findall(r"https?://creativecommons\.org/licenses/[^\s<>\"']+", value)
            if "all rights reserved" in value.lower():
                raise ItemRejected("conflicting_licence")
            if (
                name != "copyright"
                and not licences
                and " ".join(value.split()) not in policy.rights_notices
            ):
                raise ItemRejected("unrecognised_licence")
            for licence in licences:
                if licence.replace("http://", "https://").rstrip("/") != policy.licence_url.rstrip(
                    "/"
                ):
                    raise ItemRejected("conflicting_licence")


def normalise_item(node, policy: FeedPolicy, atom: bool) -> dict:
    check_licence(node, policy)
    headline = plain_text(field(node, "title"))
    if not headline or len(headline) > 500:
        raise ItemRejected("missing_or_oversized_headline")
    if atom:
        url = next(
            (
                link.get("href", "")
                for link in node.findall(f"{ATOM}link")
                if link.get("rel", "alternate") == "alternate"
            ),
            "",
        )
    else:
        url = field(node, "link")
    url = url.strip()
    canonical = canonical_url(url, policy)
    authors = []
    for child in node:
        if local_name(child.tag) in {"creator", "author"}:
            author = plain_text(field(child, "name") if atom else "".join(child.itertext()))
            if author and author not in authors:
                authors.append(author[:200])
    if not authors:
        raise ItemRejected("missing_author_attribution")
    published, warning = publication_date(field(node, "published" if atom else "pubdate"))
    description = plain_text(field(node, "summary" if atom else "description"))
    provenance = {
        "normalisation_version": "rss-metadata-1",
        "format": "atom" if atom else "rss",
        "description_truncated": len(description) > DESCRIPTION_LIMIT,
        "licence_url": policy.licence_url,
        "terms_url": policy.terms_url,
        "licence_basis": "publisher_policy_with_no_conflicting_feed_rights",
        "text_basis": ["headline"] + (["description"] if description else []),
        "warnings": [warning] if warning else [],
    }
    if published and published > datetime.now(UTC):
        provenance["warnings"].append("publication_date_in_future")
    return {
        "url": canonical,
        "original_url": url,
        "source_url": policy.url,
        "source_guid": plain_text(field(node, "id" if atom else "guid"))[:1000] or None,
        "headline": headline,
        "description": description[:DESCRIPTION_LIMIT] or None,
        "authors": authors,
        "published_at": published,
        "content_permission_url": policy.licence_url,
        "content_attribution": f"{headline} — {', '.join(authors)}; {url}; {policy.licence_url}",
        "provenance": provenance,
    }


@dataclass
class ParsedFeed:
    fetched_count: int
    articles: list[dict]
    rejections: Counter


def parse_feed(content: bytes, policy: FeedPolicy) -> ParsedFeed:
    if len(content) > MAX_BYTES:
        raise FeedError("response_too_large", "Feed exceeded the response size limit")
    try:
        root = fromstring(content, forbid_dtd=True, forbid_entities=True, forbid_external=True)
    except (ParseError, DefusedXmlException) as exc:
        raise FeedError("invalid_xml", "Feed XML could not be safely parsed") from exc
    atom = root.tag == f"{ATOM}feed"
    if atom:
        channel = root
        items = root.findall(f"{ATOM}entry")
    elif root.tag == "rss" and root.find("channel") is not None:
        channel = root.find("channel")
        items = channel.findall("item")
    else:
        raise FeedError("unsupported_feed", "Expected RSS 2.0 or Atom")
    try:
        check_licence(channel, policy)
    except ItemRejected as exc:
        raise FeedError("feed_rights_conflict", "Feed-level rights require review") from exc
    rejections = Counter()
    articles = []
    for item in items[:MAX_ENTRIES]:
        try:
            articles.append(normalise_item(item, policy, atom))
        except ItemRejected as exc:
            rejections[str(exc)] += 1
    if len(items) > MAX_ENTRIES:
        rejections["entry_limit"] += len(items) - MAX_ENTRIES
    return ParsedFeed(len(items), articles, rejections)
