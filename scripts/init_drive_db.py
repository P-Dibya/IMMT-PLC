import json
import os
import sys
import uuid
from werkzeug.security import generate_password_hash

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from drive_storage import DriveStorage, utc_now, DATA_DIR, BASE_DIR


def main():
    ds = DriveStorage()
    now = utc_now()

    seed_users = [
        {
            "id": "adm-" + uuid.uuid4().hex[:8],
            "username": "admin",
            "email": "sahoodebuna78@gmail.com",
            "full_name": "Dibyajyoti Sahoo (Admin)",
            "role": "admin",
            "department": "ICS / SCADA Security & PLC Engineering",
            "batch": "CSIR-IMMT Faculty",
            "status": "active",
            "password_hash": generate_password_hash("Admin@IMMT2026", method="scrypt"),
            "created_at": now,
            "last_login": None,
            "cookie_consent": {"essential": True, "functional": True, "analytics": True, "updated_at": now},
        },
        {
            "id": "stu-" + uuid.uuid4().hex[:8],
            "username": "student01",
            "email": "student01@csir-immt.in",
            "full_name": "Aarav Verma",
            "role": "student",
            "department": "Electronics & Instrumentation Engineering",
            "batch": "IMMT-2026-Batch-A",
            "status": "active",
            "password_hash": generate_password_hash("Student@2026", method="scrypt"),
            "created_at": now,
            "last_login": None,
            "cookie_consent": {"essential": True, "functional": True, "analytics": False, "updated_at": now},
        },
        {
            "id": "stu-" + uuid.uuid4().hex[:8],
            "username": "priya_plc",
            "email": "priya.plc@csir-immt.in",
            "full_name": "Priya Mishra",
            "role": "student",
            "department": "Electrical & Automation Engineering",
            "batch": "IMMT-2026-Batch-A",
            "status": "active",
            "password_hash": generate_password_hash("PlcLab@2026", method="scrypt"),
            "created_at": now,
            "last_login": None,
            "cookie_consent": {"essential": True, "functional": True, "analytics": True, "updated_at": now},
        },
    ]

    seed_announcements = [
        {
            "id": "ann-1",
            "title": "Welcome to CSIR-IMMT 5-Day PLC & SCADA Portal",
            "body": "All 19 Static Kit experiments, 449 S7-1500 OPC UA tags, and 4 AI PLC training videos are now live and synced with our 5 TB Google Drive vault.",
            "author": "Dibyajyoti Sahoo (Admin)",
            "created_at": now,
            "priority": "high",
        },
        {
            "id": "ann-2",
            "title": "Exp 06 Star-Delta Interlock Safety Reminder",
            "body": "Verify the 50ms timer deadband between Star contactor K2 (Q0.1) and Delta contactor K3 (Q0.2) in the Student Ladder Simulator before hardware commissioning.",
            "author": "Dibyajyoti Sahoo (Admin)",
            "created_at": now,
            "priority": "normal",
        },
    ]

    print("Initializing Google Drive database folders & JSON tables...")
    ds.initialize(seed_users=seed_users, seed_announcements=seed_announcements)

    # Upload 4 AI PLC Videos to Drive videos/ folder
    vid_dir = os.path.join(BASE_DIR, "static", "videos")
    for fn in sorted(os.listdir(vid_dir)):
        if fn.endswith(".mp4"):
            fid = ds.upload_asset("videos", os.path.join(vid_dir, fn))
            print(f"Uploaded video {fn} -> Drive ID: {fid}")

    # Upload PDF reference docs to Drive docs/ folder
    docs_dir = os.path.join(BASE_DIR, "static", "docs")
    for fn in sorted(os.listdir(docs_dir)):
        if fn.lower().endswith(".pdf"):
            fid = ds.upload_asset("docs", os.path.join(docs_dir, fn))
            print(f"Uploaded doc {fn} -> Drive ID: {fid}")

    # Sync initial audit log entry
    audits = ds.read_json("audit_logs.json")
    audits["events"].append({
        "id": "evt-" + uuid.uuid4().hex[:8],
        "timestamp": utc_now(),
        "actor": "system",
        "role": "admin",
        "action": "DRIVE_DB_INITIALIZED",
        "detail": "Initialized 5 TB Google Drive database, seeded credentials, and uploaded AI PLC videos + lab PDFs.",
    })
    ds.write_json("audit_logs.json", audits, async_drive=False)

    print("Drive Status:", json.dumps(ds.get_status(), indent=2))


if __name__ == "__main__":
    main()
