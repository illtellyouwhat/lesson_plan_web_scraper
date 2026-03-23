"""Main scraping orchestration for ESL Brains lesson pages.

This module handles:
- Browser setup and lifecycle management
- URL discovery from paginated index
- Per-lesson content extraction (metadata, downloads, links)
"""
import logging
import time
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import List, Optional

import requests
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import NoSuchElementException, TimeoutException
from webdriver_manager.chrome import ChromeDriverManager

from config import SiteProfile

logger = logging.getLogger(__name__)


def discover_lesson_urls(config: SiteProfile) -> List[str]:
    """
    Discover all lesson URLs from ESL Brains paginated index.

    Uses Beautiful Soup to scrape the lesson index pages without requiring
    browser automation (faster and more lightweight than Selenium).

    Args:
        config: Site configuration with pagination settings

    Returns:
        List of full lesson URLs to scrape

    Note:
        URLs containing '/lesson-set/' are filtered out as they're just
        collections of other lessons, not individual content pages.
    """
    pagination = config.pagination

    # Build list of index pages to scrape
    urls = [pagination.base_url] + [
        pagination.base_url + pagination.page_template.format(page=i)
        for i in range(pagination.start_page, pagination.end_page + 1)
    ]

    masterlist = []

    for url in urls:
        try:
            response = requests.get(url, timeout=10)
            response.raise_for_status()
            soup = BeautifulSoup(response.content, "html.parser")

            # Find all lesson detail links on the index page
            btn_links = soup.find_all("a", class_=config.selectors.detail_link.replace(".", "").replace("a", "").strip())
            for link in btn_links:
                href = link.get("href")
                if href:
                    masterlist.append(href)

            logger.info(f"Found {len(btn_links)} lessons on {url}")

        except Exception as e:
            logger.warning(f"Failed to scrape index page {url}: {e}")

    # Filter out lesson-set URLs (these are just collections, not individual lessons)
    masterlist = [url for url in masterlist if "/lesson-set/" not in url]

    logger.info(f"Discovered {len(masterlist)} total lesson URLs")
    return masterlist


def setup_driver(download_dir: Path, config: SiteProfile) -> webdriver.Chrome:
    """
    Initialize Chrome WebDriver with custom download settings.

    Configures Chrome to:
    - Download PDFs automatically (no preview)
    - Save files to specified directory
    - Disable unnecessary features for performance
    - Run in semi-headless mode (visible but minimal UI)

    A background thread is started to automatically close site popups
    that can interfere with scraping.

    Args:
        download_dir: Absolute path where downloads will be saved
        config: Site configuration (currently unused, kept for future extension)

    Returns:
        Configured Chrome WebDriver instance
    """
    download_dir.mkdir(parents=True, exist_ok=True)

    chrome_options = Options()
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("--disable-gpu")
    chrome_options.add_argument("--disable-extensions")
    chrome_options.add_argument("--remote-debugging-port=9222")

    chrome_options.add_experimental_option("prefs", {
        "plugins.always_open_pdf_externally": False,  # Download PDFs instead of opening
        "download.default_directory": str(download_dir.absolute()),
        "download.prompt_for_download": False,
        "download.directory_upgrade": True,
        "safebrowsing.enabled": True
    })

    try:
        service = Service(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=chrome_options)
        logger.info("✅ WebDriver initialized successfully!")
    except Exception as e:
        logger.error(f"❌ WebDriver failed to start: {e}")
        raise

    # Start background thread to close popups
    popup_thread = threading.Thread(target=close_site_popups, args=(driver,), daemon=True)
    popup_thread.start()

    return driver


def close_site_popups(driver: webdriver.Chrome) -> None:
    """
    Continuously monitors and closes popup overlays.

    WHY THIS IS NEEDED:
    ESL Brains occasionally shows promotional popups or subscription
    reminders that can block interaction with page elements. This
    function runs in a background thread to automatically close them.

    Runs indefinitely until the driver is closed (daemon thread).

    Args:
        driver: Active Selenium WebDriver instance
    """
    while True:
        try:
            popup_elements = driver.find_elements(
                By.XPATH,
                "//div[contains(@class, 'popup') or contains(@class, 'overlay') or contains(@class, 'modal')]"
            )

            for popup in popup_elements:
                try:
                    close_button = popup.find_element(
                        By.XPATH,
                        ".//button[contains(text(), '×') or contains(@class, 'close')]"
                    )
                    driver.execute_script("arguments[0].click();", close_button)
                    logger.info("✅ Popup closed!")
                except NoSuchElementException:
                    pass  # Popup exists but no close button

        except Exception:
            pass  # No popups found or driver closed

        time.sleep(2)


