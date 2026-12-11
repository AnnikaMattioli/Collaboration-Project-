# UK News Bias Checker

A web app that compares how UK news outlets cover the same stories, helping readers explore differences in coverage, headlines, framing, and political perspective.

Inspired by Ground News, built as a collaborative university project.

Backend setup: [backend/README.md](backend/README.md). Initial frontend API contract:
[docs/api-contract.md](docs/api-contract.md). Phase 1 implements `/health` only;
the remaining endpoints are planned.

## What we’re building

Users will be able to:

- Browse stories grouped from multiple news outlets.
- Compare headlines and article links for the same story.
- See which tracked outlets covered a story and which have no matching article in our dataset.
- View sourced political leaning labels for outlets.
- Explore article-level framing signals, including loaded language, quoted sources, and differences in emphasis.
- Filter stories by topic, outlet, date, and political leaning.

We will distinguish **outlet-level ratings** from **article-level analysis**. An outlet’s general political leaning does not determine the bias of every article it publishes.

## First-month scope

Build a working prototype containing all three core areas:

1. **Coverage comparison:** group related articles and show coverage across tracked outlets.
2. **Political leaning:** display sourced outlet ratings, with attribution and an “unrated” option.
3. **Framing comparison:** compare headlines and show explainable language signals.

Start with approximately 6–10 UK-focused outlets and a limited set of topics. Expand once ingestion and story grouping work reliably.

For the first version, framing analysis will focus on headlines and descriptions. Full-text analysis will depend on permitted access to article content.

## Tech stack

| Layer | Technology |
|---|---|
| Frontend | Next.js, TypeScript |
| Backend | Python, FastAPI |
| Database | PostgreSQL |
| Article processing | Python, text similarity and clustering |
| Development | Git, GitHub, Docker Compose |
| Testing | pytest for backend; frontend component and browser tests |

Use free tools and local development wherever possible. Paid AI APIs are optional future additions.

## Responsibilities

### Annika — Backend and data processing

- Design the database schema and API.
- Build news ingestion using permitted RSS feeds and APIs.
- Normalise article metadata and remove duplicates.
- Group articles covering the same story.
- Store outlet ratings with their sources and methodology.
- Implement coverage summaries and framing signals.
- Add scheduled ingestion, error handling, and backend tests.
- Document API endpoints and local setup.

### James — Frontend and user experience

- Design the page layouts and navigation.
- Build the story feed and filtering controls.
- Build the story comparison page.
- Display outlet ratings, coverage, and framing explanations.
- Integrate the frontend with the backend API.
- Handle loading, empty, and error states.
- Make the interface responsive and accessible.
- Add tests for important user journeys.

### Shared work

- Agree on the API contract and example responses early.
- Choose the initial outlets and topics.
- Define what each rating and signal means.
- Review story clusters and analysis against real examples.
- Review each other’s pull requests.
- Integrate regularly and prepare the final demo.

## How the system works

```text
RSS feeds / permitted APIs
            |
            v
Fetch and normalise articles
            |
            v
Remove duplicates and store metadata
            |
            v
Group articles into stories
            |
            v
Calculate coverage and framing signals
            |
            v
FastAPI → Next.js interface
```

Ingestion runs separately from user requests so browsing the app does not trigger scraping.

## Data collection

Prefer RSS feeds and permitted news APIs. Evaluate each source for:

- Availability and usage terms.
- Free usage limits.
- Metadata and text available.
- Update frequency.
- Attribution requirements.

Store article URLs, outlet names, headlines, publication times, descriptions, and ingestion timestamps. Store additional text only where permitted.

Show links to the original reporting and make the dataset’s limits visible.

## Analysis approach

### Grouping articles into stories

Start with publication time, headline similarity, and named entities. Evaluate a free, locally running text embedding model if basic matching is insufficient.

Give each article a story assignment and retain enough information to inspect incorrect matches.

### Coverage gaps

For each story, show which tracked outlets have matching articles.

