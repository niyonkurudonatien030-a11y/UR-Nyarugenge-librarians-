# librarians_data.py
"""Data module: librarians of the UR-CST Library and their notifications."""

librarians = [
    {"name": "Jeanne Mukeshimana", "phone": "0788200001"},
    {"name": "Patrick Rugamba", "phone": "0788200002"},
    {"name": "Solange Ishimwe", "phone": "0788200003"},
]

from datetime import date, timedelta

# lost-book reports sent to the librarians
notifications = [
    {"date": date.today() - timedelta(days=20), "reg_no": "222001003",
     "student": "Aline Mutesi",
     "text": "Aline Mutesi (222001003) lost 'African Folk Tales Illustrated' "
             "[ART-102]. Cost RWF 12,000 added to debts.",
     "sent_to": "Jeanne Mukeshimana, Patrick Rugamba, Solange Ishimwe"},
]

LIBRARIAN_PIN = "2026"   # demo PIN used on the librarian login screen
