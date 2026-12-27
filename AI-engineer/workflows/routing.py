
from dataclasses import dataclass , asdict
import json
import re
from configs import CLIENT, MODEL, MODEL_2
from workflows.common import (LEVEL_STYLE, Stats, get_item, llm, llm_json,
                              normalize_result, print_run)
import inngest , asyncio
import fastapi
from fastapi import FastAPI
import inngest.fast_api


SYSTEM = "You are a careful English teacher for Persian-speaking learners."

#---------------------------------------------------------------- step 1

VALID_LEVELS = {"A1", "A2", "B1", "B2", "C1", "C2"}
DEFAULT_LEVEL = "B1"  

def detect_level(text:str, stats:Stats, model=MODEL) -> str:
   prompt = f"""Detect the CEFR level of the learner's text below.
Choose exactly one of: A1, A2, B1, B2, C1, C2.

RULES:
- Judge the complexity of the vocabulary and sentence structures the learner TRIES to use. Ignore spelling and grammar mistakes.
- For very short text, judge by complexity, not length.
- Idioms, slang, and formal register suggest B2 or higher.
- Common words with several meanings (e.g. "get", "run") do NOT raise the level.
- If unsure between two levels, choose the lower one.

Reply with ONE JSON object only: {{"level": "..."}}

<text>
{text}
</text>"""

   data = llm_json(prompt, stats, SYSTEM, model)
   level = data.get("level", "") if isinstance(data, dict) else ""
   level = level.strip().upper() if isinstance(level, str) else ""
   return level if level in VALID_LEVELS else DEFAULT_LEVEL
   
    
# -------------------------------------------- step2
@dataclass(frozen=True)
class Rule:
   type: str
   name: str
   pattern: re.Pattern

def _r(type_:str, name:str, pattern:str, flags:int = re.I) -> Rule:
   return Rule(type_, name, re.compile(pattern, flags))

PRIORITY = ["grammar", "vocabulary", "spelling", "pronunciation", "punctuation"]

RULES = [
    # ---------- grammar ----------
   _r("grammar", "3rd_person_s",
       r"\b(he|she|it)\s+(go|have|do|want|like|need|play|work|live|make|take|come)\b"),
   _r("grammar", "aux_wrong_form",
       r"\b(he|she|it)\s+don't\b|\b(I|you|we|they)\s+doesn't\b"),
   _r("grammar", "be_plus_base_verb",
       r"\b(am|is|are)\s+(agree|disagree|go|come|play|eat|study)\b"),
   _r("grammar", "did_plus_past",
       r"\bdidn't\s+(went|had|saw|ate|took|made|came)\b|\bdoesn't\s+(goes|has|likes|wants)\b"),
   _r("grammar", "double_comparative",
      r"\bmore\s+(better|easier|bigger|faster|cheaper)\b"),
   _r("grammar", "past_time_base_verb",
       r"\b(yesterday|last\s+(?:night|week|month|year))\b[^.!?]*\b(go|eat|see|buy|come|take)\b"),
   _r("grammar", "have_age",
       r"\bI\s+have\s+\d+\s+years?\b"),

    # ---------- vocabulary (collocation / preposition) ----------
   _r("vocabulary", "make_do_confusion",
       r"\bmake\s+(a\s+)?(photo|homework|exercise)\b|\bdo\s+(a\s+)?(mistake|photo)\b"),
   _r("vocabulary", "say_explain_me",
       r"\b(say|explain)\s+me\b"),
   _r("vocabulary", "discuss_about",
       r"\bdiscuss\s+about\b"),
   _r("vocabulary", "wrong_preposition",
       r"\bmarry\s+with\b|\bdepend\s+of\b"),
   _r("vocabulary", "very_much_countable",
       r"\bvery\s+much\s+(people|friends|books|students)\b"),
   _r("vocabulary", "open_close_light",
       r"\b(open|close)\s+the\s+(light|lamp)\b"),

    # ---------- spelling ----------
   _r("spelling", "common_typo",
       r"\b(wich|becuase|freind|recieve|definately|teh|wierd|seperate)\b"),

    # ---------- pronunciation ----------
   _r("pronunciation", "initial_e_cluster",
       r"\b(estudent|eschool|espeak|estation|estart|esport|estress|eskill)s?\b"),

    # ---------- punctuation / capitalization ----------
   _r("punctuation", "lowercase_i",
       r"(?<![\w'’.])i(?![\w'’.])", flags=0),
   _r("punctuation", "no_space_after_comma",
       r",(?=[A-Za-z])", flags=0),
   _r("punctuation", "space_before_punct",
       r"\s+[,.!?]", flags=0),
   _r("punctuation", "double_space",
       r"[^\S\n]{2,}", flags=0),
]


