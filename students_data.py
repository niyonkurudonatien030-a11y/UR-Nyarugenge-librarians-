# students_data.py
"""Data module: registered students, their debts and the message log."""


def make_student(reg_no, name, email, phone, age, grade, department):
    """Return one student record (a dictionary)."""
    return {
        "reg_no": reg_no,
        "name": name,
        "email": email,
        "phone": phone,
        "age": age,
        "grade": grade,
        "department": department,
    }


# Key = registration number, value = student details (imaginary samples)
students = {
    "222001001": make_student(
        "222001001", "Divine Uwamahoro", "divine@example.com",
        "0788100001", 21, "Year 2", "ETE"
    ),
    "222001002": make_student(
        "222001002", "Eric Habineza", "eric@example.com",
        "0788100002", 22, "Year 2", "ETE"
    ),
    "222001003": make_student(
        "222001003", "Aline Mutesi", "aline@example.com",
        "0788100003", 20, "Year 1", "EEE"
    ),
}

from datetime import date, timedelta

debts = {"222001003": 12000}   # reg_no -> unpaid RWF owed to the school system
# Itemised ledger: every fine / lost-book cost with its reason and paid flag
debt_items = [
    {"reg_no": "222001003", "reason": "Lost book: African Folk Tales Illustrated",
     "amount": 12000, "date": date.today() - timedelta(days=20), "paid": False},
]
messages = []   # every automatic message sent: reg_no, phone, date, text
