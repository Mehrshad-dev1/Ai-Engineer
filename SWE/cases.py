"""
--cases.py--

This file provides the problem text and the starting commit, 
but it does not pass the reference patch and the official tests to the agent component.
"""
import json
import argparse
from datasets import load_dataset

DATASET = "princeton-nlp/SWE-bench_Lite"
AGENT_FIELDS = ("instance_id", "repo", "base_commit", "problem_statement")

def load_case(instance_id: str) -> dict[str, str]:
    """
    Load a single case from the SWE-bench_Lite dataset.

    Args:
        instance_id (str): The instance ID of the case to load.

    Returns:
        dict[str, str]: A dictionary containing the case information.
    """
    dataset = load_dataset(DATASET, split="test")
    for row in dataset:
        if row["instance_id"] == instance_id:
            return {field: row[field] for field in AGENT_FIELDS}
    raise ValueError(f"Instance ID '{instance_id}' not found in the dataset.")

if __name__ == "__main__" :
    parser = argparse.ArgumentParser()
    parser.add_argument("instance_id", type=str, help="The instance ID of the case to load.")
    args = parser.parse_args()
    print(json.dumps(load_case(args.instance_id), indent=2, ensure_ascii=False))