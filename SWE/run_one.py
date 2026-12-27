import json
from cases import load_case
from model import MODEL_NAMES
from agent import run_agent

case = load_case("astropy__astropy-14182")

print("base_commit :", case["base_commit"])
print(f"\nproblem statement:\n{case['problem_statement']}")
print("model:", MODEL_NAMES[0])

patch = run_agent(
    repo_path="workspaces/astropy-14182",
    problem_statement=case["problem_statement"],
    model_name=MODEL_NAMES[0],
)

print("---- PATCH ----")
print(patch or "(empty patch)")


with open("predictions.jsonl", "w") as f:
    f.write(json.dumps({
        "instance_id": "astropy__astropy-14182",
        "model_name_or_path": MODEL_NAMES[0],
        "model_patch": patch,
    }) + "\n")
print("saved, patch length:", len(patch))