def route_rule_based(text:str, level:str|None = None) -> dict:
    ''' Step 2: Identify the type of problem using rules. LLM cost is zero. '''
    hits = []
    for rule in RULES:
        for match in rule.pattern.finditer(text):
            hits.append({"type": rule.type, "rule": rule.name, "match": match.group(0)}) #match.span()

    s = text.strip()
    if s and s[0].islower():
        hits.append({"type": "punctuation", "rule": "no_initial_capital", "match": s[:10]})
    if s and s[-1] not in ".!?\"')":
        hits.append({"type": "punctuation", "rule": "no_final_punct", "match": s[-10:]})

    found = {h["type"] for h in hits}
    routes = [t for t in PRIORITY if t in found] or ["general"]  # fallback

    return {"level": level, "routes": routes, "hits": hits, "error_count": len(hits), 
            "confidence": "high" if hits else "low", "source": 'rule'}
 

# ----------------------------------------------------------------------- step3
ALLOWED = {"grammar", "vocabulary", "spelling", "punctuation", "general"}

def route_llm_based(text:str, level:str|None = None, stats:Stats|None = None, model=MODEL) -> dict:
    """Step 3: classify problem types with an LLM (higher cost than step 2)."""
    prompt = f"""You are a careful English teacher for Persian-speaking learners.
            Learner level: {level or "unknown"}.

Task: classify the problems in the learner's text. Do NOT correct the text.

Rules:
- Count only real mistakes (grammar, spelling, punctuation, wrong word choice).
  Ignore pure style preferences.
- "routes": every error type found, chosen only from:
  grammar, vocabulary, spelling, punctuation, general. Use [] if there are no errors.
- "error_count": integer, number of distinct mistakes.
- "confidence": "high" if the errors are clear and unambiguous (e.g. "I like apple.");
  "low" if the input is ambiguous, e.g. it may just be informal style
  ("Me and him gonna go") or has multiple interpretations.

Reply with ONE JSON object only, no extra text. Example:
{{"routes": ["grammar", "spelling"], "error_count": 2, "confidence": "high"}}

Text :
{text}
"""
    data = llm_json(prompt, stats, model)

    raw_routes = data.get("routes", [])
    routes = [r for r in raw_routes if r in ALLOWED] if isinstance(raw_routes, list) else []

    try:
        error_count = int(data.get("error_count", 0))
    except (TypeError, ValueError):
        error_count = 0

    confidence = data.get("confidence")
    if confidence not in ("high", "low"):
        confidence = "low"       

    return {
      "level": level,
      "routes": routes or ["general"],  
      "error_count": error_count,
      "confidence": confidence,
      "source": "llm"}

# ----------------------------------------------------------------------- step4
def path_a(text:str, level:str, route_result:dict, stats:Stats|None = None, model=MODEL) -> dict: 
    ''' stich to it when confidence=high '''
    prompt = f""" You are a careful English teacher for Persian-speaking learners.
Learner level:{level}.

Task: correct the learner's text and explain each correction in simple English.

Rules:
- Correct only real mistakes (grammar, spelling, punctuation, wrong word choice). Ignore style preferences.
- If the text is already correct, return an empty "issues" list.
- Keep explanations short and suitable for the learner's level.

Reply with ONE JSON object only, no extra text. Example:
{{"corrected_text": "...", "exercise": "...", 
"issues": [{{"original": "...", "correction": "...", "type": "grammar|spelling|punctuation|vocabulary", 
"explanation": "..."}}]}}

Text :
{text}
"""
    data = llm_json(prompt, stats, SYSTEM, model) 
    data = data if isinstance(data, dict) else {}
    
    issues = [i for i in data.get("issues", []) if isinstance(i, dict)]
    for i in issues:
        i.setdefault("explanation", "")
    
    
    return{
    "level": level,
    "original": text,
    "correction": data.get("correction", ""),
    "type": route_result["routes"] ,  
    "explanations": data.get("explanations", []),
    "corrected_text": data.get("corrected_text") or text,
    "rule_error_count": route_result["error_count"],
    "confidence": route_result["confidence"],
    "source": route_result["source"],
    "issues": issues,
    }
    

def path_b(text:str, level:str, route_result:dict, stats:Stats|None = None, model=MODEL) -> dict: 
    ''' stich to it when has mix-errors'''
    prompt = f"""You are a careful English teacher for Persian-speaking learners.
Learner level: {level}

Task: correct the learner's text and explain each correction in simple English.

Rules:
- Correct only real mistakes (grammar, spelling, punctuation, wrong word choice). Ignore style preferences.
- If the text is already correct, return an empty "issues" list and an empty "exercise".
- Keep explanations short and suitable for the learner's level.
- "exercise": ONE short practice sentence or question about the most important mistake.
- The text contains several kinds of mistakes. List every real mistake as a separate issue,
  ordered from most to least important, and keep each explanation to one sentence.

Reply with ONE JSON object only, no extra text. Example:
{{"corrected_text": "...", "exercise": "...", "issues": [{{"original": "...", "correction": "...", "type": "grammar|spelling|punctuation|vocabulary", "explanation": "..."}}]}}

Text:
{text}
"""
    data = llm_json(prompt, stats, SYSTEM, model) 
    data = data if isinstance(data, dict) else {}
    
    issues = [i for i in data.get("issues", []) if isinstance(i, dict)]
    for i in issues:
        i.setdefault("explanation", "")
    
    
    return{
    "level": level,
    "original": text,
    "correction": data.get("correction", ""),
    "type": route_result["routes"] ,  
    "explanations": data.get("explanations", []),
    "corrected_text": data.get("corrected_text") or text,
    "rule_error_count": route_result["error_count"],
    "confidence": route_result["confidence"],
    "source": route_result["source"],
    "issues": issues,
    }



