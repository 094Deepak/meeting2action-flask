import os, io, json
from flask import Flask, render_template, request, jsonify, send_file
from dotenv import load_dotenv
from extractor import extract_tasks_from_text, to_ics
from intent import classify_intent, parse_status_command
import pandas as pd

# optional LLM (fallback to rule-based if no key)
load_dotenv()
OPENAI_KEY = os.getenv("OPENAI_API_KEY", "").strip()
try:
    from openai import OpenAI
    oai = OpenAI(api_key=OPENAI_KEY) if OPENAI_KEY else None
except Exception:
    oai = None

app = Flask(__name__)

# --- in-memory "DB" (per server) ---
STATE = {
    "tasks": [],      # list of dicts
    "history": []     # chat messages
}

def add_tasks(new_tasks):
    # merge by (responsible, task, eta)
    seen = {(t["responsible"], t["task"], t["eta"]) for t in STATE["tasks"]}
    for t in new_tasks:
        key = (t.get("responsible"), t.get("task"), t.get("eta"))
        if key not in seen:
            STATE["tasks"].append(t); seen.add(key)

def llm_reply(prompt, sys_prompt=None):
    if not oai:
        # simple, friendly rule-based reply
        return "Got it! I updated the task list. Ask me to list tasks or export .ics anytime."
    sp = sys_prompt or "You are a helpful assistant for meetings. Be concise and friendly."
    resp = oai.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role":"system","content":sp},{"role":"user","content":prompt}],
        temperature=0.2,
        max_tokens=300
    )
    return resp.choices[0].message.content.strip()

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/api/chat", methods=["POST"])
def chat():
    data = request.get_json(force=True)
    text = (data.get("message") or "").strip()
    if not text:
        return jsonify({"reply":"Please type something 🙂"})

    intent = classify_intent(text)

    if intent == "add_task_line":
        # user typed: "add: Ajay to do X by Friday"
        line = text.split(":",1)[1] if ":" in text else text
        tasks = extract_tasks_from_text(line)
        if tasks: add_tasks(tasks)
        reply = llm_reply(f"User added: {line}. Confirm briefly and suggest next helpful step.")
        return jsonify({"reply": reply})

    if intent == "extract_from_transcript":
        # find tasks in a pasted transcript
        tasks = extract_tasks_from_text(text)
        if tasks: add_tasks(tasks)
        count = len(tasks)
        reply = f"I extracted {count} task(s) from that text and updated your list."
        if oai:
            reply = llm_reply(f"Transcript given:\n{text}\nYou extracted {count} tasks. Confirm & summarize in 1-2 lines.")
        return jsonify({"reply": reply})

    if intent == "list_tasks":
        if not STATE["tasks"]:
            return jsonify({"reply":"You have no tasks yet. Try: add: Riya to send invoice by Monday"})
        # nice summary
        lines=[]
        for i,t in enumerate(STATE["tasks"], start=1):
            lines.append(f"{i}. {t.get('responsible') or 'Unassigned'} — {t['task']} — {t.get('eta') or 'no ETA'} — {t['status']}")
        return jsonify({"reply":"Here’s your task list:\n" + "\n".join(lines)})

    if intent == "set_status":
        parsed = parse_status_command(text)
        if not parsed:
            return jsonify({"reply":"Use: status: <row_number> = <Pending|In Progress|Completed>"})
        idx, status = parsed
        if 0 <= idx < len(STATE["tasks"]):
            STATE["tasks"][idx]["status"] = status
            return jsonify({"reply": f"Updated task {idx+1} to {status}."})
        else:
            return jsonify({"reply":"That task number doesn’t exist. Try 'list tasks' first."})

    if intent == "export_ics":
        if not STATE["tasks"]:
            return jsonify({"reply":"No tasks yet to export. Add some first."})
        return jsonify({"reply":"Click the 📅 ICS button in the Task List to download."})

    if intent == "clear_tasks":
        STATE["tasks"].clear()
        return jsonify({"reply":"All tasks cleared."})

    # default: general chat
    reply = llm_reply(text, "You are a helpful productivity assistant. Be brief. If user mentions a task inline, acknowledge and ask if you should add it.")
    return jsonify({"reply": reply})

@app.route("/api/tasks")
def tasks():
    return jsonify({"tasks": STATE["tasks"]})

@app.route("/api/clear", methods=["POST"])
def clear():
    STATE["tasks"].clear()
    return jsonify({"ok": True})

@app.route("/api/export_csv")
def export_csv():
    if not STATE["tasks"]:  # empty CSV
        df = pd.DataFrame(columns=["responsible","task","eta","status"])
    else:
        df = pd.DataFrame(STATE["tasks"])
    buf = io.StringIO(); df.to_csv(buf, index=False)
    buf.seek(0)
    return send_file(io.BytesIO(buf.getvalue().encode("utf-8")),
                     mimetype="text/csv",
                     as_attachment=True,
                     download_name="tasks.csv")

@app.route("/api/export_ics")
def export_ics():
    ics = to_ics(STATE["tasks"])
    return send_file(io.BytesIO(ics.encode("utf-8")),
                     mimetype="text/calendar",
                     as_attachment=True,
                     download_name="tasks.ics")

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 5000)), debug=True)
