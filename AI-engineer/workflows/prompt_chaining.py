"""Pattern 1: PROMPT CHAINING.

Split the job into fixed steps. Each model call does ONE easy thing and receives the
previous step's output. Between steps, plain Python "gates" verify the output before
we pay for the next call.

    detect issues -> [gate 1] -> explain -> rewrite -> [gate 2] -> exercises
                        |
                        +-- no real issues? stop early (saves 3 calls)

"""
import json
import re

from workflows.common import (LEVEL_STYLE, Stats, get_item, llm, llm_json,
                              normalize_result, print_run)

SYSTEM = "You are a careful English teacher for Persian-speaking learners."


# ---------------------------------------------------------------- step 1
def detect_issues(text: str, level: str, stats: Stats) -> list:
    prompt = f"""Find the real errors in this learner's text (level {level}).

Rules:
- Only real mistakes: grammar, spelling, prepositions, wrong word choice. Never style preferences.
- "original" must be copied EXACTLY from the text, as short as possible.
- If the text has no errors, return an empty list.

Reply with ONE JSON object only:
{{"issues": [{{"original": "...", "correction": "...", "type": "grammar|spelling|preposition|word_choice"}}]}}

Text:
{text}"""
    issues = llm_json(prompt, stats, SYSTEM).get("issues", [])
    return issues if isinstance(issues, list) else []


# ---------------------------------------------------------------- gate 1 (pure code)
def gate_issues(text: str, issues: list) -> tuple[list, int]:
    """Keep only issues whose quoted 'original' really exists in the text.
    This catches hallucinated errors BEFORE they reach later steps."""
    lowered = text.lower()
    kept = []
    for i in issues:
        if not isinstance(i, dict):
            continue
        original, correction = i.get("original"), i.get("correction")
        if not isinstance(original, str) or not isinstance(correction, str):
            continue
        if original.lower() in lowered and original.lower() != correction.lower():
            kept.append({"original": original, "correction": correction,
                         "type": str(i.get("type", ""))})
    return kept, len(issues) - len(kept)


# ---------------------------------------------------------------- step 2
def explain_issues(issues:list, level:str, stats:Stats) -> list[str]:
    """ 
    - in baseline used explaination in step 1, here we separate it into a new step
    - 3 issues model return 2 explanations, pad with empty string
    - 3 issues model return 4 explanations, truncate to 3
    """
    prompt = f"""Explain each correction to an English learner.
{LEVEL_STYLE[level]}
Give exactly ONE short explanation per item, in the same order.

Reply with ONE JSON object only: {{"explanations": ["...", "..."]}}

Corrections:
{json.dumps(issues, ensure_ascii=False)}"""
    explanations = llm_json(prompt, stats, SYSTEM).get("explanations", [])
    if not isinstance(explanations, list):
        explanations = []
    explanations = [str(e) for e in explanations]
    explanations += [""] * (len(issues) - len(explanations))  # pad if the model returned too few
    return explanations[: len(issues)]


# ---------------------------------------------------------------- step 3 + gate 2
def check_rewrite(original_text:str, rewritten:str, issues:list) -> tuple[bool, str]:
    """Gate 2 (pure code): every correction is present AND the length is still similar."""
    lowered = rewritten.lower()
    missing = [i["correction"] for i in issues if i["correction"].lower() not in lowered]
    if missing:
        return False, f"These corrections are missing: {missing}"
    ratio = len(rewritten) / max(len(original_text), 1)
    if not 0.8 <= ratio <= 1.25:
        return False, f"Length changed too much (ratio {ratio:.2f}). Change ONLY the listed errors."
    return True, ""


def apply_fixes(text: str, issues: list) -> str:
    """Deterministic fallback if the model keeps failing the gate."""
    for i in issues:
        text = re.sub(re.escape(i["original"]), lambda m, c=i["correction"]: c, text, 
                      count=1, flags=re.IGNORECASE)
    return text


def rewrite_text(text:str, issues:list, stats:Stats) -> tuple[str, int]:
    base_prompt = f"""Rewrite the learner's text. Apply ONLY these corrections and change nothing else.

Corrections:
{json.dumps([{"original": i["original"], "correction": i["correction"]} for i in issues], ensure_ascii=False)}

Reply with the corrected text only, no comments.

Text:
{text}"""
    prompt, rejections = base_prompt, 0
    for _ in range(2):  # first try + one retry
        rewritten = llm(prompt, stats, SYSTEM)
        ok, reason = check_rewrite(text, rewritten, issues)
        if ok:
            return rewritten, rejections
        rejections += 1
        prompt = base_prompt + f"\n\nYour previous attempt was rejected. {reason}"
    return apply_fixes(text, issues), rejections  # fallback: no more paid calls


# ---------------------------------------------------------------- step 4
def make_exercises(issues: list, level: str, stats: Stats) -> list[str]:
    prompt = f"""Write 2 short fill-in-the-blank exercises (level {level}) that practise the mistakes below.
Each exercise is ONE sentence with ___ for the gap. Put the answer in brackets at the end.

Reply with ONE JSON object only: {{"exercises": ["...", "..."]}}

Mistakes:
{json.dumps([{"original": i["original"], "correction": i["correction"]} for i in issues], ensure_ascii=False)}"""
    exercises = llm_json(prompt, stats, SYSTEM).get("exercises", [])
    return [str(e) for e in exercises] if isinstance(exercises, list) else []


# ---------------------------------------------------------------- the chain
def feedback_chain(text:str, level:str) -> tuple[dict, Stats]:
    stats = Stats()
    meta = {"dropped_issues": 0, "rewrite_rejections": 0}

    # Step 1 + gate 1
    raw = detect_issues(text, level, stats)
    issues, meta["dropped_issues"] = gate_issues(text, raw)

    # Early exit: nothing real to fix, so skip the remaining calls
    if not issues:
        return normalize_result({"issues": [], "corrected_text": text,
                                 "exercises": [], "meta": meta}), stats

    # Step 2
    explanations = explain_issues(issues, level, stats)
    for issue, explanation in zip(issues, explanations):
        issue["explanation"] = explanation

    # Step 3 + gate 2
    corrected_text, meta["rewrite_rejections"] = rewrite_text(text, issues, stats)

    # Step 4
    exercises = make_exercises(issues, level, stats)

    return normalize_result({"issues": issues, "corrected_text": corrected_text,
                             "exercises": exercises, "meta": meta}), stats


if __name__ == "__main__":
    for item_id in ("A2-02", "A2-07"):  # one text with errors, one clean text
        item = get_item(item_id)
        result, stats = feedback_chain(item["text"], item["level"])
        print_run(item, result, stats)
      