def path_c(text:str, level:str, route_result:dict, stats:Stats|None = None, model=MODEL) -> dict: 
    """Switch to it when confidence=low && mixed errors. 
    path_b (correct) + verify (a second LLM call checks the first result)."""

    # 1) same as path_b
    result = path_b(text, level, route_result, stats, model=MODEL_2)

    # 2) verify
    prompt = f"""You are a strict reviewer of an English teacher's work for Persian-speaking learners.
Learner level: {level}

Below are the original text, the proposed corrected text, and the list of issues.

Check:
- The corrected text is correct English and keeps the original meaning.
- Every issue is a real mistake (not a style preference) and its correction is right.
- No real mistake in the original was missed.

If everything is fine, reply: {{"ok": true, "problems": []}}
If not, reply with a fixed version:
{{"ok": false, "problems": ["..."], "corrected_text": "...", "issues": [{{"original": "...", "correction": "...", "type": "grammar|spelling|punctuation|vocabulary", "explanation": "..."}}]}}

Reply with ONE JSON object only, no extra text.

Original text:
{text}

Proposed corrected text:
{result["corrected_text"]}

Issues:
{json.dumps(result["issues"], ensure_ascii=False)}
"""

    data = llm_json(prompt, stats, SYSTEM, model) 
    data = data if isinstance(data, dict) else {}
    
    issues = [i for i in data.get("issues", []) if isinstance(i, dict)]
    for i in issues:
        i.setdefault("explanation", "")

    ok = data.get("ok") is True
    problems = data.get("problems", [])
    
    if not ok and data.get("corrected_text"):
        issues = [i for i in data.get("issues", []) if isinstance(i, dict)]
        for i in issues:
            i.setdefault("explanation", "")
        result["corrected_text"] = data["corrected_text"]
        result["issues"] = issues
        result["error_count"] = len(issues)

    result["verified"] = ok
    result["verify_problems"] = problems if isinstance(problems, list) else []
    return result


# ------------------------------------------------------------------------ step 5
inngest_client = inngest.Inngest(app_id='english-tutor')

def detect_level_step(text:str) -> dict:
    stats = Stats()
    level = detect_level(text, stats)
    return {"level": level, "stats": asdict(stats)}


def route_step(text:str, level:str, stats:Stats|None = None ) -> dict :
    """choose between rule-based and llm-based routing. If rule-based finds nothing, use llm-based."""
    stats = Stats()
    r = route_rule_based(text, level) # step2
    if r["error_count"] == 0:
        r = route_llm_based(text, level, stats) # step3
    return {"route": r, "stats": asdict(stats)}


PATHS = {"A":path_a, "B":path_b, "C":path_c}
def pick_path(r:dict) -> str:
    """Pick the right path based on the routing result."""
    routes = r.get("routes") or []
    conf = r.get("confidence")
    if len(routes)<=1  or conf=="high" :
        return "A"
    if conf == "low":
        return "C"          # mixed + low
    return "B"              # mixed + not low


def correct_step(r:dict, text:str, level:str, stats:Stats|None = None) -> dict:
    """Choose the right path and correct the text."""
    stats = Stats()
    key = pick_path(r)
    print(f"PATH -->{key} <-- ")
    out = normalize_result(PATHS[key](text, level, r, stats))
    #For evaluation: You can later assess the results broken down by path.
    out["meta"] = {**out["meta"], "path": key,
                   "routes": r["routes"], "confidence": r["confidence"]}
    return {"result": out, "stats": asdict(stats)}
       

# ----------------------------------------------------------------------- final
def merge_stats(*ds):
    out = {}
    for d in ds:
        for k, v in d.items():
            out[k] = out.get(k, 0) + v #assume all fields are numeric  
    return out


@inngest_client.create_function(fn_id='correct-text' , trigger=inngest.TriggerEvent(event='text/submitted'))


async def feedback_routing(ctx: inngest.Context) -> dict:
    """The main routing process: detect level, route, and correct."""
    text = ctx.event.data["text"]
    d = await ctx.step.run("detect-level", detect_level_step, text)
    r = await ctx.step.run("route-step", route_step, text, d["level"])
    c = await ctx.step.run("correct-step", correct_step, r["route"], text, d["level"])
    return {"result": c["result"],
            "stats": merge_stats(d["stats"], r["stats"], c["stats"])}
   
                
app = FastAPI()
inngest.fast_api.serve(app, inngest_client, [feedback_routing])

