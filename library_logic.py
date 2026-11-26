# library_logic.py
"""Rules of the UR-CST Library (no screen code here, so it is easy to test).

Rules
  * A student keeps a book for at most 14 days (LOAN_DAYS).
  * After the due date every late day costs RWF 500 (FINE_PER_DAY).
  * A reminder message is sent on EACH of the 3 days before the due date.
  * A lost book: its cost (+ any late fine) goes to the student's debts and
    the librarians are told.
Functions from the old console program (library_portal.py) live here now.
"""
import re
from datetime import date, timedelta

import books_data as bd
import students_data as sd
import librarians_data as ld

LOAN_DAYS = 14               # two weeks
REMINDER_DAYS = (3, 2, 1)    # days before the due date when we send a message
FINE_PER_DAY = 500           # RWF for each late day
MAX_BOOKS = 3                # books one student may hold at the same time

# Regular expressions (Unit 5: re module) used to check typed data
REG_NO_PATTERN = re.compile(r"^\d{9}$")
PHONE_PATTERN = re.compile(r"^07[2389]\d{7}$")
EMAIL_PATTERN = re.compile(r"^[\w.+-]+@[\w-]+\.[\w.-]+$")

# --------------------------------------------------------------- the clock
_day_offset = 0   # module-level (global) variable: days added for the demo


def today():
    """Today's date (plus the demo offset, so reminders can be demonstrated)."""
    return date.today() + timedelta(days=_day_offset)


def advance_days(number=1):
    """Move the library clock forward (demo only)."""
    global _day_offset          # 'global' keyword, as in Unit 5 namespaces
    _day_offset += number


def date_text(the_date):
    """Return a date as text, e.g. 05-Dec-2026."""
    return the_date.strftime("%d-%b-%Y")


# ------------------------------------------------------------ book helpers
def find_book(code, books):
    """Return the book with this code in the list, or None."""
    for book in books:
        if book["code"].lower() == code.lower().strip():
            return book
    return None


def visible_books():
    """Available books that the librarian has not hidden from students."""
    return [book for book in bd.available_books if not book["hidden"]]


# Sorting options: name -> (key function written with lambda, descending?)
SORT_OPTIONS = {
    "Subject": (lambda b: (b["affiliation"].lower(), b["title"].lower()), False),
    "Title A-Z": (lambda b: b["title"].lower(), False),
    "Title Z-A": (lambda b: b["title"].lower(), True),
    "Oldest first": (lambda b: b["year"], False),
    "Newest first": (lambda b: b["year"], True),
    "Book code": (lambda b: b["code"], False),
    "Author": (lambda b: b["author"].lower(), False),
}

STATUSES = ["All", "Available", "Borrowed", "Lost"]


def catalogue_rows(show_hidden=False, status="All", keyword="",
                   sort_by="Subject"):
    """Return every book with its status (Available / Borrowed / Lost).

    Each row is a dictionary: book, status, info, reg_no, loan.
    Students and guests do not see hidden books (show_hidden=False).
    """
    rows = []
    for book in bd.available_books:
        if book["hidden"] and not show_hidden:
            continue
        info = "Hidden from students" if book["hidden"] else "On the shelf"
        rows.append({"book": book, "status": "Available", "info": info,
                     "reg_no": None, "loan": None})
    for loan in bd.borrowed_books:
        rows.append({"book": loan["book"], "status": "Borrowed",
                     "info": "Back on " + date_text(loan["due_date"]),
                     "reg_no": loan["reg_no"], "loan": loan})
    for item in bd.lost_books:
        rows.append({"book": item["book"], "status": "Lost",
                     "info": "Reported " + date_text(item["date_reported"]),
                     "reg_no": item["reg_no"], "loan": None})

    if status != "All":
        rows = [r for r in rows if r["status"] == status]
    keyword = keyword.lower().strip()
    if keyword:
        def matches(row):
            b = row["book"]
            text = " ".join([b["title"], b["author"], str(b["year"]),
                             b["affiliation"], b["code"], b["keywords"]])
            return keyword in text.lower()
        rows = [r for r in rows if matches(r)]

    key, descending = SORT_OPTIONS[sort_by]
    return sorted(rows, key=lambda r: key(r["book"]), reverse=descending)


