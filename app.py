"""QuickNote - Flask REST API + single-page frontend."""
import os
import sqlite3

from flask import Flask, jsonify, render_template, request

import database

MAX_NOTE_LENGTH = 5000

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 64 * 1024  # reject oversized bodies


def ok(data=None, status=200, **extra):
    body = {"success": True, "data": data}
    body.update(extra)
    return jsonify(body), status


def fail(message, status):
    return jsonify({"success": False, "error": message}), status


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/notes", methods=["GET"])
def get_notes():
    search = (request.args.get("search") or "").strip()
    try:
        notes = database.list_notes(search or None)
        return ok(notes, count=len(notes), total=database.count_notes())
    except sqlite3.Error:
        app.logger.exception("Database error while listing notes")
        return fail("Database error while loading notes.", 500)


@app.route("/notes", methods=["POST"])
def add_note():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return fail("Request body must be valid JSON.", 400)
    if "text" not in payload:
        return fail("Missing required field: 'text'.", 400)
    text = payload["text"]
    if not isinstance(text, str):
        return fail("'text' must be a string.", 400)
    text = text.strip()
    if not text:
        return fail("Note cannot be empty.", 400)
    if len(text) > MAX_NOTE_LENGTH:
        return fail(f"Note is too long (max {MAX_NOTE_LENGTH} characters).", 400)
    try:
        note = database.create_note(text)
        return ok(note, 201)
    except sqlite3.Error:
        app.logger.exception("Database error while creating note")
        return fail("Database error while saving the note.", 500)


@app.route("/notes/<note_id>", methods=["DELETE"])
def remove_note(note_id):
    if not note_id.isdigit() or int(note_id) < 1:
        return fail("Invalid note ID.", 400)
    try:
        if not database.delete_note(int(note_id)):
            return fail("Note not found.", 404)
        return ok({"id": int(note_id)})
    except sqlite3.Error:
        app.logger.exception("Database error while deleting note")
        return fail("Database error while deleting the note.", 500)


@app.route("/notes/<note_id>/pin", methods=["PATCH"])
def pin_note(note_id):
    if not note_id.isdigit() or int(note_id) < 1:
        return fail("Invalid note ID.", 400)
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict) or not isinstance(payload.get("pinned"), bool):
        return fail("Body must be JSON like {\"pinned\": true}.", 400)
    try:
        note = database.set_pinned(int(note_id), payload["pinned"])
        if note is None:
            return fail("Note not found.", 404)
        return ok(note)
    except sqlite3.Error:
        app.logger.exception("Database error while pinning note")
        return fail("Database error while updating the note.", 500)


@app.errorhandler(404)
def not_found(_):
    return fail("Resource not found.", 404)


@app.errorhandler(405)
def method_not_allowed(_):
    return fail("Method not allowed.", 405)


@app.errorhandler(413)
def too_large(_):
    return fail("Request body too large.", 413)


@app.errorhandler(500)
def server_error(_):
    return fail("Internal server error.", 500)


database.init_db()

if __name__ == "__main__":
    app.run(
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "5000")),
        debug=os.environ.get("FLASK_DEBUG") == "1",
    )
