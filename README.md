# QuickNote

**Capture Your Thoughts. Keep Them Forever.**

A lightweight full-stack note-taking application built with Python Flask, SQLite, HTML, CSS and JavaScript.

![QuickNote desktop screenshot](static/images/screenshot-desktop.png)

## Overview

QuickNote is a minimalist, Notion-inspired note-taking app. A Flask backend exposes a small JSON REST API on top of a persistent SQLite database, and a vanilla JavaScript frontend talks to it with the Fetch API. There are no frontend frameworks and only one Python dependency (Flask).

## Features

**Core**
- Create notes (`POST /notes`) and see them appear instantly, with no page refresh
- Notes load automatically on page open, newest first, with readable timestamps
- Delete notes, with a confirmation dialog
- Server-side validation: empty and whitespace-only notes are rejected, and text is trimmed
- Persistent storage in a SQLite file; notes survive server restarts
- Success and error toast notifications

**Extras**
- Keyword search (server-side, with match highlighting)
- Pin important notes (persisted in SQLite; pinned notes sort first)
- Copy a note to the clipboard
- Live character counter (5000 character limit)
- Light and dark theme (remembers your choice, respects the OS preference on first visit)
- Loading indicators, empty-state design, `Ctrl + Enter` (or `Cmd + Enter`) to save
- Responsive layout for mobile, tablet and desktop

**Security and quality**
- All SQL is parameterized (including search; `LIKE` wildcards are escaped)
- Notes are rendered with `textContent` / safe DOM methods, never as HTML
- Consistent JSON responses and proper HTTP status codes (400, 404, 405, 413, 500)
- No secrets or sensitive configuration in the code

## Technology Stack

| Layer | Technology |
|---|---|
| Frontend | HTML5, CSS3, vanilla JavaScript (Fetch API) |
| Backend | Python 3.9+, Flask |
| Database | SQLite (`sqlite3` from the standard library) |
| API | REST, JSON |

## Project Structure

```
QuickNote/
├── app.py              # Flask app and routes
├── database.py         # SQLite access layer (parameterized queries)
├── requirements.txt
├── README.md
├── .gitignore
├── notes.db            # created automatically on first run (git-ignored)
├── templates/
│   └── index.html
├── static/
│   ├── css/style.css
│   ├── js/script.js
│   └── images/         # screenshots
└── tests/
    └── test_api.py     # API test suite
```

## Installation

Requires Python 3.9 or newer.

```bash
# 1. Clone the repository
git clone https://github.com/<your-username>/quicknote-fullstack.git
cd quicknote-fullstack

# 2. Create and activate a virtual environment
python3 -m venv venv
source venv/bin/activate          # Windows (PowerShell): venv\Scripts\Activate.ps1

# 3. Install dependencies
pip install -r requirements.txt
```

### Database initialization

There is nothing to do by hand: `notes.db` and the `notes` table are created automatically the first time the app starts. To initialize it explicitly:

```bash
python -c "import database; database.init_db()"
```

The table looks like this:

```sql
CREATE TABLE notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    text TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    pinned INTEGER NOT NULL DEFAULT 0      -- extra column for the "pin" feature
);
```

## Running the App

```bash
python app.py
```

Open <http://127.0.0.1:5000>.

Optional environment variables: `PORT` (default `5000`), `HOST` (default `127.0.0.1`), `FLASK_DEBUG=1` (enable debug mode and auto-reload), `QUICKNOTE_DB` (path to a different SQLite file).

## API Documentation

All responses are JSON: `{"success": true, "data": ...}` on success and `{"success": false, "error": "message"}` on failure.

| Method | Endpoint | Description | Success |
|---|---|---|---|
| GET | `/` | Homepage | 200 |
| GET | `/notes` | List notes (pinned first, then newest first). Optional `?search=keyword` | 200 |
| POST | `/notes` | Create a note. Body: `{"text": "..."}` | 201 |
| DELETE | `/notes/<id>` | Delete a note | 200 |
| PATCH | `/notes/<id>/pin` | Pin or unpin. Body: `{"pinned": true}` | 200 |

**Error codes:** `400` invalid JSON, missing/empty/whitespace/non-string/too-long text, or invalid ID · `404` note or route not found · `405` method not allowed · `413` request body too large · `500` database or server error.

Examples:

```bash
# Create
curl -X POST http://127.0.0.1:5000/notes -H "Content-Type: application/json" -d '{"text": "Buy milk"}'
# {"data":{"created_at":"2026-01-01T10:00:00Z","id":1,"pinned":false,"text":"Buy milk"},"success":true}

# List / search
curl http://127.0.0.1:5000/notes
curl "http://127.0.0.1:5000/notes?search=milk"

# Pin
curl -X PATCH http://127.0.0.1:5000/notes/1/pin -H "Content-Type: application/json" -d '{"pinned": true}'

# Delete
curl -X DELETE http://127.0.0.1:5000/notes/1

# Validation (returns 400)
curl -i -X POST http://127.0.0.1:5000/notes -H "Content-Type: application/json" -d '{"text": "   "}'
```

## Screenshots

| Desktop (light) | Desktop (dark) | Mobile |
|---|---|---|
| ![Desktop](static/images/screenshot-desktop.png) | ![Dark](static/images/screenshot-dark.png) | <img src="static/images/screenshot-mobile.png" width="220" alt="Mobile"> |

## Testing

Automated API tests use a temporary database, so your real notes are never touched:

```bash
python -m unittest discover -s tests -v
```

They cover: homepage, create and fetch, trimming, newest-first ordering, rejection of empty/whitespace/invalid payloads, delete (including 404 and invalid IDs), search (including `%` and `_` literals), pinning, SQL-injection strings, and HTML stored verbatim.

**Manual persistence check:**

```bash
python app.py                                   # start
curl -X POST localhost:5000/notes -H "Content-Type: application/json" -d '{"text":"persist me"}'
# stop the server (Ctrl+C), start it again, then:
curl localhost:5000/notes                       # "persist me" is still there
```

**Manual UI checklist:** save a note, delete it (confirm dialog), pin and unpin, search, copy, toggle the theme, press `Ctrl + Enter`, and resize the window or use browser dev tools device mode to check mobile and tablet layouts.

## Future Enhancements

- Edit existing notes
- Tags / folders and Markdown support
- User accounts and authentication
- Export and import (JSON / Markdown)
- Pagination or infinite scroll for large collections
- Trash with undo for deleted notes
- Docker image and CI workflow

## License

MIT. Use it however you like.
