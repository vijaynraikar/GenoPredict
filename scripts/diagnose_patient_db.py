import sys
import os
sys.path.insert(0, os.path.abspath('.'))

import requests
from backend.services.auth_service import create_access_token
from backend.database.connection import SessionLocal
from backend.database.models import User, Patient, Laboratory, VCFCase

def main():
    db = SessionLocal()
    print("=== DATABASE DIAGNOSIS ===")
    total_patients = db.query(Patient).count()
    total_cases = db.query(VCFCase).count()
    demo_patients = db.query(Patient).filter(Patient.is_demo == True).count()
    lab1_patients = db.query(Patient).filter(Patient.lab_id == 1).count()
    lab1_demo = db.query(Patient).filter(Patient.lab_id == 1, Patient.is_demo == True).count()
    print(f"Total Patients in DB: {total_patients}")
    print(f"Total Cases in DB: {total_cases}")
    print(f"Total Demo Patients: {demo_patients}")
    print(f"Lab 1 Patients: {lab1_patients} (Demo: {lab1_demo})")

    # Check Researcher access
    researcher = db.query(User).filter(User.role == "Researcher", User.lab_id == 1).first()
    if researcher:
        print(f"Researcher User: {researcher.username} (id: {researcher.user_id}, email: {researcher.email}, active: {researcher.is_active})")
        r_token = create_access_token({"sub": str(researcher.user_id), "email": researcher.email, "lab_id": researcher.lab_id, "role": researcher.role})
    else:
        print("No Researcher user in Lab 1")
        r_token = None

    admin = db.query(User).filter(User.username == "admin").first()
    admin_token = create_access_token({"sub": str(admin.user_id), "email": admin.email, "lab_id": admin.lab_id, "role": admin.role})
    print(f"Admin User: {admin.username} (id: {admin.user_id}, email: {admin.email})")

    db.close()

    print("\n=== API ENDPOINT TESTS ===")
    base_url = "http://127.0.0.1:8000"

    # 1. Admin with Bearer header
    try:
        r1 = requests.get(f"{base_url}/api/patients?page=1&limit=5", headers={"Authorization": f"Bearer {admin_token}"})
        print(f"1. Admin with Bearer Token: Status {r1.status_code}")
        if r1.status_code == 200:
            data = r1.json()
            print(f"   Success: {data.get('success')}, Total: {data.get('total')}, Returned: {len(data.get('patients', []))}")
        else:
            print(f"   Error: {r1.text}")
    except Exception as e:
        print(f"1. Connection failed: {e}")

    # 2. Admin with Cookie ONLY
    try:
        r2 = requests.get(f"{base_url}/api/patients?page=1&limit=5", cookies={"genomeai_session": admin_token})
        print(f"2. Admin with Cookie ONLY: Status {r2.status_code}")
        if r2.status_code == 200:
            data = r2.json()
            print(f"   Success: {data.get('success')}, Total: {data.get('total')}, Returned: {len(data.get('patients', []))}")
        else:
            print(f"   Error response: {r2.text}")
    except Exception as e:
        print(f"2. Connection failed: {e}")

    # 3. Researcher with Bearer header
    if r_token:
        try:
            r3 = requests.get(f"{base_url}/api/patients?page=1&limit=5", headers={"Authorization": f"Bearer {r_token}"})
            print(f"3. Researcher with Bearer Token: Status {r3.status_code}")
            if r3.status_code == 200:
                data = r3.json()
                print(f"   Success: {data.get('success')}, Total: {data.get('total')}, Returned: {len(data.get('patients', []))}")
            else:
                print(f"   Error: {r3.text}")
        except Exception as e:
            print(f"3. Connection failed: {e}")

    # 4. No Auth
    try:
        r4 = requests.get(f"{base_url}/api/patients?page=1&limit=5")
        print(f"4. No Auth: Status {r4.status_code} (Expected 401)")
    except Exception as e:
        print(f"4. Connection failed: {e}")

if __name__ == "__main__":
    main()
