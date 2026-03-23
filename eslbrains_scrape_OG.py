
import logging
from pathlib import Path
from difflib import get_close_matches 
import unicodedata
import requests
import re
from bs4 import BeautifulSoup
import os
#from urllib.parse import urlparse #Sometimes needed if sort function is having trouble getting everything , haven't used yet
import shutil
import glob
import time
import yt_dlp
import threading
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
#from selenium.webdriver.common.action_chains import ActionChains
#from selenium.webdriver.common.keys import Keys
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
#from selenium.common.exceptions import NoSuchElementException, TimeoutException

''' ESLBrains has lesson plans for teachers they are ordered by lesson name in the URL and may contain: 
    - Youtube videos or an article for reference
    - a Google Slides presentation
    - two work sheets (student/teacher versions SV/TV)'''

''' The script gets the lesson name and makes a folder for which the files will be sorted into after download
    it then, checks/downloads youtube videos, articles, worksheets, and google slides presentations, lastly it sorts the files
     into the appropriate folder '''

''' The user can still use the site to navigate and find lessons without a subsscription but as an added precaution if
    internet is not available the metadata about the lessons (level,time,category) are downloaded and added to a 
    google sheet for reference'''





'''**************************************************************************'''
''' MAIN functions for scraping/sorting USE THESE FUNCTIONS IN MAIN LOGIC'''
'''**************************************************************************'''


''' Creates a logfile "script_log" in the download folder to track progress'''
def start_logger(DOWNLOAD_BASE_PATH): # DOWNLOAD_BASE_PATH = "C:\Users\13476\Downloads\Madison"

    LOG_FILE = os.path.join(DOWNLOAD_BASE_PATH, "script_log.txt")  # Change filename/path as needed

    logging.basicConfig(
        filename=LOG_FILE,
        filemode="w",  # "w" to overwrite each run, use "a" to append
        level=logging.INFO,  # Set logging level
        format="%(asctime)s - %(levelname)s - %(message)s",
    )

    # Optional: Add a console handler so logs still appear in the terminal
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_formatter = logging.Formatter("%(asctime)s - %(levelname)s - %(message)s")
    console_handler.setFormatter(console_formatter)
    logging.getLogger().addHandler(console_handler)





''' Uses Beautiful Soup to get a master list of URLS to scrape'''
def get_url_list(base_url, start_page: int,end_page: int): #base_url = "https://eslbrains.com/lesson/"

    
    urls = [base_url] + [base_url + f"page/{i}/" for i in range(start_page, end_page)]
    masterlist = []

    for url in urls:
        response = requests.get(url)
        soup = BeautifulSoup(response.content, "html.parser")

        btn_links = soup.find_all("a", class_="btn btn--yellowbg")
        for link in btn_links:
            masterlist.append(link.get("href"))

    lesson_sets = [url for url in masterlist if "/lesson-set/" in url] #URLS with /lesson-set/ are just lists of lessons already existing, they are taken out of the masterlist and used seperately later in metadata scraping
    masterlist = [url for url in masterlist if "/lesson-set/" not in url]
        

    return masterlist, lesson_sets


''' Starts Selenium driver to be passed into get_login() and get_content() funcitons''' 
def setup_driver(DOWNLOAD_BASE_PATH):
     
    # Setup Chrome options
    chrome_options = Options()
    chrome_options.add_argument("--no-sandbox")  
    chrome_options.add_argument("--disable-dev-shm-usage")  
    chrome_options.add_argument("--disable-gpu")  
    chrome_options.add_argument("--disable-extensions")  
    chrome_options.add_argument("--remote-debugging-port=9222")
    chrome_options.add_experimental_option("prefs", {
        "plugins.always_open_pdf_externally": False,
        "download.default_directory": DOWNLOAD_BASE_PATH,  
        "download.prompt_for_download": False,
        "download.directory_upgrade": True,
        "safebrowsing.enabled": True
    })


    # Initialize Chrome WebDriver
    try:
        service = Service(ChromeDriverManager().install()) #Use driver manager to drive correcdt version of Chrome
        driver = webdriver.Chrome(service=service, options=chrome_options)
        logging.info("✅ WebDriver initialized successfully!")
    except Exception as e:
        logging.info(f"❌ WebDriver failed to start: {e}")
        
    # ✅ Start the popup killer in a separate thread
    popup_thread = threading.Thread(target=close_site_popups, daemon=True) # references close_site_popups() in SUB functions section
    popup_thread.start()

    return driver

