import json
import re
import time
from dataclasses import dataclass
from pathlib import Path

from configs import CLIENT, MODEL

ROOT = Path(__file__).resolve().parent.parent
DATASET_PATH = ROOT / "data" / "feedback_dataset.json"

REASONING_EFFORT = None

LEVEL_STYLE = {
    "A2": "Use very simple English (max 10 words per sentence) and add a short Persian hint in parentheses.",
    "B1": "Use simple English. Add a Persian hint only if the rule is tricky.",
    "B2": "Use clear English. No Persian.",
}


@dataclass
class Stats:
    """Cost of one run: how many calls, how many tokens, how long."""
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    seconds: float = 0.0

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens

    def __str__(self) -> str:
        return (f"calls={self.calls} tokens={self.total_tokens} "
                f"(in={self.input_tokens}, out={self.output_tokens}) time={self.seconds:.1f}s")


def llm(prompt:str, stats: Stats, system:str|None =None, model=MODEL) -> str:
    """One model call. Every call goes through here so cost is always counted."""
    kwargs = {}
    
    if REASONING_EFFORT:
        kwargs["reasoning"] = {"effort": REASONING_EFFORT}

    start = time.perf_counter()
    r = CLIENT.responses.create(model=model, input=prompt, **kwargs)
    stats.seconds += time.perf_counter() - start
    stats.calls += 1
    stats.input_tokens += r.usage.input_tokens
    stats.output_tokens += r.usage.output_tokens
    return r.output_text.strip()


def parse_json(text: str):
    """Parse a JSON object from model text; tolerate ``` fences and chatter around it."""
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, flags=re.DOTALL)
        if match:
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                pass
    return None


def llm_json(prompt:str, stats:Stats, system:str|None = None, retries:int = 1) -> dict:
    """Call the model and return a dict. Retries once if the reply is not valid JSON."""
    for _ in range(retries + 1):
        data = parse_json(llm(prompt, stats, system, model=MODEL))
        if isinstance(data, dict):
            return data
        prompt += "\n\nYour previous reply was not valid JSON. Reply with ONE valid JSON object only."
    return {}


def normalize_result(data: dict) -> dict:
    """Force any variant's output into the shared schema (so the harness never crashes)."""
    issues = []
    for i in data.get("issues", []):
        if isinstance(i, dict):
            issues.append({
                "original": str(i.get("original", "")),
                "correction": str(i.get("correction", "")),
                "type": str(i.get("type", "")),
                "explanation": str(i.get("explanation", "")),
            })
    exercises = data.get("exercises", [])
    return {
        "issues": issues,
        "corrected_text": str(data.get("corrected_text", "")),
        "exercises": [str(e) for e in exercises] if isinstance(exercises, list) else [],
        "meta": data.get("meta", {}),
    }


def load_dataset() -> list[dict]:
    return json.loads(DATASET_PATH.read_text(encoding="utf-8"))


def get_item(item_id: str) -> dict:
    return next(d for d in load_dataset() if d["id"] == item_id)


def print_run(item: dict, result: dict, stats: Stats) -> None:
    """Pretty-print one run, plus the seeded errors so you can eyeball recall."""
    print(f"\n=== {item['id']} ({item['level']}) ===")
    print("TEXT:    ", item["text"])
    print("SEEDED:  ", [e["wrong"] for e in item["errors"]] or "(none, clean text)")
    print("FOUND:   ", [i["original"] for i in result["issues"]] or "(none)")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    print("COST:    ", stats)