# Initial outlet research — 19 December 2026

Ten feeds covering UK reporting or analysis were checked with bounded requests; all returned
HTTP 200 and parseable RSS/Atom. [Machine-readable results](source-access-checks.json)
record requested/final URLs, timestamps, media types and item counts. No article text
was retained. An accessible feed is not a reuse licence or a claim of complete coverage.
These are technical checks, not successful ingestion runs.

## Candidates

| Outlet | Primary feed evidence and current result | Usage review and decision |
|---|---|---|
| BBC News | [Official feed documentation](https://support.bbc.co.uk/platform/feeds/LastFifty.htm); [UK feed](https://feeds.bbci.co.uk/news/uk/rss.xml), 26 items | [Official published terms PDF, sections 8 and 15](https://downloads.bbc.co.uk/usingthebbc/bbc_terms_of_use_19September2022english.pdf) restrict extracted metadata and computer analysis. The current [terms page](https://www.bbc.co.uk/usingthebbc/terms-of-use) was inaccessible to the research tool. Permission/current terms verification needed. Seeded, inactive. |
| Sky News | [Publisher RSS guide](https://news.sky.com/info/rss); [UK feed](https://feeds.skynews.com/feeds/rss/uk.xml), 10 items | [Terms linked by Sky News](https://www.sky.com/help/articles/skycom-terms-and-conditions) loaded without the substantive terms body. Reuse rights unconfirmed. Seeded, inactive. |
| The Conversation (UK) | [Publisher feed directory](https://theconversation.com/uk/feeds); [UK Atom feed](https://theconversation.com/uk/articles.atom), 50 items | [Republishing guidelines](https://theconversation.com/uk/republishing-guidelines) allow attributed excerpts with links, restrict editing and systematic republication, and specify author/institution credits and online counter requirements. Establish a bounded excerpt policy and clarify its fit with this comparison tool before activation. Seeded, inactive. |
| The Guardian | [Feed guide](https://www.theguardian.com/help/feeds); [UK news feed](https://www.theguardian.com/uk-news/rss), 45 items | Personal noncommercial feeds; automated reuse needs further clearance. [API terms](https://www.theguardian.com/open-platform/terms-and-conditions): key, daily refresh, separate analysis/ML permission. Seeded, inactive. |
| The Independent | [Publisher feed guide](https://www.independent.co.uk/service/rss-feeds-775086.html); [UK feed](https://www.independent.co.uk/news/uk/rss), 57 items | Personal/noncommercial reading; republication needs licensing. Seeded, inactive. |
| openDemocracy | [Publisher-hosted feed](https://www.opendemocracy.net/rss/), 15 items | [Licensing policy](https://www.opendemocracy.net/syndication-2/) requires per-item licence review and attribution; regular reuse above two pieces/month calls for contact. No automatic approval inferred from a Creative Commons footer. Seeded, inactive. |
| Financial Times | [Publisher-hosted UK feed](https://www.ft.com/rss/home/uk), 9 items | [Republishing terms](https://legal.ft.com/wp-content/uploads/2022/07/Republishing-Terms-26-Aug-2022.pdf) describe licensed feeds and agreed limits, not a blanket free reuse grant. General copyright-policy page could not be retrieved. Seeded, inactive. |
| The Telegraph | [Publisher-hosted feed](https://www.telegraph.co.uk/rss.xml), 120 items | [Terms page](https://www.telegraph.co.uk/about-us/terms-and-conditions/) could not be retrieved. Feed availability verified; storage/analysis permission unconfirmed. Seeded, inactive. |

The [Guardian API access page](https://open-platform.theguardian.com/access/) describes
a free noncommercial tier (including student work), 500 requests/day and one/second.
It still requires registration and compliance with the API terms. No key was requested,
no paid service was added, and no automated analysis rights were assumed.

These observations are implementation decisions based on the pages available during
review. Some documents are older; a successful retrieval does not make a policy newly
published. Recheck applicable terms before activation and again before any public demo.

## Seeded catalogue and initial permitted sources

All ten candidates are seeded offline with verified feed metadata and reuse notes.
Eight remain inactive because their reuse conditions are unresolved or require permission.
After Annika approved academic analysis and broader coverage, two are eligible for the
metadata-only prototype (respecting per-item exclusions and attribution):

| Source | Verified feed | Reuse basis and limits |
|---|---|---|
| LSE British Politics and Policy (academic analysis) | [Publisher-hosted feed](https://blogs.lse.ac.uk/politicsandpolicy/feed/), 10 items | [Republishing policy](https://blogs.lse.ac.uk/republishing-policy/): CC BY 4.0 unless marked otherwise. Credit title, author, source and licence; retain notices, note edits, exclude third-party media and avoid implied endorsement. |
| Global Voices (UK coverage) | [UK feed](https://globalvoices.org/-/world/western-europe/united-kingdom/feed/), 15 items; listed in [publisher feed directory](https://globalvoices.org/feeds/) | [Republishing guidelines](https://globalvoices.org/about/global-voices-attribution-policy/): CC BY 3.0 unless marked otherwise. Retain author and original link, licence and changes; third-party media excluded. |

LSE adds academic commentary, not another daily news service. Global Voices is
Netherlands-based ([publisher details](https://globalvoices.org/about/)); only its UK
feed is selected. `country: NL` describes its publisher location, not the feed's scope.
This is a diverse initial corpus, not a representative sample of UK journalism or a
balanced set of political views. Ratings remain independent of source selection.

Both feeds expose creator metadata. Phase 3 must retain author/licence attribution,
reject items with conflicting permissions, and restrict storage to headlines, supplied
short descriptions and provenance. No images or full article text are approved by this
configuration. Display supporting analysis separately from the unchanged source text.

Global Voices' newest UK item at verification was 29 September 2026; a successful fetch
does not imply recent reporting. Publication recency and ingestion freshness must be
presented separately. Sparse/different editorial coverage may limit story matching.
No publisher contact, paid service, or generative model has been introduced.

Ratings are intentionally absent. No candidate's political leaning is inferred from
its name, ownership, selection, self-description or this research.