'''Naviagates to login page for credentials'''
def get_login(login_url,driver):

    driver.get(login_url)


'''Runs after login to continue scraping the content from URLS in masterlist seperate loops go over the pdf files that are the 
target of the 'student and 'teacher div class buttons, a google slides presentation that needs to load on another page and reformat the link to download as a pptx
and any mp4 youtube files as well as external articles as html files.'''
def get_content(masterlist,driver,DOWNLOAD_BASE_PATH):

    for url in masterlist:
    
        driver.get(url)
        wait_for_page_to_load()

        # first grab the lesson name and make a folder to sort the files into later 
        lesson_name = get_lesson_name_from_title(driver)
        lesson_folder = create_lesson_folder(lesson_name,DOWNLOAD_BASE_PATH)

        logging.info(f"📂 Organizing files in: {lesson_folder}")

        
        # Clicks on the teacher and student buttons that contain their respective worksheets: SV/TV pdfs  
        try:
            student_button = WebDriverWait(driver, 10).until(
                EC.element_to_be_clickable((By.CLASS_NAME, "btn--student"))
            )

            driver.execute_script("arguments[0].scrollIntoView();", student_button)
            student_button.click()
            logging.info(f"✅ Clicked Student button on {url}")
            time.sleep(5)  # Give time for download to start

        except Exception as e:
            logging.info(f"❌ No Student button found on {url}: {e}")



        try:
            teacher_button = WebDriverWait(driver, 10).until(
                EC.element_to_be_clickable((By.CLASS_NAME, "btn--teacher"))
            )

            driver.execute_script("arguments[0].scrollIntoView();", teacher_button)
            teacher_button.click()
            logging.info(f"✅ Clicked Teacher button on {url}")
            time.sleep(5)  # Give time for download to start

        except Exception as e:
            logging.info(f"❌ No Teacher button found on {url}: {e}")

        
        
        # Look for youtube links, loop through found list, and download them 
        # Youtube links are embedded in lesson page so no need to click/redirect before grabbing links
        
        youtube_links = get_youtube_links(driver)

        for yt_link in youtube_links:
            download_youtube_video(yt_link, lesson_folder)


        # Get Google Slides presentation and save as PPTX
        # link must be clicked on, wait to fully load, then URL reformatted to successfully download
        # get_google_slides_link() ---> download_google_slides_link()

        slides_link = get_google_slides_link(driver)

        if slides_link:
            download_google_slides(slides_link, DOWNLOAD_BASE_PATH,lesson_name)

        # check to see if there is a link to an external article/URL and download it if possible
        article_present = False
        try:
            driver.find_element(By.CLASS_NAME, "content_article_url")
            article_present = True
        except:
            pass  # Do nothing if the article div is not found

        if article_present:
            download_article_page(driver, lesson_name, lesson_folder)
        else:
            logging.info(f"ℹ️ No article found for {lesson_name}.")    

    # Close the browser after all downloads
    

def close_browser(driver):
    driver.quit()


'''Sorting functions to be applied after downloading content and creating lesson folders'''


'''There is someitmes no consistent naming convention between the URL and the filenames/lesson name. This function helps to match files
more closely where naming conventions diverge, it is defined outside the main function as it could be usefull in other places in the future'''

def normalize_text(text):
    
    text = text.lower()  # Convert to lowercase
    text = unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode('utf-8')  # Remove diacritics
    text = text.replace("’", "'").replace("'", "")  # Normalize apostrophes
    text = text.replace("_", "-").replace("–", "-").replace("—", "-")  # Normalize dashes
    text = re.sub(r"\s+", "-", text)  # Replace spaces with hyphens
    text = re.sub(r"[-]+", "-", text)  # Replace multiple dashes with a single dash
    text = re.sub(r"[^a-z0-9-]", "", text)  # Remove all non-alphanumeric characters except hyphens
    return text.strip()
        

