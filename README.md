# Squad Health PDF Automation Project

This project automates downloading a PDF using Selenium, extracting OCR text, analyzing it with an LLM, and submitting answers back to the interview page.

## Features
- Selenium-based PDF download (handles iFrames + Cloudflare delay)
- OCR using pdf2image + pytesseract
- LLM-based dynamic question answering
- Modular, clean Python architecture

## Setup

### Create Virtual Environment (Windows cmd)
```bash
python -m venv .venv
.venv\Scripts\activate
```

### Install Dependencies
```bash
pip install -r requirements.txt
```

### System Requirements
- Google Chrome
- ChromeDriver
- Tesseract OCR
- Poppler (for pdf2image)

## Run
```bash
python main.py
```

Set your OpenAI API key:
```bash
set OPENAI_API_KEY=your_key_here
```
