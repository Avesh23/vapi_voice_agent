# Step5: Streamlit dashboard (Just for testing)
import streamlit as st
import datetime as dt
import requests
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()
API_KEY = os.getenv("API_KEY")

st.title("Avesh Dental Clinic" )
base_url = st.text_input("Backend URL", "http://localhost:4444").rstrip("/")
headers = {"X-API-KEY": API_KEY}

patient_name = st.text_input("Patient name")
phone_number = st.text_input("Phone number") # New field
reason = st.text_input("Reason")
start_date = st.date_input("Date", value=dt.date.today() + dt.timedelta(days=1))

# Generate 30-minute slots from 9 AM to 6 PM in 12-hour format
time_slots = []
curr = dt.datetime.combine(dt.date.today(), dt.time(9, 0))
end = dt.datetime.combine(dt.date.today(), dt.time(18, 0))
while curr <= end:
    time_slots.append(curr.time())
    curr += dt.timedelta(minutes=30)

def format_time_choice(t):
    return t.strftime("%I:%M %p").lstrip("0")

start_time = st.selectbox("Select Time", options=time_slots, format_func=format_time_choice)

if st.button("Schedule"):
    p_name = patient_name.strip()
    p_phone = phone_number.strip()
    p_reason = reason.strip()
    if not p_name:
        st.error("Please enter the Patient Name.")
    elif not p_phone:
        st.error("Please enter the Phone Number.")
    elif len("".join(filter(str.isdigit, p_phone))) != 10:
        st.error("Phone number must be exactly 10 digits.")
    elif not p_reason:
        st.error("Please enter the Reason for the appointment.")
    else:
        start_dt = dt.datetime.combine(start_date, start_time)
        payload = {
            "patient_name": p_name,
            "phone_number": p_phone,
            "reason": p_reason,
            "start_time": start_dt.isoformat(),
        }
        try:
            resp = requests.post(f"{base_url}/schedule_appointment/", json=payload, headers=headers, timeout=10)
            if resp.status_code != 200:
                detail = resp.json().get("detail", "An error occurred")
                # If detail is a list (technical validation error), turn it into a friendly string
                if isinstance(detail, list):
                    friendly_msgs = []
                    for err in detail:
                        field = err.get("loc", [])[-1]
                        msg = err.get("msg", "invalid input")
                        friendly_msgs.append(f"{field.replace('_', ' ').title()} is invalid: {msg}")
                    st.error("Invalid Input: " + ". ".join(friendly_msgs))
                else:
                    st.error(f"Schedule failed: {detail}")
            else:
                st.success("Scheduled")
        except requests.RequestException as exc:
            st.error(f"Connection error: {exc}")

st.divider()
st.subheader("Cancel")

cancel_mrn = st.text_input("Patient ID to cancel (e.g., P-1)", key="cancel_mrn")
cancel_date = st.date_input("Date to cancel", key="cancel_date", value=dt.date.today())

if st.button("Cancel appointments"):
    payload = {
            "patient_mrn": cancel_mrn.strip(), 
            "date": cancel_date.isoformat()
               }
    try:
        resp = requests.post(f"{base_url}/cancel_appointment/", json=payload, headers=headers, timeout=10)
        if resp.status_code != 200:
            error_msg = resp.json().get("detail", "An error occurred")
            st.error(f"Cancel failed: {error_msg}")
        else:
            data = resp.json() if resp.content else {}
            st.success(f"Canceled: {data.get('canceled_count', 0)}")    
    except requests.RequestException as exc:
        st.error(f"Connection error: {exc}")


appointments_date = st.date_input("Date to check appointments", key="check_appointment_date", value=dt.date.today())
if st.button("Check appointments"):
    try:
        payload = {"date": appointments_date.isoformat()}
        resp = requests.post(f"{base_url}/list_appointments/", json=payload, headers=headers, timeout=10)
        resp.raise_for_status()
        
        # Display with 12-hour time format and MRN
        data = resp.json()
        if data:
            import pandas as pd
            df = pd.DataFrame(data)
            df['start_time'] = pd.to_datetime(df['start_time'])
            st.dataframe(
                df, 
                use_container_width=True, 
                hide_index=True,
                column_config={
                    "patient_mrn": "Patient ID",
                    "patient_name": "Name",
                    "start_time": st.column_config.DatetimeColumn("Time", format="h:mm a")
                }
            )
        else:
            st.info("No appointments found for this date.")
    except requests.RequestException as exc:
        st.warning(f"Could not load appointments: {exc}")