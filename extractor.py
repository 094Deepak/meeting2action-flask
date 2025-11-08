# extractor.py — task NLP + calendar export
import re, io
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
import dateparser
from ics import Calendar, Event

OWNER_PATTERNS = [
    r"(?P<owner>[A-Z][a-z]+)\s+(?:to|will|'ll)\s+(?P<task>.+?)(?:\s+(?:by|on|before)\s+(?P<date>.+?))?[\.]*$",
    r"(?:Action:?)\s*(?P<owner>[A-Z][a-z]+)\s*[-:]\s*(?P<task>.+?)(?:\s+(?:by|on|before)\s+(?P<date>.+?))?[\.]*$",
    r"(?P<owner>Team)\s+(?:to|will|'ll)\s+(?P<task>.+?)(?:\s+(?:by|on|before)\s+(?P<date>.+?))?[\.]*$",
]

def parse_eta(s: Optional[str]) -> Optional[str]:
    if not s: return None
    dt = dateparser.parse(s, settings={"PREFER_DATES_FROM":"future"})
    return dt.date().isoformat() if dt else None

def line_to_task(line: str) -> Optional[Dict[str,Any]]:
    line = line.strip()
    if not line: return None
    for pat in OWNER_PATTERNS:
        m = re.search(pat, line, flags=re.IGNORECASE)
        if m:
            owner = m.group("owner")
            task = (m.group("task") or "").strip().rstrip(".")
            date_str = m.group("date") if "date" in m.groupdict() else None
            eta = parse_eta(date_str) if date_str else None
            return {"responsible": owner or None, "task": task, "eta": eta, "status": "Pending"}
    # bullets
    m2 = re.search(r"^(?:-|\*)\s*(.+)$", line)
    if m2:
        return {"responsible": None, "task": m2.group(1).strip(), "eta": None, "status": "Pending"}
    # I/We will …
    if re.search(r"\b(I|We|Let’s|Lets)\b", line, re.IGNORECASE) and re.search(r"\b(will|to)\b", line, re.IGNORECASE):
        task = re.sub(r"^(I|We|Let’s|Lets)\s+(will|to)\s+", "", line, flags=re.IGNORECASE).strip()
        mdate = re.search(r"(?:by|on|before)\s+(.+)$", line, re.IGNORECASE)
        eta = parse_eta(mdate.group(1)) if mdate else None
        return {"responsible": None, "task": task, "eta": eta, "status": "Pending"}
    return None

def extract_tasks_from_text(text: str) -> List[Dict[str,Any]]:
    parts = re.split(r"[\r\n]+|\.\s+", text)
    tasks, seen = [], set()
    for ln in parts:
        t = line_to_task(ln)
        if t:
            key = (t["responsible"], t["task"], t["eta"])
            if key not in seen:
                seen.add(key); tasks.append(t)
    return tasks

def to_ics(tasks: List[Dict[str,Any]]) -> str:
    cal = Calendar()
    for t in tasks:
        if not t.get("eta"): continue
        try:
            dt = datetime.fromisoformat(t["eta"])
        except Exception:
            d = dateparser.parse(str(t["eta"]))
            if not d: continue
            dt = d
        ev = Event()
        ev.name = f"{t['task']} — {t['responsible'] or 'Unassigned'}"
        ev.begin = dt.replace(hour=9, minute=0)
        ev.duration = timedelta(hours=1)
        ev.description = f"Status: {t.get('status','Pending')}"
        cal.events.add(ev)
    s = io.StringIO(); s.writelines(cal); return s.getvalue()
