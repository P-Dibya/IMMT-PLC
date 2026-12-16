#!/usr/bin/env python3
"""
Cyber Automation & CSIR-IMMT PLC/SCADA Multi-Layer Web Platform
===============================================================
Layers:
  1. Public Portal (/) + Cookie Consent & Privacy Governance (/privacy)
  2. Dedicated Login Windows (/login/student & /login/admin)
  3. Student Learning Hub (/student) — 19 Static Kit Labs, 5-Day Curriculum,
     AI PLC Video Academy, OPC UA Tag Explorer, PID Simulator, Drive Progress
  4. Admin Command Center (/admin) — 5 TB Google Drive DB Sync, User/Credential
     Management, Security Audit Logs, Cookie Consent Analytics, Backups
"""

import json
import os
import secrets
import subprocess
import time
import uuid
from collections import deque
from functools import wraps
from typing import Any, Dict, Optional

from flask import (
    Flask,
    jsonify,
    make_response,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from werkzeug.security import check_password_hash, generate_password_hash

from drive_storage import BASE_DIR, DATA_DIR, DriveStorage, utc_now

app = Flask(__name__, template_folder="templates", static_folder="static")


def _load_or_create_secret() -> str:
    env_secret = os.environ.get("APP_SECRET") or os.environ.get("SECRET_KEY")
    if env_secret and env_secret.strip():
        return env_secret.strip()
    os.makedirs(DATA_DIR, exist_ok=True)
    secret_path = os.path.join(DATA_DIR, ".app_secret")
    val = secrets.token_hex(32)
    try:
        # Exclusive create avoids a multi-worker startup race on Gunicorn.
        with open(secret_path, "x", encoding="utf-8") as f:
            f.write(val)
        return val
    except FileExistsError:
        with open(secret_path, "r", encoding="utf-8") as f:
            existing = f.read().strip()
            if existing:
                return existing
    with open(secret_path, "w", encoding="utf-8") as f:
        f.write(val)
    return val


APP_SECRET = _load_or_create_secret()
app.config["SECRET_KEY"] = APP_SECRET
serializer = URLSafeTimedSerializer(APP_SECRET, salt="cae-plc-portal-v1")

STUDENT_COOKIE = "cae_student_session"
ADMIN_COOKIE = "cae_admin_session"
CONSENT_COOKIE = "cae_cookie_consent"
THEME_COOKIE = "cae_theme"

drive_db = DriveStorage()

SERVER_STARTED_AT = time.time()
SERVER_STARTED_ISO = utc_now()
TRAFFIC_STATS: Dict[str, Any] = {
    "total_requests": 0,
    "status_counts": {"2xx": 0, "3xx": 0, "4xx": 0, "5xx": 0},
    "route_hits": {},
    "security_alerts": 0,
}
RECENT_REQUESTS = deque(maxlen=40)


@app.after_request
def _record_surveillance_metrics(response):
    path = request.path
    if not path.startswith("/static/") and path != "/api/admin/surveillance":
        TRAFFIC_STATS["total_requests"] += 1
        bucket = f"{response.status_code // 100}xx"
        TRAFFIC_STATS["status_counts"][bucket] = TRAFFIC_STATS["status_counts"].get(bucket, 0) + 1
        TRAFFIC_STATS["route_hits"][path] = TRAFFIC_STATS["route_hits"].get(path, 0) + 1
        if response.status_code in (401, 403):
            TRAFFIC_STATS["security_alerts"] += 1
        RECENT_REQUESTS.appendleft({
            "timestamp": utc_now(),
            "method": request.method,
            "path": path,
            "status": response.status_code,
            "ip": request.remote_addr or "127.0.0.1",
        })
    return response


def _get_git_repo_status() -> Dict[str, Any]:
    info = {
        "repo_url": "https://github.com/P-Dibya/IMMT-PLC.git",
        "branch": "main",
        "commit": "unknown",
        "commit_msg": "",
        "dirty_files": 0,
    }
    try:
        r_url = subprocess.run(["git", "-C", BASE_DIR, "remote", "get-url", "origin"], capture_output=True, text=True, timeout=5)
        if r_url.returncode == 0 and r_url.stdout.strip():
            info["repo_url"] = r_url.stdout.strip()
        r_br = subprocess.run(["git", "-C", BASE_DIR, "rev-parse", "--abbrev-ref", "HEAD"], capture_output=True, text=True, timeout=5)
        if r_br.returncode == 0:
            info["branch"] = r_br.stdout.strip()
        r_log = subprocess.run(["git", "-C", BASE_DIR, "log", "-1", "--pretty=%h|%s"], capture_output=True, text=True, timeout=5)
        if r_log.returncode == 0 and "|" in r_log.stdout:
            h, msg = r_log.stdout.strip().split("|", 1)
            info["commit"] = h
            info["commit_msg"] = msg
        r_st = subprocess.run(["git", "-C", BASE_DIR, "status", "--porcelain"], capture_output=True, text=True, timeout=5)
        if r_st.returncode == 0:
            info["dirty_files"] = len([ln for ln in r_st.stdout.splitlines() if ln.strip()])
    except Exception:
        pass
    return info


def _load_kb() -> Dict[str, Any]:
    kb_path = os.path.join(DATA_DIR, "plc_knowledge_base.json")
    if os.path.exists(kb_path):
        with open(kb_path, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"experiments": [], "training_schedule": [], "decks": [], "opcua_tags": [], "tia_projects": [], "docs": []}


def _load_videos() -> list:
    v_path = os.path.join(DATA_DIR, "videos_manifest.json")
    if os.path.exists(v_path):
        with open(v_path, "r", encoding="utf-8") as f:
            return json.load(f)
    return []


BLOG_POSTS = [
    {
        "id": 1,
        "title": "Securing Modbus TCP: Vulnerabilities, Attack Vectors & Mitigations",
        "excerpt": "An in-depth analysis of known Modbus TCP weaknesses, replay-attack demonstrations in a lab environment, and practical hardening recommendations for ICS networks.",
        "category": "OT Cybersecurity",
        "tags": ["OT Cybersecurity", "Modbus", "ICS Security"],
        "read_time": "12 min read",
        "date": "2026-06-15",
        "icon": "🔒",
    },
    {
        "id": 2,
        "title": "IEC 61131-3 Structured Text: Building a Reusable PID Function Block",
        "excerpt": "Step-by-step guide to writing a portable, vendor-agnostic PID controller in IEC 61131-3 ST, with anti-windup logic and bumpless transfer implementation.",
        "category": "PLC Programming",
        "tags": ["PLC Programming", "IEC 61131-3", "PID"],
        "read_time": "10 min read",
        "date": "2026-06-10",
        "icon": "⚙️",
    },
    {
        "id": 3,
        "title": "OPC UA Security: Configuring Certificates & Encrypted Sessions",
        "excerpt": "A practical walkthrough of OPC UA certificate management, configuring SecurityPolicy endpoints, and auditing client-server trust on a Siemens S7-1500 setup.",
        "category": "SCADA Development",
        "tags": ["OPC UA", "SCADA", "S7-1500"],
        "read_time": "14 min read",
        "date": "2026-06-05",
        "icon": "🛡️",
    },
    {
        "id": 4,
        "title": "IEC 62443 Zones & Conduits: Practical Network Segmentation for OT",
        "excerpt": "Map your plant network to IEC 62443-3-2 Security Level requirements, design DMZ architectures, and enforce conduit policies with firewall rule examples.",
        "category": "Network Security",
        "tags": ["IEC 62443", "OT Security", "DMZ"],
        "read_time": "16 min read",
        "date": "2026-05-28",
        "icon": "🌐",
    },
]

AUTHOR_PROFILE = {
    "name": "Dibyajyoti Sahoo",
    "brand": "Cyber Automation Engineer",
    "title": "ICS/SCADA Security Researcher · Automation Engineer · CSIR-IMMT Trainer",
    "bio": (
        "Specialist in Industrial Control Systems (Siemens TIA Portal S7-1500), SCADA/HMI architecture (ISA-101 / ISA-18.2), "
        "and OT Cybersecurity (IEC 62443). Author of the CSIR-IMMT Bhubaneswar Static Kits Manual covering 19 industrial PLC "
        "experiments and the 5-Day PLC & SCADA Training Curriculum."
    ),
    "location": "CSIR-IMMT Bhubaneswar, India / Remote",
    "social": {
        "github": "https://github.com/P-Dibya",
        "linkedin": "https://www.linkedin.com/in/dibyajyoti-sahoo-127400300/",
        "twitter": "https://x.com/Dibyajy81971874",
        "email": "sahoodebu179@gmail.com",
    },
}


# ---------------------------------------------------------------------------
# Cookie & Auth Helpers
# ---------------------------------------------------------------------------
def _decode_token(cookie_name: str, max_age: int) -> Optional[Dict[str, Any]]:
    raw = request.cookies.get(cookie_name)
    if not raw:
        return None
    try:
        return serializer.loads(raw, max_age=max_age)
    except (BadSignature, SignatureExpired):
        return None


def _find_user_by_id(uid: str) -> Optional[Dict[str, Any]]:
    users = drive_db.read_json("users.json").get("users", [])
    return next((u for u in users if u.get("id") == uid), None)


def _find_user_by_identity(identity: str, role: Optional[str] = None) -> Optional[Dict[str, Any]]:
    ident = identity.strip().lower()
    users = drive_db.read_json("users.json").get("users", [])
    for u in users:
        if role and u.get("role") != role:
            continue
        if u.get("email", "").lower() == ident or u.get("username", "").lower() == ident:
            return u
    return None


def _sanitize_user(u: Dict[str, Any]) -> Dict[str, Any]:
    return {k: v for k, v in u.items() if k != "password_hash"}


def get_current_admin() -> Optional[Dict[str, Any]]:
    tok = _decode_token(ADMIN_COOKIE, max_age=12 * 3600)
    if not tok or tok.get("role") != "admin":
        return None
    u = _find_user_by_id(tok.get("uid", ""))
    if u and u.get("role") == "admin" and u.get("status") == "active":
        return u
    return None


def get_current_student() -> Optional[Dict[str, Any]]:
    tok = _decode_token(STUDENT_COOKIE, max_age=7 * 24 * 3600)
    if not tok or tok.get("role") != "student":
        return None
    u = _find_user_by_id(tok.get("uid", ""))
    if u and u.get("role") == "student" and u.get("status") == "active":
        return u
    return None


def get_consent_from_cookie() -> Dict[str, Any]:
    raw = request.cookies.get(CONSENT_COOKIE)
    if raw:
        try:
            data = json.loads(raw)
            return {
                "decided": True,
                "essential": True,
                "functional": bool(data.get("functional", False)),
                "analytics": bool(data.get("analytics", False)),
                "updated_at": data.get("updated_at"),
            }
        except Exception:
            pass
    return {"decided": False, "essential": True, "functional": False, "analytics": False, "updated_at": None}


def _append_audit(actor: str, role: str, action: str, detail: str):
    audits = drive_db.read_json("audit_logs.json")
    events = audits.setdefault("events", [])
    events.insert(0, {
        "id": "evt-" + uuid.uuid4().hex[:8],
        "timestamp": utc_now(),
        "actor": actor,
        "role": role,
        "action": action,
        "ip": request.remote_addr or "127.0.0.1",
        "detail": detail,
    })
    audits["events"] = events[:300]
    drive_db.write_json("audit_logs.json", audits, async_drive=True)


def student_or_admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        stu = get_current_student()
        adm = get_current_admin()
        if not stu and not adm:
            if request.path.startswith("/api/"):
                return jsonify({"success": False, "error": "Student or Admin login required"}), 401
            return redirect(url_for("login_student_page"))
        return fn(*args, **kwargs)
    return wrapper


def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        adm = get_current_admin()
        if not adm:
            if request.path.startswith("/api/"):
                return jsonify({"success": False, "error": "Admin privileges required. Use the Admin Login window."}), 403
            return redirect(url_for("login_admin_page", err="admin_required"))
        return fn(*args, **kwargs)
    return wrapper


# ---------------------------------------------------------------------------
# Multi-Layer HTML Page Routes
# ---------------------------------------------------------------------------
@app.route("/")
def home_page():
    return render_template(
        "index.html",
        student=get_current_student(),
        admin=get_current_admin(),
        consent=get_consent_from_cookie(),
        theme=request.cookies.get(THEME_COOKIE, "dark"),
    )


@app.route("/login/student")
def login_student_page():
    if get_current_student():
        return redirect(url_for("student_hub_page"))
    return render_template(
        "login_student.html",
        consent=get_consent_from_cookie(),
        theme=request.cookies.get(THEME_COOKIE, "dark"),
    )


@app.route("/login/admin")
def login_admin_page():
    if get_current_admin():
        return redirect(url_for("admin_dashboard_page"))
    return render_template(
        "login_admin.html",
        err=request.args.get("err", ""),
        consent=get_consent_from_cookie(),
        theme=request.cookies.get(THEME_COOKIE, "dark"),
    )


@app.route("/student")
@student_or_admin_required
def student_hub_page():
    stu = get_current_student()
    adm = get_current_admin()
    active_user = stu or adm
    return render_template(
        "student.html",
        user=_sanitize_user(active_user),
        student=stu,
        admin=adm,
        is_admin=bool(adm),
        consent=get_consent_from_cookie(),
        theme=request.cookies.get(THEME_COOKIE, "dark"),
    )


@app.route("/admin")
@admin_required
def admin_dashboard_page():
    adm = get_current_admin()
    return render_template(
        "admin.html",
        admin=_sanitize_user(adm),
        student=get_current_student(),
        consent=get_consent_from_cookie(),
        theme=request.cookies.get(THEME_COOKIE, "dark"),
    )


@app.route("/privacy")
def privacy_page():
    return render_template(
        "privacy.html",
        student=get_current_student(),
        admin=get_current_admin(),
        consent=get_consent_from_cookie(),
        theme=request.cookies.get(THEME_COOKIE, "dark"),
    )


# ---------------------------------------------------------------------------
# Authentication APIs (Separate Student & Admin Login Flows)
# ---------------------------------------------------------------------------
@app.route("/api/auth/me", methods=["GET"])
def api_auth_me():
    stu = get_current_student()
    adm = get_current_admin()
    return jsonify({
        "success": True,
        "student": _sanitize_user(stu) if stu else None,
        "admin": _sanitize_user(adm) if adm else None,
        "consent": get_consent_from_cookie(),
    })


@app.route("/api/auth/student/login", methods=["POST"])
def api_student_login():
    data = request.get_json(silent=True) or {}
    identity = (data.get("identity") or "").strip()
    password = data.get("password") or ""
    if not identity or not password:
        return jsonify({"success": False, "error": "Email/username and password are required."}), 400

    # Strictly look up student accounts in this login window
    user = _find_user_by_identity(identity, role="student")
    if not user:
        any_user = _find_user_by_identity(identity)
        if any_user and any_user.get("role") == "admin":
            return jsonify({
                "success": False,
                "error": "This is an Admin account. Please sign in through the dedicated Admin Console Login window.",
            }), 403
        _append_audit(identity, "student", "STUDENT_LOGIN_FAILED", "Invalid student identity")
        return jsonify({"success": False, "error": "Invalid student credentials."}), 401

    if user.get("status") != "active":
        return jsonify({"success": False, "error": "Account is suspended. Contact Admin."}), 403

    if not check_password_hash(user["password_hash"], password):
        _append_audit(user["email"], "student", "STUDENT_LOGIN_FAILED", "Wrong password")
        return jsonify({"success": False, "error": "Invalid student credentials."}), 401

    # Update last_login in Drive-backed users.json
    users_db = drive_db.read_json("users.json")
    for u in users_db["users"]:
        if u["id"] == user["id"]:
            u["last_login"] = utc_now()
            user = u
            break
    drive_db.write_json("users.json", users_db, async_drive=True)
    _append_audit(user["email"], "student", "STUDENT_LOGIN_SUCCESS", f"Student {user['username']} logged in")

    token = serializer.dumps({"uid": user["id"], "role": "student", "username": user["username"]})
    resp = make_response(jsonify({
        "success": True,
        "user": _sanitize_user(user),
        "redirect": "/student",
    }))
    resp.set_cookie(
        STUDENT_COOKIE,
        token,
        max_age=7 * 24 * 3600,
        httponly=True,
        samesite="Lax",
        path="/",
    )
    return resp


@app.route("/api/auth/student/register", methods=["POST"])
def api_student_register():
    data = request.get_json(silent=True) or {}
    full_name = (data.get("full_name") or "").strip()
    username = (data.get("username") or "").strip().lower()
    email = (data.get("email") or "").strip().lower()
    department = (data.get("department") or "Industrial Automation & Instrumentation").strip()
    batch = (data.get("batch") or "IMMT-2026").strip()
    password = data.get("password") or ""
    accept_privacy = bool(data.get("accept_privacy"))

    if not full_name or not username or not email or len(password) < 6:
        return jsonify({"success": False, "error": "Provide full name, username, valid email, and password (6+ chars)."}), 400
    if "@" not in email:
        return jsonify({"success": False, "error": "Please enter a valid email address."}), 400
    if not accept_privacy:
        return jsonify({"success": False, "error": "You must accept the Privacy Policy & Essential Session Cookie notice to register."}), 400

    users_db = drive_db.read_json("users.json")
    for u in users_db["users"]:
        if u.get("email", "").lower() == email or u.get("username", "").lower() == username:
            return jsonify({"success": False, "error": "An account with this email or username already exists."}), 409

    now = utc_now()
    new_user = {
        "id": "stu-" + uuid.uuid4().hex[:8],
        "username": username,
        "email": email,
        "full_name": full_name,
        "role": "student",
        "department": department,
        "batch": batch,
        "status": "active",
        "password_hash": generate_password_hash(password, method="scrypt"),
        "created_at": now,
        "last_login": now,
        "cookie_consent": {
            "essential": True,
            "functional": bool(data.get("functional_cookies", True)),
            "analytics": bool(data.get("analytics_cookies", False)),
            "updated_at": now,
        },
    }
    users_db["users"].append(new_user)
    drive_db.write_json("users.json", users_db, async_drive=True)

    # Also log consent to Drive consents.json
    consents_db = drive_db.read_json("consents.json")
    consents_db["records"].insert(0, {
        "id": "cns-" + uuid.uuid4().hex[:8],
        "user_id": new_user["id"],
        "email": email,
        "essential": True,
        "functional": new_user["cookie_consent"]["functional"],
        "analytics": new_user["cookie_consent"]["analytics"],
        "updated_at": now,
        "source": "student_registration",
    })
    drive_db.write_json("consents.json", consents_db, async_drive=True)
    _append_audit(email, "student", "STUDENT_REGISTERED", f"New student {full_name} saved to Google Drive DB")

    token = serializer.dumps({"uid": new_user["id"], "role": "student", "username": username})
    resp = make_response(jsonify({
        "success": True,
        "user": _sanitize_user(new_user),
        "redirect": "/student",
        "drive_synced": True,
    }), 201)
    resp.set_cookie(STUDENT_COOKIE, token, max_age=7 * 24 * 3600, httponly=True, samesite="Lax", path="/")
    resp.set_cookie(
        CONSENT_COOKIE,
        json.dumps(new_user["cookie_consent"]),
        max_age=180 * 24 * 3600,
        httponly=False,
        samesite="Lax",
        path="/",
    )
    return resp


@app.route("/api/auth/admin/login", methods=["POST"])
def api_admin_login():
    data = request.get_json(silent=True) or {}
    identity = (data.get("identity") or "").strip()
    password = data.get("password") or ""
    if not identity or not password:
        return jsonify({"success": False, "error": "Admin ID/email and password are required."}), 400

    # Strictly enforce Admin role separation
    admin = _find_user_by_identity(identity, role="admin")
    if not admin:
        any_user = _find_user_by_identity(identity)
        if any_user and any_user.get("role") == "student":
            _append_audit(identity, "student", "ADMIN_LOGIN_BLOCKED", "Student attempted login via Admin window")
            return jsonify({
                "success": False,
                "error": "Access denied: Student accounts cannot sign in via the Admin Console. Please use the Student Login window.",
            }), 403
        _append_audit(identity, "admin", "ADMIN_LOGIN_FAILED", "Unknown admin identity")
        return jsonify({"success": False, "error": "Invalid administrator credentials."}), 401

    if not check_password_hash(admin["password_hash"], password):
        _append_audit(admin["email"], "admin", "ADMIN_LOGIN_FAILED", "Wrong admin password")
        return jsonify({"success": False, "error": "Invalid administrator credentials."}), 401

    users_db = drive_db.read_json("users.json")
    for u in users_db["users"]:
        if u["id"] == admin["id"]:
            u["last_login"] = utc_now()
            admin = u
            break
    drive_db.write_json("users.json", users_db, async_drive=True)
    _append_audit(admin["email"], "admin", "ADMIN_LOGIN_SUCCESS", "Admin signed into Command Center")

    token = serializer.dumps({"uid": admin["id"], "role": "admin", "username": admin["username"]})
    resp = make_response(jsonify({
        "success": True,
        "user": _sanitize_user(admin),
        "redirect": "/admin",
    }))
    resp.set_cookie(
        ADMIN_COOKIE,
        token,
        max_age=12 * 3600,
        httponly=True,
        samesite="Lax",
        path="/",
    )
    return resp


@app.route("/api/auth/logout", methods=["POST"])
def api_logout():
    data = request.get_json(silent=True) or {}
    scope = data.get("scope", "all")  # 'student', 'admin', or 'all'
    resp = make_response(jsonify({"success": True, "scope": scope}))
    if scope in ("student", "all"):
        resp.delete_cookie(STUDENT_COOKIE, path="/")
    if scope in ("admin", "all"):
        resp.delete_cookie(ADMIN_COOKIE, path="/")
    return resp


# ---------------------------------------------------------------------------
# Cookie Consent & Privacy Governance APIs
# ---------------------------------------------------------------------------
@app.route("/api/privacy/consent", methods=["POST"])
def api_save_consent():
    data = request.get_json(silent=True) or {}
    now = utc_now()
    consent_obj = {
        "essential": True,
        "functional": bool(data.get("functional", False)),
        "analytics": bool(data.get("analytics", False)),
        "updated_at": now,
    }
    actor_user = get_current_student() or get_current_admin()
    if actor_user:
        users_db = drive_db.read_json("users.json")
        for u in users_db["users"]:
            if u["id"] == actor_user["id"]:
                u["cookie_consent"] = consent_obj
                break
        drive_db.write_json("users.json", users_db, async_drive=True)

    consents_db = drive_db.read_json("consents.json")
    consents_db["records"].insert(0, {
        "id": "cns-" + uuid.uuid4().hex[:8],
        "user_id": actor_user["id"] if actor_user else "anonymous",
        "email": actor_user["email"] if actor_user else "visitor",
        **consent_obj,
        "source": "cookie_banner",
    })
    consents_db["records"] = consents_db["records"][:300]
    drive_db.write_json("consents.json", consents_db, async_drive=True)

    resp = make_response(jsonify({"success": True, "consent": consent_obj}))
    resp.set_cookie(
        CONSENT_COOKIE,
        json.dumps(consent_obj),
        max_age=180 * 24 * 3600,
        httponly=False,
        samesite="Lax",
        path="/",
    )
    if not consent_obj["functional"]:
        resp.delete_cookie(THEME_COOKIE, path="/")
    return resp


@app.route("/api/privacy/theme", methods=["POST"])
def api_set_theme():
    data = request.get_json(silent=True) or {}
    theme = "light" if data.get("theme") == "light" else "dark"
    consent = get_consent_from_cookie()
    resp = make_response(jsonify({"success": True, "theme": theme, "persisted_cookie": consent["functional"]}))
    if consent["functional"]:
        resp.set_cookie(THEME_COOKIE, theme, max_age=180 * 24 * 3600, httponly=False, samesite="Lax", path="/")
    return resp


@app.route("/api/privacy/export-my-data", methods=["GET"])
@student_or_admin_required
def api_export_my_data():
    user = get_current_student() or get_current_admin()
    progress_db = drive_db.read_json("progress.json").get("records", {})
    consents_db = drive_db.read_json("consents.json").get("records", [])
    my_consents = [c for c in consents_db if c.get("user_id") == user["id"]]
    export_payload = {
        "exported_at": utc_now(),
        "storage_backend": "Google Drive 5 TB Vault (CyberAutomation_PLC_Portal_DB)",
        "profile": _sanitize_user(user),
        "learning_progress": progress_db.get(user["id"], {}),
        "cookie_consents": my_consents,
    }
    resp = make_response(json.dumps(export_payload, indent=2))
    resp.headers["Content-Type"] = "application/json"
    resp.headers["Content-Disposition"] = f'attachment; filename="my_cae_data_{user["username"]}.json"'
    return resp


@app.route("/api/privacy/delete-my-account", methods=["DELETE"])
def api_delete_my_account():
    stu = get_current_student()
    if not stu:
        return jsonify({"success": False, "error": "Only signed-in student accounts can self-delete."}), 403

    users_db = drive_db.read_json("users.json")
    users_db["users"] = [u for u in users_db["users"] if u["id"] != stu["id"]]
    drive_db.write_json("users.json", users_db, async_drive=True)

    prog_db = drive_db.read_json("progress.json")
    prog_db.get("records", {}).pop(stu["id"], None)
    drive_db.write_json("progress.json", prog_db, async_drive=True)

    _append_audit(stu["email"], "student", "ACCOUNT_SELF_DELETED", "Student exercised GDPR erasure right")
    resp = make_response(jsonify({"success": True, "message": "Account and progress permanently erased from Google Drive."}))
    resp.delete_cookie(STUDENT_COOKIE, path="/")
    return resp


# ---------------------------------------------------------------------------
# Public & Student Content APIs
# ---------------------------------------------------------------------------
@app.route("/api/public/overview", methods=["GET"])
def api_public_overview():
    kb = _load_kb()
    videos = _load_videos()
    return jsonify({
        "success": True,
        "author": AUTHOR_PROFILE,
        "posts": BLOG_POSTS,
        "training_schedule": kb.get("training_schedule", []),
        "experiment_count": len(kb.get("experiments", [])),
        "experiments_preview": [
            {"id": e["id"], "title": e["title"], "category": e.get("category", "PLC Lab"), "task": e["task"]}
            for e in kb.get("experiments", [])[:8]
        ],
        "videos": videos,
        "opcua_count": len(kb.get("opcua_tags", [])),
        "tia_count": len(kb.get("tia_projects", [])),
        "docs_count": len(kb.get("docs", [])),
    })


@app.route("/api/student/hub", methods=["GET"])
@student_or_admin_required
def api_student_hub():
    user = get_current_student() or get_current_admin()
    kb = _load_kb()
    videos = _load_videos()
    progress_db = drive_db.read_json("progress.json").get("records", {})
    my_progress = progress_db.get(user["id"], {
        "completed_experiments": [],
        "completed_days": [],
        "watched_videos": [],
        "notes": "",
        "updated_at": None,
    })
    announcements = drive_db.read_json("announcements.json").get("items", [])
    return jsonify({
        "success": True,
        "user": _sanitize_user(user),
        "knowledge_base": kb,
        "videos": videos,
        "progress": my_progress,
        "announcements": announcements,
    })


@app.route("/api/student/progress", methods=["POST"])
@student_or_admin_required
def api_save_student_progress():
    user = get_current_student() or get_current_admin()
    data = request.get_json(silent=True) or {}
    prog_db = drive_db.read_json("progress.json")
    records = prog_db.setdefault("records", {})
    existing = records.get(user["id"], {
        "completed_experiments": [],
        "completed_days": [],
        "watched_videos": [],
        "notes": "",
    })
    if "completed_experiments" in data:
        existing["completed_experiments"] = sorted(list({int(x) for x in data["completed_experiments"]}))
    if "completed_days" in data:
        existing["completed_days"] = sorted(list({int(x) for x in data["completed_days"]}))
    if "watched_videos" in data:
        existing["watched_videos"] = list(dict.fromkeys([str(x) for x in data["watched_videos"]]))
    if "notes" in data:
        existing["notes"] = str(data["notes"])[:8000]
    if "quiz_score" in data and data["quiz_score"] is not None:
        existing["quiz_score"] = int(data["quiz_score"])
        existing["quiz_total"] = int(data.get("quiz_total", 5))
    existing["updated_at"] = utc_now()
    records[user["id"]] = existing
    drive_db.write_json("progress.json", prog_db, async_drive=True)
    return jsonify({"success": True, "progress": existing})


# ---------------------------------------------------------------------------
# Admin Command Center APIs
# ---------------------------------------------------------------------------
@app.route("/api/admin/dashboard", methods=["GET"])
@admin_required
def api_admin_dashboard():
    users = [_sanitize_user(u) for u in drive_db.read_json("users.json").get("users", [])]
    progress_records = drive_db.read_json("progress.json").get("records", {})
    audits = drive_db.read_json("audit_logs.json").get("events", [])[:50]
    consents = drive_db.read_json("consents.json").get("records", [])[:50]
    announcements = drive_db.read_json("announcements.json").get("items", [])
    kb = _load_kb()
    videos = _load_videos()

    # Attach completion counts per student
    for u in users:
        p = progress_records.get(u["id"], {})
        u["completed_experiments_count"] = len(p.get("completed_experiments", []))
        u["completed_days_count"] = len(p.get("completed_days", []))
        u["watched_videos_count"] = len(p.get("watched_videos", []))

    return jsonify({
        "success": True,
        "users": users,
        "drive_status": drive_db.get_status(),
        "audit_logs": audits,
        "consents": consents,
        "announcements": announcements,
        "stats": {
            "total_users": len(users),
            "students_count": sum(1 for u in users if u.get("role") == "student"),
            "admins_count": sum(1 for u in users if u.get("role") == "admin"),
            "experiments_count": len(kb.get("experiments", [])),
            "videos_count": len(videos),
            "docs_count": len(kb.get("docs", [])),
        },
    })


@app.route("/api/admin/users", methods=["POST"])
@admin_required
def api_admin_create_user():
    admin = get_current_admin()
    data = request.get_json(silent=True) or {}
    full_name = (data.get("full_name") or "").strip()
    username = (data.get("username") or "").strip().lower()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    role = data.get("role") if data.get("role") in ("student", "admin") else "student"
    batch = (data.get("batch") or "IMMT-2026").strip()
    department = (data.get("department") or "Automation Engineering").strip()

    if not full_name or not username or not email or len(password) < 6:
        return jsonify({"success": False, "error": "Provide full name, username, email, and 6+ char password."}), 400

    users_db = drive_db.read_json("users.json")
    for u in users_db["users"]:
        if u.get("email", "").lower() == email or u.get("username", "").lower() == username:
            return jsonify({"success": False, "error": "Username or email already exists."}), 409

    now = utc_now()
    new_user = {
        "id": ("adm-" if role == "admin" else "stu-") + uuid.uuid4().hex[:8],
        "username": username,
        "email": email,
        "full_name": full_name,
        "role": role,
        "department": department,
        "batch": batch,
        "status": "active",
        "password_hash": generate_password_hash(password, method="scrypt"),
        "created_at": now,
        "last_login": None,
        "cookie_consent": {"essential": True, "functional": True, "analytics": False, "updated_at": now},
    }
    users_db["users"].append(new_user)
    drive_db.write_json("users.json", users_db, async_drive=True)
    _append_audit(admin["email"], "admin", "ADMIN_CREATED_USER", f"Created {role} account: {email}")
    return jsonify({"success": True, "user": _sanitize_user(new_user)}), 201


@app.route("/api/admin/users/<user_id>", methods=["PATCH", "DELETE"])
@admin_required
def api_admin_modify_user(user_id: str):
    admin = get_current_admin()
    users_db = drive_db.read_json("users.json")
    target = next((u for u in users_db["users"] if u["id"] == user_id), None)
    if not target:
        return jsonify({"success": False, "error": "User not found"}), 404

    if request.method == "DELETE":
        if target["id"] == admin["id"]:
            return jsonify({"success": False, "error": "Cannot delete your own active admin account."}), 400
        users_db["users"] = [u for u in users_db["users"] if u["id"] != user_id]
        drive_db.write_json("users.json", users_db, async_drive=True)
        _append_audit(admin["email"], "admin", "ADMIN_DELETED_USER", f"Removed {target['email']}")
        return jsonify({"success": True})

    data = request.get_json(silent=True) or {}
    if "status" in data and data["status"] in ("active", "suspended"):
        if target["id"] == admin["id"] and data["status"] != "active":
            return jsonify({"success": False, "error": "Cannot suspend your own active admin account."}), 400
        target["status"] = data["status"]
    if "batch" in data:
        target["batch"] = str(data["batch"])[:60]
    if "new_password" in data and len(str(data["new_password"])) >= 6:
        target["password_hash"] = generate_password_hash(str(data["new_password"]), method="scrypt")
    drive_db.write_json("users.json", users_db, async_drive=True)
    _append_audit(admin["email"], "admin", "ADMIN_UPDATED_USER", f"Updated user {target['email']}")
    return jsonify({"success": True, "user": _sanitize_user(target)})


@app.route("/api/admin/announcements", methods=["POST"])
@admin_required
def api_admin_add_announcement():
    admin = get_current_admin()
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    body = (data.get("body") or "").strip()
    priority = data.get("priority") if data.get("priority") in ("normal", "high") else "normal"
    if not title or not body:
        return jsonify({"success": False, "error": "Title and body are required."}), 400

    ann_db = drive_db.read_json("announcements.json")
    item = {
        "id": "ann-" + uuid.uuid4().hex[:6],
        "title": title,
        "body": body,
        "priority": priority,
        "author": admin["full_name"],
        "created_at": utc_now(),
    }
    ann_db.setdefault("items", []).insert(0, item)
    drive_db.write_json("announcements.json", ann_db, async_drive=True)
    _append_audit(admin["email"], "admin", "ANNOUNCEMENT_POSTED", title)
    return jsonify({"success": True, "item": item}), 201


@app.route("/api/admin/drive/sync", methods=["POST"])
@admin_required
def api_admin_drive_sync():
    admin = get_current_admin()
    res = drive_db.sync_all_now()
    _append_audit(admin["email"], "admin", "DRIVE_MANUAL_SYNC", "Forced full Drive sync & quota check")
    return jsonify({"success": True, **res, "drive_status": drive_db.get_status()})


@app.route("/api/admin/drive/backup", methods=["POST"])
@admin_required
def api_admin_drive_backup():
    admin = get_current_admin()
    snap = drive_db.create_backup_snapshot()
    _append_audit(admin["email"], "admin", "DRIVE_BACKUP_CREATED", f"Snapshot {snap.get('snapshot')} -> {snap.get('drive_id')}")
    return jsonify({"success": True, **snap})


@app.route("/api/admin/drive/upload-resource", methods=["POST"])
@admin_required
def api_admin_upload_resource():
    admin = get_current_admin()
    if "file" not in request.files:
        return jsonify({"success": False, "error": "No file provided."}), 400
    f = request.files["file"]
    if not f or not f.filename:
        return jsonify({"success": False, "error": "Empty filename."}), 400
    from werkzeug.utils import secure_filename
    fname = secure_filename(f.filename)
    if not fname:
        return jsonify({"success": False, "error": "Invalid filename."}), 400

    docs_dir = os.path.join(BASE_DIR, "static", "docs")
    os.makedirs(docs_dir, exist_ok=True)
    dst = os.path.join(docs_dir, fname)
    f.save(dst)
    label = (request.form.get("label") or fname).strip()
    drive_id = drive_db.upload_asset("docs", dst)

    kb_path = os.path.join(DATA_DIR, "plc_knowledge_base.json")
    kb = _load_kb()
    docs = kb.setdefault("docs", [])
    docs = [d for d in docs if d.get("filename") != fname]
    docs.insert(0, {
        "filename": fname,
        "label": label,
        "size_kb": round(os.path.getsize(dst) / 1024, 1),
        "url": f"/static/docs/{fname}",
        "drive_id": drive_id,
    })
    kb["docs"] = docs
    with open(kb_path, "w", encoding="utf-8") as kf:
        json.dump(kb, kf, indent=2, ensure_ascii=False)

    _append_audit(admin["email"], "admin", "DRIVE_RESOURCE_UPLOADED", f"Uploaded {fname} -> Drive ID {drive_id}")
    return jsonify({"success": True, "filename": fname, "drive_id": drive_id})


@app.route("/api/admin/surveillance", methods=["GET"])
@admin_required
def api_admin_surveillance():
    uptime_sec = int(time.time() - SERVER_STARTED_AT)
    audits = drive_db.read_json("audit_logs.json").get("events", [])
    alerts = [
        e for e in audits
        if "FAILED" in e.get("action", "") or "BLOCKED" in e.get("action", "") or "DELETED" in e.get("action", "")
    ][:20]
    users = drive_db.read_json("users.json").get("users", [])
    return jsonify({
        "success": True,
        "server": {
            "status": "ONLINE",
            "started_at": SERVER_STARTED_ISO,
            "uptime_seconds": uptime_sec,
            "total_requests": TRAFFIC_STATS["total_requests"],
            "status_counts": TRAFFIC_STATS["status_counts"],
            "security_alerts_count": TRAFFIC_STATS["security_alerts"],
            "route_hits": TRAFFIC_STATS["route_hits"],
        },
        "recent_requests": list(RECENT_REQUESTS),
        "security_alerts": alerts,
        "active_accounts": sum(1 for u in users if u.get("status") == "active"),
        "suspended_accounts": sum(1 for u in users if u.get("status") != "active"),
        "repo": _get_git_repo_status(),
        "drive_status": drive_db.get_status(),
    })


@app.route("/api/health", methods=["GET"])
def api_health():
    return jsonify({
        "status": "ok",
        "timestamp": utc_now(),
        "uptime_seconds": int(time.time() - SERVER_STARTED_AT),
        "drive_folder": drive_db.get_status().get("root_folder_id"),
    })


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5050))
    host = "0.0.0.0" if "PORT" in os.environ else "127.0.0.1"
    print("=" * 72)
    print("Cyber Automation & CSIR-IMMT PLC/SCADA Multi-Layer Portal")
    print(f"Starting Flask server on http://{host}:{port}")
    print(f"  Public Portal : http://{host}:{port}/")
    print(f"  Student Login : http://{host}:{port}/login/student")
    print(f"  Admin Login   : http://{host}:{port}/login/admin")
    print(f"  Privacy Center: http://{host}:{port}/privacy")
    print("=" * 72)
    app.run(host=host, port=port, debug=False, threaded=True)
