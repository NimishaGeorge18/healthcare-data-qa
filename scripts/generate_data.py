"""Generate a small, fully synthetic healthcare database in SQLite.

No real patient data is used. Every value comes from Python's `random`
module with a fixed seed, so running this script twice produces the
exact same database.

Usage (from the project root):
    python scripts/generate_data.py
"""

import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

SEED = 42
DB_PATH = Path(__file__).resolve().parent.parent / "data" / "healthcare.db"

NUM_PATIENTS = 600
START_DATE = date(2024, 1, 1)
END_DATE = date(2025, 12, 31)

# ---------------------------------------------------------------------------
# Reference data (small lookup tables)
# ---------------------------------------------------------------------------

DEPARTMENTS = [
    (1, "Cardiology"),
    (2, "Pulmonology"),
    (3, "Endocrinology"),
    (4, "Neurology"),
    (5, "General Surgery"),
    (6, "Orthopedics"),
    (7, "Internal Medicine"),
    (8, "Psychiatry"),
]

# (code, description, category, department_id, readmission_probability)
# Codes follow the ICD-10-CM format. Conditions like heart failure and COPD
# get a higher readmission probability, as they do in real hospitals.
DIAGNOSES = [
    ("I50.9", "Heart failure, unspecified", "Circulatory", 1, 0.30),
    ("I21.9", "Acute myocardial infarction, unspecified", "Circulatory", 1, 0.20),
    ("I10", "Essential (primary) hypertension", "Circulatory", 1, 0.05),
    ("J44.1", "COPD with acute exacerbation", "Respiratory", 2, 0.28),
    ("J18.9", "Pneumonia, unspecified organism", "Respiratory", 2, 0.15),
    ("E11.9", "Type 2 diabetes mellitus without complications", "Endocrine", 3, 0.10),
    ("I63.9", "Cerebral infarction, unspecified", "Circulatory", 4, 0.15),
    ("K80.20", "Calculus of gallbladder without cholecystitis", "Digestive", 5, 0.05),
    ("K85.90", "Acute pancreatitis, unspecified", "Digestive", 5, 0.12),
    ("S72.001A", "Fracture of right femur neck, initial encounter", "Injury", 6, 0.08),
    ("A41.9", "Sepsis, unspecified organism", "Infectious", 7, 0.22),
    ("N39.0", "Urinary tract infection, site not specified", "Genitourinary", 7, 0.10),
    ("N17.9", "Acute kidney failure, unspecified", "Genitourinary", 7, 0.18),
    ("F32.9", "Major depressive disorder, single episode", "Mental health", 8, 0.12),
]

ENCOUNTER_TYPES = ["inpatient", "emergency", "outpatient"]
ENCOUNTER_WEIGHTS = [0.45, 0.35, 0.20]

# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------

SCHEMA_SQL = """
CREATE TABLE departments (
    department_id   INTEGER PRIMARY KEY,
    name            TEXT NOT NULL UNIQUE
);

CREATE TABLE diagnoses (
    diagnosis_code  TEXT PRIMARY KEY,          -- ICD-10-CM style code
    description     TEXT NOT NULL,
    category        TEXT NOT NULL
);

CREATE TABLE patients (
    patient_id      INTEGER PRIMARY KEY,
    sex             TEXT NOT NULL CHECK (sex IN ('F', 'M')),
    birth_date      TEXT NOT NULL,             -- ISO format YYYY-MM-DD
    insurance_type  TEXT NOT NULL
        CHECK (insurance_type IN ('Medicare', 'Medicaid', 'Commercial', 'Self-pay'))
);

CREATE TABLE encounters (
    encounter_id            INTEGER PRIMARY KEY,
    patient_id              INTEGER NOT NULL REFERENCES patients(patient_id),
    department_id           INTEGER NOT NULL REFERENCES departments(department_id),
    primary_diagnosis_code  TEXT NOT NULL REFERENCES diagnoses(diagnosis_code),
    encounter_type          TEXT NOT NULL
        CHECK (encounter_type IN ('inpatient', 'emergency', 'outpatient')),
    admit_date              TEXT NOT NULL,     -- ISO format YYYY-MM-DD
    discharge_date          TEXT NOT NULL,     -- same day for outpatient visits
    total_charge            REAL NOT NULL      -- US dollars
);

CREATE INDEX idx_encounters_patient ON encounters(patient_id);
CREATE INDEX idx_encounters_admit_date ON encounters(admit_date);
"""

# ---------------------------------------------------------------------------
# Generators
# ---------------------------------------------------------------------------