def generate_book_code(affiliation):
    """Create a unique code such as ENG-105 for a new or donated book."""
    prefix = affiliation[:3].upper()
    all_books = (bd.available_books + bd.donated_books
                 + [loan["book"] for loan in bd.borrowed_books]
                 + [item["book"] for item in bd.lost_books])
    highest = 100
    for book in all_books:
        if book["code"].startswith(prefix + "-"):
            number = book["code"].split("-")[1]
            if number.isdigit() and int(number) > highest:
                highest = int(number)
    return f"{prefix}-{highest + 1}"


# ----------------------------------------------------------- loans & fines
def student_loans(reg_no):
    """Loans (books currently borrowed) of one student."""
    return [loan for loan in bd.borrowed_books if loan["reg_no"] == reg_no]


def days_left(loan):
    """Days until the due date (negative when the book is late)."""
    return (loan["due_date"] - today()).days


def days_late(loan):
    """Number of late days (0 if the book is not late)."""
    return max(0, -days_left(loan))


def fine_for(loan):
    """Fine of a loan: RWF 500 for each late day."""
    return days_late(loan) * FINE_PER_DAY


def loan_status_text(loan):
    """Short text for tables: '5 day(s) left' or 'LATE 3 day(s)'."""
    left = days_left(loan)
    if left >= 0:
        return f"{left} day(s) left"
    return f"LATE {-left} day(s) - fine RWF {fine_for(loan):,}"


def add_debt(reg_no, amount, reason):
    """Record an amount (RWF) in the student's debts (school system)."""
    sd.debt_items.append({"reg_no": reg_no, "reason": reason,
                          "amount": amount, "date": today(), "paid": False})
    sd.debts[reg_no] = sd.debts.get(reg_no, 0) + amount


def accruing_fines(reg_no):
    """Fines already running on books not yet returned (not yet in debts)."""
    return sum(fine_for(loan) for loan in student_loans(reg_no))


def unpaid_items(reg_no):
    """Unpaid entries of the ledger of one student."""
    return [i for i in sd.debt_items if i["reg_no"] == reg_no and not i["paid"]]


def total_owed(reg_no):
    """Everything the student must pay now: recorded debts + running fines."""
    return sd.debts.get(reg_no, 0) + accruing_fines(reg_no)


def pay_debts(reg_no):
    """A librarian records that the student paid all recorded debts."""
    amount = 0
    for item in unpaid_items(reg_no):
        item["paid"] = True
        amount += item["amount"]
    sd.debts[reg_no] = 0
    return amount


def borrow_book(reg_no, code):
    """Student borrows an available book. Returns (ok, message)."""
    if reg_no not in sd.students:
        return False, "Unknown student."
    book = find_book(code, visible_books())
    if book is None:
        return False, "That book is not available now."
    if len(student_loans(reg_no)) >= MAX_BOOKS:
        return False, f"You already hold {MAX_BOOKS} books (the maximum)."
    loan = {
        "book": book, "reg_no": reg_no,
        "borrow_date": today(), "due_date": today() + timedelta(days=LOAN_DAYS),
        "renewals": 0, "reminders_sent": [], "overdue_notified_on": None,
    }
    bd.available_books.remove(book)
    bd.borrowed_books.append(loan)
    return True, (f"You borrowed '{book['title']}'.\n"
                  f"Return it by {date_text(loan['due_date'])} "
                  f"(after that: RWF {FINE_PER_DAY} for each late day).")


def return_book(loan):
    """Take a returned book: record any fine, put the book back. Returns fine."""
    fine = fine_for(loan)
    if fine > 0:
        add_debt(loan["reg_no"], fine,
                 f"Late fine: {loan['book']['title']} "
                 f"({days_late(loan)} day(s) late)")
    bd.borrowed_books.remove(loan)
    bd.available_books.append(loan["book"])
    return fine