Use wording such as **“No matching article found in our dataset”**. Missing coverage may reflect ingestion failures, matching errors, or limited access.

### Political leaning

Use existing outlet ratings where reuse is permitted. Record:

- Rating and rating source.
- Link to the methodology.
- Date recorded or reviewed.
- Any uncertainty or disagreement.

Do not invent ratings for unsupported outlets. Keep outlet ratings separate from article analysis.

### Article framing

Begin with transparent signals:

- Potentially loaded terms, highlighted in context.
- Differences in headline wording.
- People and organisations mentioned.
- Quoted sources, where sufficient text is available.
- Differences in emphasis between articles.

Treat these as indicators for readers to inspect. Sentiment alone will not be used as a political bias score.

## Initial data model

| Entity | Purpose |
|---|---|
| Outlet | Name, website, feeds, and country |
| OutletRating | Political leaning, source, methodology, and review date |
| Article | URL, headline, description, outlet, and timestamps |
| Story | Group of articles about the same event |
| StoryArticle | Article membership and matching score |
| ArticleAnalysis | Framing signals, supporting text, and analysis version |
| IngestionRun | Fetch status, errors, and freshness |

## Initial API

Agree on example JSON responses during week one so frontend and backend development can proceed independently.

| Endpoint | Purpose |
|---|---|
| `GET /stories` | Paginated stories with filters |
| `GET /stories/{id}` | Story details and related articles |
| `GET /stories/{id}/coverage` | Coverage across tracked outlets |
| `GET /articles/{id}/analysis` | Framing signals and supporting evidence |
| `GET /outlets` | Tracked outlets and sourced ratings |
| `GET /health` | Backend availability |

Responses should include data freshness and analysis availability where relevant.

## Four-week plan

| Week | Annika — Backend | James — Frontend | Shared outcome |
|---|---|---|---|
| 1 | Set up FastAPI/PostgreSQL, schema, and initial ingestion | Set up Next.js, layouts, feed, and comparison page using mock data | Agree API contract; display real articles end to end |
| 2 | Add deduplication, initial story grouping, and coverage endpoint | Connect live feed, filters, and coverage comparison | Browse grouped stories and compare outlet coverage |
| 3 | Add sourced outlet ratings and baseline framing analysis | Display leaning labels, headline comparisons, and analysis explanations | All three core features work end to end |
| 4 | Improve matching, ingestion reliability, and backend checks | Improve accessibility, responsive layouts, and user journey tests | Test against real examples, fix issues, and prepare demo |

If time becomes tight, reduce the number of outlets and topics while retaining a basic implementation of each core feature.

## Validation

- Manually label a small set of article pairs as “same story” or “different story” to evaluate grouping.
- Check duplicate detection and inconsistent timestamps.
- Verify coverage summaries against stored articles.
- Ensure each outlet rating links to its supporting source.
- Ensure framing signals show supporting text.
- Test ingestion failures and missing analysis.
- Test the main journey: browse → open story → compare outlets → visit source.

## Collaboration workflow

Suggested repository structure:

```text
frontend/
backend/
docs/
docker-compose.yml
.env.example
README.md
```

- Use GitHub Issues for small, clearly owned tasks.
- Work in feature branches and open pull requests.
- Keep the main branch runnable.
- Review each other’s changes.
- Agree API changes together and update mock responses.
- Keep secrets out of Git; document configuration in `.env.example`.
- Integrate throughout the month.

## Definition of done

The prototype is ready when:

- Multiple UK outlets ingest successfully.
- Articles are grouped into inspectable stories.
- Users can compare headlines and coverage.
- Outlet ratings include attribution.
- Framing signals include explanations and evidence.
- Data limitations and freshness are visible.
- The app runs locally using documented instructions.
- Both contributors can demonstrate the complete user journey.

## Future improvements

- More outlets and countries.
- Better story clustering and topic classification.
- Broader full-text analysis where permitted.
- Coverage trends over time.
- User feedback on incorrect matches.
- Optional AI-generated comparisons with evidence links.
