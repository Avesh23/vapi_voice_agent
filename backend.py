# Step1: Import Database objects
import os
import datetime as dt
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Depends, Security
from fastapi.security.api_key import APIKeyHeader
from sqlalchemy.orm import Session
from sqlalchemy import select, and_
from pydantic import BaseModel, field_validator
from database import init_db, Appointment, Patient, get_db

# Load environment variables
load_dotenv()
API_KEY = os.getenv("API_KEY")
API_KEY_NAME = "X-API-KEY"
api_key_header = APIKeyHeader(name=API_KEY_NAME, auto_error=False)

# Twilio Configuration
from twilio.rest import Client
TWILIO_SID = os.getenv("Account_SID")
TWILIO_TOKEN = os.getenv("Auth_Token")
TWILIO_FROM = os.getenv("Phone_Number")

def send_confirmation_sms(to_number: str, patient_name: str, appointment_time: dt.datetime, patient_mrn: str):
    try:
        client = Client(TWILIO_SID, TWILIO_TOKEN)
        time_str = appointment_time.strftime("%I:%M %p on %Y-%m-%d")
        message_body = (
            f"Hi {patient_name}, your dental appointment at Avesh Clinic is confirmed for {time_str}. "
            f"Your Patient ID is {patient_mrn}. Please keep this ID for your records and if you need to cancel."
        )
        
        message = client.messages.create(
            body=message_body,
            from_=TWILIO_FROM,
            to=to_number
        )
        print(f"SMS sent successfully: {message.sid}")
    except Exception as e:
        print(f"Failed to send SMS: {e}")

async def get_api_key(api_key_header: str = Security(api_key_header)):
    if api_key_header == API_KEY:
        return api_key_header
    raise HTTPException(
        status_code=403, detail="Could not validate credentials"
    )

init_db()

# Step3: Create Data Contracts using Pydantic Models
class AppointmentRequest(BaseModel):
    patient_name: str
    phone_number: str 
    reason: str
    start_time: dt.datetime

    @field_validator('phone_number')
    @classmethod
    def validate_phone(cls, v: str) -> str:
        clean_v = "".join(filter(str.isdigit, v))
        if len(clean_v) != 10:
            raise ValueError("Phone number must be exactly 10 digits.")
        return f"+91{clean_v}"

class AppointmentResponse(BaseModel):
    id: int
    patient_mrn: str # Professional ID like P-101
    patient_name: str
    phone_number: str
    reason: str | None
    start_time: dt.datetime
    canceled: bool
    created_at: dt.datetime

class CancelAppointmentRequest(BaseModel):
    patient_mrn: str # Use the Unique ID for cancellation
    date: dt.date

class CancelAppointmentResponse(BaseModel):
    canceled_count: int

class ListAppointmentRequest(BaseModel):
    date: dt.date

# Step2: Create FastAPI application and endpoints
app = FastAPI(dependencies=[Depends(get_api_key)])

# Configuration Constants
OFFICE_START_HOUR = 9
OFFICE_END_HOUR = 18
LUNCH_START_HOUR = 13
LUNCH_END_HOUR = 14
APPOINTMENT_DURATION_MINS = 30

# schedule appt
@app.post("/schedule_appointment/")
def schedule_appointment(request: AppointmentRequest, db: Session = Depends(get_db)):
    # 1. Normalize and Validation
    now = dt.datetime.now()
    start_time = request.start_time.replace(tzinfo=None) if request.start_time.tzinfo else request.start_time
    end_time = start_time + dt.timedelta(minutes=APPOINTMENT_DURATION_MINS)

    if start_time < now:
        raise HTTPException(status_code=400, detail="Cannot book appointments in the past.")
    if start_time.weekday() == 6:
        raise HTTPException(status_code=400, detail="The clinic is closed on Sundays.")
    if start_time.hour < OFFICE_START_HOUR or end_time.hour > OFFICE_END_HOUR or (end_time.hour == OFFICE_END_HOUR and end_time.minute > 0):
        raise HTTPException(status_code=400, detail="Appointments must be between 9:00 AM and 6:00 PM.")

    lunch_start = start_time.replace(hour=LUNCH_START_HOUR, minute=0, second=0, microsecond=0)
    lunch_end = start_time.replace(hour=LUNCH_END_HOUR, minute=0, second=0, microsecond=0)
    if start_time < lunch_end and lunch_start < end_time:
        raise HTTPException(status_code=400, detail="it's a lunch time so doctors are not available at this time take some other slot")

    # 2. Overlap Check
    day_start = start_time.replace(hour=0, minute=0, second=0, microsecond=0)
    day_end = day_start + dt.timedelta(days=1)
    existing_appointments = db.execute(
        select(Appointment).where(and_(
            Appointment.start_time >= day_start,
            Appointment.start_time < day_end,
            Appointment.canceled == False
        ))
    ).scalars().all()
    for ext in existing_appointments:
        ext_end = ext.start_time + dt.timedelta(minutes=APPOINTMENT_DURATION_MINS)
        if start_time < ext_end and ext.start_time < end_time:
            raise HTTPException(status_code=400, detail="This slot is already taken by someone. Please choose another time.")

    # 3. Patient Identity Logic (Lookup or Create)
    patient = db.execute(select(Patient).where(Patient.phone_number == request.phone_number)).scalar_one_or_none()
    if not patient:
        patient = Patient(patient_name=request.patient_name, phone_number=request.phone_number)
        db.add(patient)
        db.flush() 

    # 4. Save Appointment
    new_appointment = Appointment(patient_id=patient.id, reason=request.reason, start_time=start_time)
    db.add(new_appointment)
    db.commit()
    db.refresh(new_appointment)

    # 5. SMS Confirmation
    patient_mrn = f"P-{patient.id}"
    send_confirmation_sms(patient.phone_number, patient.patient_name, new_appointment.start_time, patient_mrn)
    
    return AppointmentResponse(
        id=new_appointment.id,
        patient_mrn=patient_mrn,
        patient_name=patient.patient_name,
        phone_number=patient.phone_number,
        reason=new_appointment.reason,
        start_time=new_appointment.start_time,
        canceled=new_appointment.canceled,
        created_at=new_appointment.created_at
    )

