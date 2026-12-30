# product-update-digest

**[View the live digest →](https://mrajcok.github.io/product-update-digest/)**

A daily cron job that scrapes news and blog posts from Cribl, Ocient, and Palo Alto Networks (XSIAM) — blog posts, press releases, and product release notes — summarizes them with an LLM via [OpenRouter](https://openrouter.ai), publishes a static feed to GitHub Pages, and stores embeddings in a [sqlite-vec](https://github.com/asg017/sqlite-vec) vector database for retrieval by an AI assistant using MCP server `hermes/digest_mcp.py` or the `tools/search.py` or `tools/rag.py` CLI.

## What it does

1. **Scrapes** Cribl, Ocient, and Palo Alto Networks (XSIAM only) for new or changed content
2. **Deduplicates** using SQLite — skips unchanged content via URL tracking and SHA-256 content hashing
3. **Summarizes** each new item using a configurable LLM (default: `google/gemma-4-26b-a4b-it` via OpenRouter)
4. **Stores** summaries and two types of embeddings in sqlite-vec: whole-document vectors for semantic search, and overlapping chunks for RAG (default: `google/gemini-embedding-2` via OpenRouter)
5. **Publishes** a static HTML digest to GitHub Pages

## Requirements

- Python 3.13
- [uv](https://docs.astral.sh/uv/) — fast Python package manager
- [OpenRouter](https://openrouter.ai) API key or local Ollama server for LLM calls
- GitHub personal access token with `repo` scope (for pushing to GitHub Pages)

## Setup

```bash
# install uv (once per machine)
curl -LsSf https://astral.sh/uv/install.sh | sh

git clone https://github.com/<you>/product-update-digest.git
cd product-update-digest
make sync
cp .env.example .env
# edit .env with your API keys and config
```

`make sync` runs `uv sync --extra dev`, which creates the venv and installs all dependencies. No separate services required.

## Configuration

All configuration is via environment variables (`.env` file locally, system env in production):

| Variable | Description |
|---|---|
| `OPENROUTER_API_KEY` | OpenRouter API key |
| `OPENROUTER_SUMMARIZATION_MODEL` | LLM for summaries (default: `google/gemma-4-26b-a4b-it`) |
| `OPENROUTER_STAGE_SUMMARIZATION_MODEL` | LLM for `--stage summarize` (defaults to `OPENROUTER_SUMMARIZATION_MODEL`) |
| `OPENROUTER_RAG_MODEL` | LLM for RAG Q&A in `tools/rag.py` (defaults to `OPENROUTER_SUMMARIZATION_MODEL`) |
| `OPENROUTER_EMBEDDING_MODEL` | Embedding model (default: `google/gemini-embedding-2`) |
| `EMBEDDING_DIMENSIONS` | Vector dimensions matching the embedding model (default: `3072`) |
| `MAX_SOURCE_TEXT_CHARS` | Chars of raw text fed to the whole-doc embedding model (default: `15000`) |
| `SUMMARIZER_CONTENT_CHARS` | Chars of raw text sent to the summarization LLM (default: `15000`) |
| `SEARCH_SCORE_THRESHOLD` | Minimum cosine similarity (0–1) to return a search or RAG result (default: `0.10`) |
| `RAG_CHUNK_SIZE_CHARS` | Characters per RAG chunk (default: `2000`) |
| `RAG_CHUNK_OVERLAP_CHARS` | Overlap between consecutive chunks (default: `200`) |
| `SQLITE_DB_PATH` | Path to SQLite database (default: `data/product_updates.db`) |
| `GITHUB_TOKEN` | GitHub PAT for pushing to gh-pages |
| `GITHUB_REPO` | Target GitHub repo for Pages (e.g., `username/product-updates`) |
| `GITHUB_PAGES_BRANCH` | Branch to publish to (default: `gh-pages`) |
| `MAX_ARTICLE_AGE_DAYS` | How far back to index articles (default: `30`) |
| `COMPANY_PAGE_LIMIT` | Max articles shown on each vendor page on GitHub Pages (default: `30`; all articles are still searchable in the vector DB) |
| `MAX_API_RETRIES` | Max retry attempts for LLM/embedding API calls (default: `5`) |
| `OLLAMA_BASE_URL` | Local Ollama server URL (e.g. `http://localhost:11434/v1`); when set, takes precedence over OpenRouter for summarization and RAG |
| `OLLAMA_SUMMARIZATION_MODEL` | Ollama model for full-pipeline summarization (e.g. `gemma3:4b`) |
| `OLLAMA_STAGE_SUMMARIZATION_MODEL` | Ollama model for `--stage summarize`; defaults to `OLLAMA_SUMMARIZATION_MODEL` |
| `OLLAMA_RAG_MODEL` | Ollama model for RAG Q&A; defaults to `OLLAMA_SUMMARIZATION_MODEL` |
| `DISCORD_NOTIFY` | Post a per-vendor summary to Discord after each run (default: `true`; set `false` to disable) |
| `DISCORD_NOTIFY_METHOD` | `webhook` (default) or `hermes` |
| `DISCORD_WEBHOOK_URL` | Discord webhook URL; required when `DISCORD_NOTIFY_METHOD=webhook` |
| `DISCORD_HERMES_CHANNEL` | Channel to send to via hermes CLI (default: `discord:#general`); required when `DISCORD_NOTIFY_METHOD=hermes` |
| `DISCORD_HERMES_BIN` | Path to the hermes binary (default: `/home/hermes/.local/bin/hermes`) |

### Discord run-completion notification

After each daily run the digest posts a per-vendor summary to Discord (**on by default**).

**Method: webhook** — create a webhook in your Discord channel settings and set `DISCORD_WEBHOOK_URL`. No hermes dependency.

**Method: hermes** — uses the hermes CLI and your existing bot token. Set `DISCORD_NOTIFY_METHOD=hermes` and `DISCORD_HERMES_CHANNEL`.

The message looks like:

```
**Daily digest complete**
• Cribl: 3 new articles
• Ocient: 1 new article
• Palo Alto XSIAM: 5 found, 4 processed (1 failed)
**Total: 9 found, 8 processed**
```

Notification errors are logged as warnings and never interrupt the pipeline. Set `DISCORD_NOTIFY=false` to disable.

### Model recommendations
As of 2026-05-30, evaluated by Claude Sonnet 4.6.

**Summarization** (`OPENROUTER_SUMMARIZATION_MODEL` / `OPENROUTER_STAGE_SUMMARIZATION_MODEL`):

| Model | Input | Output | Notes |
|---|---|---|---|
| `google/gemma-4-26b-a4b-it:free` | free | free | Rate-limited; good for `--stage summarize` testing |
| `google/gemma-3-12b-it` | $0.04/M | $0.13/M | Budget pick; solid quality |
| `google/gemma-3-27b-it` | $0.08/M | $0.16/M | **Best bang-for-buck; default** |
| `deepseek/deepseek-v4-flash` | $0.10/M | $0.20/M | Fast; 1M context window |
| `deepseek/deepseek-v3.2` | $0.25/M | $0.38/M | Higher quality step-up |
| `anthropic/claude-haiku-4-5` | ~$1/M | ~$5/M | Reference point; 6–30× pricier than Gemma |

**Expected cost with `google/gemma-3-27b-it`:** a typical article (2,000 token input, 300 token output) costs roughly $0.0002. At 5 new articles per day that's ~$0.001/day or **under $0.04/month**. A full corpus re-summarization of 300 articles costs about $0.06 total.

**Embeddings** (`OPENROUTER_EMBEDDING_MODEL` / `EMBEDDING_DIMENSIONS`):

| Model | Price | Dimensions | Notes |
|---|---|---|---|
| `google/gemini-embedding-2` | $0.20/M | 3072 | **Default; served by Google Vertex** |
| `qwen/qwen3-embedding-8b` | $0.01/M | 4096 | Former default; no longer served by Nebius without BYOK |
| `openai/text-embedding-3-small` | $0.02/M | 1536 | Well-tested; former default |
| `openai/text-embedding-3-large` | $0.13/M | 3072 | OpenAI's best; diminishing returns here |

**Expected cost with `google/gemini-embedding-2`:** re-embedding a corpus of ~300 articles plus their RAG chunks (~1.5M tokens total) costs about $0.30. Ongoing daily cost is a fraction of a cent.

> **Note:** switching embedding models requires re-embedding your entire vector store since vector dimensions must be consistent. Drop the `vec_items` and `vec_embeddings` tables and re-run the full pipeline.

## Usage

```bash
uv run digest                   # full pipeline: scrape → summarize → vector → publish
uv run digest --site cribl      # run only the Cribl scraper (default: all three)
uv run digest --site xsiam      # run only the Palo Alto XSIAM scraper
uv run digest --publish         # rebuild full site from DB and push to GitHub Pages

# Count discoverable URLs without scraping or writing to the DB
uv run digest --count                          # all vendors, default 30-day window
uv run digest --count --site cribl             # one vendor
uv run digest --count --site cribl --since 2026-01-01   # custom date window

# Override the article age cutoff for any command (overrides MAX_ARTICLE_AGE_DAYS)
uv run digest --since 2026-01-01               # full pipeline back to Jan 1
uv run digest --stage scrape --since 2026-01-01 --site cribl   # backfill scrape
```

### Pipeline stages (for development / testing)
All stage commands write preview HTML to `data/dry-run/` for local review before publishing.

Run one stage at a time with `--stage <name>`:

| Stage | Command | What it does |
|---|---|---|
| scrape | `uv run digest --stage scrape` | Fetches pages, caches text in SQLite, writes `data/dry-run/` scrape preview |
| summarize | `uv run digest --stage summarize` | Calls LLM on cached articles, writes summary preview to `data/dry-run/` |
| vector | `uv run digest --stage vector` | Embeds cached articles (whole-doc + chunks) into a temp store (`data/dry-run/vec_test.db`), writes full-text listing preview |
| render | `uv run digest --stage render` | Renders the full site from the DB to `data/dry-run/` for local review |

The `scrape`, `summarize`, and `vector` stages write **preview** HTML to `data/dry-run/` showing only the articles processed in that run — they are not suitable for publishing directly. Use `--stage render` to generate a full preview of the site as it would appear on GitHub Pages, then `--publish` to push it. `--stage render` is also useful as a recovery tool if the published pages ever get into a bad state.

`--stage summarize` uses `OPENROUTER_STAGE_SUMMARIZATION_MODEL` (falls back to `OPENROUTER_SUMMARIZATION_MODEL` if unset). Set it to a free-tier model (e.g. `google/gemma-4-26b-a4b-it:free`) to avoid charges during testing. Alternatively, set `OLLAMA_BASE_URL` to use a local model instead.

Use `--limit N` to control how many articles per company are processed. Defaults to 1 for `scrape` and `summarize`; all cached articles for `vector` and `render`.

Use `--category` to filter by article type — useful for checking whether summaries look right for each category:

| Value | Description |
|---|---|
| `blog` | Blog posts |
| `press_release` | Press releases |
| `product` | Product page changes |

```bash
uv run digest --stage scrape --limit 5 --site ocient
uv run digest --stage scrape --limit 3 --site xsiam
uv run digest --stage summarize --category press_release
uv run digest --stage summarize --category blog --site cribl
```

## Semantic search

```bash
uv run python tools/search.py                        # search production store
uv run python tools/search.py --company cribl
uv run python tools/search.py --results 10
uv run python tools/search.py --temp                 # search --stage vector dry-run store
uv run python tools/search.py --temp --company cribl
uv run python tools/search.py --discord              # preview Discord-formatted output
```

Returns whole-document results ranked by cosine similarity, displaying LLM-generated summaries. Results below `SEARCH_SCORE_THRESHOLD` are suppressed. The `--discord` flag renders results as Discord markdown (converts `##` headings to bold, preserves `**bold**` and bullet lists). The `format_results_for_discord()` function in `tools/search.py` is importable for use in a bot directly.

## RAG (question answering)

```bash
uv run python tools/rag.py                           # Q&A against production store
uv run python tools/rag.py --company cribl
uv run python tools/rag.py --results 6               # chunks to retrieve (default: 5)
uv run python tools/rag.py --temp                    # use --stage vector dry-run store
uv run python tools/rag.py --show-chunks             # print retrieved chunks before the answer
uv run python tools/rag.py --discord                 # format answer as Discord markdown
```

Retrieves the most relevant article *chunks* (not whole documents) for the question, then passes them to the RAG LLM to produce a grounded answer with numbered citations. The `--discord` flag formats the answer and source list for posting in Discord. `format_results_for_discord()` in `tools/search.py` and the RAG answer text are both importable for a Discord bot.

## Running tests

```bash
make test
```

101 tests, no external services required (SQLite uses in-memory DB; HTTP calls are mocked).

## Hermes AI integration

`src/hermes/digest_mcp.py` is a standalone [MCP](https://modelcontextprotocol.io) server that
exposes the vector store to a [Hermes](https://hermes-agent.nousresearch.com) AI gateway,
enabling natural-language search and RAG Q&A via Discord (or any platform Hermes supports).

### How it works

The script runs as a stdio MCP server under the Hermes system account. It has no dependency
on this project's source tree — it queries the sqlite-vec database directly using the known
schema and calls OpenRouter for embeddings and completions via httpx. This lets the project
directory stay locked down (mode 700) while Hermes reads only the database from a separate
group-accessible directory.

Two tools are exposed to the Hermes reasoning loop:

| Tool | Description |
|---|---|
| `semantic_search(query, company?, n_results?)` | Whole-document KNN search — good for "what's new with Cribl?" style queries |
| `rag_query(question, company?, n_chunks?)` | Chunk retrieval — returns ranked passages for the host LLM (Hermes) to synthesize into a cited answer; good for specific questions like "Does Cribl support HIPAA?" |

### Setup

See [INSTALL.md](INSTALL.md) for the full VPS installation guide.
The quick version for the MCP server specifically:

```bash
# 1. Create a hermes-readable data directory
mkdir -p /home/mark/digest-data
sudo chown mark:hermes /home/mark/digest-data
sudo chmod 2750 /home/mark/digest-data

# 2. Create a venv for the MCP server (separate from the project venv)
cd /home/mark/digest-data
uv venv --python 3.13 venv
uv pip install --python venv/bin/python sqlite-vec httpx mcp
sudo chown -R mark:hermes venv && sudo chmod -R g+rX venv

# 3. Deploy the MCP server script
cd /home/mark/product-update-digest
make deploy-mcp
```

After each `git pull` that updates `src/hermes/digest_mcp.py`, re-run `make deploy-mcp`.

### Hermes config.yaml

Add to `/home/hermes/.hermes/config.yaml`:

```yaml
mcp_servers:
  digest-search:
    command: /home/mark/digest-data/venv/bin/python
    args: [/home/mark/digest-data/digest_mcp.py]
    env:
      DIGEST_DB_PATH: /home/mark/digest-data/product_updates.db
      OPENROUTER_EMBEDDING_MODEL: google/gemini-embedding-2
      EMBEDDING_DIMENSIONS: "3072"
      SEARCH_SCORE_THRESHOLD: "0.10"
```

`OPENROUTER_API_KEY` is omitted — Hermes inherits it from its own `.env`.

### Usage via Discord

After restarting the Hermes gateway (`sudo systemctl restart hermes-gateway`):

```
@hai what's new with Cribl?
@hai does Ocient support columnar storage for time-series data?
@hai search for Palo Alto press releases about AI
```

## Deployment

See [INSTALL.md](INSTALL.md) for full instructions covering GitHub Pages first-time initialization and cron job configuration.

## Architecture

![Pipeline diagram](docs/flow-diagram.svg)

![RAG diagram](docs/flow-discord-rag-search.svg)

```
main.py                        # orchestration entry point
config.py                      # pydantic-settings config
summarizer/
  __init__.py                  # LangChain summarization chain
scrapers/
  base.py                      # abstract scraper (dedup loop, retry logic)
  cribl.py                     # Cribl scraper (sitemap-based discovery)
  ocient.py                    # Ocient scraper (sitemap-based discovery)
  paloalto.py                  # Palo Alto Networks scraper (XSIAM content only; tag page + main sitemap)
storage/
  models.py                    # Pydantic models: ScrapedPage, ArticleRecord, ProductUpdate
  db.py                        # SQLite client (URL tracking, deduplication)
  vec_client.py                # sqlite-vec client (vector storage, semantic search)
publisher/
  github_pages.py              # Jinja2 HTML rendering + git push to gh-pages
  templates/
    index.html.j2              # top N updates across all companies (INDEX_PAGE_LIMIT)
    company_index.html.j2      # recent articles for one company, grouped by month (capped at COMPANY_PAGE_LIMIT)
tools/
  search.py                    # CLI for semantic search (whole-doc vectors, returns summaries)
  rag.py                       # CLI for RAG Q&A (chunk retrieval → LLM answer with citations)
docs/
  plan.md                      # implementation plan
```

**Storage split**: SQLite handles deduplication and operational metadata; sqlite-vec handles embeddings and semantic search. Both live in the same `.db` file and are cross-referenced via a `vec_id` field (MD5 of the normalized URL).

## Vector store schema

Each article produces two types of embeddings written during the vector stage:

**Whole-document** (`vec_items` + `vec_embeddings`) — used by `tools/search.py` for semantic search:

| Field | Type | Notes |
|---|---|---|
| `id` | string | MD5 of normalized URL (`vec_id_for(url)`) |
| `url` | string | canonical article URL |
| `company` | string | `cribl`, `ocient`, or `xsiam` |
| `category` | string | `blog`, `press_release`, or `product` |
| `title` | string | article title |
| `scraped_at` | string | ISO 8601 |
| `published_date` | string | ISO 8601, nullable |
| `summary` | string | LLM-generated summary |
| `source_text` | string | truncated raw article text (up to `MAX_SOURCE_TEXT_CHARS`) |

**Chunks** (`vec_chunk_items` + `vec_chunk_embeddings`) — used by `tools/rag.py` for passage-level retrieval:

| Field | Type | Notes |
|---|---|---|
| `id` | string | `{article_id}_c{n}` |
| `article_id` | string | references `vec_items.id` |
| `url` | string | canonical article URL |
| `company` / `category` / `title` / `published_date` | string | copied from parent article (`company` is `cribl`, `ocient`, or `xsiam`) |
| `chunk_index` | integer | position within the article |
| `chunk_text` | string | the chunk content (`RAG_CHUNK_SIZE_CHARS` with `RAG_CHUNK_OVERLAP_CHARS` overlap) |

Chunk embeddings are generated in a single batched API call per article. A 15,000-char article with 2,000-char chunks and 200-char overlap produces ~8 chunks.

## Design Notes

Cribl and Ocient scrapers use sitemap.xml files for URL discovery, which avoids JS-rendered pagination and provides reliable `lastmod` dates for pre-filtering old articles.

The XSIAM scraper uses two different discovery strategies:

- **Blog posts**: scraped from `paloaltonetworks.com/blog/tag/xsiam/` (the XSIAM tag page), which renders as static HTML without JavaScript. The blog sitemap index (`blog/sitemap_index.xml`) cannot be used because all its child sitemaps have `lastmod` dates months in the past — even when new posts exist — so the 30-day cutoff filter would silently drop every child sitemap.
- **Press releases**: filtered from the main `sitemap.xml` (which is a flat urlset), keeping only `/company/press/` URLs that also contain "xsiam". The press release pages lack `article:published_time` meta tags, so dates are extracted from the PR Newswire dateline in the article body (e.g. `"March 6, 2023 /PRNewswire/"`). This correctly ages out old releases rather than falling back to the sitemap `lastmod`, which Palo Alto sets to the current date for all entries daily.

All HTTP fetching uses httpx only — no headless browser needed.

Vector storage uses sqlite-vec (a ~163KB SQLite extension) instead of a separate Chroma server. This eliminates the need for a running HTTP service and reduces the venv from ~500MB to ~260MB by dropping onnxruntime, numpy, kubernetes, and grpcio.

Semantic search (`tools/search.py`) uses whole-document vectors and returns LLM summaries — fast and good for "what's new" queries. RAG (`tools/rag.py`) uses chunk-level vectors to retrieve specific passages, then synthesizes a grounded answer via an LLM — better for specific questions like "Does Cribl support HIPAA?". Both suppress results below `SEARCH_SCORE_THRESHOLD` (default 0.10). The MCP `rag_query` tool follows the standard MCP pattern of returning raw chunks to the host LLM (Hermes) rather than calling an LLM internally.

## License

MIT