def random_date(rng: random.Random, start: date, end: date) -> date:
    """Return a random date between start and end (inclusive)."""
    return start + timedelta(days=rng.randint(0, (end - start).days))


def generate_patients(rng: random.Random) -> list[tuple]:
    patients = []
    for patient_id in range(1, NUM_PATIENTS + 1):
        sex = rng.choice(["F", "M"])
        age = rng.randint(18, 90)
        birth_date = date(2025 - age, rng.randint(1, 12), rng.randint(1, 28))
        # Older patients are mostly on Medicare, like in the real US system.
        if age >= 65:
            insurance = rng.choices(["Medicare", "Commercial", "Medicaid"], [0.80, 0.15, 0.05])[0]
        else:
            insurance = rng.choices(
                ["Commercial", "Medicaid", "Self-pay", "Medicare"], [0.60, 0.25, 0.12, 0.03]
            )[0]
        patients.append((patient_id, sex, birth_date.isoformat(), insurance))
    return patients


def charge_for(rng: random.Random, encounter_type: str, length_of_stay: int) -> float:
    if encounter_type == "inpatient":
        amount = length_of_stay * rng.uniform(2500, 4000) + rng.uniform(1000, 5000)
    elif encounter_type == "emergency":
        amount = rng.uniform(800, 3000)
    else:
        amount = rng.uniform(150, 600)
    return round(amount, 2)


def generate_encounters(rng: random.Random, patients: list[tuple]) -> list[tuple]:
    """Build each patient's visits as a timeline so visits never overlap.

    After an inpatient stay, the patient is sometimes readmitted within
    1-30 days (probability depends on the diagnosis). Otherwise the next
    visit is 31-240 days later. This guarantees the data contains real
    30-day readmissions to ask questions about.
    """
    encounters = []
    encounter_id = 1

    for patient_id, *_ in patients:
        current = random_date(rng, START_DATE, date(2025, 6, 30))
        num_visits = rng.choices([1, 2, 3, 4, 5], [0.30, 0.30, 0.20, 0.12, 0.08])[0]
        diagnosis = rng.choice(DIAGNOSES)  # patients tend to keep a main condition
        readmission = False                # is the next visit a readmission?

        for _ in range(num_visits):
            if current > END_DATE:
                break

            # A readmission is for the same condition and is always inpatient.
            # Otherwise: 70% same condition, 30% something new, random type.
            if readmission:
                encounter_type = "inpatient"
            else:
                if rng.random() < 0.30:
                    diagnosis = rng.choice(DIAGNOSES)
                encounter_type = rng.choices(ENCOUNTER_TYPES, ENCOUNTER_WEIGHTS)[0]
            code, _desc, _cat, department_id, readmit_prob = diagnosis

            if encounter_type == "inpatient":
                length_of_stay = rng.randint(1, 10)
            elif encounter_type == "emergency":
                length_of_stay = rng.choice([0, 0, 1])
            else:
                length_of_stay = 0

            admit = current
            discharge = admit + timedelta(days=length_of_stay)

            encounters.append((
                encounter_id,
                patient_id,
                department_id,
                code,
                encounter_type,
                admit.isoformat(),
                discharge.isoformat(),
                charge_for(rng, encounter_type, length_of_stay),
            ))
            encounter_id += 1

            # Decide when the next visit happens.
            readmission = encounter_type == "inpatient" and rng.random() < readmit_prob
            gap = rng.randint(1, 30) if readmission else rng.randint(31, 240)
            current = discharge + timedelta(days=gap)

    return encounters


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def build_database(db_path: Path = DB_PATH, seed: int = SEED) -> None:
    rng = random.Random(seed)  # our own generator, so results are reproducible

    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()  # start fresh every run

    patients = generate_patients(rng)
    encounters = generate_encounters(rng, patients)
    diagnoses = [(code, desc, cat) for code, desc, cat, _dept, _p in DIAGNOSES]

    with sqlite3.connect(db_path) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript(SCHEMA_SQL)
        conn.executemany("INSERT INTO departments VALUES (?, ?)", DEPARTMENTS)
        conn.executemany("INSERT INTO diagnoses VALUES (?, ?, ?)", diagnoses)
        conn.executemany("INSERT INTO patients VALUES (?, ?, ?, ?)", patients)
        conn.executemany(
            "INSERT INTO encounters VALUES (?, ?, ?, ?, ?, ?, ?, ?)", encounters
        )

        print(f"Created {db_path}")
        for table in ["departments", "diagnoses", "patients", "encounters"]:
            count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            print(f"  {table:<12} {count:>5} rows")
    conn.close()


if __name__ == "__main__":
    build_database()
