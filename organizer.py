"""File organization and validation utilities.

After downloads complete, files are in a flat directory with auto-generated names.
This module handles:
- Matching downloaded files to lesson folders (fuzzy matching)
- Moving files into correct lesson directories
- Detecting missing expected files (SV/TV PDFs, PPTX)
- Cleaning up duplicate downloads
"""
import glob
import logging
import os
import re
import shutil
import unicodedata
from pathlib import Path
from typing import List, Dict

from config import FilenameHints

logger = logging.getLogger(__name__)


def normalize_for_matching(text: str) -> str:
    """
    Normalize text for fuzzy matching between lesson names and filenames.

    WHY THIS IS NEEDED:
    - Lesson folder: "Healthy-Eating-Habits"
    - Downloaded PDF: "ESL Brains - healthy eating habits SV (1).pdf"

    We need to match these despite:
    - Different capitalization
    - Extra prefixes ("ESL Brains - ")
    - Punctuation differences (hyphens vs spaces)
    - Duplicate suffixes (" (1)")

    This function standardizes both folder names and filenames so we can
    reliably match them.

    Args:
        text: Lesson name or filename to normalize

    Returns:
        Lowercase string with punctuation removed, words separated by hyphens
    """
    text = text.lower()
    # Remove diacritics (e.g., é → e)
    text = unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode('utf-8')
    # Normalize apostrophes
    text = text.replace("'", "'").replace("'", "")
    # Normalize dashes
    text = text.replace("_", "-").replace("–", "-").replace("—", "-")
    # Replace spaces with hyphens
    text = re.sub(r"\s+", "-", text)
    # Replace multiple dashes with single dash
    text = re.sub(r"[-]+", "-", text)
    # Remove all non-alphanumeric characters except hyphens
    text = re.sub(r"[^a-z0-9-]", "", text)
    return text.strip("-")


def organize_downloads(download_dir: Path, logger_instance) -> None:
    """
    Sort all downloaded files into their respective lesson folders.

    This function handles PDFs, MP4s, HTML files, and PPTX presentations.
    It uses fuzzy matching to handle inconsistencies between lesson folder
    names and downloaded filenames.

    Args:
        download_dir: Base directory containing lesson folders and downloaded files
        logger_instance: Logger for tracking operations
    """
    download_dir = Path(download_dir).resolve()

    # Get list of all lesson folders
    lesson_folders = [
        f.name for f in download_dir.iterdir()
        if f.is_dir() and f.name not in ["__pycache__", ".git"]
    ]

    if not lesson_folders:
        logger_instance.warning("No lesson folders found in download directory")
        return

    logger_instance.info(f"Found {len(lesson_folders)} lesson folders")

    # Sort each file type
    _sort_pdf_files(download_dir, lesson_folders, logger_instance)
    _sort_mp4_files(download_dir, lesson_folders, logger_instance)
    _sort_html_files(download_dir, lesson_folders, logger_instance)
    _sort_pptx_files(download_dir, lesson_folders, logger_instance)


def _sort_pdf_files(download_dir: Path, lesson_folders: List[str], logger_instance) -> None:
    """
    Sort PDF files into lesson folders.

    PDFs often have an "ESL-Brains-" prefix that we strip before matching.

    Args:
        download_dir: Base directory
        lesson_folders: List of lesson folder names
        logger_instance: Logger
    """
    pdf_files = list(download_dir.glob("*.pdf"))

    for pdf in pdf_files:
        filename = pdf.name
        new_filename = filename

        # Remove "ESL-Brains-" prefix if present
        if filename.startswith("ESL-Brains-"):
            new_filename = filename.replace("ESL-Brains-", "")
            new_path = download_dir / new_filename
            pdf.rename(new_path)
            logger_instance.info(f"📄 Renamed PDF: {filename} → {new_filename}")
            pdf = new_path  # Update path reference

        # Normalize for matching
        clean_filename = normalize_for_matching(pdf.stem)

        # Create normalized folder lookup
        normalized_folders = {normalize_for_matching(folder): folder for folder in lesson_folders}

        # Find best matching folder
        matching_folder = None
        for norm_folder, original_folder in normalized_folders.items():
            # Check if filename starts with or contains the folder name
            if clean_filename.startswith(norm_folder) or norm_folder in clean_filename:
                matching_folder = original_folder
                break

        if matching_folder:
            dest_path = download_dir / matching_folder / pdf.name
            shutil.move(str(pdf), str(dest_path))
            logger_instance.info(f"✅ Moved PDF: {pdf.name} → {matching_folder}")
        else:
            logger_instance.warning(f"❌ No matching folder found for PDF: {filename}")


def _sort_mp4_files(download_dir: Path, lesson_folders: List[str], logger_instance) -> None:
    """
    Sort MP4 video files into lesson folders.

    YouTube downloads typically include the lesson name in their title,
    making them easier to match than PDFs.

    Args:
        download_dir: Base directory
        lesson_folders: List of lesson folder names
        logger_instance: Logger
    """
    mp4_files = list(download_dir.glob("*.mp4"))

    for mp4 in mp4_files:
        filename = mp4.name

        # Find matching folder (lesson name appears in video filename)
        matching_folder = None
        for folder in lesson_folders:
            if folder in filename:
                matching_folder = folder
                break

        if matching_folder:
            dest_path = download_dir / matching_folder / filename
            shutil.move(str(mp4), str(dest_path))
            logger_instance.info(f"✅ Moved MP4: {filename} → {matching_folder}")
        else:
            logger_instance.warning(f"❌ No matching folder found for MP4: {filename}")


