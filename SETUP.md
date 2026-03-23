# Setup & Usage Guide

Complete instructions for installing and running the ESL Brains scraper.

---

## Requirements

- **Python 3.10 or higher**
- **Chrome browser** (must be installed)
- **ESL Brains subscription** (for login credentials)
- **~5GB free disk space** (for downloaded materials)
- **Internet connection** (for scraping and downloads)

**Supported Operating Systems:**
- macOS (tested)
- Linux (tested)
- Windows (should work, may need path adjustments)

---

## Installation

### Step 1: Install uv (Modern Python Package Manager)

`uv` is a fast, modern replacement for pip/poetry that handles virtual environments and dependencies automatically.

**macOS/Linux:**
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

**Windows:**
```powershell
powershell -c "irm https://astral.sh/uv/install.ps1 | iex"
```

**Alternative (if you have pip):**
```bash
pip install uv
```

**Verify installation:**
```bash
uv --version
# Should output: uv 0.x.x
```

If the command isn't found, restart your terminal or add uv to your PATH.

---

### Step 2: Clone or Download This Project

```bash
# If you have git
git clone <repository-url>
cd eslbrains_scraper

# OR download and extract the ZIP, then:
cd eslbrains_scraper
```

---

### Step 3: Install Dependencies

```bash
# From the project directory
uv sync
```

That's it! `uv sync` automatically:
- Creates a virtual environment (`.venv/`)
- Installs all dependencies from `pyproject.toml`
- Locks versions for reproducibility
- Ensures correct Python version (3.10+)

**What gets installed:**
- `selenium` - Browser automation
- `beautifulsoup4` - HTML parsing for URL discovery
- `webdriver-manager` - Automatic ChromeDriver installation
- `requests` - HTTP downloads
- `yt-dlp` - YouTube video downloads

---

## Configuration

### Basic Setup (Recommended)

The default configuration works out of the box. Downloads will be saved to `./downloads` in the project directory.

### Custom Configuration (Optional)

Edit [`config.py`](config.py) to customize:

```python
# Download location
@dataclass
class DownloadConfig:
    base_dir: Path = Path("./downloads")  # Change to your preferred path
    overwrite_existing: bool = False      # Set True to re-download existing files

# Page range to scrape
@dataclass
class PaginationConfig:
    base_url: str = "https://eslbrains.com/lesson/"
    start_page: int = 2
    end_page: int = 5  # Adjust based on available lessons (check site)

# Timeout adjustments (if you have slow internet)
@dataclass
class TimeoutConfig:
    page_load: int = 15        # Increase if pages load slowly
    element_load: int = 10
    download_wait: int = 5
```

**When to adjust:**
- **Download location:** Change `base_dir` to save files elsewhere
- **Page range:** Increase `end_page` to scrape more lessons
- **Slow connection:** Increase timeout values if you see timeout errors

---

## Usage

### Running the Scraper

```bash
# From the project directory
uv run python main.py
```

**What happens:**

1. **URL Discovery** (10-15 seconds)
   - Scrapes ESL Brains index pages
   - Builds list of lessons to download
   - Prints count of lessons found

2. **Browser Opens** (automatic)
   - Chrome browser opens to ESL Brains login page
   - **You must log in manually**

3. **Manual Login** (user action required)
   ```
   👉 Complete login in browser, then press Enter to continue...
   ```
   - Enter your ESL Brains credentials in the browser
   - Complete any 2FA/CAPTCHA if prompted
   - **IMPORTANT:** Don't close the browser
   - Press Enter in the terminal when logged in

