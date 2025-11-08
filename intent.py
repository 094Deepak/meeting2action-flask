# intent.py — classify simple user intents
import re

def classify_intent(text: str) -> str:
    t = text.strip().lower()
    if t.startswith("add:") or t.startswith("create:"):
        return "add_task_line"
    if "export" in t and "ics" in t:
        return "export_ics"
    if t.startswith("list") or "show tasks" in t:
        return "list_tasks"
    if t.startswith("clear tasks"):
        return "clear_tasks"
    if t.startswith("status"):
        return "set_status"
    if "transcript" in t or "meeting" in t:
        return "extract_from_transcript"
    return "chat"

def parse_status_command(text: str):
    # e.g., "status: 2 = Completed"  (2nd row to Completed)
    m = re.search(r"status\s*:\s*(\d+)\s*=\s*(pending|in progress|completed)", text, re.I)
    if not m: return None
    idx = int(m.group(1)) - 1
    status = m.group(2).title()
    return idx, status
