"""Entry point for ESL Brains scraper.

Run this to scrape lessons:
    python main.py

The script will:
1. Discover lesson URLs from index pages
2. Open browser and wait for manual login
3. Scrape each lesson (worksheets, slides, videos, articles)
4. Organize files into lesson folders
5. Report any missing files
"""
import logging
from pathlib import Path

from config import SITE_CONFIG
from scraper import discover_lesson_urls, driver_context, LessonScraper
from organizer import organize_downloads, validate_lessons


def setup_logging(download_dir: Path) -> logging.Logger:
    """
    Configure logging to both file and console.

    Creates a log file (script_log.txt) in the download directory
    to track progress and any issues.

    Args:
        download_dir: Directory where log file will be created

    Returns:
        Configured logger instance
    """
    download_dir.mkdir(parents=True, exist_ok=True)
    log_file = download_dir / "script_log.txt"

    # Configure root logger
    logging.basicConfig(
        filename=str(log_file),
        filemode="w",  # Overwrite log each run
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
    )

    # Add console handler so logs appear in terminal
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_formatter = logging.Formatter("%(asctime)s - %(levelname)s - %(message)s")
    console_handler.setFormatter(console_formatter)
    logging.getLogger().addHandler(console_handler)

    return logging.getLogger(__name__)


def main():
    """Run the complete scraping workflow."""
    config = SITE_CONFIG
    download_dir = config.download.base_dir

    # Setup logging
    logger = setup_logging(download_dir)
    logger.info("=" * 60)
    logger.info("ESL Brains Scraper - Starting")
    logger.info("=" * 60)

    # Step 1: Discover lesson URLs from index pages
    logger.info("\nDiscovering lesson URLs...")
    lesson_urls = discover_lesson_urls(config)

    if not lesson_urls:
        logger.error("No lessons found! Check pagination config and internet connection.")
        return

    logger.info(f"Found {len(lesson_urls)} lessons to scrape\n")

    # Step 2: Scrape lessons with browser automation
    with driver_context(download_dir, config) as driver:
        # Manual login step
        if config.login_url:
            logger.info(f"Opening login page: {config.login_url}")
            driver.get(config.login_url)
            input("\n👉 Complete login in browser, then press Enter to continue...\n")

        # Scrape all lessons
        scraper = LessonScraper(driver, config, logger)
        scraper.scrape_all(lesson_urls, download_dir)

    # Step 3: Organize downloaded files into lesson folders
    logger.info("\n" + "=" * 60)
    logger.info("Organizing downloads into lesson folders...")
    logger.info("=" * 60)
    organize_downloads(download_dir, logger)

    # Step 4: Validate and report missing files
    logger.info("\n" + "=" * 60)
    logger.info("Validating downloaded files...")
    logger.info("=" * 60)
    missing = validate_lessons(download_dir, config.filename_hints, logger)

    # Final summary
    logger.info("\n" + "=" * 60)
    if missing:
        logger.warning(f"⚠️  {len(missing)} lessons have missing files")
        logger.warning("Check missing_files_log.txt in download folder for details")
    else:
        logger.info("✅ All lessons complete!")

    logger.info(f"\nDownloads saved to: {download_dir.absolute()}")
    logger.info("Check script_log.txt for detailed progress")
    logger.info("=" * 60)


if __name__ == "__main__":
    main()
