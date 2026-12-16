# Cyber Automation & CSIR-IMMT PLC/SCADA Multi-Layer Portal

Multi-layer industrial automation learning platform built from the CSIR-IMMT 5-Day PLC & SCADA Training Plan, 19 Static Kit PLC experiments, S7-1500 OPC UA NodeSet (`449` tags), TIA Portal v19 project archive (`27` projects), lab PDFs, PID tuning simulator, and narrated AI PLC training videos — with separated Student and Admin login windows, HTTP cookie consent governance, and persistent storage on your **5 TB Google Drive**.

## Quick Start

```powershell
cd "d:\Dibya Jyoti Practice\heart of life"
python app.py
```

Or double-click `start_portal.bat`.

## Portal Layers & URLs

- **Public Portal**: `http://127.0.0.1:5050/`
- **Student Login / Register Window**: `http://127.0.0.1:5050/login/student`
- **Student Learning Hub**: `http://127.0.0.1:5050/student`
- **Admin Login Window**: `http://127.0.0.1:5050/login/admin`
- **Admin Command Center**: `http://127.0.0.1:5050/admin`
- **Privacy & Cookie Governance Center**: `http://127.0.0.1:5050/privacy`

## Default Accounts (Stored Scrypt-Hashed on Google Drive)

- **Admin**: `admin` (or `sahoodebuna78@gmail.com`) / `Admin@IMMT2026`
- **Demo Student**: `student01@csir-immt.in` / `Student@2026`

## Google Drive 5 TB Storage Structure (`CyberAutomation_PLC_Portal_DB`)

- `db/`: `users.json`, `progress.json`, `consents.json`, `audit_logs.json`, `announcements.json`
- `videos/`: 4 AI-narrated 720p MP4 PLC & SCADA lessons
- `docs/`: 7 CSIR-IMMT lab PDFs (plus any resources uploaded from `/admin`)
- `backups/`: Timestamped JSON snapshots created from `/admin`

## Online Surveillance, CI & Cloud Hosting (`P-Dibya/IMMT-PLC`)

- **Admin Online Surveillance Tab (`/admin` -> `🛰️ Online Surveillance`)**: Live server uptime, HTTP status/traffic monitor, failed-login & `403` intrusion alert stream, 5 TB Drive sync heartbeat, and Git repository status.
- **GitHub Actions Surveillance (`.github/workflows/surveillance.yml`)**: Runs automated health, knowledge-base, and role-isolation checks on every push and every 6 hours.
- **Cloud Deployment (`Procfile`, `render.yaml`)**: Ready for Render/Railway/Gunicorn deployment via `gunicorn -w 2 --threads 4 -b 0.0.0.0:$PORT app:app` with `/api/health` check.

