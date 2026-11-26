"""classifier.py - ML + rule-based logic for the AI IT Helpdesk (Practical 08)."""
import re
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

CATEGORIES = ["Network", "Printer", "Software", "Server", "Account", "Other"]

TEAMS = {
    "Network": "IT Network Team",
    "Printer": "Desktop Support",
    "Software": "Software Support Team",
    "Server": "IT Infrastructure",
    "Account": "Identity & Access Team",
    "Other": "General IT Support",
}

# ---------------------------------------------------------------
# 1. Small synthetic training dataset (no external files needed)
# ---------------------------------------------------------------
DATA = {
    "Network": [
        "my laptop cannot connect to office wifi", "wifi keeps disconnecting every few minutes",
        "no internet connection in the meeting room", "vpn not connecting from home",
        "ethernet cable connected but network is unreachable", "internet is very slow on my desktop",
        "cannot reach company intranet website", "wifi signal is very weak on second floor",
        "dns error when opening websites", "router in our branch office is not working",
        "unable to connect to guest wifi network", "lan port at my desk is dead",
    ],
    "Printer": [
        "my printer is offline and not printing", "printer shows paper jam error",
        "printout is blurry with black lines", "need to install driver for new printer",
        "printer toner is empty and prints are faded", "scanner on the multifunction printer is not working",
        "print job stuck in queue and will not print", "cannot find network printer on my computer",
        "printer makes loud noise and stops", "documents print blank pages",
        "printer tray is not feeding paper", "wireless printer keeps going offline",
    ],
    "Software": [
        "ms excel crashes when opening", "word document freezes and closes unexpectedly",
        "need to install adobe reader on my laptop", "outlook application not opening",
        "software license expired for design tool", "application shows error after windows update",
        "teams app keeps crashing during meetings", "cannot install antivirus software",
        "powerpoint file is corrupted and will not open", "browser extension is not working",
        "erp software is very slow and hangs", "request to upgrade visual studio version",
    ],
    "Server": [
        "the main server is not responding", "production database is down",
        "file server is not accessible for the whole team", "email server is down since morning",
        "web server returns 500 internal error", "server cpu usage is at 100 percent",
        "backup job failed on the data center server", "cannot ssh into the linux server",
        "application server needs restart", "disk space on the server is full",
        "virtual machine on the hosting server crashed", "database server connection timed out",
    ],
    "Account": [
        "i forgot my password and cannot log in", "my account is locked after too many attempts",
        "need to reset my email password", "request access to shared drive folder",
        "new employee needs a user account created", "two factor authentication code is not working",
        "my login credentials are not accepted", "need permission to access hr portal",
        "password has expired and cannot change it", "unable to sign in to my company account",
        "please unlock my active directory account", "remove access for resigned employee account",
    ],
    "Other": [
        "need a new monitor for my desk", "request for a wireless mouse and keyboard",
        "please book the projector for tomorrow meeting", "office air conditioner is not cooling",
        "how do i request a new laptop", "need training on cyber security awareness",
        "the desk chair is broken", "where can i find the it policy document",
        "request to move my desk to another floor", "need a phone extension for the new cabin",
        "general question about it support hours", "lost my id badge please help",
    ],
}

# ---------------------------------------------------------------
# 2. PII redaction using Regex (order matters: card before phone)
# ---------------------------------------------------------------
PII_PATTERNS = [
    ("Email", "[EMAIL]", r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"),
    ("Credit card", "[CREDIT_CARD]", r"\b(?:\d[ -]?){13,16}\b"),
    ("Employee ID", "[EMPLOYEE_ID]", r"(?i)\b(?:employee\s*(?:id|number|no\.?)?\s*[:#]?\s*[a-z]*\d{3,8}|emp[-_]?\d{3,8})\b"),
    ("Phone", "[PHONE]", r"(?<!\w)(?:\+\d{1,3}[\s-]?)?(?:\d{5}[\s-]?\d{5}|\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4})(?!\w)"),
]


def redact_pii(text):
    """Replace PII with placeholders. Returns (sanitized_text, {type: count})."""
    found = {}
    for name, placeholder, pattern in PII_PATTERNS:
        text, n = re.subn(pattern, placeholder, text)
        if n:
            found[name] = n
    return text, found


def preprocess(text):
    """Simple cleaning: drop placeholders, lower-case, normalise wi-fi, remove symbols."""
    text = re.sub(r"\[[A-Z_]+\]", " ", text)
    text = text.lower()
    text = re.sub(r"wi[\s-]?fi", "wifi", text)
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


# ---------------------------------------------------------------
# 3. Train TF-IDF + Logistic Regression when the app starts
# ---------------------------------------------------------------
def train_model():
    texts, labels = [], []
    for category, tickets in DATA.items():
        for t in tickets:
            texts.append(preprocess(t))
            labels.append(category)
    model = Pipeline([
        # TF-IDF turns text into numbers; ngram_range=(1,2) = single words + word pairs
        ("tfidf", TfidfVectorizer(ngram_range=(1, 2), stop_words="english")),
        # Logistic Regression learns which words point to which category
        ("clf", LogisticRegression(max_iter=1000, C=10)),
    ])
    model.fit(texts, labels)
    return model


MODEL = train_model()


def classify(sanitized_text):
    """Return (category, confidence %, {category: probability %}) using predict_proba()."""
    clean = preprocess(sanitized_text)
    probs = MODEL.predict_proba([clean])[0]          # one probability per class
    by_class = dict(zip(MODEL.named_steps["clf"].classes_, probs))
    scores = {c: round(by_class[c] * 100, 1) for c in CATEGORIES}
    category = max(scores, key=scores.get)
    return category, scores[category], scores


def explain(sanitized_text, category, top_n=5):
    """Top words/phrases that pushed the model towards `category`.
    contribution = TF-IDF value of the term x model weight for that class."""
    clean = preprocess(sanitized_text)
    tfidf, clf = MODEL.named_steps["tfidf"], MODEL.named_steps["clf"]
    row = tfidf.transform([clean]).tocoo()
    names = tfidf.get_feature_names_out()
    class_index = list(clf.classes_).index(category)
    terms = []
    for col, value in zip(row.col, row.data):
        contribution = value * clf.coef_[class_index][col]
        if contribution > 0:
            terms.append((names[col], round(float(value), 3), contribution))
    terms.sort(key=lambda t: t[2], reverse=True)
    return [{"term": t, "tfidf": v} for t, v, _ in terms[:top_n]]


# ---------------------------------------------------------------
# 4. Keyword-based priority rules (checked from most to least urgent)
# ---------------------------------------------------------------
PRIORITY_RULES = [
    ("Critical", ["production database", "database is down", "server is down", "data breach",
                  "ransomware", "hacked", "outage", "all users", "everyone", "company wide"]),
    ("High", ["not responding", "urgent", "asap", "immediately", "down", "cannot", "can't",
              "unable", "crash", "deadline"]),
    ("Medium", ["slow", "error", "not working", "failed", "offline", "problem", "issue", "freeze"]),
]


def get_priority(text):
    """Return (priority, matched keyword)."""
    t = text.lower()
    for level, words in PRIORITY_RULES:
        for w in words:
            if w in t:
                return level, w
    return "Low", "no urgent keyword"
