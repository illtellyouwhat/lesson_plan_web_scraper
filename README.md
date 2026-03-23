# ESL Brains Lesson Downloader

My wife is an ESL teacher who uses [ESL Brains](https://eslbrains.com) for lesson plans. She had a subscription but the site doesn't offer bulk downloads — pulling together materials for a week of lessons meant logging in, opening each lesson individually, clicking through multiple download buttons, chasing Google Slides through redirect chains, and manually renaming everything so it wasn't just a dump of random filenames. She asked if I could make it easier.

## The Solution

An automated scraper that handles the entire workflow:

- **Authenticates** via Selenium (manual login, then hands off to automation)
- **Discovers** all available lesson URLs from paginated index
- **Scrapes** each lesson page for:
  - Student and teacher worksheets (PDF downloads)
  - Google Slides presentations (extracted through redirect chain, downloaded as PPTX)
  - Embedded YouTube videos (yt-dlp download)
  - Linked articles (saved as HTML for offline access)
- **Organizes** everything into folders by lesson name with fuzzy matching
- **Validates** that all expected files were downloaded
- **Reports** any missing content for manual review

She now runs this weekly to update her library.

---

## Technical Challenges Solved

### 1. Google Slides Extraction Through Redirects

ESL Brains doesn't expose Google Slides URLs directly. Instead, a lesson page links to `eslbrains.com/lesson-redirect/...`, which loads an iframe containing the actual Slides URL. The scraper navigates to the redirect page, waits for the iframe to load, extracts the URL, then navigates back to the lesson page before continuing.

See [`scraper.py:_extract_google_slides_link()`](scraper.py#L207-L269) for the implementation.

### 2. Inconsistent Lesson Structure Handling

Not all lessons have all file types — some have YouTube videos, others don't; slides are usually present but occasionally missing. Each content type is scraped independently so a missing element doesn't stop the run. Failures are logged and surfaced in a validation step at the end so anything missed can be handled manually.

### 3. File Organization with Fuzzy Matching

Lesson folder names and downloaded filenames don't match cleanly:

- Folder: `Healthy-Eating-Habits`
- Downloaded PDF: `ESL Brains - healthy eating habits SV (1).pdf`

A text normalization pipeline handles the differences — lowercase, normalize punctuation, strip duplicate download indicators so files land in the right place even with significant naming divergence.

See [`organizer.py:normalize_for_matching()`](organizer.py#L22-L65) for details.

### 4. Resilient Error Handling

Web scraping is fragile. A background thread continuously closes popup overlays, explicit waits replace arbitrary sleeps, and per-lesson error isolation means one failure doesn't stop the entire run. Detailed logging goes to both file and console for debugging.

---

## Development Approach

[`eslbrains_scrape_OG.py`](eslbrains_scrape_OG.py) is the original code — a single 790-line file written to solve the problem as fast as possible while I was still figuring out how the site worked. It explores the site structure, adds features as edge cases appear, and has inline comments explaining why things are complex. It ran for six months without issues.

The remaining files are a refactor I did afterward to make the code easier to work with going forward. The 790 lines split into five focused modules, implicit configuration became explicit dataclasses with type hints, and functions were reorganized around single responsibilities. The domain knowledge and WHY comments from the original were preserved throughout. Functionality is identical, the structure is just easier to navigate and maintain.

---

## Tech Stack

- **Python 3.10+** — type hints and dataclasses throughout
- **Selenium** — browser automation for authenticated scraping
- **Beautiful Soup** — initial URL discovery (faster than Selenium for static pages)
- **yt-dlp** — YouTube video downloads
- **Requests** — direct HTTP downloads for Google Slides
- **uv** — package management
- **webdriver-manager** — automatic ChromeDriver installation

---

## Project Structure

```
eslbrains_scraper/
├── config.py              # Site-specific configuration (dataclasses)
├── scraper.py             # Main scraping orchestration
├── downloads.py           # Download helpers (YouTube, Slides, articles)
├── organizer.py           # File sorting & validation
├── main.py                # Entry point
├── eslbrains_scrape_OG.py # Original single-file version
├── README.md              # This file
├── pyproject.toml         # uv project configuration
└── .python-version        # Python version specification
```

---

*Built with assistance from Claude (Anthropic).*