4. **Automated Scraping** (10-20 minutes for 50 lessons)
   - Progress logged to console and `script_log.txt`
   - You'll see messages like:
     ```
     ✅ Clicked Student button
     🎥 Found YouTube Video: https://...
     📄 Extracted Google Slides URL
     ✅ Downloaded Slides: Healthy-Eating-Habits.pptx
     ```
   - Browser navigates automatically (don't interfere)

5. **File Organization** (automatic)
   - Downloaded files sorted into lesson folders
   - Duplicate files removed
   - Lesson folders created in `downloads/`

6. **Validation Report** (automatic)
   - Checks for missing files (SV/TV PDFs, PPTX)
   - Reports any incomplete lessons
   - Creates `missing_files_log.txt` if issues found

7. **Complete**
   ```
   ✅ All lessons complete!
   Downloads saved to: /path/to/downloads
   ```

**Estimated time:** 15-20 minutes for 50 lessons

---

### Running Without uv (Advanced)

If you prefer traditional Python workflow:

```bash
# Activate the virtual environment uv created
source .venv/bin/activate  # Linux/macOS
# OR
.venv\Scripts\activate  # Windows

# Run directly
python main.py

# When done
deactivate
```

---

## Understanding the Output

### Console Output

While scraping, you'll see real-time progress:

```
2024-01-15 10:30:15 - INFO - Discovering lesson URLs...
2024-01-15 10:30:18 - INFO - Found 52 lessons to scrape

2024-01-15 10:30:20 - INFO - ============================================================
2024-01-15 10:30:20 - INFO - Scraping lesson 1/52: https://eslbrains.com/lesson/healthy-eating/
2024-01-15 10:30:20 - INFO - ============================================================
2024-01-15 10:30:22 - INFO - ✅ Page fully loaded
2024-01-15 10:30:22 - INFO - 📂 Extracted Lesson Name: Healthy-Eating-Habits
2024-01-15 10:30:25 - INFO - ✅ Clicked student button
2024-01-15 10:30:30 - INFO - ✅ Clicked teacher button
2024-01-15 10:30:32 - INFO - 🎥 Found YouTube Video: https://www.youtube.com/watch?v=ABC123
...
```

### File Structure

After completion:

```
downloads/
├── script_log.txt              # Detailed log of entire run
├── missing_files_log.txt       # Created only if files are missing
├── Healthy-Eating-Habits/
│   ├── Healthy-Eating-Habits-SV.pdf  # Student worksheet
│   ├── Healthy-Eating-Habits-TV.pdf  # Teacher worksheet
│   ├── Healthy-Eating-Habits.pptx    # Google Slides presentation
│   ├── Healthy-Eating-Habits.mp4     # YouTube video (if present)
│   └── Healthy-Eating-Habits.html    # Article HTML (if present)
├── Another-Lesson-Name/
│   └── ...
└── ...
```

### Log Files

**script_log.txt** - Complete run log:
- Every URL scraped
- Every file downloaded
- Any errors or warnings
- Timing information

**missing_files_log.txt** - Created if files are missing:
```
Healthy-Eating-Habits missing PPTX
Some-Other-Lesson missing TV PDF
```

Use this to identify which lessons need manual download or re-run.

---

## Troubleshooting

### Browser won't open

**Symptom:** `❌ WebDriver failed to start`

**Solutions:**
1. Ensure Chrome is installed and updated
2. Try reinstalling dependencies:
   ```bash
   uv sync --reinstall
   ```
3. Check ChromeDriver compatibility:
   ```bash
   uv run python -c "from webdriver_manager.chrome import ChromeDriverManager; ChromeDriverManager().install()"
   ```

---

### Login page doesn't appear

**Symptom:** Browser opens but shows wrong page or error

**Solutions:**
1. Check internet connection
2. Verify `config.py` → `login_url` is correct:
   ```python
   login_url: Optional[str] = "https://eslbrains.com/login/"
   ```
3. Try accessing ESL Brains manually in a regular browser first

---

### Downloads fail

**Symptom:** `❌ Failed to download` messages in logs

**Common causes:**
- **YouTube videos:** Some may be restricted or removed
- **Google Slides:** Presentation may not be public
- **Articles:** External site may be down or blocking automated access

**Solutions:**
1. Check `script_log.txt` for specific error messages
2. Re-run scraper (will attempt failed downloads again)
3. Download missing files manually from ESL Brains
4. Some failures are expected (not all lessons have all file types)

---

### Files not organizing correctly

**Symptom:** Files remain in `downloads/` root instead of lesson folders

**Solutions:**
1. Check lesson folder names match filename patterns
2. Adjust fuzzy matching in `organizer.py` if needed
3. Manually move files using `missing_files_log.txt` as a guide
4. Run validation separately:
   ```bash
   uv run python -c "from organizer import organize_downloads; from pathlib import Path; import logging; organize_downloads(Path('./downloads'), logging.getLogger())"
   ```

---

### Timeout errors

**Symptom:** `⏱ Timeout` messages in logs

**Solutions:**
1. Increase timeout values in `config.py`:
   ```python
   @dataclass
   class TimeoutConfig:
       page_load: int = 30        # Increase from 15
       element_load: int = 20     # Increase from 10
   ```
2. Check internet connection speed
3. Try running during off-peak hours (ESL Brains may be slower at certain times)

---

### Permission denied / Access errors

**Symptom:** `PermissionError` when creating directories or moving files

**Solutions:**
1. Ensure you have write permissions to download directory
2. Close any programs using the download folder
3. On Windows, try running terminal as Administrator
4. Change download directory to a location you control:
   ```python
   base_dir: Path = Path("C:/Users/YourName/Documents/ESL_Downloads")
   ```

---

### Scraper hangs / Stops responding

**Symptom:** No progress for several minutes

**Solutions:**
1. Check if browser has a popup blocking progress (should auto-close but may fail)
2. Kill and restart:
   ```bash
   Ctrl+C  # Stop the script
   uv run python main.py  # Restart
   ```
3. Check `script_log.txt` to see where it stopped
4. Manually close any browser windows and retry

---

## Dependency Management with uv

### Adding new dependencies

```bash
uv add package-name
```

Example:
```bash
uv add pandas  # If you want to add data analysis
```

### Updating dependencies

```bash
uv sync --upgrade
```

Updates all packages to their latest compatible versions.

### Viewing installed packages

```bash
uv pip list
```

### Removing a dependency

```bash
uv remove package-name
```

### Cleaning up

```bash
# Remove virtual environment
rm -rf .venv

# Recreate from scratch
uv sync
```

---

## Advanced Usage

### Scraping a subset of lessons

Edit `config.py` to narrow the page range:

```python
@dataclass
class PaginationConfig:
    start_page: int = 2
    end_page: int = 3  # Only scrape pages 2-3
```

Or manually edit `main.py` to filter URLs:

```python
# After: lesson_urls = discover_lesson_urls(config)
lesson_urls = lesson_urls[:10]  # Only scrape first 10 lessons
```

### Re-scraping failed lessons

1. Check `missing_files_log.txt` for incomplete lessons
2. Note the lesson names
3. Manually construct URLs or re-run entire scraper

**Tip:** The scraper is idempotent - re-running won't duplicate files, it will skip existing ones.

### Running in the background

**Linux/macOS:**
```bash
nohup uv run python main.py > output.log 2>&1 &
```

**Windows:**
Use Task Scheduler or run in a separate terminal window.

---

## Performance Tips

1. **Close unnecessary browser tabs** - Reduces memory usage
2. **Use wired internet** - More stable than WiFi for long scraping sessions
3. **Don't interact with the browser** - Let automation run uninterrupted
4. **Run during off-peak hours** - Faster site response times

---

## Getting Help

1. **Check logs:** `script_log.txt` has detailed information
2. **Review this guide:** Most issues are covered in Troubleshooting
3. **Check configuration:** Verify `config.py` settings are correct
4. **Test manually:** Try accessing ESL Brains in a regular browser first

---

## Updating the Scraper

If ESL Brains changes its site structure:

1. **Update selectors** in `config.py`:
   ```python
   @dataclass
   class SelectorConfig:
       student_button: str = ".btn--student"  # Update if button class changes
       # ... other selectors
   ```

2. **Test with a small page range:**
   ```python
   end_page: int = 2  # Test with just 1-2 lessons first
   ```

3. **Check logs** for new error patterns

Most site updates only require selector changes in `config.py` - the rest of the code is resilient to structural changes.

---

## Uninstallation

```bash
# Remove virtual environment
rm -rf .venv

# Remove downloaded files (optional)
rm -rf downloads

# Remove the project directory
cd ..
rm -rf eslbrains_scraper
```

---

## FAQ

**Q: Does this violate ESL Brains' terms of service?**
A: This scraper requires a valid subscription and respects rate limits. It automates manual downloads you're already entitled to. Check ESL Brains' ToS for specifics.

**Q: Can I run this on a schedule (e.g., weekly)?**
A: Yes, use cron (Linux/macOS) or Task Scheduler (Windows). Note: You'll need to handle login automation (currently manual).

**Q: Can I use this for other websites?**
A: The architecture is adaptable. Update `config.py` with new selectors and URLs, then adjust scraping logic in `scraper.py` as needed.

**Q: Why does it use Chrome instead of headless mode?**
A: Manual login requires a visible browser. After login, the browser could run headless, but the visual feedback is helpful.

**Q: How do I scrape more/fewer lessons?**
A: Adjust `end_page` in `config.py` to match ESL Brains' pagination.

---

**Happy scraping! 🚀**

For more information, see the [README.md](README.md) for project background and technical details.
