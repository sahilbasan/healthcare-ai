# HealthCare AI – Smart Healthcare Assistant

A Flask chatbot that gives general healthcare information using the Google Gemini API.
Chat history is stored per browser session in SQLite. Not a medical device; it does not diagnose or prescribe.

## Project structure
```
healthcare-ai/
├── app.py              # Flask server, Gemini call, SQLite
├── requirements.txt
├── .env.example        # copy to .env
├── templates/index.html
└── static/ (style.css, script.js)
```

## Setup
1. Install Python 3.9+.
2. Get a free API key at https://aistudio.google.com/apikey
3. In the project folder:
```
python -m venv venv
venv\Scripts\activate          # Windows
source venv/bin/activate       # macOS / Linux
pip install -r requirements.txt
```
4. Copy `.env.example` to `.env` and paste your key into `GEMINI_API_KEY`.
5. Run:
```
python app.py
```
6. Open http://127.0.0.1:5000

## How it works
- `POST /api/chat` sends your message plus the last 10 messages and a safety-focused system prompt to Gemini.
- If the key is missing or invalid, or the API is unreachable, the app shows a clear error. It never fakes a reply.
- `GET /api/history` and `POST /api/clear` load and delete the conversation.
- Messages containing emergency terms (e.g. chest pain) also show a red banner telling the user to call emergency services.
- The API key lives only in `.env` on the server, never in the browser.

## Troubleshooting
- "AI service is not configured": `.env` is missing or `GEMINI_API_KEY` is empty. Restart after editing.
- "API key was rejected": regenerate the key.
- "Over its free quota": wait a minute, or set `GEMINI_MODEL` to another available model.
