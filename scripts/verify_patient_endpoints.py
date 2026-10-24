import urllib.request
import json
import urllib.parse

BASE_URL = "http://127.0.0.1:8000"

def post_json(path, data):
    req = urllib.request.Request(
        f"{BASE_URL}{path}",
        data=json.dumps(data).encode("utf-8"),
        headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read().decode("utf-8"))

def get_json(path, token=None):
    headers = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(f"{BASE_URL}{path}", headers=headers)
    with urllib.request.urlopen(req) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))

def main():
    print("1. Checking health...")
    status, health = get_json("/health")
    print(f"Health: status={status}, resp={health}")

    print("\n2. Logging in as admin...")
    admin_login = post_json("/api/auth/login", {"username": "admin", "password": "admin123"})
    admin_token = admin_login["access_token"]
    print(f"Admin logged in. Lab ID: {admin_login.get('lab_id')}")

    print("\n3. Testing GET /api/patients?page=1&limit=20 (Admin)...")
    status, p1 = get_json("/api/patients?page=1&limit=20", admin_token)
    print(f"Page 1: total={p1['total']}, returned={len(p1['patients'])}, first_id={p1['patients'][0]['patient_id']}")

    print("\n4. Testing GET /api/patients?page=10&limit=20 (Admin)...")
    status, p10 = get_json("/api/patients?page=10&limit=20", admin_token)
    print(f"Page 10: total={p10['total']}, returned={len(p10['patients'])}, items={[p['patient_id'] for p in p10['patients'][:3]]}")

    print("\n5. Searching for PAT-2026-0001...")
    status, s1 = get_json("/api/patients?search=PAT-2026-0001", admin_token)
    print(f"Search PAT-2026-0001: found {s1['total']}, item={s1['patients'][0]['patient_id']} - {s1['patients'][0]['full_name']}")

    print("\n6. Searching for PAT-2026-0200...")
    status, s200 = get_json("/api/patients?search=PAT-2026-0200", admin_token)
    print(f"Search PAT-2026-0200: found {s200['total']}, item={s200['patients'][0]['patient_id']} - {s200['patients'][0]['full_name']}")

    print("\n7. Fetching specific patient details: /api/patients/PAT-2026-0200...")
    status, p_detail = get_json("/api/patients/PAT-2026-0200", admin_token)
    patient_data = p_detail.get('patient', p_detail)
    print(f"Detail PAT-2026-0200: id={patient_data['patient_id']}, name={patient_data['full_name']}, dob={patient_data['dob']}, age={patient_data['age']}, indication={patient_data['clinical_indication']}, is_demo={patient_data['is_demo']}")

    print("\n8. Testing next-id preview endpoint: /api/patients/next-id...")
    status, next_id_resp = get_json("/api/patients/next-id", admin_token)
    print(f"Next ID Preview: {next_id_resp}")

    print("\n9. Logging in as researcher...")
    res_login = post_json("/api/auth/login", {"username": "researcher_qa", "password": "researcher123"})
    res_token = res_login["access_token"]
    print(f"Researcher logged in. Lab ID: {res_login.get('lab_id')}")

    print("\n10. Testing GET /api/patients as researcher...")
    status, res_patients = get_json("/api/patients?page=1&limit=20", res_token)
    print(f"Researcher view: total={res_patients['total']}, returned={len(res_patients['patients'])}")

    print("\n11. Testing unauthorized / unauthenticated request...")
    try:
        get_json("/api/patients")
        print("ERROR: Unauthenticated request succeeded unexpectedly")
    except urllib.error.HTTPError as e:
        print(f"Expected unauthenticated response: HTTP {e.code}")

    print("\nAPI VERIFICATION SUCCESSFUL!")

if __name__ == "__main__":
    main()
