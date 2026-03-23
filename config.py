"""Site-specific configuration for ESL Brains scraper.

All site-dependent values (URLs, selectors, timeouts) are centralized here.
To adapt this scraper for a different site, you'd only need to modify this file.
"""
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


@dataclass
class PaginationConfig:
    """Settings for discovering lesson URLs across paginated index."""
    base_url: str = "https://eslbrains.com/lesson/"
    start_page: int = 2  # First page is the base_url, pagination starts at 2
    end_page: int = 5    # Adjust based on available lessons
    page_template: str = "page/{page}/"


@dataclass
class SelectorConfig:
    """CSS selectors for finding elements on ESL Brains pages.

    These selectors target specific buttons and elements on the lesson pages.
    If the site's HTML structure changes, update these selectors accordingly.
    """
    # Links to individual lesson pages from index
    detail_link: str = "a.btn.btn--yellowbg"

    # Download buttons on lesson pages
    student_button: str = ".btn--student"  # Student worksheet (SV) PDF
    teacher_button: str = ".btn--teacher"  # Teacher worksheet (TV) PDF
    slides_button: str = ".btn--elesson"   # Links to slides redirect page

    # Content containers
    youtube_container: str = ".yb-player"           # Contains video embed
    article_link_container: str = ".content_article_url"  # External article link
    lesson_title: str = ".entry-title"              # Page title element


@dataclass
class FilenameHints:
    """Expected file markers for validation.

    ESL Brains uses specific markers to distinguish file types:
    - SV (Student Version): Worksheet for students
    - TV (Teacher Version): Worksheet with answers for teachers
    """
    student_marker: str = "SV"
    teacher_marker: str = "TV"
    slides_extension: str = ".pptx"


@dataclass
class TimeoutConfig:
    """Wait times and sleep durations for page loads and downloads.

    These values are tuned based on ESL Brains' actual page load times.
    Increase if you have a slower connection or the site becomes sluggish.
    """
    page_load: int = 15        # Seconds to wait for page elements
    element_load: int = 10     # Seconds to wait for specific elements
    download_wait: int = 5     # Seconds to wait after clicking download button
    article_load: int = 3      # Extra wait for dynamic article content
    popup_check: int = 2       # Interval for popup detection thread


@dataclass
class DownloadConfig:
    """Download directory and file handling settings."""
    base_dir: Path = Path("./downloads")  # Change to your preferred path
    overwrite_existing: bool = False      # If True, re-download existing files


@dataclass
class SiteProfile:
    """Master configuration combining all settings.

    This is the single source of truth for all scraper configuration.
    Import SITE_CONFIG from this module to access all settings.
    """
    pagination: PaginationConfig = field(default_factory=PaginationConfig)
    selectors: SelectorConfig = field(default_factory=SelectorConfig)
    filename_hints: FilenameHints = field(default_factory=FilenameHints)
    timeouts: TimeoutConfig = field(default_factory=TimeoutConfig)
    download: DownloadConfig = field(default_factory=DownloadConfig)
    login_url: Optional[str] = "https://eslbrains.com/login/"


# Single instance to import and use throughout the scraper
SITE_CONFIG = SiteProfile()