@contextmanager
def driver_context(download_dir: Path, config: SiteProfile):
    """
    Context manager for WebDriver lifecycle.

    Ensures the browser is properly closed even if errors occur.

    Usage:
        with driver_context(download_path, config) as driver:
            # Use driver for scraping
            driver.get(url)

    Args:
        download_dir: Where to save downloaded files
        config: Site configuration

    Yields:
        Configured Chrome WebDriver instance
    """
    driver = setup_driver(download_dir, config)
    try:
        yield driver
    finally:
        driver.quit()
        logger.info("🔒 WebDriver closed")


class LessonScraper:
    """Orchestrates scraping of individual lesson pages.

    This class maintains state (driver, config, logger) that's needed
    across multiple scraping operations on a single lesson page.
    """

    def __init__(self, driver: webdriver.Chrome, config: SiteProfile, logger_instance):
        """
        Initialize lesson scraper.

        Args:
            driver: Active Selenium WebDriver
            config: Site configuration with selectors and timeouts
            logger_instance: Logger for tracking progress
        """
        self.driver = driver
        self.config = config
        self.logger = logger_instance

    def scrape_all(self, lesson_urls: List[str], download_dir: Path) -> None:
        """
        Scrape all lessons from the provided URL list.

        For each lesson:
        1. Navigate to the lesson page
        2. Extract lesson name and create folder
        3. Download worksheets (student/teacher PDFs)
        4. Extract and download YouTube videos
        5. Extract and download Google Slides presentation
        6. Save external article HTML (if present)

        Args:
            lesson_urls: List of full lesson page URLs
            download_dir: Base directory for organizing downloads
        """
        total = len(lesson_urls)

        for idx, url in enumerate(lesson_urls, 1):
            self.logger.info(f"\n{'='*60}")
            self.logger.info(f"Scraping lesson {idx}/{total}: {url}")
            self.logger.info(f"{'='*60}")

            try:
                self.scrape_lesson(url, download_dir)
            except Exception as e:
                self.logger.error(f"❌ Failed to scrape {url}: {e}")
                continue  # Move to next lesson even if one fails

            time.sleep(2)  # Polite delay between requests

    def scrape_lesson(self, url: str, download_dir: Path) -> None:
        """
        Scrape all content from a single lesson page.

        Args:
            url: Full URL to the lesson page
            download_dir: Base directory for downloads
        """
        self.driver.get(url)
        self._wait_for_page_load()

        # Extract lesson metadata
        lesson_name = self._get_lesson_name()
        if not lesson_name:
            self.logger.warning(f"⚠️ Could not extract lesson name from {url}, skipping")
            return

        lesson_folder = download_dir / lesson_name
        lesson_folder.mkdir(parents=True, exist_ok=True)
        self.logger.info(f"📂 Organizing files in: {lesson_folder}")

        # Download worksheets (PDF files)
        self._download_worksheet("student", self.config.selectors.student_button)
        self._download_worksheet("teacher", self.config.selectors.teacher_button)

        # Download YouTube videos
        youtube_links = self._get_youtube_links()
        if youtube_links:
            # Import here to avoid circular dependency
            from downloads import download_youtube_videos
            download_youtube_videos(youtube_links, lesson_folder)

        # Download Google Slides presentation
        slides_url = self._extract_google_slides_link()
        if slides_url:
            from downloads import download_google_slides
            download_google_slides(slides_url, download_dir, lesson_name)

        # Save external article HTML
        if self._has_article():
            from downloads import save_article_html
            save_article_html(
                self.driver,
                lesson_name,
                lesson_folder,
                self.config.selectors.article_link_container,
                self.config.timeouts.element_load
            )
        else:
            self.logger.info(f"ℹ️ No article found for {lesson_name}")

    def _wait_for_page_load(self) -> None:
        """Wait for lesson page to fully load before interacting."""
        try:
            WebDriverWait(self.driver, self.config.timeouts.page_load).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, self.config.selectors.student_button))
            )
            self.logger.info("✅ Page fully loaded")
        except TimeoutException:
            self.logger.warning("⚠️ Page took too long to load, some elements may be missing")

    def _get_lesson_name(self) -> Optional[str]:
        """
        Extract lesson name from page title and format for use as folder name.

        Returns:
            Formatted lesson name (e.g., "Healthy-Eating-Habits") or None if extraction fails
        """
        try:
            title_element = WebDriverWait(self.driver, self.config.timeouts.element_load).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, self.config.selectors.lesson_title))
            )
            lesson_title = title_element.text.strip()

            # Format for filesystem: remove punctuation, replace spaces with hyphens
            import re
            formatted_name = re.sub(r"[.,:()!?'\"]", "", lesson_title)
            formatted_name = re.sub(r"\s+", "-", formatted_name)

            self.logger.info(f"📂 Extracted Lesson Name: {formatted_name}")
            return formatted_name

        except Exception as e:
            self.logger.error(f"❌ Failed to extract lesson name: {e}")
            return None

    def _download_worksheet(self, worksheet_type: str, button_selector: str) -> None:
        """
        Click button to download a worksheet PDF.

        Args:
            worksheet_type: "student" or "teacher" (for logging)
            button_selector: CSS selector for the download button
        """
        try:
            button = WebDriverWait(self.driver, self.config.timeouts.element_load).until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, button_selector))
            )

            self.driver.execute_script("arguments[0].scrollIntoView();", button)
            button.click()
            self.logger.info(f"✅ Clicked {worksheet_type} button")
            time.sleep(self.config.timeouts.download_wait)

        except TimeoutException:
            self.logger.info(f"❌ No {worksheet_type} button found on this lesson")
        except Exception as e:
            self.logger.warning(f"❌ Failed to click {worksheet_type} button: {e}")

    def _get_youtube_links(self) -> List[str]:
        """
        Extract YouTube video URLs embedded in the lesson page.

        ESL Brains embeds videos using a custom player with data-video-id attributes.
        We extract these IDs and construct full YouTube URLs.

        Returns:
            List of YouTube URLs (e.g., ["https://www.youtube.com/watch?v=ABC123"])
        """
        youtube_links = []
        try:
            video_elements = self.driver.find_elements(By.CSS_SELECTOR, self.config.selectors.youtube_container)

            for video in video_elements:
                video_id = video.get_attribute("data-video-id")
                if video_id:
                    youtube_url = f"https://www.youtube.com/watch?v={video_id}"
                    youtube_links.append(youtube_url)
                    self.logger.info(f"🎥 Found YouTube Video: {youtube_url}")

        except Exception as e:
            self.logger.warning(f"❌ Error finding YouTube videos: {e}")

        return youtube_links

    def _extract_google_slides_link(self) -> Optional[str]:
        """
        Extract Google Slides presentation URL from ESL Brains lesson page.

        WHY THIS IS COMPLEX:
        ESL Brains doesn't show the Google Slides URL directly on the lesson page.
        Instead, there's a button (.btn--elesson) that redirects to an intermediate
        page (eslbrains.com/lesson-redirect/...), which contains an iframe with the
        actual Google Slides URL.

        Process:
        1. Save current lesson URL (we'll need to return here)
        2. Click the 'E-Lesson' button → redirects to intermediate page
        3. Wait for that page to load the Google Slides iframe
        4. Extract the iframe's src attribute (the real Slides URL)
        5. Navigate back to the original lesson page
        6. Wait for page to reload before continuing

        Why we navigate back: The scraper needs to stay on the lesson page to
        extract other content (videos, articles). The redirect would break the flow.

        Returns:
            Google Slides URL if found, None otherwise
        """
        original_url = self.driver.current_url

        try:
            # Step 1: Extract redirect URL from button
            slides_button = WebDriverWait(self.driver, self.config.timeouts.element_load).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, self.config.selectors.slides_button))
            )
            redirect_url = slides_button.get_attribute("href")

            if not redirect_url:
                self.logger.warning("E-Lesson button found but has no href")
                return None

            self.logger.info(f"📄 Extracted ESL Brains redirect link: {redirect_url}")

            # Step 2: Navigate to redirect page
            self.driver.get(redirect_url)

            # Step 3: Wait for Google Slides iframe to appear
            WebDriverWait(self.driver, self.config.timeouts.element_load).until(
                lambda d: "docs.google.com/presentation" in d.page_source or "iframe" in d.page_source
            )

            # Step 4: Try to extract from iframe first (most common)
            slides_url = None
            try:
                iframe = self.driver.find_element(By.TAG_NAME, "iframe")
                slides_url = iframe.get_attribute("src")
            except NoSuchElementException:
                # Fallback: Search for direct links in page
                self.logger.info("⚠️ No iframe found, searching for direct links...")
                links = self.driver.find_elements(By.TAG_NAME, "a")
                for link in links:
                    href = link.get_attribute("href")
                    if href and "docs.google.com/presentation" in href:
                        slides_url = href
                        break

            if not slides_url or "docs.google.com/presentation" not in slides_url:
                self.logger.warning("Could not find Google Slides URL in redirect page")
                return None

            self.logger.info(f"📄 Final Google Slides URL: {slides_url}")

            # Step 5: Return to original lesson page
            self.driver.get(original_url)

            # Step 6: Wait for lesson page to reload
            WebDriverWait(self.driver, self.config.timeouts.element_load).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, self.config.selectors.student_button))
            )
            self.logger.info("🔄 Returned to original lesson page")

            return slides_url

        except TimeoutException:
            self.logger.warning("⏱ Timeout while extracting Slides link")
            self.driver.get(original_url)  # Always return to lesson page
            return None
        except Exception as e:
            self.logger.error(f"Unexpected error extracting Slides link: {e}")
            self.driver.get(original_url)
            return None

    def _has_article(self) -> bool:
        """
        Check if the lesson page has an external article link.

        Returns:
            True if article div is present, False otherwise
        """
        try:
            self.driver.find_element(By.CSS_SELECTOR, self.config.selectors.article_link_container)
            return True
        except NoSuchElementException:
            return False
