"""Live end-to-end audit verification script for GenomeAI Activity Logging."""
import json
import requests

BASE_URL = "http://127.0.0.1:8000"
FIXTURE_HEADERS = {"X-GenomeAI-Test-Fixture": "true"}

def test_live_workflow():
    print("=== 1. Live Login as Suhani (Test Fixture Flagged) ===")
    resp_login = requests.post(
        f"{BASE_URL}/api/auth/login",
        json={"email": "suhanikeni4312@gmail.com", "password": "12345678"},
        headers=FIXTURE_HEADERS,
    )
    assert resp_login.status_code == 200, f"Login failed: {resp_login.text}"
    token_suhani = resp_login.json()["access_token"]
    headers_suhani = {"Authorization": f"Bearer {token_suhani}", **FIXTURE_HEADERS}
    print("Login Status: 200 OK")

    print("\n=== 2. Verify Operational Activity Logs for Suhani (Lab 1) ===")
    resp_logs = requests.get(f"{BASE_URL}/api/activity-logs?page=1&limit=10", headers=headers_suhani)
    assert resp_logs.status_code == 200
    data_logs = resp_logs.json()
    print("Total Operational Logs in Lab 1:", data_logs["total"])
    for item in data_logs["logs"][:5]:
        print(f" - [{item['created_at']}] {item['action_type']} by {item['actor_name']} ({item['actor_email']}) | synthetic={item.get('is_synthetic')} | source={item.get('source_type')}")

    # Ensure Dr. Sarah Jenkins is NOT in operational logs
    jenkins_found = any("Jenkins" in (item.get("actor_name") or "") or "admin@genomeai.lab" in (item.get("actor_email") or "") for item in data_logs["logs"])
    print("Is Dr. Sarah Jenkins in operational logs?", jenkins_found)
    assert not jenkins_found, "Dr. Sarah Jenkins must not appear in operational logs!"

    # Ensure Alex Vance is NOT in operational logs (Alex Vance is a demo account)
    alex_found = any("Alex" in (item.get("actor_name") or "") or "tech@genomeai.lab" in (item.get("actor_email") or "") for item in data_logs["logs"])
    print("Is Alex Vance in operational logs?", alex_found)
    assert not alex_found, "Alex Vance must not appear in operational logs without include_synthetic=true!"

    print("\n=== 3. Verify Synthetic Logs with include_synthetic=true ===")
    resp_all = requests.get(f"{BASE_URL}/api/activity-logs?page=1&limit=5&include_synthetic=true", headers=headers_suhani)
    data_all = resp_all.json()
    print("Total All Logs (inc synthetic) in Lab 1:", data_all["total"])
    assert data_all["total"] > data_logs["total"]

    print("\n=== 4. Test User Logout ===")
    resp_logout = requests.post(f"{BASE_URL}/api/auth/logout", headers=headers_suhani)
    assert resp_logout.status_code == 200
    print("Logout Status: 200 OK")

    print("\n=== 5. Test Invalid Login Attempt ===")
    resp_fail = requests.post(
        f"{BASE_URL}/api/auth/login",
        json={"email": "suhanikeni4312@gmail.com", "password": "wrongpassword123"},
        headers=FIXTURE_HEADERS,
    )
    print("Failed Login Status (Expected 401):", resp_fail.status_code)
    assert resp_fail.status_code == 401

    print("\n=== 6. Re-login as Suhani to verify failed login & logout in logs ===")
    resp_login2 = requests.post(
        f"{BASE_URL}/api/auth/login",
        json={"email": "suhanikeni4312@gmail.com", "password": "12345678"},
        headers=FIXTURE_HEADERS,
    )
    assert resp_login2.status_code == 200
    token2 = resp_login2.json()["access_token"]
    headers2 = {"Authorization": f"Bearer {token2}", **FIXTURE_HEADERS}

    resp_verify = requests.get(f"{BASE_URL}/api/activity-logs?page=1&limit=6&include_synthetic=true", headers=headers2)
    logs2 = resp_verify.json()["logs"]
    print("Recent activities at top of log (including test fixtures):")
    for item in logs2[:5]:
        print(f" - [{item['created_at']}] {item['action_type']} by {item['actor_name']} ({item['actor_email']}) [status={item['status']}]")

    actions = [item["action_type"] for item in logs2[:5]]
    print("Recent actions sequence:", actions)
    assert "LOGIN_SUCCESS" in actions, "Expected LOGIN_SUCCESS in recent actions"
    assert "LOGIN_FAILED" in actions, "Expected LOGIN_FAILED in recent actions"
    assert "LOGOUT" in actions, "Expected LOGOUT in recent actions"

    print("\n=== 7. Verify Sanitization of Metadata ===")
    fail_log = next(item for item in logs2 if item["action_type"] == "LOGIN_FAILED")
    meta_str = str(fail_log.get("metadata") or {})
    assert "wrongpassword" not in meta_str, "Password must not be stored in metadata!"
    print("Failed log metadata is sanitized:", fail_log.get("metadata"))

    print("\n=== 8. Verify Demo User Attribution (Alex Vance) ===")
    resp_tech = requests.post(
        f"{BASE_URL}/api/auth/login",
        json={"email": "tech@genomeai.lab", "password": "tech123"},
        headers=FIXTURE_HEADERS,
    )
    assert resp_tech.status_code == 200

    # Check that Alex's login is recorded under Alex Vance in test fixtures
    resp_check = requests.get(f"{BASE_URL}/api/activity-logs?page=1&limit=3&include_synthetic=true", headers=headers2)
    latest_event = resp_check.json()["logs"][0]
    print(f"Latest event after tech login: [{latest_event['action_type']}] by {latest_event['actor_name']} ({latest_event['actor_email']})")
    assert latest_event["actor_email"] == "tech@genomeai.lab"
    assert latest_event["actor_name"] == "Alex Vance"
    assert latest_event["is_synthetic"] == True, "Alex Vance must be tagged as synthetic demo data"

    print("\n=== ALL LIVE VERIFICATION CHECKS PASSED PERFECTLY! ===")

if __name__ == "__main__":
    test_live_workflow()
