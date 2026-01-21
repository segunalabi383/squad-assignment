import os
import time
from typing import Dict, List

from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import Select

from llm import answer_questions
from ocr import extract_text
from selenium_bot import (
    create_driver,
    download_pdf,
    find_form,
    switch_to_frame_path,
    wait_for_page_ready,
)

DOWNLOAD_DIR = os.getcwd()
URL = "https://staging.squadhealth.ai/interview"

def _label_text(form, element) -> str:
    element_id = element.get_attribute("id")
    if element_id:
        labels = form.find_elements(By.CSS_SELECTOR, f'label[for="{element_id}"]')
        if labels:
            return labels[0].text.strip()

    labels = element.find_elements(By.XPATH, "ancestor::label")
    if labels:
        return labels[0].text.strip()

    for attr in ("aria-label", "placeholder", "name"):
        value = element.get_attribute(attr)
        if value:
            return value.strip()

    return ""


def _collect_fields(form) -> List[Dict]:
    fields = []
    elements = form.find_elements(By.CSS_SELECTOR, "input, textarea, select")
    for idx, element in enumerate(elements):
        tag = element.tag_name.lower()
        input_type = (element.get_attribute("type") or "").lower()
        if tag == "input" and input_type in {"hidden", "submit", "button", "file", "image", "reset"}:
            continue

        question = _label_text(form, element) or f"Field {idx + 1}"
        field_id = f"q{idx + 1}"
        fields.append(
            {
                "id": field_id,
                "question": question,
                "element": element,
                "tag": tag,
                "input_type": input_type,
            }
        )
    return fields


def _fill_fields(fields: List[Dict], answers: Dict[str, str]) -> None:
    for field in fields:
        element = field["element"]
        answer = answers.get(field["id"], "").strip()
        if not answer:
            continue

        tag = field["tag"]
        input_type = field["input_type"]
        if tag == "select":
            select = Select(element)
            options = [opt.text.strip() for opt in select.options]
            match = next((opt for opt in options if opt.lower() == answer.lower()), None)
            if match:
                select.select_by_visible_text(match)
            continue

        if tag == "input" and input_type in {"checkbox", "radio"}:
            if answer.lower() in {"yes", "true", "1", "checked"}:
                if not element.is_selected():
                    element.click()
            continue

        element.clear()
        element.send_keys(answer)


def _submit_form(form) -> None:
    buttons = form.find_elements(
        By.CSS_SELECTOR, "button[type='submit'], input[type='submit'], button"
    )
    for button in buttons:
        text = (button.text or "").strip().lower()
        if not text or "submit" in text:
            button.click()
            return
    raise RuntimeError("Submit button not found.")


def main():
    print("Starting automation pipeline...")

    user_data_dir = os.getenv("CHROME_PROFILE_DIR")
    driver = create_driver(DOWNLOAD_DIR, headless=False, user_data_dir=user_data_dir)
    try:
        pdf_path = download_pdf(driver, URL, DOWNLOAD_DIR)
        print(f"PDF downloaded: {os.path.basename(pdf_path)}")

        text = extract_text(pdf_path)
        print("OCR extraction complete")

        driver.get(URL)
        wait_for_page_ready(driver)

        form, frame_path = find_form(driver)
        if form is None:
            raise RuntimeError("Form not found on the page.")

        switch_to_frame_path(driver, frame_path)
        form, _ = find_form(driver)
        fields = _collect_fields(form)
        questions = [{"id": f["id"], "question": f["question"]} for f in fields]
        print("Questions extracted")

        answers = answer_questions(text, questions)
        print("LLM analysis complete")

        _fill_fields(fields, answers)
        _submit_form(form)

        print("Form submitted successfully")
        time.sleep(5)
    finally:
        driver.quit()

if __name__ == "__main__":
    main()
