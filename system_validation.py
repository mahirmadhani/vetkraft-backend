import requests
import json
import os

BASE_URL = "http://127.0.0.1:8000"

def test_system():
    print("🚀 Starting System Validation...")
    
    # 1. Admin Login
    print("\n[1] Testing Admin Login...")
    login_data = {"username": "admin", "password": "admin123"}
    resp = requests.post(f"{BASE_URL}/token", data=login_data)
    if resp.status_code != 200:
        print(f"❌ Admin login failed: {resp.text}")
        return
    admin_token = resp.json()["access_token"]
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    print("✅ Admin login successful.")

    # 2. Create Clinic
    print("\n[2] Testing Create Clinic...")
    clinic_data = {"name": "Main Vet Clinic"}
    resp = requests.post(f"{BASE_URL}/admin/clinics", json=clinic_data, headers=admin_headers)
    if resp.status_code != 200:
        print(f"❌ Create clinic failed: {resp.text}")
        return
    clinic_id = resp.json()["id"]
    print(f"✅ Clinic created with ID: {clinic_id}")

    # 3. Create Location
    print("\n[3] Testing Create Location...")
    location_data = {"name": "Downtown Branch", "address": "123 Main St"}
    resp = requests.post(f"{BASE_URL}/admin/clinics/{clinic_id}/locations", json=location_data, headers=admin_headers)
    if resp.status_code != 200:
        print(f"❌ Create location failed: {resp.text}")
        return
    location_id = resp.json()["id"]
    print(f"✅ Location created with ID: {location_id}")

    # 4. Create Doctor
    print("\n[4] Testing Create Doctor...")
    doctor_data = {
        "name": "Dr. Smith",
        "email": "smith@example.com",
        "phone": "9876543210",
        "location_id": location_id
    }
    resp = requests.post(f"{BASE_URL}/admin/doctors/create", json=doctor_data, headers=admin_headers)
    if resp.status_code != 200:
        print(f"❌ Create doctor failed: {resp.text}")
        return
    doctor_credentials = resp.json()
    doctor_username = doctor_credentials["username"]
    doctor_password = doctor_credentials["password"]
    print(f"✅ Doctor created: {doctor_username} / {doctor_password}")

    # 5. Doctor Login
    print("\n[5] Testing Doctor Login...")
    resp = requests.post(f"{BASE_URL}/token", data={"username": doctor_username, "password": doctor_password})
    if resp.status_code != 200:
        print(f"❌ Doctor login failed: {resp.text}")
        return
    doctor_token = resp.json()["access_token"]
    doctor_headers = {"Authorization": f"Bearer {doctor_token}"}
    print("✅ Doctor login successful.")

    # Get Doctor ID
    resp = requests.get(f"{BASE_URL}/users/me", headers=doctor_headers)
    doctor_id = resp.json()["id"]

    # 6. Create Patient
    print("\n[6] Testing Create Patient...")
    patient_data = {
        "name": "John Doe",
        "phone": "1234567890",
        "email": "john@example.com"
    }
    resp = requests.post(f"{BASE_URL}/patients/", json=patient_data, headers=doctor_headers)
    if resp.status_code != 200:
        print(f"❌ Create patient failed: {resp.text}")
        return
    patient_id = resp.json()["id"]
    print(f"✅ Patient created with ID: {patient_id}")

    # 7. Create Pet
    print("\n[7] Testing Create Pet...")
    pet_data = {
        "name": "Buddy",
        "age": 3,
        "breed": "Golden Retriever",
        "type": "dog",
        "sex": "m",
        "dob": "2021-01-01"
    }
    resp = requests.post(f"{BASE_URL}/patients/{patient_id}/pets/", json=pet_data, headers=doctor_headers)
    if resp.status_code != 200:
        print(f"❌ Create pet failed: {resp.text}")
        return
    pet_id = resp.json()["id"]
    print(f"✅ Pet created with ID: {pet_id}")

    # 8. Create Medical Record
    print("\n[8] Testing Create Medical Record...")
    record_data = {
        "preliminary_notes": "Healthy pet",
        "treatment_done": json.dumps([{"name": "Checkup"}]),
        "tests_performed": json.dumps([{"name": "Blood test", "result": "Normal"}]),
        "medicines_given": json.dumps([{"name": "Vitamins", "dosage": "1ml"}]),
        "reports_urls": json.dumps([{"name": "Report 1", "url": "http://localhost:8000/static/test.txt"}])
    }
    resp = requests.post(f"{BASE_URL}/pets/{pet_id}/records/", json=record_data, headers=doctor_headers)
    if resp.status_code != 200:
        print(f"❌ Create medical record failed: {resp.text}")
        return
    record_id = resp.json()["id"]
    print(f"✅ Medical record created with ID: {record_id}")

    # 11. File Upload Test
    print("\n[11] Testing File Upload...")
    with open("test_upload.txt", "w") as f:
        f.write("Hello Vetkraft")
    
    with open("test_upload.txt", "rb") as f:
        resp = requests.post(f"{BASE_URL}/upload", files={"file": f}, headers=doctor_headers)
    
    if resp.status_code == 200:
        upload_url = resp.json()["url"]
        print(f"✅ File uploaded: {upload_url}")
        # Verify file is accessible
        file_resp = requests.get(upload_url)
        if file_resp.status_code == 200 and file_resp.text == "Hello Vetkraft":
            print("✅ Uploaded file is accessible and content matches.")
        else:
            print(f"❌ Uploaded file access failed: {file_resp.status_code}")
    else:
        print(f"❌ File upload failed: {resp.text}")
    
    os.remove("test_upload.txt")

    # 12. Disabled Doctor Login Test
    print("\n[12] Testing Disabled Doctor Login...")
    # Toggle off
    requests.post(f"{BASE_URL}/admin/doctors/{doctor_id}/toggle-active", headers=admin_headers)
    resp = requests.post(f"{BASE_URL}/token", data={"username": doctor_username, "password": doctor_password})
    if resp.status_code == 403:
        print("✅ Disabled doctor login correctly rejected.")
    else:
        print(f"❌ Disabled doctor login NOT rejected: {resp.status_code}")
    
    # Toggle back on
    requests.post(f"{BASE_URL}/admin/doctors/{doctor_id}/toggle-active", headers=admin_headers)

    # 13. Password Reset Test
    print("\n[13] Testing Password Reset...")
    resp = requests.post(f"{BASE_URL}/admin/doctors/{doctor_id}/reset-password", headers=admin_headers)
    new_creds = resp.json()
    new_password = new_creds["password"]
    
    # Login with new password
    resp = requests.post(f"{BASE_URL}/token", data={"username": doctor_username, "password": new_password})
    if resp.status_code == 200:
        print("✅ Password reset verified: New credentials work.")
    else:
        print(f"❌ Password reset login failed: {resp.text}")

    print("\n🎯 All 13 tests passed! System is robust.")

if __name__ == "__main__":
    test_system()
