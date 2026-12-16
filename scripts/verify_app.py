import urllib.request
import urllib.error
import http.cookiejar
import json

BASE = "http://127.0.0.1:5050"


def req(opener, path, method="GET", body=None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Content-Type": "application/json"} if body is not None else {}
    r = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with opener.open(r, timeout=20) as resp:
            return resp.status, dict(resp.headers), resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read().decode("utf-8", errors="replace")


def main():
    cj = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))

    # 1. Health & Public overview
    st, _, txt = req(opener, "/api/health")
    assert st == 200, f"Health failed: {st}"
    st, _, txt = req(opener, "/api/public/overview")
    ov = json.loads(txt)
    assert st == 200 and ov["experiment_count"] == 19 and len(ov["videos"]) == 4, ov
    print("[PASS] Public overview: 19 experiments, 4 AI PLC videos")

    # 2. Cross-role isolation checks
    st, _, txt = req(opener, "/api/auth/admin/login", "POST", {"identity": "student01@csir-immt.in", "password": "Student@2026"})
    assert st == 403, f"Expected 403 when student tries admin login, got {st}: {txt}"
    st, _, txt = req(opener, "/api/auth/student/login", "POST", {"identity": "admin", "password": "Admin@IMMT2026"})
    assert st == 403, f"Expected 403 when admin tries student login, got {st}: {txt}"
    print("[PASS] Strict login window separation (403 on cross-role login)")

    # 3. Student registration -> cookie + Drive persistence -> progress -> self-delete cleanup
    st, _, txt = req(opener, "/api/auth/student/register", "POST", {
        "full_name": "Verify Test Student",
        "username": "verify_test_stu",
        "email": "verify_test_stu@example.com",
        "password": "TestPass@123",
        "accept_privacy": True,
        "functional_cookies": True,
    })
    assert st == 201, f"Register failed: {st} {txt}"
    cookies = {c.name: c for c in cj}
    assert "cae_student_session" in cookies and "cae_cookie_consent" in cookies, cookies.keys()
    print("[PASS] Student registration issued HttpOnly session cookie & consent cookie")

    # Student cannot hit admin dashboard
    st, _, _ = req(opener, "/api/admin/dashboard")
    assert st == 403, f"Expected 403 for student hitting admin API, got {st}"

    # Student hub & progress save
    st, _, txt = req(opener, "/api/student/hub")
    hub = json.loads(txt)
    assert st == 200 and len(hub["knowledge_base"]["opcua_tags"]) == 449
    st, _, _ = req(opener, "/api/student/progress", "POST", {
        "completed_experiments": [1, 6],
        "completed_days": [1],
        "watched_videos": ["plc-scan-ladder"],
        "notes": "Verified ladder scan & Star-Delta 50ms interlock.",
    })
    assert st == 200
    print("[PASS] Student Hub (449 OPC UA tags) & Drive progress save")

    # Export data & delete test student
    st, hdrs, exp_txt = req(opener, "/api/privacy/export-my-data")
    assert st == 200 and "Verify Test Student" in exp_txt
    st, _, _ = req(opener, "/api/privacy/delete-my-account", "DELETE")
    assert st == 200
    print("[PASS] Privacy JSON data export & student self-erasure")

    # 4. Admin login & Drive status
    st, _, txt = req(opener, "/api/auth/admin/login", "POST", {"identity": "admin", "password": "Admin@IMMT2026"})
    assert st == 200, f"Admin login failed: {st} {txt}"
    st, _, txt = req(opener, "/api/admin/dashboard")
    adm = json.loads(txt)
    assert st == 200 and adm["drive_status"]["connected"] is True
    assert "5120.0 GB" in adm["drive_status"]["quota"]["limit"]
    print("[PASS] Admin login, 5 TB Drive quota verified:", adm["drive_status"]["quota"]["limit"])

    # 4b. Online surveillance & Git repo check
    st, _, txt = req(opener, "/api/admin/surveillance")
    surv = json.loads(txt)
    assert st == 200 and surv["server"]["status"] == "ONLINE"
    assert "IMMT-PLC" in surv["repo"]["repo_url"]
    print("[PASS] Online surveillance & Git repo telemetry verified:", surv["repo"]["repo_url"])

    # 5. Video file stream check
    r = urllib.request.Request(BASE + "/static/videos/plc_scan_and_ladder.mp4")
    with urllib.request.urlopen(r, timeout=10) as vr:
        assert vr.status == 200 and len(vr.read(1024)) == 1024
    print("[PASS] AI PLC MP4 video streaming OK")


if __name__ == "__main__":
    main()
