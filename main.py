from fastapi import FastAPI, Depends, HTTPException, status, File, UploadFile
from fastapi.staticfiles import StaticFiles
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import LargeBinary
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy import create_engine, Boolean, Column, ForeignKey, Integer, String, Date, DateTime
from sqlalchemy.orm import sessionmaker, declarative_base, relationship, Session
from pydantic import BaseModel
from typing import List, Optional, Any
from datetime import date, datetime, timedelta
import bcrypt as _bcrypt
import random
import string
import json
import jwt
from jwt.exceptions import InvalidTokenError
import os
import shutil

from dotenv import load_dotenv

load_dotenv()
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin123")
# ==========================================
# DATABASE SETUP
# ==========================================
SQLALCHEMY_DATABASE_URL = os.getenv("DATABASE_URL")
engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    pool_pre_ping=True,
    connect_args={"sslmode": "require"}
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# ==========================================
# SQLALCHEMY MODELS
# ==========================================
class Clinic(Base):
    __tablename__ = "clinics"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    locations = relationship("Location", back_populates="clinic")

class Location(Base):
    __tablename__ = "locations"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    address = Column(String, nullable=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id"))
    clinic = relationship("Clinic", back_populates="locations")
    doctors = relationship("Doctor", back_populates="location")

class Doctor(Base):
    __tablename__ = "doctors"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True)
    hashed_password = Column(String, nullable=False)
    is_first_login = Column(Boolean, default=True)
    role = Column(String, default="doctor") # "admin" or "doctor"
    name = Column(String, nullable=True)
    email = Column(String, nullable=True)
    phone = Column(String, nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    location_id = Column(Integer, ForeignKey("locations.id"), nullable=True)
    location = relationship("Location", back_populates="doctors")

class Patient(Base):
    __tablename__ = "patients"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    phone = Column(String, index=True)
    email = Column(String, index=True)
    doctor_id = Column(Integer, ForeignKey("doctors.id"))
    pets = relationship("Pet", back_populates="owner")

class Pet(Base):
    __tablename__ = "pets"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    age = Column(Integer)
    breed = Column(String)
    type = Column(String)
    sex = Column(String)
    dob = Column(Date, nullable=True)
    patient_id = Column(Integer, ForeignKey("patients.id"))
    owner = relationship("Patient", back_populates="pets")

class MedicalRecord(Base):
    __tablename__ = "medical_records"
    id = Column(Integer, primary_key=True, index=True)
    pet_id = Column(Integer, ForeignKey("pets.id"))
    doctor_id = Column(Integer, ForeignKey("doctors.id"))
    patient_id = Column(Integer, ForeignKey("patients.id"))
    timestamp = Column(DateTime, default=datetime.utcnow)
    
    preliminary_notes = Column(String, nullable=True)
    treatment_done = Column(String, nullable=True)
    tests_performed = Column(String, nullable=True)
    medicines_given = Column(String, nullable=True)
    reports_urls = Column(String, nullable=True) # Stored as JSON string list

# ==========================================
# PYDANTIC SCHEMAS
# ==========================================
class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    username: str | None = None
    role: str | None = None

class DoctorBase(BaseModel):
    username: str

class DoctorSchema(DoctorBase):
    id: int
    is_first_login: bool
    role: str
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    is_active: bool
    created_at: Optional[datetime] = None
    location_id: Optional[int] = None
    class Config:
        from_attributes = True

class DoctorCreate(BaseModel):
    username: Optional[str] = None
    password: Optional[str] = None
    name: str
    phone: str
    email: str
    location_id: int
    role: str = "doctor"

class ClinicBase(BaseModel):
    name: str

class ClinicCreate(ClinicBase):
    pass

class ClinicSchema(ClinicBase):
    id: int
    class Config:
        from_attributes = True

class LocationBase(BaseModel):
    name: str
    address: Optional[str] = None

class LocationCreate(LocationBase):
    pass

class LocationSchema(LocationBase):
    id: int
    clinic_id: int
    class Config:
        from_attributes = True

class DoctorUpdate(BaseModel):
    name: str
    phone: str
    email: str
    location_id: int

class SystemMetrics(BaseModel):
    total_doctors: int
    total_patients: int
    total_pets: int
    total_records: int
    total_clinics: int
    total_locations: int

class PetBase(BaseModel):
    name: str
    age: int
    breed: str
    type: str
    sex: str
    dob: Optional[date] = None

class PetCreate(PetBase):
    pass

class PetSchema(PetBase):
    id: int
    patient_id: int
    class Config:
        from_attributes = True

class MedicalRecordBase(BaseModel):
    preliminary_notes: Optional[str] = None
    treatment_done: Optional[str] = None
    tests_performed: Optional[str] = None
    medicines_given: Optional[str] = None
    reports_urls: Optional[str] = None

class MedicalRecordCreate(MedicalRecordBase):
    pass

class MedicalRecordSchema(MedicalRecordBase):
    id: int
    pet_id: int
    doctor_id: int
    patient_id: int
    timestamp: datetime
    class Config:
        from_attributes = True

class PatientBase(BaseModel):
    name: str
    phone: str
    email: str

class PatientCreate(PatientBase):
    pass

class PatientSchema(PatientBase):
    id: int
    pets: List[PetSchema] = []
    class Config:
        from_attributes = True

class ChangePasswordRequest(BaseModel):
    new_password: str

# ==========================================
# AUTHENTICATION
# ==========================================
SECRET_KEY = os.getenv("SECRET_KEY", "09d25e094faa6ca2556c818166b7a9563b93f7099f6f0f4caa6cf63b88e8d3e7")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

import bcrypt as _bcrypt

def verify_password(plain_password: str, hashed_password) -> bool:
    try:
        return _bcrypt.checkpw(
            plain_password.encode('utf-8'),
            hashed_password.encode('utf-8') # ✅ already bytes
        )
    except Exception:
        return False
    
def get_password_hash(password: str) -> str:
    salt = _bcrypt.gensalt(rounds=12)
    hashed = _bcrypt.hashpw(password.encode('utf-8'), salt) 
    return hashed.decode('utf-8')

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=15)
    to_encode.update({"exp": expire, "role": data.get("role")})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    credentials_exception = HTTPException(
        status_code=401,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])

        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception

    except InvalidTokenError:
        raise credentials_exception

    user = db.query(Doctor).filter(Doctor.username == username).first()

    if user is None:
        raise credentials_exception

    return user

