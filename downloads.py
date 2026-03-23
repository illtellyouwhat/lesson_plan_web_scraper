"""Download utilities for different media types.

Each function handles one type of download with appropriate error handling
and logging. All downloads are idempotent (safe to retry).
"""
import logging
import time
from pathlib import Path
from typing import List

import requests
import yt_dlp
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException

logger = logging.getLogger(__name__)


def download_youtube_videos(links: List[str], save_dir: Path) -> None:
    """
    Download YouTube videos using yt-dlp.

    Videos are saved as: {save_dir}/{video_title}.{ext}

    Failures are logged but don't stop processing other videos.
    This allows partial success if one video is unavailable/restricted.

    Args:
        links: List of YouTube URLs (e.g., https://www.youtube.com/watch?v=...)
        save_dir: Directory to save videos (created if doesn't exist)
    """
    if not links:
        return

    save_dir.mkdir(parents=True, exist_ok=True)

    for link in links:
        try:
            ydl_opts = {
                "outtmpl": f"{save_dir}/%(title)s.%(ext)s",
                "format": "best",  # Download best quality available
                "quiet": True,     # Suppress yt-dlp output
            }
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([link])
            logger.info(f"✅ Downloaded YouTube: {link}")
        except Exception as e:
            logger.warning(f"❌ Failed to download {link}: {e}")


def download_google_slides(slides_url: str, save_dir: Path, lesson_name: str) -> None:
    """
    Download Google Slides presentation as PPTX file.

    HOW IT WORKS:
    Google Slides URLs look like:
      https://docs.google.com/presentation/d/{FILE_ID}/edit...

    We transform this to the export endpoint:
      https://docs.google.com/presentation/d/{FILE_ID}/export/pptx

    This gives us a direct download without authentication (the presentation
    must be public/accessible via the link, which ESL Brains slides are).

    Args:
        slides_url: Full Google Slides URL from iframe extraction
        save_dir: Directory to save PPTX file
        lesson_name: Used as filename (e.g., "Healthy-Eating.pptx")
    """
    if not slides_url:
        logger.warning("No slides URL provided, skipping")
        return

    try:
        # Extract file ID from URL
        # URL format: https://docs.google.com/presentation/d/FILE_ID/edit...
        file_id = slides_url.split("/d/")[1].split("/")[0]
        export_url = f"https://docs.google.com/presentation/d/{file_id}/export/pptx"

        # Download with timeout (presentations can be large)
        response = requests.get(export_url, stream=True, timeout=30)

        if response.status_code == 200:
            save_dir.mkdir(parents=True, exist_ok=True)
            filepath = save_dir / f"{lesson_name}.pptx"
            with filepath.open("wb") as f:
                f.write(response.content)
            logger.info(f"✅ Downloaded Slides: {filepath.name}")
        else:
            logger.warning(f"❌ Slides download failed (HTTP {response.status_code}): {export_url}")

    except (IndexError, KeyError):
        logger.warning(f"❌ Invalid Slides URL format: {slides_url}")
    except Exception as e:
        logger.error(f"❌ Unexpected error downloading Slides: {e}")


def save_article_html(
    driver: WebDriver,
    lesson_name: str,
    save_dir: Path,
    article_selector: str,
    timeout: int
) -> None:
    """
    Save externally linked article as HTML file.

    CONTEXT:
    Some lessons link to external articles (news sites, blogs, etc.) instead
    of embedding content. We save the full HTML for offline access since
    external links can break or require subscriptions.

    Process:
    1. Find article link on lesson page
    2. Navigate to article (handles redirects automatically)
    3. Wait for page to fully load
    4. Save complete page HTML
    5. Return to lesson page

    Args:
        driver: Selenium WebDriver (must be on lesson page)
        lesson_name: Used for filename
        save_dir: Where to save HTML file
        article_selector: CSS selector for article link container
        timeout: Max wait time for page loads
    """
    # Store the current lesson page URL so we can return to it
    original_url = driver.current_url

    try:
        # Find article link container
        article_div = WebDriverWait(driver, timeout).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, article_selector))
        )
        article_link = article_div.find_element(By.TAG_NAME, "a").get_attribute("href")

        if not article_link:
            logger.info(f"Article div found but no link for: {lesson_name}")
            return

        logger.info(f"📄 Visiting article: {article_link}")

        # Navigate to article
        driver.get(article_link)
        WebDriverWait(driver, timeout).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )
        time.sleep(3)  # Let dynamic content load

        # Log final URL after any redirects
        final_url = driver.current_url
        if final_url != article_link:
            logger.info(f"🔄 Redirected to: {final_url}")

        # Save HTML
        save_dir.mkdir(parents=True, exist_ok=True)
        filepath = save_dir / f"{lesson_name}.html"
        filepath.write_text(driver.page_source, encoding="utf-8")
        logger.info(f"✅ Saved article: {filepath.name}")

        # Return to lesson page
        driver.get(original_url)
        WebDriverWait(driver, timeout).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )
        logger.info("🔄 Returned to original lesson page")

    except TimeoutException:
        logger.warning(f"⏱ Timeout waiting for article link: {lesson_name}")
        # Attempt to return to lesson page even after timeout
        try:
            driver.get(original_url)
        except Exception:
            pass
    except Exception as e:
        logger.warning(f"❌ Could not save article for {lesson_name}: {e}")
        # Attempt to return to lesson page even after error
        try:
            driver.get(original_url)
        except Exception:
            pass