''' Main sorting function'''

''' MAY REQUIRE TWEAKING: sometimes lesson folders are named slightly differently or very differently, this function
will get most of the way there but some changes in matching methods might be necessary to get the ramaining to sort  '''

def rename_and_sort_files(DOWNLOAD_BASE_PATH):

    DOWNLOAD_BASE_PATH = os.path.normpath(DOWNLOAD_BASE_PATH)
       
    # Get a list of all lesson folders
    lesson_folders = [f for f in os.listdir(DOWNLOAD_BASE_PATH) if os.path.isdir(os.path.join(DOWNLOAD_BASE_PATH, f))]

    
    # define all files in directory that are .pdfs
    pdf_files = glob.glob(os.path.join(DOWNLOAD_BASE_PATH, "*.pdf"))
    
    # sort .pdf files
    for pdf in pdf_files:

        filename = os.path.basename(pdf)
        new_filename = filename  # Default: keep the original filename if it doesnt trigger needing to be changed
        new_filepath = pdf  # Default: keep the original file path

        # Remove "ESL-Brains-" from the filename
        if filename.startswith("ESL-Brains-"):
            new_filename = filename.replace("ESL-Brains-", "")
            new_filepath = os.path.join(DOWNLOAD_BASE_PATH, new_filename)
            os.rename(pdf, new_filepath)  # Rename the file
            logging.info(f"📄 Renamed PDF: {filename} → {new_filename}")

        # Normalize filename for better matching
        clean_filename = normalize_text(new_filename)
        #clean_filename = clean_filename[:8] #TURN THIS ON AS NECESSARY

        # Normalize folder names for better matching
        normalized_folders = {normalize_text(folder): folder for folder in lesson_folders}

        # Find the best matching folder (ignoring case, apostrophes, underscores)
        matching_folder = next((normalized_folders[folder] for folder in normalized_folders if clean_filename.startswith(folder) or folder in clean_filename), None)

        if matching_folder:
            final_path = os.path.join(DOWNLOAD_BASE_PATH, matching_folder, new_filename)
            shutil.move(new_filepath, final_path)  # Move to the correct folder
            logging.info(f"✅ Moved PDF: {new_filename} → {matching_folder}")
        else:
            logging.info(f"❌ No matching folder found for {filename}")

        
    
    

    # define all files in directory that are .mp4s
    mp4_files = glob.glob(os.path.join(DOWNLOAD_BASE_PATH, "*.mp4"))
    
    # sort youtube files
    for mp4 in mp4_files:
        filename = os.path.basename(mp4)
        
        # Convert spaces to dashes for matching
        #final_path = filename.replace(" ", "-") ##Use inplace of final_path if necessary
        
        # Find the correct folder
        matching_folder = next((folder for folder in lesson_folders if folder in filename), None)
        
        if matching_folder:
            final_path = os.path.join(DOWNLOAD_BASE_PATH, matching_folder, filename) #Change to final_path if file uses " " instead of "-"
            shutil.move(mp4, final_path)  # Move to the correct folder
            logging.info(f"✅ Moved MP4: {filename} → {matching_folder}")

        else:
            logging.info(f"❌ No matching folder found for {filename}")


    # define all files in directory that are .html
    html_files = glob.glob(os.path.join(DOWNLOAD_BASE_PATH, "*.html"))

    # sort .html files
    for html in html_files:
        filename = os.path.basename(html)
        
        # Convert spaces to dashes for matching
        modified_filename = filename.replace(" ", "-") #replace in final_path of if matching folder: if html file has spaces in it 
        
        # Find the correct folder
        matching_folder = next((folder for folder in lesson_folders if folder in filename), None)
        
        if matching_folder:
            final_path = os.path.join(DOWNLOAD_BASE_PATH, matching_folder, filename)
            shutil.move(html, final_path)  # Move to the correct folder
            logging.info(f"✅ Moved HTML: {filename} → {matching_folder}")
        else:
            logging.info(f"❌ No matching folder found for {filename}")

    
    # define all files in directory that are .pptx
    pptx_files = glob.glob(os.path.join(DOWNLOAD_BASE_PATH, "*.pptx"))

    # sort .pptx files
    for pptx in pptx_files:
        filename = os.path.basename(pptx)
        
        # Convert spaces to dashes for matching
        modified_filename = filename.replace(" ", "-")  #USE IN final_path if necessary

        # Find the correct folder
        matching_folder = next((folder for folder in lesson_folders if folder in filename), None)
        
        if matching_folder:
            final_path = os.path.join(DOWNLOAD_BASE_PATH, matching_folder, filename) #Change to modified_filename if file uses " " instead of "-"
            shutil.move(pptx, final_path)  # Move to the correct folder
            logging.info(f"✅ Moved PPTX: {filename} → {matching_folder}")
        else:
            logging.info(f"❌ No matching folder found for {filename}")


