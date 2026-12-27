from dataclasses import asdict
import pandas as pd
from workflows.common import Stats, get_item, normalize_result, print_run
from workflows.baseline import feedback_baseline
from workflows.prompt_chaining import feedback_chain
from workflows.routing import feedback_chain

METHODS = {
    "baseline": feedback_baseline,
    "chain": feedback_chain,
    "routing": feedback_chain,
}
#text without errors, to check for over-correction. 
# If the model changes it, it's a false positive.
CLEAN_IDS = {"A2-07"} 

# estimate model price per token, in USD. These are rough estimates, not exact.
PRICE_IN = 3 / 1e6
PRICE_OUT = 15 / 1e6


def run_eval(item_ids):
    rows = []
    for item_id in item_ids:
        item = get_item(item_id)
        is_clean = item_id in CLEAN_IDS

        for name, fn in METHODS.items():
            result, stats = fn(item["text"], item["level"])

            corrected = result["corrected_text"].strip() #the corrected text returned by the model
            failed = corrected == "" #the model didn't produce any output, or its output was faulty.
            changed = (not failed) and corrected != item["text"].strip() #the model has produced valid output, but that output differs from the original text; therefore, the model has altered the text.

            rows.append({
                "item": item_id,
                "method": name,
                "failed": failed,
                "n_issues": len(result["issues"]),
                "n_exercises": len(result["exercises"]),
                "changed": changed,
                "over_correction": is_clean and changed,
                "missed": (not is_clean) and (not changed) and (not failed),
                "calls": stats.calls,
                "input_tokens": stats.input_tokens,
                "output_tokens": stats.output_tokens,
                "total_tokens": stats.total_tokens,
                "seconds": stats.seconds,
                "cost": stats.input_tokens * PRICE_IN + stats.output_tokens * PRICE_OUT,
            })
    return pd.DataFrame(rows)


if __name__ == "__main__":
    df = run_eval(["A2-02", "A2-07"])
    print(df.to_string())

    summary = df.groupby("method").agg(
        failed=("failed", "sum"),
        over_correction=("over_correction", "sum"),
        missed=("missed", "sum"),
        avg_issues=("n_issues", "mean"),
        avg_calls=("calls", "mean"),
        avg_tokens=("total_tokens", "mean"),
        avg_cost=("cost", "mean"),
        avg_seconds=("seconds", "mean"),
    )
    print(summary)