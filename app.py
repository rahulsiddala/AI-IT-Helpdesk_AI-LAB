"""app.py - Flask routes for the AI IT Helpdesk (Practical 08).
Run with:  python app.py   then open http://127.0.0.1:5000/"""
from flask import Flask, render_template, request, jsonify
from classifier import (CATEGORIES, TEAMS, redact_pii, classify, explain, get_priority)

app = Flask(__name__)

# In-memory history: lives only while the server runs (no database used)
HISTORY = []


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/analyze", methods=["POST"])
def analyze():
    ticket = (request.get_json(silent=True) or {}).get("ticket", "").strip()
    if not ticket:
        return jsonify(error="Please enter a ticket description."), 400

    sanitized, found = redact_pii(ticket)                    # step 1: hide PII
    category, confidence, scores = classify(sanitized)       # step 2-4: TF-IDF + LR on sanitized text
    keywords = explain(sanitized, category)                  # explainability
    priority, matched = get_priority(sanitized)              # rule-based priority
    team = TEAMS[category]

    entry = {"id": len(HISTORY) + 1, "ticket": sanitized, "category": category,
             "priority": priority, "confidence": confidence, "correction": None}
    HISTORY.append(entry)                                    # only the sanitized text is stored

    return jsonify(
        id=entry["id"], original=ticket, sanitized=sanitized,
        pii_found=found, privacy_status="PII found and hidden" if found else "No PII found",
        category=category, confidence=confidence, scores=scores, keywords=keywords,
        priority=priority, priority_reason=matched, team=team,
        steps=[
            ["1. PII redaction", f"{sum(found.values())} item(s) hidden with regex"],
            ["2. Text cleaning", "lower-case, symbols removed, wi-fi normalised"],
            ["3. TF-IDF", "words and word pairs converted to numbers"],
            ["4. Logistic Regression", f"predict_proba() gave {category} = {confidence}%"],
            ["5. Priority and team", f"{priority} priority, sent to {team}"],
        ])


@app.route("/correct", methods=["POST"])
def correct():
    data = request.get_json(silent=True) or {}
    if data.get("category") not in CATEGORIES:
        return jsonify(error="Invalid category."), 400
    for entry in HISTORY:
        if entry["id"] == data.get("id"):
            entry["correction"] = data["category"]           # model is NOT retrained
            return jsonify(ok=True)
    return jsonify(error="Ticket not found."), 404


@app.route("/api/history")
def api_history():
    return jsonify(HISTORY)


@app.route("/clear_history", methods=["POST"])
def clear_history():
    HISTORY.clear()
    return jsonify(ok=True)


@app.route("/history")
def history():
    return render_template("history.html", history=HISTORY)


@app.route("/ethics")
def ethics():
    return render_template("ethics.html")


@app.route("/report")
def report():
    return render_template("report.html")


@app.route("/viva")
def viva():
    return render_template("viva.html")


if __name__ == "__main__":
    app.run(debug=True)