'''This function is run after the sorting function to ensure that 
1) there are no duplicate downloads (files that have (#) in their filename
2) make a log of files that are missing. 
The function returns the list: directories_with_issues that will be used to update the masterlist variable so that the files can be redownloaded from the get_content() function. '''


def find_missing_files(DOWNLOAD_BASE_PATH):
    # create lists to be saved as txt files 
    # 1)missing_log gives what files are missing 
    # 2)directories_with_issues will be used to update masterlist variable
    missing_log = []
    directories_with_issues = []

# goes through all foders in dl directory and applies check_lesson_folder() which uses a dictionary value for the three filetypes.
# If any value is FALSE (missing) for the filetypes the lesson folder and filetype is noted in a list that later gets turned into 
# missing_files_log.txt, it also makes a seperate list "directories_with_issues" that will be used to plug back into the baseURL in 
#the main script so that the missing files can easily be downloaded again through get_content())
    for lesson_folder in Path(DOWNLOAD_BASE_PATH).iterdir():
        if lesson_folder.is_dir():
            missing = check_lesson_folder(lesson_folder)
            if missing:
                missing_log.extend(missing)
                directories_with_issues.append(lesson_folder.name)

    # Log missing files if any
    if missing_log:

        # make log files 
        log_path = Path(DOWNLOAD_BASE_PATH) / "missing_files_log.txt"
        dir_log_path = Path(DOWNLOAD_BASE_PATH) / "directories_with_issues.txt"
        
        # write missing_log list to missing_files_log.txt and directories_with_issues to directories_with_issues.txt
        with log_path.open('w') as log_file, dir_log_path.open('w') as dir_log_file:

            for line in missing_log:
                log_file.write(line + "\n")
            
            for dir_name in directories_with_issues:
                dir_log_file.write(dir_name + "\n")
        logging.info("Logged missing files and directories with issues.")
    else:
        logging.info("All files are present and accounted for.")

    return directories_with_issues

''' EXTRA FUNCTION IF rename_sort_files() does not catch everything'''
''' THIS ASSUMES A directories_with_issues.txt HAS BEEN CREATED, RUN find_missing_files() FIRST'''

