# 🏥 VAPI Voice Agent — Production-Ready Hospital Appointment System

A high-performance, secure, AI-powered voice agent backend for managing hospital appointments. This system is built with **FastAPI**, **PostgreSQL**, and **SQLAlchemy**, and is fully integrated with **Twilio SMS** for automated patient notifications.

Designed to serve as a robust tool-provider for [VAPI](https://vapi.ai/), it enables patients to schedule, cancel, and discover available time slots via natural language calls.

---

## ✨ Production Features

- **🔐 API Security** — Every endpoint is protected by an `X-API-KEY` header to prevent unauthorized access.
- **📱 Automatic SMS Confirmations** — Automated confirmation texts sent via **Twilio** including unique Patient IDs.
- **🆔 Patient MRN System** — Intelligent patient recognition using 10-digit phone numbers, assigning a permanent **Medical Record Number (MRN)**.
- **🕒 Smart Scheduling Logic** — Advanced validation for:
    - **Office Hours:** 9:00 AM – 6:00 PM.
    - **Lunch Break:** 1:00 PM – 2:00 PM (Blocked).
    - **Holidays:** Sundays (Closed).
    - **No Past Bookings:** Prevents scheduling for times that have already passed.
    - **No Double-Bookings:** Automated overlap detection for 30-minute slots.
- **🐘 PostgreSQL & Migrations** — Production-grade data storage with **Alembic** version control for database schema changes.
- **🔍 Availability Discovery** — Specialized tool for VAPI to proactively find and offer free 30-minute slots.

---

## 🏗️ Project Architecture

```
├── alembic/            # Database migration scripts and configuration
├── backend.py          # Secure FastAPI server with smart logic
├── database.py         # PostgreSQL models and connection management
├── dummy_frontend.py   # Admin Dashboard (Streamlit)
├── .env                # Sensitive environment variables (Secret)
├── alembic.ini         # Alembic configuration
└── README.md
```

---

## 📋 Prerequisites

- **Python 3.11+**
- **PostgreSQL** installed and running.
- **Twilio Account** (Account SID, Auth Token, and a Phone Number).

---

## 🚀 Getting Started

### 1. Setup Environment
Create a `.env` file in the root directory and add the following:

```env
# Security
API_KEY=your_secret_key_here

# Database
DATABASE_URL=postgresql://user:password@localhost:5432/hospital_db

# Twilio
Account_SID=your_twilio_sid
Auth_Token=your_twilio_token
Phone_Number=your_twilio_phone_number

# Server
HOST=127.0.0.1
PORT=4444
```

### 2. Install Dependencies & Run Migrations
```bash
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt  # (or install fastapi, sqlalchemy, psycopg2-binary, twilio, python-dotenv, alembic, streamlit)

# Run migrations to build the PostgreSQL schema
alembic upgrade head
```

### 3. Start the Backend
```bash
.\venv\Scripts\python.exe backend.py
```

### 4. Admin Dashboard
```bash
streamlit run dummy_frontend.py
```

---

## 📡 API Endpoints

**Security Note:** All requests MUST include the header `X-API-KEY`.

### Discover Availability
`POST /get_available_slots/`
*Used by VAPI to find free times.*
- **Payload:** `{"date": "2026-05-01"}`
- **Returns:** List of free 30-minute slots (e.g., `["9:00 AM", "10:30 AM"]`).

### Schedule Appointment
`POST /schedule_appointment/`
- **Payload:** `{"patient_name": "Avesh", "phone_number": "9876543210", "reason": "Checkup", "start_time": "2026-05-01T10:00:00"}`
- **Logic:** Adds `+91` to phone, checks for overlaps/holidays/breaks, creates Patient ID (MRN), and sends Twilio SMS.

### Cancel Appointment
`POST /cancel_appointment/`
- **Payload:** `{"patient_mrn": "P-1", "date": "2026-05-01"}`
- **Security:** Uses the unique MRN sent to the patient via SMS.

---

## 🔌 VAPI Tool Configuration
Configure your VAPI assistant with the following tools pointing to your ngrok URL:
1. `schedule_appointment`
2. `cancel_appointment`
3. `get_available_slots`

**Important:** Add the `X-API-KEY` header to every tool configuration in the VAPI dashboard.