def get_current_admin(current_user: Doctor = Depends(get_current_user)):
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return current_user

# ==========================================
# FASTAPI APP & ROUTES
# ==========================================

app = FastAPI(title="Vetkraft API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:5174", "http://127.0.0.1:5174", "https://vetkraft-frontend.vercel.app", "https://app.vetkraft.in"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount uploads directory
os.makedirs("uploads", exist_ok=True)
app.mount("/static", StaticFiles(directory="uploads"), name="static")

@app.post("/upload")
async def upload_file(file: UploadFile = File(...), current_user: Doctor = Depends(get_current_user)):
    file_path = os.path.join("uploads", file.filename)
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    url = f"http://localhost:8000/static/{file.filename}"
    return {"url": url, "filename": file.filename}


def generate_random_string(length=8):
    letters_and_digits = string.ascii_letters + string.digits
    return ''.join(random.choice(letters_and_digits) for i in range(length))

@app.on_event("startup")
def startup_event():
    print("🔥 STARTUP RUNNING")

    Base.metadata.create_all(bind=engine)
    print("🔥 TABLES CREATED")

    with SessionLocal() as db:
        admin = db.query(Doctor).filter(Doctor.username == "admin").first()

        if not admin:
            print("🔥 CREATING ADMIN")

            hashed_pw = get_password_hash(ADMIN_PASSWORD)

            new_admin = Doctor(
                username="admin",
                hashed_password=hashed_pw,
                role="admin",
                name="System Administrator",
                email="admin@vetkraft.com",
                is_first_login=True
            )

            db.add(new_admin)
            db.commit()

            print("🔥 ADMIN CREATED")

        else:
            print("🔥 ADMIN EXISTS — CHECKING PASSWORD FORMAT")

            # Fix old broken hashes (one-time repair)
            if not admin.hashed_password.startswith("$2b$"):
                print("🔥 FIXING BROKEN PASSWORD")

                admin.hashed_password = get_password_hash(ADMIN_PASSWORD)
                db.commit()

@app.post("/token", response_model=Token)
def login_for_access_token(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.query(Doctor).filter(Doctor.username == form_data.username).first()
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access disabled by admin",
        )
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.username, "role": user.role}, expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer"}

@app.get("/users/me", response_model=DoctorSchema)
def read_users_me(current_user: Doctor = Depends(get_current_user)):
    return current_user