def extra_sort(DOWNLOAD_BASE_PATH,masterlist):

    ''' Further strips down folder/filename to better match where there is a big divergence in naming convention'''
    def extract_core_name(name):
            
        # Common phrases that might not be in the masterlist change as patterns are found in logfile
        patterns_to_remove = [
            "present-simple", "affirmative", "question-tags", "ever-never", "phrases-with-on",
            "functional-language", "exploring", "expressing-opinions", "making-requests"
        ]
        for pattern in patterns_to_remove:
            name = name.replace(pattern, "")
        name = re.sub(r"[-]+", "-", name).strip("-")  # Normalize hyphens
        return name


    directories_with_issues_path = Path(DOWNLOAD_BASE_PATH) / "directories_with_issues.txt"

    # Read the file and split into a list of directory names
    if directories_with_issues_path.exists():
        with directories_with_issues_path.open("r") as file:
            directories_with_issues = [line.strip() for line in file.readlines()]  # Strip to remove extra spaces/newlines
    else:
        print("⚠️ Error: directories_with_issues.txt not found!")
        directories_with_issues = []

    normalized_directories = [normalize_text(dir_name) for dir_name in directories_with_issues]
    # Filter URLs that contain any of the directory names

    core_directories = [extract_core_name(dir_name) for dir_name in normalized_directories]

    # Normalize masterlist URLs
    normalized_masterlist = {url: normalize_text(url.rstrip("/").split("/")[-1]) for url in masterlist}

    # Matching logic
    filtered_urls = []

    for dir_name, core_name in zip(normalized_directories, core_directories):
        # 1️⃣ Exact Match or Partial Match
        best_match = [url for url, norm_url in normalized_masterlist.items() if dir_name in norm_url or norm_url in dir_name or core_name in norm_url]

        # 2️⃣ If no match, try fuzzy matching
        if not best_match:
            fuzzy_match = get_close_matches(core_name, normalized_masterlist.values(), n=1, cutoff=0.6)
            if fuzzy_match:
                best_match = [url for url, norm_url in normalized_masterlist.items() if norm_url == fuzzy_match[0]]

        if best_match:
            filtered_urls.append(best_match[0])

    # Debugging: Show missing matches
    missing_matches = [dir_name for dir_name, core_name in zip(normalized_directories, core_directories) if not any(core_name in norm_url for norm_url in normalized_masterlist.values())]
    if missing_matches:
        print("\n⚠️ These directories still did not find a match:", missing_matches)

    # Print final filtered URLs
    print("\n✅ Matching URLs:")
    for url in filtered_urls:
        print(url)


''' This takes the list returned by find_missing_files() and returns a new list of URLS that have missing content'''

def update_masterlist(URL,missing_lessons):

     return [URL + lesson.strip() + "/" for lesson in missing_lessons]



'''******************************************************************************************'''
''' SUB Selenium functions for scraping: These functions are used within the MAIN finctions'''
'''******************************************************************************************'''


"""Waits for the page to fully load before interacting with elements."""

def wait_for_page_to_load():
    
    try:
        WebDriverWait(driver, 15).until(
            EC.presence_of_element_located((By.CLASS_NAME, ["btn--student","btn--teacher"]))
        )
        logging.info("✅ Page fully loaded.")
    except:
        logging.info("⚠️ Page took too long to load, some elements may be missing.")


"""Continuously checks for and closes popups while the script is running."""
def close_site_popups():
    
    while True:
        try:
            popup_elements = driver.find_elements(By.XPATH, "//div[contains(@class, 'popup') or contains(@class, 'overlay') or contains(@class, 'modal')]")
            
            for popup in popup_elements:
                try:
                    close_button = popup.find_element(By.XPATH, ".//button[contains(text(), '×') or contains(@class, 'close')]")
                    driver.execute_script("arguments[0].click();", close_button)  # Click close button
                    logging.info("✅ Popup closed!")
                except NoSuchElementException:
                    logging.info("⚠️ Popup detected, but no close button found!")

        except NoSuchElementException:
            pass  # No popups found

        time.sleep(2)  # Check for popups every 2 seconds


'''ALL FUNCTIONS BELOW USED IN get_content() FUNCTION '''

'''Extracts the lesson name from the <h1 class='entry-title'> element and formats it for a folder name.'''
def get_lesson_name_from_title(driver):
    
    try:
        #Locate the <h1 class="entry-title">
        lesson_title_element = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.CLASS_NAME, "entry-title"))
        )
        lesson_title = lesson_title_element.text.strip()

        
        formatted_lesson_name = re.sub(r"[.,:()!?'\"']", "", lesson_title) # Remove punctuation 
        formatted_lesson_name = re.sub(r"\s+", "-", formatted_lesson_name) # Replace spaces with hyphens


        logging.info(f"📂 Extracted Lesson Name: {formatted_lesson_name}") #log action in 
        return formatted_lesson_name

    except Exception as e:
        logging.info(f"❌ Failed to extract lesson name from title: {e}")
        return None