# cancel appt
@app.post("/cancel_appointment/")
def cancel_appointment(request: CancelAppointmentRequest, db: Session = Depends(get_db)):   
    try:
        p_id = int(request.patient_mrn.replace("P-", ""))
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid Patient ID format. Should be like P-101")

    start_dt = dt.datetime.combine(request.date, dt.time.min)
    end_dt = start_dt + dt.timedelta(days=1)

    result = db.execute(
        select(Appointment)
        .where(Appointment.patient_id == p_id)
        .where(Appointment.start_time >= start_dt)
        .where(Appointment.start_time < end_dt)
        .where(Appointment.canceled == False)
    )

    appointments = result.scalars().all()
    if not appointments:
        return HTTPException(status_code=404, detail="No matching appointment for the details found in our system")

    for appointment in appointments:
        appointment.canceled = True
    db.commit()
    return CancelAppointmentResponse(canceled_count=len(appointments))

# list appt
@app.post("/list_appointments/")
def list_appointments(request: ListAppointmentRequest, db: Session = Depends(get_db)):
    start_dt = dt.datetime.combine(request.date, dt.time.min)
    end_dt = start_dt + dt.timedelta(days=1)
    
    result = db.execute(
        select(Appointment)
        .where(Appointment.canceled == False)
        .where(Appointment.start_time >= start_dt)
        .where(Appointment.start_time < end_dt)
        .order_by(Appointment.start_time.asc())
    )
    booked_appointments = []
    for appt in result.scalars().all():
        booked_appointments.append(AppointmentResponse(
            id=appt.id,
            patient_mrn=f"P-{appt.patient.id}",
            patient_name=appt.patient.patient_name,
            phone_number=appt.patient.phone_number,
            reason=appt.reason,
            start_time=appt.start_time,
            canceled=appt.canceled,
            created_at=appt.created_at
        ))
    return booked_appointments

@app.post("/get_available_slots/")
def get_available_slots(request: ListAppointmentRequest, db: Session = Depends(get_db)):
    if request.date.weekday() == 6:
        return {"date": request.date, "available_slots": [], "message": "The clinic is closed on Sundays."}

    day_start = dt.datetime.combine(request.date, dt.time.min)
    day_end = day_start + dt.timedelta(days=1)
    existing_appointments = db.execute(select(Appointment).where(and_(Appointment.start_time >= day_start, Appointment.start_time < day_end, Appointment.canceled == False))).scalars().all()
    booked_times = [appt.start_time for appt in existing_appointments]

    available_slots = []
    now = dt.datetime.now()
    curr_time = day_start.replace(hour=OFFICE_START_HOUR, minute=0)
    end_limit = day_start.replace(hour=OFFICE_END_HOUR, minute=0)
    lunch_start = day_start.replace(hour=LUNCH_START_HOUR, minute=0)
    lunch_end = day_start.replace(hour=LUNCH_END_HOUR, minute=0)

    while curr_time < end_limit:
        slot_end = curr_time + dt.timedelta(minutes=APPOINTMENT_DURATION_MINS)
        if curr_time < now:
            curr_time += dt.timedelta(minutes=APPOINTMENT_DURATION_MINS)
            continue
        if curr_time < lunch_end and lunch_start < slot_end:
            curr_time += dt.timedelta(minutes=APPOINTMENT_DURATION_MINS)
            continue
        is_booked = False
        for bt in booked_times:
            bt_end = bt + dt.timedelta(minutes=APPOINTMENT_DURATION_MINS)
            if curr_time < bt_end and bt < slot_end:
                is_booked = True
                break
        if not is_booked:
            available_slots.append(curr_time.strftime("%I:%M %p").lstrip("0"))
        curr_time += dt.timedelta(minutes=APPOINTMENT_DURATION_MINS)

    return {"date": request.date.isoformat(), "available_slots": available_slots, "count": len(available_slots)}

import uvicorn
if __name__ == "__main__":
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "4444"))
    uvicorn.run("backend:app", host=host, port=port, reload=True)
