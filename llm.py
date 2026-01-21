import json
import os
import re
from typing import Dict, List

from openai import OpenAI


def _extract_json(text: str) -> Dict:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if not match:
            raise
        return json.loads(match.group(0))


def answer_questions(document_text: str, questions: List[Dict[str, str]]) -> Dict[str, str]:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is not set.")

    client = OpenAI(api_key=api_key)

    payload = {
        "questions": questions,
        "instructions": (
            "Return JSON only. Use the provided question id for each answer. "
            "If the document lacks information, answer with the best inference "
            "or 'Not specified' if truly unknown."
        ),
    }

    prompt = (
        "You are an AI assistant analyzing a document.\n\n"
        f"Document:\n{document_text}\n\n"
        "Answer the questions in the provided list. "
        "Output JSON in the format:\n"
        '{ "answers": { "<id>": "<answer>", "...": "..." } }\n\n'
        f"Questions payload:\n{json.dumps(payload)}"
    )

    response = client.chat.completions.create(
        model="gpt-4.1-mini",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.2,
    )

    content = response.choices[0].message.content
    data = _extract_json(content)
    return data.get("answers", {})