"""Creates a folder for the lesson if it doesn't exist."""
def create_lesson_folder(lesson_name,DOWNLOAD_BASE_PATH):
    
    folder_path = os.path.join(DOWNLOAD_BASE_PATH, lesson_name)
    os.makedirs(folder_path, exist_ok=True)
    return folder_path


"""Extracts YouTube video URLs embedded in the lesson page."""
def get_youtube_links(driver):
    
    youtube_links = []
    try:
        # Find all div elements with class 'yb-player'
        video_elements = driver.find_elements(By.CLASS_NAME, "yb-player")
        
        for video in video_elements:
            video_id = video.get_attribute("data-video-id")
            if video_id:
                youtube_url = f"https://www.youtube.com/watch?v={video_id}"
                youtube_links.append(youtube_url)
                logging.info(f"🎥 Found YouTube Video: {youtube_url}")

    except Exception as e:
        logging.info(f"❌ Error finding YouTube videos: {e}")


    return youtube_links
    


"""Downloads YouTube video using yt-dlp."""
def download_youtube_video(video_url, save_path):
    
    try:
        # yt-dlp options for downloading
        ydl_opts = {
            "outtmpl": f"{save_path}%(title)s.%(ext)s",  # Save with title name
            "format": "best",  # Get the best quality video
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl: # make sure instance is closed when finished
            ydl.download([video_url])

        logging.info(f"✅ Downloaded: {video_url}")

    except Exception as e:
        logging.info(f"❌ Failed to download {video_url}: {e}")
        

"""Extracts the Google Slides link by following the redirect from the ESL Brains button and waiting for it to load."""
def get_google_slides_link(driver):
    
    try:
        # Store the original lesson page URL
        original_lesson_url = driver.current_url

        # Find the 'btn--elesson' button and extract its href
        slides_button = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.CLASS_NAME, "btn--elesson"))
        )
        slides_redirect_url = slides_button.get_attribute("href")

        if not slides_redirect_url:
            logging.info("❌ No Google Slides redirect link found.")
            

            return None

        logging.info(f"📄 Extracted ESL Brains redirect link: {slides_redirect_url}")

        # Navigate to the extracted link
        driver.get(slides_redirect_url)

        # Wait for the actual Google Slides link to appear on the page
        WebDriverWait(driver, 10).until(
            lambda d: "docs.google.com/presentation" in d.page_source or "iframe" in d.page_source
        )

        # Check if the page contains an iframe with the Google Slides link
        try:
            google_slides_iframe = driver.find_element(By.TAG_NAME, "iframe")
            final_slides_url = google_slides_iframe.get_attribute("src")
        except:
            logging.info("⚠️ No iframe found, searching for direct links...")
            final_slides_url = None

        # If no iframe, look for direct Google Docs links in the page source
        if not final_slides_url:
            all_links = driver.find_elements(By.TAG_NAME, "a")
            for link in all_links:
                href = link.get_attribute("href")
                if href and "docs.google.com/presentation" in href:
                    final_slides_url = href
                    break  # Stop at the first valid Google Slides link

        if not final_slides_url or "docs.google.com/presentation" not in final_slides_url:
            logging.info(f"❌ Failed to extract a valid Google Slides link. Page might have changed.")
            

            return None

        logging.info(f"📄 Final Google Slides URL: {final_slides_url}")

        # Navigate back to the original ESL Brains lesson page
        driver.get(original_lesson_url)

        # Wait for the lesson page to reload before continuing
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.CLASS_NAME, "btn--student"))
        )
        logging.info("🔄 Returned to original lesson page.")

        return final_slides_url

    except Exception as e:
        logging.info(f"❌ Error extracting Google Slides link: {e}")
        

        return None
    

"""Converts a Google Slides URL into a direct PPTX download link."""    
def get_downloadable_slides_link(slides_url):
    
    if not slides_url:
        return None
    try:
        file_id = slides_url.split("/d/")[1].split("/")[0]  # Extract Google Drive file ID
        return f"https://docs.google.com/presentation/d/{file_id}/export/pptx" # Format URL for download link 
    except IndexError:
        logging.info("❌ Invalid Google Slides URL format.")
        

        return None


