import datetime as dt
import os
from dotenv import load_dotenv
from sqlalchemy import Boolean, Column, DateTime, Integer, String, create_engine, ForeignKey
from sqlalchemy.orm import Session, declarative_base, sessionmaker, relationship

load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL")

# For PostgreSQL, we don't need check_same_thread
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

class Patient(Base):
    __tablename__ = "patients"
    # Professional Unique ID (e.g., P-1, P-2)
    id = Column(Integer, primary_key=True, index=True)
    patient_name = Column(String, index=True)
    phone_number = Column(String, unique=True, index=True)
    created_at = Column(DateTime, default=dt.datetime.utcnow)
    
    # Link to appointments
    appointments = relationship("Appointment", back_populates="patient")

class Appointment(Base):
    __tablename__ = "appointments"
    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), index=True)
    reason = Column(String, nullable=True)
    start_time = Column(DateTime, index=True)
    canceled = Column(Boolean, default=False)
    created_at = Column(DateTime, default=dt.datetime.utcnow)

    # Link back to patient
    patient = relationship("Patient", back_populates="appointments")


def init_db() -> None:
    Base.metadata.create_all(bind=engine)


def get_db():
    db: Session = SessionLocal()
    try:
        yield db
    finally:
        db.close()

#init_db()