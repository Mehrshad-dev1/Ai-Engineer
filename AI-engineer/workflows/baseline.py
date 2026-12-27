"""Baseline: ONE model call does everything.

every other pattern has to beat this on quality, or be cheap enough to justify itself.
will compare the quality,cost other workflows with base.
"""
from workflows.common import (LEVEL_STYLE, Stats, get_item, llm_json, normalize_result, print_run)

SYSTEM = "You are a careful English teacher for Persiain-speaking learners."


def feedback_baseline(text:str, level:str) -> tuple[dict, Stats]:
    stats = Stats()
    prompt = f"""Give feedback on this learner's text (level {level}).

1. Find the real errors: grammar, spelling, prepositions, wrong word choice. Never style preferences.
   "original" must be copied EXACTLY from the text, as short as possible.
2. Explain each error briefly. {LEVEL_STYLE[level]}
3. Rewrite the text with ONLY those errors fixed.
4. Write 2 short fill-in-the-blank exercises (one sentence each, ___ for the gap, answer in brackets).
If the text has no errors: issues = [], corrected_text = the text unchanged, exercises = [].

Reply with ONE JSON object only:
{{"issues": [{{"original": "...", "correction": "...", "type": "grammar|spelling|preposition|word_choice", "explanation": "..."}}],
  "corrected_text": "...",
  "exercises": ["...", "..."]}}

Text:
{text}
"""
    data = llm_json(prompt, stats, SYSTEM)
    return normalize_result(data), stats


if __name__ == "__main__":
    for item_id in ("A2-02", "A2-07"):  # one text with errors, one clean text
        item = get_item(item_id)
        result, stats = feedback_baseline(item["text"], item["level"])
        print_run(item, result, stats)
   