"""Downloads the Google Slides file as a PPTX into the correct folder."""
def download_google_slides(slides_url, DOWNLOAD_BASE_PATH,lesson_name):
    
    download_url = get_downloadable_slides_link(slides_url)

    if not download_url:
        logging.info("❌ No valid Google Slides URL found.")
        return

    response = requests.get(download_url, stream=True)
    
    # after successful loading download file with the lesson_name as the filename
    if response.status_code == 200: 
        file_name = os.path.join(DOWNLOAD_BASE_PATH, f"{lesson_name}.pptx")
        with open(file_name, "wb") as file:
            file.write(response.content)
        logging.info(f"✅ Google Slides downloaded as PPTX in {DOWNLOAD_BASE_PATH}")
    else:
        logging.info(f"❌ Failed to download Google Slides. HTTP Status: {response.status_code}")




"""Finds an article link in class: 'content_article_url', follows the redirect, and saves the webpage as an HTML file."""
def download_article_page(driver, lesson_name, lesson_folder):
    
    try:
        # Locate the article div and extract the link
        article_div = WebDriverWait(driver, 5).until(
            EC.presence_of_element_located((By.CLASS_NAME, "content_article_url"))
        )
        article_link = article_div.find_element(By.TAG_NAME, "a").get_attribute("href")

        if not article_link:
            logging.info(f"❌ No article link found for {lesson_name}.")
            return

        logging.info(f"📄 Extracted article link: {article_link}")

        # Navigate to the extracted article link
        driver.get(article_link)

        # Wait for the page to fully load
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )
        time.sleep(3)  # Allow extra time for content to load

        # Get the final page URL after redirection
        final_url = driver.current_url
        logging.info(f"🔄 Redirected to final article page: {final_url}")

        # Get the page source (HTML content)
        page_source = driver.page_source

        # Define the save path for the HTML file
        article_filename = os.path.join(lesson_folder, f"{lesson_name}.html")

        # Save the HTML content
        with open(article_filename, "w", encoding="utf-8") as f:
            f.write(page_source)

        logging.info(f"✅ Saved article as {article_filename}")

        # ✅ Navigate back to the lesson page
        driver.get(original_lesson_url)
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.CLASS_NAME, "btn--student"))
        )
        logging.info("🔄 Returned to original lesson page.")

    except Exception as e:
        log_message = f"❌ Failed to download article for {lesson_name}."
        logging.info(log_message)

''' THESE FUNCTIONS USED IN find_missing_files() FUNCTION'''

def delete_duplicates(file_path):
    """Deletes duplicate files with (x) at the end of the filename (any number)."""
    pattern = re.compile(r"\(\d+\)$")  # Matches (1), (2), (3)... at the end of filename (before extension)
    
    if pattern.search(file_path.stem):  # Check if filename matches the pattern
        file_path.unlink()  # Delete the file
        logging.info(f"🗑 Deleted duplicate file: {file_path}")


def check_lesson_folder(lesson_folder):
    """Checks for the required files in each lesson folder (at least 1 of each following): (1)SV\(1)TV in filename and (1).pptx extention."""
    files_checked = {
        'sv': False,
        'tv': False,
        'pptx': False
    }

    # Iterate through files in the folder
    for file in lesson_folder.iterdir():
        filename_stem = file.stem  # Get filename without extension
        
        # ✅ Remove duplicate copies (e.g., "(1)", "(2)", etc. at the end)
        delete_duplicates(file)

        # ✅ Check for required files
        if file.suffix == '.pdf' and 'SV' in filename_stem:
            files_checked['sv'] = True
        elif file.suffix == '.pdf' and 'TV' in filename_stem:
            files_checked['tv'] = True
        elif file.suffix == '.pptx':
            files_checked['pptx'] = True

    # ✅ Check for missing files
    missing_files = []
    for key, found in files_checked.items():
        if not found:
            missing_files.append(f"{lesson_folder.name} missing {key.upper()} PDF" if key != 'pptx' else f"{lesson_folder.name} missing PPTX")

    return missing_files




    