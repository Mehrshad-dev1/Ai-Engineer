"""
    --- agent.py --- 
this is our harneess for the agent, it will take the problem statement 
and the starting commit, 
"""
from model import CLIENT, MODEL_NAMES
from prompts import PROMPT_V1
from tools import TOOLS, run_tool
from pathlib import Path
import subprocess
import json


MAX_STEPS = 40


def reset_repo(repo:Path) -> None:
    """Discard all local changes so every run starts from the clean base_commit."""
    subprocess.run(["git", "reset", "--hard", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "clean", "-fdq"], cwd=repo, check=True)


def run_agent(repo_path:str, problem_statement:str, model_name:str) -> str :
    repo = Path(repo_path).resolve()
    reset_repo(repo)
    
    messages = [
        {'role':"system", 'content':PROMPT_V1} ,
        {'role':"user", 'content':f"Problem statement:\n {problem_statement}"}
    ]
    
    for step in range(MAX_STEPS):
        response = CLIENT.chat.completions.create(
            model=model_name, 
            messages=messages,
            tools=TOOLS,
            tool_choice="auto",
            max_tokens=4096,
            )
        msg = response.choices[0].message
        
        assistant_msg = {"role": "assistant", "content": msg.content or ""}
        if msg.tool_calls:
            assistant_msg["tool_calls"] = [
                {
                    "id": c.id,
                    "type": "function",
                    "function": {
                        "name": c.function.name,
                        "arguments": c.function.arguments or "{}",
                    },
                }
                for c in msg.tool_calls
            ]
        messages.append(assistant_msg)

        if not msg.tool_calls:
            messages.append({
                'role':"user", 
                'content': "continue using the tools, or call `finish` when the fix is complete."
                })
            continue
        
        finished = False
        for call in msg.tool_calls:
            name = call.function.name
            try:
                args = json.loads(call.function.arguments or "{}")
            except json.JSONDecodeError as e:
                result = f"error: invalid JSON arguments: {e}"
            else:
                if name == "finish":
                    finished = True
                    result = "finished"
                else:
                    result = run_tool(repo, name, args)

            messages.append({
                "role": "tool",
                "tool_call_id": call.id,
                "content": result,
            })

        if finished:
            break

    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    return subprocess.run(["git", "diff", "--cached"], cwd=repo, capture_output=True, text=True).stdout
    
        
        