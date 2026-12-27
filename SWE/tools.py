"""
    --- tools.py ---
    Tool definitions and tool execution for the agent.
"""
import subprocess
from pathlib import Path

CMD_TIMEOUT = 300


TOOLS = [
    {'type': "function" ,
        'function':{
            'name': "list_files" ,
            'description': "List files and directories at a relative path inside the repo. Use '.' for the repository root.",
            'parameters': {
                'type': "object" ,
                'properties': {
                    'path':{'type': "string" , 'description': "relative path, '.' for root"} } ,
            'required': ["path"]
            }
        }
    } ,
    
    {'type': "function" ,
        'function':{
            'name': "read_file" ,
            'description': "Read the text file with the line number" ,
            'parameters':{
                'type': "object" ,
                'properties':{
                    'path': {'type':"string"} ,
                    'start': {'type':"integer"} ,
                    'end': {'type':"integer"} } ,
                'required': ["path"]
            }
        }
    } ,
    
    {"type": "function", 
    "function": {
        "name": "search",
        "description": "Search a regex pattern in the repo (like grep -rn).",
        "parameters": {
            "type": "object", 
            "properties": {
                "pattern": {"type": "string"}},
            "required": ["pattern"]}}},
       
    {"type": "function", 
     "function": {
        "name": "replace_in_file",
        "description": "Replace an exact text snippet in a file. old must appear exactly once.",
        "parameters": {
            "type": "object", 
            "properties": {
                "path": {"type": "string"},
                "old": {"type": "string"},
                "new": {"type": "string"}},
            "required": ["path", "old", "new"]}}},
    
    {"type": "function", 
     "function": {
        "name": "run_command",
        "description": "Run a shell command inside the repo root (e.g. a quick python snippet).",
        "parameters": {
            "type": "object", 
            "properties": {
                "command": {"type": "string"}},
            "required": ["command"]}}},
    
    {"type": "function", 
     "function": {
        "name": "finish",
        "description": "Call when the fix is complete.",
        "parameters": {
            "type": "object", 
            "properties": {
                "summary": {"type": "string"}},
            "required": ["summary"]}}},
 
]


def _safe_path(repo: Path, rel: str) -> Path:
    """
    This function takes a relative path (repo / rel) converts into an actual path(resolve())
    and ensures that it lies within the repository:
    """
    p = (repo / rel).resolve()
    if repo.resolve() not in p.parents and p != repo.resolve():
        raise ValueError(f"path outside repo: {rel}")
    return p


def run_tool(repo: Path, name: str, args: dict) -> str:
    try:
        if name == "list_files":
            base = _safe_path(repo, args["path"])
            items = sorted(p.name + ("/" if p.is_dir() else "") for p in base.iterdir())
            return "\n".join(items[:300])

        if name == "read_file":
            lines = _safe_path(repo, args["path"]).read_text(errors="replace").splitlines()
            start = max(args.get("start", 1), 1)
            end = min(args.get("end", len(lines)), len(lines))
            return "\n".join(f"{i}: {lines[i-1]}" for i in range(start, end + 1))[:20000]

        if name == "search":
            try:
                r = subprocess.run(["grep", "-rn", "--include=*.py", args["pattern"], "."],
                               cwd=repo, capture_output=True, text=True, timeout=CMD_TIMEOUT)
                return r.stdout[:10000] or "no matches"
            except Exception as e:
                return f"error: {type(e).__name__}: {e}"
            

        if name == "replace_in_file":
            p = _safe_path(repo, args["path"])
            text = p.read_text()
            count = text.count(args["old"])
            if count != 1:
                return f"error: 'old' found {count} times, must be exactly 1"
            p.write_text(text.replace(args["old"], args["new"]))
            return "ok"

        if name == "run_command":
            r = subprocess.run(args["command"], shell=True, cwd=repo,
                               capture_output=True, text=True, timeout=CMD_TIMEOUT)
            return (r.stdout + r.stderr)[-5000:] or f"exit code {r.returncode}"

        return f"unknown tool: {name}"
    except Exception as e:
        return f"error: {type(e).__name__}: {e}"