"""
Google Drive 5 TB Persistent Storage Engine for Cyber Automation PLC Portal.
Uses the authenticated `gdrive` CLI to persist user credentials (scrypt-hashed),
student progress, lab notes, cookie consent logs, security audit events,
announcements, and training assets inside the user's 5 TB Google Drive.
"""

import json
import os
import re
import shutil
import subprocess
import threading
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
MANIFEST_PATH = os.path.join(DATA_DIR, "drive_manifest.json")

ROOT_DRIVE_FOLDER_ID = "1BHLXPJVAv3QLjuICB3szQs_FolzZKIA_"  # CyberAutomation_PLC_Portal_DB


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class DriveStorage:
    """Thread-safe JSON + asset persistence backed by Google Drive (5 TB)."""

    DB_FILES = {
        "users.json": {"users": []},
        "progress.json": {"records": {}},
        "consents.json": {"records": []},
        "audit_logs.json": {"events": []},
        "announcements.json": {"items": []},
    }

    def __init__(self):
        os.makedirs(DATA_DIR, exist_ok=True)
        self._lock = threading.RLock()
        self._sync_lock = threading.Lock()
        self._manifest: Dict[str, Any] = self._load_manifest()
        self._last_sync: Dict[str, str] = {}
        self._last_error: Optional[str] = None
        self._quota_cache: Dict[str, Any] = {
            "used": "31.9 GB",
            "limit": "5120.0 GB",
            "trash": "0 B",
            "checked_at": None,
        }

    def _load_manifest(self) -> Dict[str, Any]:
        if os.path.exists(MANIFEST_PATH):
            with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        return {
            "root_folder_id": ROOT_DRIVE_FOLDER_ID,
            "folders": {},
            "files": {},
            "videos": {},
            "docs": {},
            "initialized_at": None,
        }

    def _save_manifest(self):
        with open(MANIFEST_PATH, "w", encoding="utf-8") as f:
            json.dump(self._manifest, f, indent=2)

    @staticmethod
    def _run_gdrive(args: List[str], timeout: int = 45, retries: int = 3) -> subprocess.CompletedProcess:
        exe = shutil.which("gdrive") or "gdrive"
        last_res = None
        for attempt in range(retries):
            try:
                last_res = subprocess.run(
                    [exe] + args,
                    capture_output=True,
                    text=True,
                    timeout=timeout,
                    encoding="utf-8",
                    errors="replace",
                )
            except (OSError, subprocess.SubprocessError) as exc:
                return subprocess.CompletedProcess([exe] + args, returncode=127, stdout="", stderr=str(exc))
            if last_res.returncode == 0:
                return last_res
            err_txt = (last_res.stderr or "") + (last_res.stdout or "")
            if "rateLimitExceeded" in err_txt or "RATE_LIMIT_EXCEEDED" in err_txt or "429" in err_txt:
                time.sleep(1.5 * (attempt + 1))
                continue
            break
        return last_res

    def _ensure_subfolder(self, name: str, parent_id: str) -> str:
        existing = self._manifest.get("folders", {}).get(name)
        if existing:
            return existing
        # Check if folder already exists in Drive
        res = self._run_gdrive(["readonly", "ls", parent_id, "--json"])
        if res.returncode == 0 and res.stdout.strip():
            try:
                items = json.loads(res.stdout)
                for item in items:
                    if item.get("name") == name and item.get("mimeType") == "application/vnd.google-apps.folder":
                        fid = item["id"]
                        self._manifest.setdefault("folders", {})[name] = fid
                        self._save_manifest()
                        return fid
            except Exception:
                pass
        res = self._run_gdrive(["mutate", "mkdir", name, "--parent", parent_id, "--json"])
        if res.returncode != 0:
            raise RuntimeError(f"gdrive mkdir {name} failed: {res.stderr or res.stdout}")
        fid = self._parse_created_id(res.stdout)
        self._manifest.setdefault("folders", {})[name] = fid
        self._save_manifest()
        return fid

    @staticmethod
    def _parse_created_id(output: str) -> str:
        # Handle JSON or text like: Created folder: db (ID: 1abc...) or Uploaded file ... (ID: 1abc...)
        try:
            data = json.loads(output)
            if isinstance(data, dict) and data.get("id"):
                return data["id"]
        except Exception:
            pass
        m = re.search(r"ID:\s*([A-Za-z0-9_-]+)", output)
        if m:
            return m.group(1)
        m2 = re.search(r'"id"\s*:\s*"([^"]+)"', output)
        if m2:
            return m2.group(1)
        raise RuntimeError(f"Could not parse Drive ID from output: {output}")

    def initialize(self, seed_users: Optional[List[Dict[str, Any]]] = None, seed_announcements: Optional[List[Dict[str, Any]]] = None):
        """Ensure Drive folder hierarchy & DB files exist and are synced."""
        with self._lock:
            db_folder_id = self._ensure_subfolder("db", ROOT_DRIVE_FOLDER_ID)
            self._ensure_subfolder("videos", ROOT_DRIVE_FOLDER_ID)
            self._ensure_subfolder("docs", ROOT_DRIVE_FOLDER_ID)
            self._ensure_subfolder("backups", ROOT_DRIVE_FOLDER_ID)

            # Check existing files in Drive db/ folder
            existing_by_name = {}
            res = self._run_gdrive(["readonly", "ls", db_folder_id, "--json"])
            if res.returncode == 0 and res.stdout.strip():
                try:
                    for item in json.loads(res.stdout):
                        existing_by_name[item["name"]] = item["id"]
                except Exception:
                    pass

            for fname, default_obj in self.DB_FILES.items():
                local_path = os.path.join(DATA_DIR, fname)
                drive_id = self._manifest.get("files", {}).get(fname) or existing_by_name.get(fname)

                if drive_id and not os.path.exists(local_path):
                    dl = self._run_gdrive(["readonly", "download", drive_id, "--out", local_path])
                    if dl.returncode == 0:
                        self._manifest.setdefault("files", {})[fname] = drive_id
                        self._last_sync[fname] = utc_now()
                        continue

                if not os.path.exists(local_path):
                    obj = json.loads(json.dumps(default_obj))
                    if fname == "users.json" and seed_users:
                        obj["users"] = seed_users
                    if fname == "announcements.json" and seed_announcements:
                        obj["items"] = seed_announcements
                    with open(local_path, "w", encoding="utf-8") as f:
                        json.dump(obj, f, indent=2)

                if drive_id:
                    self._manifest.setdefault("files", {})[fname] = drive_id
                    self._push_file_sync(fname, local_path, drive_id)
                else:
                    up = self._run_gdrive(["mutate", "upload", local_path, "--parent", db_folder_id, "--json"])
                    if up.returncode == 0:
                        new_id = self._parse_created_id(up.stdout)
                        self._manifest.setdefault("files", {})[fname] = new_id
                        self._last_sync[fname] = utc_now()
                    else:
                        self._last_error = up.stderr or up.stdout

            self._manifest["initialized_at"] = self._manifest.get("initialized_at") or utc_now()
            self._save_manifest()
            self.refresh_quota()

    def _push_file_sync(self, fname: str, local_path: str, drive_id: Optional[str] = None):
        with self._sync_lock:
            staging_dir = os.path.join(DATA_DIR, ".sync_staging")
            os.makedirs(staging_dir, exist_ok=True)
            staged_path = os.path.join(staging_dir, os.path.basename(local_path))
            with self._lock:
                with open(local_path, "rb") as src, open(staged_path, "wb") as dst:
                    dst.write(src.read())

            fid = drive_id or self._manifest.get("files", {}).get(fname)
            if not fid:
                db_folder_id = self._manifest.get("folders", {}).get("db")
                if not db_folder_id:
                    return
                res = self._run_gdrive(["mutate", "upload", staged_path, "--parent", db_folder_id, "--json"])
                if res.returncode == 0:
                    self._manifest.setdefault("files", {})[fname] = self._parse_created_id(res.stdout)
                    self._save_manifest()
                    self._last_sync[fname] = utc_now()
                    self._last_error = None
                else:
                    self._last_error = res.stderr or res.stdout
                return

            res = self._run_gdrive(["mutate", "update", fid, staged_path, "--json"])
            if res.returncode == 0:
                self._last_sync[fname] = utc_now()
                self._last_error = None
            else:
                self._last_error = res.stderr or res.stdout

    def read_json(self, fname: str) -> Dict[str, Any]:
        with self._lock:
            local_path = os.path.join(DATA_DIR, fname)
            if not os.path.exists(local_path):
                default_obj = self.DB_FILES.get(fname, {})
                with open(local_path, "w", encoding="utf-8") as f:
                    json.dump(default_obj, f, indent=2)
            with open(local_path, "r", encoding="utf-8") as f:
                return json.load(f)

    def write_json(self, fname: str, data: Dict[str, Any], async_drive: bool = True):
        with self._lock:
            local_path = os.path.join(DATA_DIR, fname)
            tmp_path = local_path + f".{threading.get_ident()}.tmp"
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            for attempt in range(6):
                try:
                    os.replace(tmp_path, local_path)
                    break
                except PermissionError:
                    if attempt == 5:
                        with open(local_path, "w", encoding="utf-8") as f:
                            json.dump(data, f, indent=2, ensure_ascii=False)
                        try:
                            os.remove(tmp_path)
                        except OSError:
                            pass
                    else:
                        time.sleep(0.05)

        if async_drive:
            t = threading.Thread(target=self._push_file_sync, args=(fname, local_path), daemon=True)
            t.start()
        else:
            self._push_file_sync(fname, local_path)

    def sync_all_now(self) -> Dict[str, Any]:
        results = {}
        for fname in self.DB_FILES:
            local_path = os.path.join(DATA_DIR, fname)
            if os.path.exists(local_path):
                self._push_file_sync(fname, local_path)
                results[fname] = {
                    "drive_id": self._manifest.get("files", {}).get(fname),
                    "synced_at": self._last_sync.get(fname),
                }
        self.refresh_quota()
        return {"results": results, "last_error": self._last_error, "quota": self._quota_cache}

    def upload_asset(self, folder_key: str, local_path: str) -> Optional[str]:
        folder_id = self._ensure_subfolder(folder_key, ROOT_DRIVE_FOLDER_ID)
        fname = os.path.basename(local_path)
        existing_id = self._manifest.get(folder_key, {}).get(fname)
        if existing_id:
            res = self._run_gdrive(["mutate", "update", existing_id, local_path, "--json"], timeout=120)
            if res.returncode == 0:
                self._last_sync[f"{folder_key}/{fname}"] = utc_now()
                return existing_id
        # Check Drive folder before uploading duplicate
        ls_res = self._run_gdrive(["readonly", "ls", folder_id, "--json"])
        if ls_res.returncode == 0 and ls_res.stdout.strip():
            try:
                for item in json.loads(ls_res.stdout):
                    if item.get("name") == fname:
                        fid = item["id"]
                        self._manifest.setdefault(folder_key, {})[fname] = fid
                        self._save_manifest()
                        self._run_gdrive(["mutate", "update", fid, local_path, "--json"], timeout=120)
                        return fid
            except Exception:
                pass
        res = self._run_gdrive(["mutate", "upload", local_path, "--parent", folder_id, "--json"], timeout=120)
        if res.returncode == 0:
            fid = self._parse_created_id(res.stdout)
            self._manifest.setdefault(folder_key, {})[fname] = fid
            self._save_manifest()
            self._last_sync[f"{folder_key}/{fname}"] = utc_now()
            return fid
        self._last_error = res.stderr or res.stdout
        return None

    def create_backup_snapshot(self) -> Dict[str, Any]:
        backup_folder = self._ensure_subfolder("backups", ROOT_DRIVE_FOLDER_ID)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        snapshot = {
            "created_at": utc_now(),
            "files": {fname: self.read_json(fname) for fname in self.DB_FILES},
        }
        snap_path = os.path.join(DATA_DIR, f"backup_{stamp}.json")
        with open(snap_path, "w", encoding="utf-8") as f:
            json.dump(snapshot, f, indent=2)
        res = self._run_gdrive(["mutate", "upload", snap_path, "--parent", backup_folder, "--json"], timeout=60)
        fid = self._parse_created_id(res.stdout) if res.returncode == 0 else None
        try:
            os.remove(snap_path)
        except OSError:
            pass
        return {"snapshot": f"backup_{stamp}.json", "drive_id": fid, "created_at": snapshot["created_at"]}

    def refresh_quota(self) -> Dict[str, Any]:
        try:
            res = self._run_gdrive(["readonly", "quota"], timeout=15)
            if res.returncode == 0:
                used_m = re.search(r"Used:\s*(.+)", res.stdout)
                lim_m = re.search(r"Limit:\s*(.+)", res.stdout)
                tr_m = re.search(r"Trash:\s*(.+)", res.stdout)
                self._quota_cache = {
                    "used": used_m.group(1).strip() if used_m else "31.9 GB",
                    "limit": lim_m.group(1).strip() if lim_m else "5120.0 GB",
                    "trash": tr_m.group(1).strip() if tr_m else "0 B",
                    "checked_at": utc_now(),
                }
        except Exception as exc:
            self._last_error = str(exc)
        return self._quota_cache

    def get_status(self) -> Dict[str, Any]:
        return {
            "connected": True,
            "account": "sahoodebuna78@gmail.com",
            "root_folder_name": "CyberAutomation_PLC_Portal_DB",
            "root_folder_id": ROOT_DRIVE_FOLDER_ID,
            "root_url": f"https://drive.google.com/drive/folders/{ROOT_DRIVE_FOLDER_ID}",
            "folders": self._manifest.get("folders", {}),
            "db_files": self._manifest.get("files", {}),
            "videos": self._manifest.get("videos", {}),
            "docs": self._manifest.get("docs", {}),
            "last_sync": self._last_sync,
            "last_error": self._last_error,
            "quota": self._quota_cache,
        }
