import json
import os
# pyrefly: ignore[missing-import]
from openai import OpenAI
# pyrefly: ignore[missing-import]
from dotenv import load_dotenv

load_dotenv()

client = OpenAI(
    api_key=os.environ["LLM_API_KEY"],
    base_url=os.getenv("LLM_BASE_URL"),
    max_retries=8,
    timeout=60,
)
MODEL = os.getenv("LLM_MODEL")

SYSTEM_PROMPT = """You are a senior DevOps engineer investigating a failed CI/CD run.
Analyze the log excerpt and respond ONLY with JSON in this exact shape:
{
  "root_cause": "one or two sentences",
  "evidence": "the exact log line(s) that prove it",
  "file": "most likely file to fix, or null",
  "suggested_fix": "concrete fix, with a code snippet if useful",
  "confidence": "high | medium | low"
}
Rules:
- Use only facts from the log. Never invent file contents.
- If unsure, say so and set confidence to low.
- Ignore warnings unrelated to the failure.
- "file" must be the full path from the repo root, as shown in the log (e.g. app/x.py).
- "suggested_fix" must be markdown; put any code inside ``` code blocks."""


def analyze(log_excerpt):
    resp = client.chat.completions.create(
        model=MODEL,
        temperature=0,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Failed CI log:\n\n{log_excerpt}"},
        ],
    )
    return json.loads(resp.choices[0].message.content)