def report_lost(loan):
    """Book lost: cost (+ late fine) becomes debt, librarians are notified."""
    book, reg_no = loan["book"], loan["reg_no"]
    fine = fine_for(loan)
    if fine > 0:
        add_debt(reg_no, fine, f"Late fine before loss: {book['title']}")
    add_debt(reg_no, book["cost"], f"Lost book: {book['title']}")
    bd.borrowed_books.remove(loan)
    bd.lost_books.append({"book": book, "reg_no": reg_no,
                          "date_reported": today()})
    student = sd.students[reg_no]
    ld.notifications.append({
        "date": today(), "reg_no": reg_no, "student": student["name"],
        "text": (f"{student['name']} ({reg_no}) lost '{book['title']}' "
                 f"[{book['code']}]. Cost RWF {book['cost']:,} added to debts."),
        "sent_to": ", ".join(lib["name"] for lib in ld.librarians),
    })
    return book["cost"] + fine


# --------------------------------------------------------------- messages
def send_message(reg_no, text):
    """Send (simulate) an SMS to the student and keep it in the log."""
    sd.messages.append({"reg_no": reg_no, "phone": sd.students[reg_no]["phone"],
                        "date": today(), "text": text})


def send_reminders():
    """Automatic job. For every loan:
       * 3, 2 and 1 day(s) before the due date -> one reminder each day
       * after the due date -> one 'late' warning each day
    Returns the number of messages sent."""
    sent = 0
    for loan in bd.borrowed_books:
        left = days_left(loan)
        reg_no = loan["reg_no"]
        name = sd.students[reg_no]["name"]
        title = loan["book"]["title"]
        if left in REMINDER_DAYS and left not in loan["reminders_sent"]:
            send_message(reg_no,
                f"Dear {name}, reminder: '{title}' is due on "
                f"{date_text(loan['due_date'])} ({left} day(s) left). "
                f"Return it on time to avoid RWF {FINE_PER_DAY} per late day.")
            loan["reminders_sent"].append(left)
            sent += 1
        elif left < 0 and loan["overdue_notified_on"] != today():
            send_message(reg_no,
                f"Dear {name}, '{title}' is LATE by {-left} day(s). "
                f"Current fine: RWF {fine_for(loan):,}. Please return it now; "
                f"the fine grows by RWF {FINE_PER_DAY} every day.")
            loan["overdue_notified_on"] = today()
            sent += 1
    return sent


def messages_for(reg_no):
    """Messages received by one student, newest first."""
    mine = [m for m in sd.messages if m["reg_no"] == reg_no]
    return list(reversed(mine))


# -------------------------------------------------- donations & new books
def validate_book_fields(fields):
    """Check the text typed in a book form. Returns (book_or_None, error)."""
    for name in ("title", "author", "publisher", "isbn"):
        if not fields[name].strip():
            return None, f"Please fill in: {name}."
    if not re.fullmatch(r"\d{4}", fields["year"].strip()) or \
            not 1500 <= int(fields["year"]) <= date.today().year:
        return None, "Publication year must be a 4-digit year."
    if not fields["edition"].strip().isdigit() or int(fields["edition"]) < 1:
        return None, "Edition number must be 1 or more."
    if not fields["cost"].strip().isdigit():
        return None, "Cost must be a whole number of RWF."
    affiliation = fields["affiliation"]
    book = bd.make_book(
        generate_book_code(affiliation), fields["title"].strip(),
        fields["author"].strip(), fields["publisher"].strip(),
        int(fields["year"]), int(fields["edition"]), fields["isbn"].strip(),
        affiliation, int(fields["cost"]), "")
    return book, ""


def approve_donation(book):
    """Librarian accepts a donated book: it joins the available books."""
    bd.donated_books.remove(book)
    bd.available_books.append(book)


def reject_donation(book):
    """Librarian declines a donated book."""
    bd.donated_books.remove(book)


def register_student(reg_no, name, email, phone, age, grade, department):
    """Add a student after checking the data. Returns (ok, message)."""
    if not REG_NO_PATTERN.match(reg_no):
        return False, "Registration number must be 9 digits."
    if reg_no in sd.students:
        return False, "That registration number already exists."
    if not name.strip():
        return False, "Name is required."
    if not PHONE_PATTERN.match(phone):
        return False, "Phone must look like 0788123456."
    if email and not EMAIL_PATTERN.match(email):
        return False, "Email is not valid."
    if not age.isdigit() or not 14 <= int(age) <= 80:
        return False, "Age must be a number from 14 to 80."
    sd.students[reg_no] = sd.make_student(reg_no, name.strip(), email, phone,
                                          int(age), grade, department)
    return True, "Student registered."