def _sort_html_files(download_dir: Path, lesson_folders: List[str], logger_instance) -> None:
    """
    Sort HTML article files into lesson folders.

    HTML files are named after the lesson, so they should match directly.

    Args:
        download_dir: Base directory
        lesson_folders: List of lesson folder names
        logger_instance: Logger
    """
    html_files = list(download_dir.glob("*.html"))

    for html in html_files:
        filename = html.name

        # Find matching folder
        matching_folder = None
        for folder in lesson_folders:
            if folder in filename:
                matching_folder = folder
                break

        if matching_folder:
            dest_path = download_dir / matching_folder / filename
            shutil.move(str(html), str(dest_path))
            logger_instance.info(f"✅ Moved HTML: {filename} → {matching_folder}")
        else:
            logger_instance.warning(f"❌ No matching folder found for HTML: {filename}")


def _sort_pptx_files(download_dir: Path, lesson_folders: List[str], logger_instance) -> None:
    """
    Sort PPTX presentation files into lesson folders.

    PPTX files are named after the lesson, so they should match directly.

    Args:
        download_dir: Base directory
        lesson_folders: List of lesson folder names
        logger_instance: Logger
    """
    pptx_files = list(download_dir.glob("*.pptx"))

    for pptx in pptx_files:
        filename = pptx.name

        # Find matching folder
        matching_folder = None
        for folder in lesson_folders:
            if folder in filename:
                matching_folder = folder
                break

        if matching_folder:
            dest_path = download_dir / matching_folder / filename
            shutil.move(str(pptx), str(dest_path))
            logger_instance.info(f"✅ Moved PPTX: {filename} → {matching_folder}")
        else:
            logger_instance.warning(f"❌ No matching folder found for PPTX: {filename}")


def validate_lessons(download_dir: Path, hints: FilenameHints, logger_instance) -> List[str]:
    """
    Validate that all lesson folders contain expected files.

    Expected files for each lesson:
    - Student worksheet (PDF with SV marker)
    - Teacher worksheet (PDF with TV marker)
    - Slides presentation (PPTX file)

    This function also removes duplicate downloads (files with "(1)", "(2)", etc.)
    that Chrome creates when downloading the same file multiple times.

    Args:
        download_dir: Base directory containing lesson folders
        hints: Configuration with file markers (SV, TV) and extensions
        logger_instance: Logger

    Returns:
        List of lesson folder names that have missing files
    """
    download_dir = Path(download_dir).resolve()
    missing_log = []
    directories_with_issues = []

    lesson_folders = [
        f for f in download_dir.iterdir()
        if f.is_dir() and f.name not in ["__pycache__", ".git"]
    ]

    for lesson_folder in lesson_folders:
        # Check for required files and clean duplicates
        missing = _check_lesson_folder(lesson_folder, hints, logger_instance)

        if missing:
            missing_log.extend(missing)
            directories_with_issues.append(lesson_folder.name)

    # Write missing files log if any issues found
    if missing_log:
        log_path = download_dir / "missing_files_log.txt"
        dir_log_path = download_dir / "directories_with_issues.txt"

        with log_path.open('w') as log_file, dir_log_path.open('w') as dir_log_file:
            for line in missing_log:
                log_file.write(line + "\n")

            for dir_name in directories_with_issues:
                dir_log_file.write(dir_name + "\n")

        logger_instance.warning(f"⚠️  Found {len(directories_with_issues)} lessons with missing files")
        logger_instance.info(f"📄 Logged missing files to: {log_path}")
    else:
        logger_instance.info("✅ All files are present and accounted for")

    return directories_with_issues


def _check_lesson_folder(lesson_folder: Path, hints: FilenameHints, logger_instance) -> List[str]:
    """
    Check a single lesson folder for required files and remove duplicates.

    Required files:
    - At least one PDF with SV (Student Version) marker
    - At least one PDF with TV (Teacher Version) marker
    - At least one PPTX presentation

    Args:
        lesson_folder: Path to the lesson folder
        hints: File markers configuration
        logger_instance: Logger

    Returns:
        List of missing file descriptions (empty if all files present)
    """
    files_checked = {
        'sv': False,
        'tv': False,
        'pptx': False
    }

    for file in lesson_folder.iterdir():
        if not file.is_file():
            continue

        filename_stem = file.stem  # Filename without extension

        # Remove duplicate files (e.g., "worksheet (1).pdf")
        _delete_duplicates(file, logger_instance)

        # Check for required files
        if file.suffix == '.pdf' and hints.student_marker in filename_stem:
            files_checked['sv'] = True
        elif file.suffix == '.pdf' and hints.teacher_marker in filename_stem:
            files_checked['tv'] = True
        elif file.suffix == hints.slides_extension:
            files_checked['pptx'] = True

    # Report missing files
    missing_files = []
    for key, found in files_checked.items():
        if not found:
            if key == 'pptx':
                missing_files.append(f"{lesson_folder.name} missing PPTX")
            else:
                missing_files.append(f"{lesson_folder.name} missing {key.upper()} PDF")

    return missing_files


def _delete_duplicates(file_path: Path, logger_instance) -> None:
    """
    Delete duplicate files with (x) at the end of the filename.

    Chrome creates these when downloading the same file multiple times:
    - worksheet.pdf (original)
    - worksheet (1).pdf (duplicate)
    - worksheet (2).pdf (duplicate)

    This function removes the duplicates, keeping only the original.

    Args:
        file_path: Path to check and potentially delete
        logger_instance: Logger
    """
    pattern = re.compile(r"\(\d+\)$")  # Matches (1), (2), (3)... at the end

    if pattern.search(file_path.stem):
        file_path.unlink()
        logger_instance.info(f"🗑 Deleted duplicate file: {file_path.name}")
