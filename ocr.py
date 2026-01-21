import os
import shutil
from typing import Optional

from pdf2image import convert_from_path
import pytesseract


def _detect_tesseract_cmd() -> Optional[str]:
    explicit = os.getenv("TESSERACT_CMD")
    if explicit:
        return explicit

    from_path = shutil.which("tesseract")
    if from_path:
        return from_path

    candidates = [
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    ]
    for candidate in candidates:
        if os.path.exists(candidate):
            return candidate
    return None


def _detect_poppler_path() -> Optional[str]:
    explicit = os.getenv("POPPLER_PATH")
    if explicit:
        return explicit

    if shutil.which("pdftoppm"):
        return None

    candidates = [
        r"C:\Program Files\poppler\Library\bin",
        r"C:\Program Files\poppler\bin",
        r"C:\Program Files (x86)\poppler\bin",
        r"C:\poppler\Library\bin",
    ]
    for candidate in candidates:
        if os.path.isdir(candidate):
            return candidate
    return None

def extract_text(pdf_path):
    print("Converting PDF to images...")
    tesseract_cmd = _detect_tesseract_cmd()
    if tesseract_cmd:
        pytesseract.pytesseract.tesseract_cmd = tesseract_cmd

    poppler_path = _detect_poppler_path()
    pages = convert_from_path(pdf_path, poppler_path=poppler_path)
    full_text = ""

    for index, page in enumerate(pages):
        print(f"OCR processing page {index + 1}")
        text = pytesseract.image_to_string(page)
        full_text += text + "\n"

    return full_text