@app.post("/users/change-password")
def change_password(
    password_req: ChangePasswordRequest,
    current_user: Doctor = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    current_user.hashed_password = get_password_hash(password_req.new_password)
    current_user.is_first_login = False
    db.commit()
    return {"msg": "Password updated successfully"}


@app.get("/patients/", response_model=list[PatientSchema])
def read_patients(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user: Doctor = Depends(get_current_user)):
    patients = db.query(Patient).filter(Patient.doctor_id == current_user.id).offset(skip).limit(limit).all()
    return patients

@app.post("/patients/", response_model=PatientSchema)
def create_patient(patient: PatientCreate, db: Session = Depends(get_db), current_user: Doctor = Depends(get_current_user)):
    print(f"[DEBUG] POST /patients/ Payload: {patient.dict()}")
    db_patient = Patient(**patient.dict(), doctor_id=current_user.id)
    db.add(db_patient)
    db.commit()
    db.refresh(db_patient)
    print(f"[DEBUG] Patient created with ID: {db_patient.id}, doctor_id: {current_user.id}")
    return db_patient

@app.get("/patients/{patient_id}", response_model=PatientSchema)
def read_patient(patient_id: int, db: Session = Depends(get_db), current_user: Doctor = Depends(get_current_user)):
    patient = db.query(Patient).filter(Patient.id == patient_id).first()
    if patient is None:
        raise HTTPException(status_code=404, detail="Patient not found")
    return patient

@app.post("/patients/{patient_id}/pets/", response_model=PetSchema)
def create_pet_for_patient(patient_id: int, pet: PetCreate, db: Session = Depends(get_db), current_user: Doctor = Depends(get_current_user)):
    print(f"[DEBUG] Add Pet Payload: {pet.dict()}, patient_id: {patient_id}")
    patient = db.query(Patient).filter(Patient.id == patient_id).first()
    if patient is None:
        raise HTTPException(status_code=404, detail="Patient not found")
    db_pet = Pet(**pet.dict(), patient_id=patient_id)
    db.add(db_pet)
    db.commit()
    db.refresh(db_pet)
    print(f"[DEBUG] DB Insert Success: Pet ID {db_pet.id}, Name: {db_pet.name}")
    return db_pet

@app.get("/pets/", response_model=list[PetSchema])
def read_pets(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user: Doctor = Depends(get_current_user)):
    pets = db.query(Pet).offset(skip).limit(limit).all()
    return pets

@app.post("/pets/{pet_id}/records/", response_model=MedicalRecordSchema)
def create_medical_record(pet_id: int, record: MedicalRecordCreate, db: Session = Depends(get_db), current_user: Doctor = Depends(get_current_user)):
    print(f"[DEBUG] Add Record Request Payload: {record.dict()} for pet {pet_id}")
    pet = db.query(Pet).filter(Pet.id == pet_id).first()
    if pet is None:
        raise HTTPException(status_code=404, detail="Pet not found")
        
    db_record = MedicalRecord(
        **record.dict(),
        pet_id=pet_id,
        patient_id=pet.patient_id,
        doctor_id=current_user.id
    )
    db.add(db_record)
    db.commit()
    db.refresh(db_record)
    print(f"[DEBUG] DB Insert Success: MedicalRecord ID {db_record.id}")
    print(f"[DEBUG] Returned Data: {db_record.timestamp}, Notes: {db_record.preliminary_notes}")
    return db_record

@app.get("/pets/{pet_id}/records/", response_model=list[MedicalRecordSchema])
def read_medical_records(pet_id: int, db: Session = Depends(get_db), current_user: Doctor = Depends(get_current_user)):
    records = db.query(MedicalRecord).filter(MedicalRecord.pet_id == pet_id).order_by(MedicalRecord.timestamp.desc()).all()
    return records

# ==========================================
# ADMIN ENDPOINTS
# ==========================================

@app.get("/admin/metrics", response_model=SystemMetrics)
def get_admin_metrics(db: Session = Depends(get_db), current_admin: Doctor = Depends(get_current_admin)):
    return SystemMetrics(
        total_doctors=db.query(Doctor).filter(Doctor.role == "doctor").count(),
        total_patients=db.query(Patient).count(),
        total_pets=db.query(Pet).count(),
        total_records=db.query(MedicalRecord).count(),
        total_clinics=db.query(Clinic).count(),
        total_locations=db.query(Location).count()
    )

@app.get("/admin/clinics", response_model=List[ClinicSchema])
def list_clinics(db: Session = Depends(get_db), current_admin: Doctor = Depends(get_current_admin)):
    return db.query(Clinic).all()

@app.post("/admin/clinics", response_model=ClinicSchema)
def create_clinic(clinic: ClinicCreate, db: Session = Depends(get_db), current_admin: Doctor = Depends(get_current_admin)):
    db_clinic = Clinic(**clinic.dict())
    db.add(db_clinic)
    db.commit()
    db.refresh(db_clinic)
    return db_clinic

@app.post("/admin/clinics/{clinic_id}/locations", response_model=LocationSchema)
def create_location(clinic_id: int, loc: LocationCreate, db: Session = Depends(get_db), current_admin: Doctor = Depends(get_current_admin)):
    db_loc = Location(**loc.dict(), clinic_id=clinic_id)
    db.add(db_loc)
    db.commit()
    db.refresh(db_loc)
    return db_loc

@app.get("/admin/locations", response_model=List[LocationSchema])
def list_locations(db: Session = Depends(get_db), current_admin: Doctor = Depends(get_current_admin)):
    return db.query(Location).all()

@app.get("/admin/doctors", response_model=List[DoctorSchema])
def list_doctors(db: Session = Depends(get_db), current_admin: Doctor = Depends(get_current_admin)):
    return db.query(Doctor).filter(Doctor.role == "doctor").all()

@app.post("/admin/doctors/create")
def admin_create_doctor(dr: DoctorCreate, db: Session = Depends(get_db), current_admin: Doctor = Depends(get_current_admin)):
    # Auto-generate ID and password
    dr_id = f"DR_{generate_random_string(4).upper()}"
    raw_password = generate_random_string(10)
    hashed_pw = get_password_hash(raw_password)
    
    new_dr = Doctor(
        username=dr_id,
        hashed_password=hashed_pw,
        name=dr.name,
        email=dr.email,
        phone=dr.phone,
        location_id=dr.location_id,
        role="doctor",
        is_first_login=True,
        is_active=True
    )
    db.add(new_dr)
    db.commit()
    db.refresh(new_dr)
    return {"msg": "Doctor created successfully", "username": dr_id, "password": raw_password}

@app.post("/admin/doctors/{doctor_id}/toggle-active")
def toggle_doctor_active(doctor_id: int, db: Session = Depends(get_db), current_admin: Doctor = Depends(get_current_admin)):
    dr = db.query(Doctor).filter(Doctor.id == doctor_id).first()
    if not dr:
        raise HTTPException(status_code=404, detail="Doctor not found")
    dr.is_active = not dr.is_active
    db.commit()
    return {"is_active": dr.is_active}

@app.put("/admin/doctors/{doctor_id}")
def admin_update_doctor(doctor_id: int, dr: DoctorUpdate, db: Session = Depends(get_db), current_admin: Doctor = Depends(get_current_admin)):
    db_dr = db.query(Doctor).filter(Doctor.id == doctor_id).first()
    if not db_dr:
        raise HTTPException(status_code=404, detail="Doctor not found")
    
    db_dr.name = dr.name
    db_dr.phone = dr.phone
    db_dr.email = dr.email
    db_dr.location_id = dr.location_id
    
    db.commit()
    db.refresh(db_dr)
    return {"msg": "Doctor updated successfully"}

@app.get("/admin/all-data")
def get_all_data(db: Session = Depends(get_db), current_admin: Doctor = Depends(get_current_admin)):
    return {
        "clinics": db.query(Clinic).all(),
        "locations": db.query(Location).all(),
        "doctors": db.query(Doctor).filter(Doctor.role == "doctor").all(),
        "patients": db.query(Patient).all(),
        "pets": db.query(Pet).all(),
        "records": db.query(MedicalRecord).all()
    }

@app.get("/admin/doctors/{dr_id}/drilldown")
def doctor_drilldown(dr_id: int, db: Session = Depends(get_db), current_admin: Doctor = Depends(get_current_admin)):
    dr = db.query(Doctor).filter(Doctor.id == dr_id).first()
    if not dr:
        raise HTTPException(status_code=404, detail="Doctor not found")
    
    patients = db.query(Patient).filter(Patient.doctor_id == dr_id).all()
    patient_ids = [p.id for p in patients]
    pets = db.query(Pet).filter(Pet.patient_id.in_(patient_ids)).all() if patient_ids else []
    pet_ids = [pet.id for pet in pets]
    records = db.query(MedicalRecord).filter(MedicalRecord.doctor_id == dr_id).all()
    
    return {
        "doctor": dr,
        "patients": patients,
        "pets": pets,
        "records": records
    }
@app.post("/admin/doctors/{doctor_id}/reset-password")
def admin_reset_password(doctor_id: int, db: Session = Depends(get_db), current_admin: Doctor = Depends(get_current_admin)):
    dr = db.query(Doctor).filter(Doctor.id == doctor_id).first()
    if not dr:
        raise HTTPException(status_code=404, detail="Doctor not found")
    
    raw_password = generate_random_string(10)
    dr.hashed_password = get_password_hash(raw_password)
    dr.is_first_login = True
    db.commit()
    
    return {"msg": "Password reset successfully", "username": dr.username, "password": raw_password}
