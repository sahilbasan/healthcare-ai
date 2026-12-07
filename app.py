"""HealthCare AI – Smart Healthcare Assistant (Flask + Gemini + SQLite)."""
import os
import sqlite3
import uuid
from contextlib import closing

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request, session
from google import genai
from google.genai import types

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", os.urandom(24).hex())

DB_PATH = os.path.join(os.path.dirname(__file__), "chat_history.db")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
MODEL_NAME = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
MAX_MESSAGE_CHARS = 1000
HISTORY_TURNS_SENT = 10

SYSTEM_PROMPT = """You are HealthCare AI, a polite and friendly general healthcare information assistant.

You MAY: explain common illnesses and symptoms in simple English, share hygiene, nutrition, sleep, exercise and wellness tips, give basic first-aid information from widely accepted guidance (e.g. WHO, Red Cross, NHS), and explain when someone should see a doctor.

You MUST NOT:
- diagnose any disease or say what a user "has";
- prescribe or recommend specific medicines, brands, or dosages;
- answer questions unrelated to health. Politely decline and invite a health question instead.

Rules:
- Use short sentences, simple words, and short bullet lists where helpful.
- For serious or worrying symptoms (chest pain, trouble breathing, stroke signs, heavy bleeding, severe allergic reaction, loss of consciousness, thoughts of self-harm, etc.), tell the user to contact local emergency services immediately.
- For other concerns, suggest seeing a qualified doctor or healthcare professional.
- End health answers with one short line: this is general information, not a substitute for professional medical advice.
- If the user mentions self-harm, respond with care and encourage contacting local emergency services or a crisis line right away."""

EMERGENCY_TERMS = (
    "chest pain", "can't breathe", "cannot breathe", "trouble breathing",
    "difficulty breathing", "unconscious", "not breathing", "severe bleeding",
    "heavy bleeding", "stroke", "heart attack", "seizure", "overdose",
    "poison", "suicide", "kill myself", "self-harm", "anaphyla",
)

client = genai.Client(api_key=GEMINI_API_KEY) if GEMINI_API_KEY else None


# ---------- Database ----------
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with closing(get_db()) as db:
        db.execute(
            """CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                role TEXT NOT NULL CHECK (role IN ('user', 'model')),
                content TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )"""
        )
        db.execute("CREATE INDEX IF NOT EXISTS idx_session ON messages(session_id, id)")
        db.commit()


def sid():
    if "sid" not in session:
        session["sid"] = uuid.uuid4().hex
        session.permanent = True
    return session["sid"]


def save(session_id, role, content):
    with closing(get_db()) as db:
        db.execute(
            "INSERT INTO messages (session_id, role, content) VALUES (?, ?, ?)",
            (session_id, role, content),
        )
        db.commit()


def load(session_id, limit=None):
    query = "SELECT role, content FROM messages WHERE session_id = ? ORDER BY id"
    with closing(get_db()) as db:
        rows = db.execute(query, (session_id,)).fetchall()
    rows = [dict(r) for r in rows]
    return rows[-limit:] if limit else rows


# ---------- Routes ----------
@app.route("/")
def index():
    sid()
    return render_template("index.html")


@app.route("/api/history")
def history():
    return jsonify(load(sid()))


@app.route("/api/clear", methods=["POST"])
def clear():
    with closing(get_db()) as db:
        db.execute("DELETE FROM messages WHERE session_id = ?", (sid(),))
        db.commit()
    return jsonify({"ok": True})


@app.route("/api/chat", methods=["POST"])
def chat():
    if client is None:
        return jsonify({"error": "The AI service is not configured. Add GEMINI_API_KEY to your .env file and restart the server."}), 503

    data = request.get_json(silent=True) or {}
    text = (data.get("message") or "").strip()
    if not text:
        return jsonify({"error": "Please type a message first."}), 400
    if len(text) > MAX_MESSAGE_CHARS:
        return jsonify({"error": f"Message is too long (max {MAX_MESSAGE_CHARS} characters)."}), 400

    session_id = sid()
    prior = load(session_id, HISTORY_TURNS_SENT)
    contents = [
        types.Content(role=m["role"], parts=[types.Part.from_text(text=m["content"])])
        for m in prior
    ]
    contents.append(types.Content(role="user", parts=[types.Part.from_text(text=text)]))

    try:
        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                temperature=0.4,
                max_output_tokens=1024,
            ),
        )
        reply = (response.text or "").strip()
    except Exception as exc:  # network, quota, invalid key, etc.
        app.logger.error("Gemini API error: %s", exc)
        msg = str(exc).lower()
        if "api key" in msg or "permission" in msg or "401" in msg or "403" in msg:
            err = "The Gemini API key was rejected. Check GEMINI_API_KEY in your .env file."
        elif "quota" in msg or "429" in msg or "resource_exhausted" in msg:
            err = "The AI service is busy or over its free quota. Please try again in a minute."
        else:
            err = "Could not reach the AI service. Check your internet connection and try again."
        return jsonify({"error": err}), 502

    if not reply:
        return jsonify({"error": "The AI could not answer that. Try rephrasing your question."}), 502

    save(session_id, "user", text)
    save(session_id, "model", reply)
    emergency = any(term in text.lower() for term in EMERGENCY_TERMS)
    return jsonify({"reply": reply, "emergency": emergency})


@app.route("/api/status")
def status():
    return jsonify({"ai_configured": client is not None, "model": MODEL_NAME})


init_db()

if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "0") == "1", port=int(os.getenv("PORT", 5000)))
