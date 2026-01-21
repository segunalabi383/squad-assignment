import os
import time
from typing import Callable, List, Optional, Tuple

from selenium import webdriver
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait

DOWNLOAD_WAIT_SECONDS = 60
PAGE_READY_TIMEOUT = 30
CF_CHALLENGE_TIMEOUT = 180


def create_driver(
    download_dir: str,
    headless: bool = False,
    user_data_dir: Optional[str] = None,
) -> webdriver.Chrome:
    options = Options()
    prefs = {
        "download.default_directory": download_dir,
        "download.prompt_for_download": False,
        "plugins.always_open_pdf_externally": True,
    }
    options.add_experimental_option("prefs", prefs)
    if headless:
        options.add_argument("--headless=new")
    if user_data_dir:
        options.add_argument(f"--user-data-dir={user_data_dir}")

    return webdriver.Chrome(options=options)


def wait_for_page_ready(driver: webdriver.Chrome, timeout: int = PAGE_READY_TIMEOUT) -> None:
    def _is_challenge(drv: webdriver.Chrome) -> bool:
        page = drv.page_source.lower()
        return (
            "cf-challenge" in page
            or "checking your browser" in page
            or "cloudflare" in page
        )

    def _ready(drv: webdriver.Chrome) -> bool:
        state = drv.execute_script("return document.readyState")
        return state == "complete" and not _is_challenge(drv)

    try:
        WebDriverWait(driver, timeout).until(_ready)
    except TimeoutException:
        if _is_challenge(driver):
            print("Cloudflare check detected. Solve it in the browser window...")
            try:
                WebDriverWait(driver, CF_CHALLENGE_TIMEOUT).until(_ready)
                return
            except TimeoutException:
                print("Cloudflare check still present after waiting.")
        else:
            print("Page readiness timeout; continuing with best effort.")


def _find_in_frames(
    driver: webdriver.Chrome,
    finder: Callable[[webdriver.Chrome], Optional[object]],
    path: Optional[List[int]] = None,
) -> Tuple[Optional[object], List[int]]:
    path = path or []
    found = finder(driver)
    if found is not None:
        return found, path

    iframes = driver.find_elements(By.TAG_NAME, "iframe")
    for idx, iframe in enumerate(iframes):
        driver.switch_to.frame(iframe)
        try:
            result, result_path = _find_in_frames(driver, finder, path + [idx])
            if result is not None:
                return result, result_path
        finally:
            driver.switch_to.parent_frame()

    return None, []


def switch_to_frame_path(driver: webdriver.Chrome, path: List[int]) -> None:
    driver.switch_to.default_content()
    for idx in path:
        frames = driver.find_elements(By.TAG_NAME, "iframe")
        if idx >= len(frames):
            raise RuntimeError("Frame path out of range; page structure changed.")
        driver.switch_to.frame(frames[idx])


def wait_for_download(download_dir: str, timeout: int = DOWNLOAD_WAIT_SECONDS) -> str:
    deadline = time.time() + timeout
    while time.time() < deadline:
        pdfs = [f for f in os.listdir(download_dir) if f.lower().endswith(".pdf")]
        if pdfs:
            in_progress = [f for f in os.listdir(download_dir) if f.endswith(".crdownload")]
            if not in_progress:
                return os.path.join(download_dir, sorted(pdfs)[0])
        time.sleep(1)
    raise TimeoutError("PDF download did not complete in time.")


def download_pdf(driver: webdriver.Chrome, url: str, download_dir: str) -> str:
    driver.get(url)
    print("Waiting for page and Cloudflare challenge...")
    wait_for_page_ready(driver)

    def _finder(drv: webdriver.Chrome):
        links = drv.find_elements(By.TAG_NAME, "a")
        for link in links:
            href = link.get_attribute("href") or ""
            if href.lower().endswith(".pdf") or ".pdf" in href.lower():
                return link

        for tag in ("embed", "object", "iframe"):
            elements = drv.find_elements(By.TAG_NAME, tag)
            for element in elements:
                src = element.get_attribute("src") or ""
                data = element.get_attribute("data") or ""
                candidate = src or data
                if candidate and ".pdf" in candidate.lower():
                    return element

        return None

    last_error = None
    for attempt in range(3):
        link, frame_path = _find_in_frames(driver, _finder)
        if link is not None:
            print("PDF target found, downloading...")
            switch_to_frame_path(driver, frame_path)
            tag = link.tag_name.lower()
            if tag in {"embed", "object", "iframe"}:
                src = link.get_attribute("src") or link.get_attribute("data")
                if src:
                    driver.get(src)
                else:
                    raise RuntimeError("PDF container found without a source URL.")
            else:
                link.click()
            return wait_for_download(download_dir)

        last_error = "PDF link not found in any iframe."
        print(f"Attempt {attempt + 1} failed; waiting before retry...")
        time.sleep(5)
        driver.get(url)
        wait_for_page_ready(driver)

    raise RuntimeError(last_error)


def find_form(driver: webdriver.Chrome) -> Tuple[Optional[object], List[int]]:
    def _finder(drv: webdriver.Chrome):
        forms = drv.find_elements(By.TAG_NAME, "form")
        return forms[0] if forms else None

    return _find_in_frames(driver, _finder)
