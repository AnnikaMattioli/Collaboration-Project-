import json
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest

from app.feeds import (
    DESCRIPTION_LIMIT,
    MAX_BYTES,
    MAX_ENTRIES,
    POLICIES,
    FeedError,
    ItemRejected,
    canonical_url,
    fetch_feed,
    parse_feed,
    publication_date,
)
from app.seed import DATA_FILE

FIXTURES = Path(__file__).parent / "fixtures"


def test_rss_metadata_and_rejections():
    parsed = parse_feed((FIXTURES / "metadata.rss").read_bytes(), POLICIES["lse"])
    assert parsed.fetched_count == 5
    assert len(parsed.articles) == 3
    assert parsed.rejections == {
        "missing_author_attribution": 1,
        "missing_or_oversized_headline": 1,
    }
    first, duplicate, missing_date = parsed.articles
    assert first["url"] == duplicate["url"]
    assert first["url"].endswith("/example/?edition=uk")
    assert first["headline"] == "Transport & policy"
    assert first["description"] == "A short description. Second paragraph."
    assert first["published_at"] == datetime(2020, 1, 6, 9, tzinfo=UTC)
    assert first["authors"] == ["Alice Example"]
    assert missing_date["published_at"] is None
    assert missing_date["provenance"]["warnings"] == ["publication_date_invalid"]
    assert missing_date["description"] is None
    assert "full_text" not in first
    assert "MUST NOT" not in json.dumps(parsed.articles, default=str)


def test_atom_metadata_and_unsafe_link():
    parsed = parse_feed((FIXTURES / "metadata.atom").read_bytes(), POLICIES["globalvoices"])
    assert parsed.fetched_count == 2
    assert parsed.rejections == {"invalid_article_url": 1}
    article = parsed.articles[0]
    assert article["published_at"] == datetime(2020, 1, 6, 8, tzinfo=UTC)
    assert article["source_guid"] == "fixture-atom-1"
    assert article["description"] == "A short excerpt."
    assert article["provenance"]["licence_url"].endswith("/by/3.0/")


@pytest.mark.parametrize(
    "value,warning",
    [
        ("", "publication_date_missing"),
        ("bad", "publication_date_invalid"),
        ("2020-01-01T12:00:00", "publication_timezone_missing"),
    ],
)
def test_uncertain_dates_are_not_invented(value, warning):
    assert publication_date(value) == (None, warning)


@pytest.mark.parametrize(
    "url",
    [
        "https://evil.example/politicsandpolicy/story/",
        "javascript:alert(1)",
        "https://user:secret@blogs.lse.ac.uk/politicsandpolicy/story/",
        "https://blogs.lse.ac.uk:9000/politicsandpolicy/story/",
        "https://blogs.lse.ac.uk/other-blog/story/",
        "https://blogs.lse.ac.uk:bad/story/",
    ],
)
def test_article_links_are_bounded_to_reviewed_publisher(url):
    with pytest.raises(ItemRejected):
        canonical_url(url, POLICIES["lse"])


@pytest.mark.parametrize(
    "body,code",
    [
        (b"<rss><channel>", "invalid_xml"),
        (b"<html>not a feed</html>", "unsupported_feed"),
        (
            b'<!DOCTYPE rss [<!ENTITY x SYSTEM "https://example.invalid/entity">]><rss>&x;</rss>',
            "invalid_xml",
        ),
        (
            b"<rss><channel><copyright>All rights reserved</copyright></channel></rss>",
            "feed_rights_conflict",
        ),
    ],
)
def test_bad_feeds_fail_explicitly(body, code):
    with pytest.raises(FeedError) as caught:
        parse_feed(body, POLICIES["lse"])
    assert caught.value.code == code


def test_licence_overrides_and_description_limits():
    body = (
        f'<rss xmlns:dc="http://purl.org/dc/elements/1.1/"><channel><item>'
        f"<title>Fixture</title><link>https://blogs.lse.ac.uk/politicsandpolicy/fixture/</link>"
        f"<dc:creator>Example</dc:creator><description>{'x' * 700}</description>"
        f"</item><item><dc:rights>All rights reserved</dc:rights></item></channel></rss>"
    )
    parsed = parse_feed(body.encode(), POLICIES["lse"])
    assert parsed.rejections == {"conflicting_licence": 1}
    assert len(parsed.articles[0]["description"]) == DESCRIPTION_LIMIT
    assert parsed.articles[0]["provenance"]["description_truncated"]


def test_empty_feed_and_entry_limit():
    assert parse_feed(b"<rss><channel/></rss>", POLICIES["lse"]).fetched_count == 0
    parsed = parse_feed(
        b"<rss><channel>" + b"<item/>" * (MAX_ENTRIES + 2) + b"</channel></rss>", POLICIES["lse"]
    )
    assert parsed.fetched_count == MAX_ENTRIES + 2
    assert parsed.rejections["entry_limit"] == 2


def test_publisher_specific_plain_text_licence_is_not_a_general_exemption():
    body = b"<rss><channel><license>Creative Commons Attribution, see our Attribution Policy for details.</license></channel></rss>"
    assert parse_feed(body, POLICIES["globalvoices"]).fetched_count == 0
    with pytest.raises(FeedError, match="rights require review"):
        parse_feed(body, POLICIES["lse"])
    with pytest.raises(FeedError, match="rights require review"):
        parse_feed(
            body.replace(
                b"Creative Commons Attribution, see our Attribution Policy for details.",
                b"An unknown licence",
            ),
            POLICIES["globalvoices"],
        )


def test_runtime_policies_match_the_reviewed_seed():
    records = {record["slug"]: record for record in json.loads(DATA_FILE.read_text())}
    for slug, policy in POLICIES.items():
        assert records[slug]["feed_url"] == policy.url
        assert records[slug]["terms_url"] == policy.terms_url
        assert records[slug]["access_status"] == "permitted_metadata"


def test_temporary_failure_retries_with_backoff():
    calls, delays = [], []

    def handler(request):
        calls.append(request)
        return httpx.Response(503 if len(calls) == 1 else 200, content=b"fixture")

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        assert fetch_feed(POLICIES["lse"], client, delays.append) == b"fixture"
    assert len(calls) == 2
    assert delays == [0.5]


@pytest.mark.parametrize(
    "status,headers",
    [
        (404, {}),
        (302, {"location": "http://127.0.0.1/"}),
        (429, {}),
        (503, {"Retry-After": "3600"}),
    ],
)
def test_nonretryable_responses_do_not_follow_or_hammer(status, headers):
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(status, headers=headers)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client, pytest.raises(FeedError):
        fetch_feed(POLICIES["lse"], client, lambda _: pytest.fail("Unexpected retry"))
    assert len(calls) == 1


def test_timeouts_stop_after_three_attempts():
    calls, delays = [], []

    def handler(request):
        calls.append(request)
        raise httpx.ReadTimeout("private connection details", request=request)

    with (
        httpx.Client(transport=httpx.MockTransport(handler)) as client,
        pytest.raises(FeedError) as caught,
    ):
        fetch_feed(POLICIES["lse"], client, delays.append)
    assert len(calls) == 3
    assert delays == [0.5, 1.0]
    assert "private" not in caught.value.message


def test_oversized_response_is_rejected():
    with (
        httpx.Client(
            transport=httpx.MockTransport(
                lambda _: httpx.Response(200, content=b"x" * (MAX_BYTES + 1))
            )
        ) as client,
        pytest.raises(FeedError) as caught,
    ):
        fetch_feed(POLICIES["lse"], client)
    assert caught.value.code == "response_too_large"
