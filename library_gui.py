# library_gui.py
"""UR-CST Library Portal - graphical user interface (run this file).

    python library_gui.py

Three kinds of users:
  Student    : see all books (available / borrowed / lost), borrow, return,
               see own books, messages and what to pay, e-books, donate.
  Librarian  : manage books, loans, students' payments, donations, alerts,
               and the Matplotlib/NumPy analysis.
  Guest      : see available books, read e-books, donate a book.
Needs: tkinter (comes with Python), numpy, matplotlib.
"""
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

import books_data as bd
import students_data as sd
import librarians_data as ld
import library_logic as lg
import library_analysis as an

NAVY, BLUE, TEAL, PAPER = "#102a43", "#176b87", "#2a9d8f", "#f4f7fa"
RED, AMBER, INK = "#b42318", "#8a5a00", "#243447"
FONT = ("Segoe UI", 10)


# ---------------------------------------------------------------- helpers
def make_table(parent, columns, widths, height=12):
    """Create a Treeview table with a scroll bar. Returns (frame, tree)."""
    frame = ttk.Frame(parent)
    tree = ttk.Treeview(frame, columns=columns, show="headings",
                        height=height, selectmode="browse")
    for name, width in zip(columns, widths):
        tree.heading(name, text=name)
        tree.column(name, width=width, anchor="w")
    bar = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=bar.set)
    tree.pack(side="left", fill="both", expand=True)
    bar.pack(side="right", fill="y")
    tree.tag_configure("Available", foreground="#17695f")
    tree.tag_configure("Borrowed", foreground=AMBER)
    tree.tag_configure("Lost", foreground=RED)
    tree.tag_configure("late", foreground=RED)
    return frame, tree


def fill(tree, rows, store):
    """Put rows in a table. rows = [(values, tag, object)]; store keeps objects."""
    tree.delete(*tree.get_children())
    store.clear()
    for values, tag, obj in rows:
        iid = tree.insert("", "end", values=values, tags=(tag,) if tag else ())
        store[iid] = obj


def selected(tree, store, what="row"):
    """Return the object of the selected row, or tell the user to select."""
    chosen = tree.selection()
    if not chosen:
        messagebox.showinfo("Select first", f"Please select a {what} in the table.")
        return None
    return store[chosen[0]]


# -------------------------------------------------------------- book form
class BookForm(ttk.Frame):
    """Form used to donate a book or (by a librarian) to add a book."""
    FIELDS = [("title", "Title"), ("author", "Author"),
              ("publisher", "Publisher"), ("year", "Publication year"),
              ("edition", "Edition No"), ("isbn", "ISBN"), ("cost", "Cost (RWF)")]

    def __init__(self, parent):
        super().__init__(parent, padding=12)
        self.vars = {}
        for row, (key, label) in enumerate(self.FIELDS):
            ttk.Label(self, text=label).grid(row=row, column=0, sticky="w", pady=4)
            self.vars[key] = tk.StringVar()
            ttk.Entry(self, textvariable=self.vars[key], width=42).grid(
                row=row, column=1, pady=4, padx=8)
        row = len(self.FIELDS)
        ttk.Label(self, text="Subject").grid(row=row, column=0, sticky="w")
        self.vars["affiliation"] = tk.StringVar(value=bd.AFFILIATIONS[0])
        ttk.Combobox(self, textvariable=self.vars["affiliation"], width=39,
                     values=bd.AFFILIATIONS, state="readonly").grid(
            row=row, column=1, pady=4, padx=8)

    def read_book(self):
        """Return a book record, or show the error and return None."""
        book, error = lg.validate_book_fields(
            {key: var.get() for key, var in self.vars.items()})
        if book is None:
            messagebox.showwarning("Check the form", error)
        return book

    def clear(self):
        for key, var in self.vars.items():
            if key != "affiliation":
                var.set("")


# ------------------------------------------------------------------- tabs
class BooksTab(ttk.Frame):
    """All books with status. Role decides the buttons."""

    def __init__(self, app, role):
        super().__init__(app.notebook, padding=10)
        self.app, self.role, self.rows = app, role, {}
        top = ttk.Frame(self)
        top.pack(fill="x")
        ttk.Label(top, text="Search:").pack(side="left")
        self.keyword = tk.StringVar()
        entry = ttk.Entry(top, textvariable=self.keyword, width=24)
        entry.pack(side="left", padx=6)
        entry.bind("<KeyRelease>", lambda e: self.refresh())
        statuses = lg.STATUSES if role != "guest" else ["Available"]
        ttk.Label(top, text="Show:").pack(side="left", padx=(10, 0))
        self.status = tk.StringVar(value="All" if role != "guest" else "Available")
        box = ttk.Combobox(top, textvariable=self.status, values=statuses,
                           width=11, state="readonly")
        box.pack(side="left", padx=6)
        box.bind("<<ComboboxSelected>>", lambda e: self.refresh())
        ttk.Label(top, text="Sort by:").pack(side="left", padx=(10, 0))
        self.sort = tk.StringVar(value="Subject")
        box = ttk.Combobox(top, textvariable=self.sort, state="readonly",
                           values=list(lg.SORT_OPTIONS), width=13)
        box.pack(side="left", padx=6)
        box.bind("<<ComboboxSelected>>", lambda e: self.refresh())

        cols = ["Code", "Title", "Author", "Year", "Subject", "Status", "Details"]
        widths = [70, 280, 160, 55, 95, 80, 170]
        if role == "librarian":
            cols.append("Borrower")
            widths.append(90)
        frame, self.tree = make_table(self, cols, widths, 16)
        frame.pack(fill="both", expand=True, pady=8)
        self.summary = ttk.Label(self, foreground=INK)
        self.summary.pack(anchor="w")

        bar = ttk.Frame(self)
        bar.pack(fill="x", pady=(6, 0))
        if role == "student":
            ttk.Button(bar, text="Borrow selected book", style="Accent.TButton",
                       command=self.borrow).pack(side="left")
            ttk.Label(bar, text=f"  Keep it at most {lg.LOAN_DAYS} days; then "
                      f"RWF {lg.FINE_PER_DAY} per late day.").pack(side="left")
        if role == "librarian":
            ttk.Button(bar, text="Add book", style="Accent.TButton",
                       command=self.add_book).pack(side="left")
            ttk.Button(bar, text="Hide / show to students",
                       command=self.toggle_hidden).pack(side="left", padx=6)
            ttk.Button(bar, text="Remove book", command=self.remove).pack(side="left")

    def refresh(self):
        rows = lg.catalogue_rows(self.role == "librarian", self.status.get(),
                                 self.keyword.get(), self.sort.get())
        table = []
        for r in rows:
            b = r["book"]
            values = [b["code"], b["title"], b["author"], b["year"],
                      b["affiliation"], r["status"], r["info"]]
            if self.role == "librarian":
                values.append(r["reg_no"] or "")
            table.append((values, r["status"], r))
        fill(self.tree, table, self.rows)
        counts = {s: sum(1 for r in rows if r["status"] == s)
                  for s in ("Available", "Borrowed", "Lost")}
        self.summary.config(text=f"Showing {len(rows)} book(s):  "
                            f"{counts['Available']} available,  "
                            f"{counts['Borrowed']} borrowed,  {counts['Lost']} lost")

    def borrow(self):
        row = selected(self.tree, self.rows, "book")
        if row is None:
            return
        if row["status"] != "Available":
            messagebox.showinfo("Not available",
                                f"This book is {row['status'].lower()} now.")
            return
        ok, text = lg.borrow_book(self.app.user["reg_no"], row["book"]["code"])
        (messagebox.showinfo if ok else messagebox.showwarning)("Borrow", text)
        self.app.refresh_all()

    def add_book(self):
        window = tk.Toplevel(self)
        window.title("Add a book")
        form = BookForm(window)
        form.pack()

        def save():
            book = form.read_book()
            if book:
                bd.available_books.append(book)
                messagebox.showinfo("Added", f"Book added with code {book['code']}.")
                window.destroy()
                self.app.refresh_all()
        ttk.Button(window, text="Save book", style="Accent.TButton",
                   command=save).pack(pady=(0, 12))

    def toggle_hidden(self):
        row = selected(self.tree, self.rows, "book")
        if row is None:
            return
        if row["status"] != "Available":
            messagebox.showinfo("Not possible", "Only available books can be hidden.")
            return
        row["book"]["hidden"] = not row["book"]["hidden"]
        self.app.refresh_all()

    def remove(self):
        row = selected(self.tree, self.rows, "book")
        if row is None:
            return
        if row["status"] != "Available":
            messagebox.showinfo("Not possible",
                                "Only books on the shelf can be removed.")
            return
        if messagebox.askyesno("Remove", f"Remove '{row['book']['title']}'?"):
            bd.available_books.remove(row["book"])
            self.app.refresh_all()


class MyBooksTab(ttk.Frame):
    """Books the student holds, with days left / fines; and books lost."""

    def __init__(self, app):
        super().__init__(app.notebook, padding=10)
        self.app, self.rows, self.lost_rows = app, {}, {}
        ttk.Label(self, text="Books I am holding", font=("Segoe UI", 12, "bold"),
                  foreground=NAVY).pack(anchor="w")
        frame, self.tree = make_table(
            self, ["Code", "Title", "Borrowed", "Due date", "Status"],
            [70, 280, 100, 100, 260], 7)
        frame.pack(fill="x", pady=6)
        bar = ttk.Frame(self)
        bar.pack(fill="x")
        ttk.Button(bar, text="Return selected book",
                   command=self.give_back).pack(side="left")
        ttk.Button(bar, text="Report selected book as LOST",
                   command=self.lost).pack(side="left", padx=6)
        ttk.Label(self, text="Books I lost", font=("Segoe UI", 12, "bold"),
                  foreground=NAVY).pack(anchor="w", pady=(18, 0))
        frame, self.lost_tree = make_table(
            self, ["Code", "Title", "Reported", "Cost (RWF)"],
            [70, 320, 120, 120], 4)
        frame.pack(fill="x", pady=6)

    def refresh(self):
        reg = self.app.user["reg_no"]
        rows = []
        for loan in lg.student_loans(reg):
            b = loan["book"]
            tag = "late" if lg.days_left(loan) < 0 else ""
            rows.append(([b["code"], b["title"], lg.date_text(loan["borrow_date"]),
                          lg.date_text(loan["due_date"]),
                          lg.loan_status_text(loan)], tag, loan))
        fill(self.tree, rows, self.rows)
        lost = [([i["book"]["code"], i["book"]["title"],
                  lg.date_text(i["date_reported"]), f"{i['book']['cost']:,}"],
                 "Lost", i) for i in bd.lost_books if i["reg_no"] == reg]
        fill(self.lost_tree, lost, self.lost_rows)

    def give_back(self):
        loan = selected(self.tree, self.rows, "book")
        if loan is None:
            return
        fine = lg.return_book(loan)
        text = "Book returned. Thank you!"
        if fine:
            text += f"\nLate fine RWF {fine:,} was added to your payments."
        messagebox.showinfo("Returned", text)
        self.app.refresh_all()

    def lost(self):
        loan = selected(self.tree, self.rows, "book")
        if loan is None:
            return
        cost = loan["book"]["cost"]
        if messagebox.askyesno("Lost book",
                f"Report '{loan['book']['title']}' as lost?\n"
                f"RWF {cost:,} (its cost) will be added to what you pay and "
                "the librarians will be told."):
            lg.report_lost(loan)
            self.app.refresh_all()


class PaymentsTab(ttk.Frame):
    """What the student has to pay."""

    def __init__(self, app):
        super().__init__(app.notebook, padding=10)
        self.app, self.rows = app, {}
        self.total = ttk.Label(self, font=("Segoe UI", 18, "bold"), foreground=RED)
        self.total.pack(anchor="w")
        self.detail = ttk.Label(self, foreground=INK)
        self.detail.pack(anchor="w", pady=(2, 8))
        frame, self.tree = make_table(
            self, ["Date", "Reason", "Amount (RWF)", "Status"],
            [100, 460, 110, 90], 12)
        frame.pack(fill="both", expand=True)
        ttk.Label(self, wraplength=800, foreground=INK, text=(
            f"Fine rule: RWF {lg.FINE_PER_DAY} for each day after the due date. "
            "A lost book costs its price. Pay at the library desk; the "
            "librarian records your payment here.")).pack(anchor="w", pady=8)

    def refresh(self):
        reg = self.app.user["reg_no"]
        owed, running = sd.debts.get(reg, 0), lg.accruing_fines(reg)
        self.total.config(text=f"To pay now: RWF {owed + running:,}")
        self.detail.config(text=f"Recorded debts RWF {owed:,}   +   "
                           f"fines running on books not yet returned RWF {running:,}")
        rows = []
        for loan in lg.student_loans(reg):
            if lg.fine_for(loan):
                rows.append(([lg.date_text(lg.today()),
                              f"Running fine: {loan['book']['title']} "
                              f"({lg.days_late(loan)} day(s) late)",
                              f"{lg.fine_for(loan):,}", "Growing"], "late", None))
        for item in reversed([i for i in sd.debt_items if i["reg_no"] == reg]):
            rows.append(([lg.date_text(item["date"]), item["reason"],
                          f"{item['amount']:,}",
                          "Paid" if item["paid"] else "UNPAID"],
                         "" if item["paid"] else "late", item))
        fill(self.tree, rows, self.rows)


class MessagesTab(ttk.Frame):
    """Reminder messages. Student: own messages. Librarian: all."""

    def __init__(self, app, role):
        super().__init__(app.notebook, padding=10)
        self.app, self.role, self.rows = app, role, {}
        text = ("Reminders arrive on each of the 3 days before the due date, "
                "and every day after it while the book is late."
                if role == "student" else "Every message sent to students.")
        ttk.Label(self, text=text, foreground=INK).pack(anchor="w")
        cols = ["Date", "Message"] if role == "student" else \
               ["Date", "Reg. No", "Phone", "Message"]
        widths = [100, 800] if role == "student" else [100, 90, 90, 640]
        frame, self.tree = make_table(self, cols, widths, 16)
        frame.pack(fill="both", expand=True, pady=8)
        if role == "librarian":
            ttk.Button(self, text="Send reminders now", style="Accent.TButton",
                       command=self.send_now).pack(anchor="w")

    def refresh(self):
        if self.role == "student":
            msgs = lg.messages_for(self.app.user["reg_no"])
            rows = [([lg.date_text(m["date"]), m["text"]], "", m) for m in msgs]
        else:
            rows = [([lg.date_text(m["date"]), m["reg_no"], m["phone"], m["text"]],
                     "", m) for m in reversed(sd.messages)]
        fill(self.tree, rows, self.rows)

    def send_now(self):
        count = lg.send_reminders()
        messagebox.showinfo("Reminders", f"{count} new message(s) sent.")
        self.app.refresh_all()


class EbooksTab(ttk.Frame):
    """Free e-books that anybody can read."""

    def __init__(self, app):
        super().__init__(app.notebook, padding=10)
        self.rows = {}
        frame, self.tree = make_table(self, ["Title", "Author"], [420, 200], 6)
        frame.pack(fill="x")
        ttk.Button(self, text="Read selected e-book", style="Accent.TButton",
                   command=self.read).pack(anchor="w", pady=8)
        self.text = tk.Text(self, height=12, wrap="word", font=("Georgia", 12),
                            bg="white", relief="solid", borderwidth=1)
        self.text.pack(fill="both", expand=True)
        self.text.config(state="disabled")
        fill(self.tree, [([e["title"], e["author"]], "", e) for e in bd.e_books],
             self.rows)

    def read(self):
        ebook = selected(self.tree, self.rows, "e-book")
        if ebook:
            self.text.config(state="normal")
            self.text.delete("1.0", "end")
            self.text.insert("1.0", ebook["title"] + "\nby " + ebook["author"]
                             + "\n\n" + ebook["text"])
            self.text.config(state="disabled")

    def refresh(self):
        pass


class DonateTab(ttk.Frame):
    """Donate a book; it waits for the librarian's approval."""

    def __init__(self, app):
        super().__init__(app.notebook, padding=10)
        ttk.Label(self, text="Donate a book to the library",
                  font=("Segoe UI", 12, "bold"), foreground=NAVY).pack(anchor="w")
        ttk.Label(self, text="A librarian will check your book before it joins "
                  "the library.").pack(anchor="w")
        self.form = BookForm(self)
        self.form.pack(anchor="w")
        ttk.Button(self, text="Send donation", style="Accent.TButton",
                   command=self.send).pack(anchor="w", padx=12)

    def send(self):
        book = self.form.read_book()
        if book:
            bd.donated_books.append(book)
            self.form.clear()
            messagebox.showinfo("Thank you!",
                                "Your donation will be checked by a librarian.")

    def refresh(self):
        pass


class LoansTab(ttk.Frame):
    """Librarian: all borrowed books."""

    def __init__(self, app):
        super().__init__(app.notebook, padding=10)
        self.app, self.rows = app, {}
        frame, self.tree = make_table(
            self, ["Reg. No", "Student", "Code", "Title", "Due date", "Status"],
            [90, 150, 70, 250, 100, 260], 16)
        frame.pack(fill="both", expand=True, pady=(0, 8))
        bar = ttk.Frame(self)
        bar.pack(fill="x")
        ttk.Button(bar, text="Record return", style="Accent.TButton",
                   command=self.give_back).pack(side="left")
        ttk.Button(bar, text="Mark as lost", command=self.lost).pack(side="left", padx=6)

    def refresh(self):
        rows = []
        for loan in sorted(bd.borrowed_books, key=lambda l: l["due_date"]):
            b = loan["book"]
            tag = "late" if lg.days_left(loan) < 0 else ""
            rows.append(([loan["reg_no"], sd.students[loan["reg_no"]]["name"],
                          b["code"], b["title"], lg.date_text(loan["due_date"]),
                          lg.loan_status_text(loan)], tag, loan))
        fill(self.tree, rows, self.rows)

    def give_back(self):
        loan = selected(self.tree, self.rows, "loan")
        if loan:
            fine = lg.return_book(loan)
            messagebox.showinfo("Returned", f"Book returned. Fine: RWF {fine:,}")
            self.app.refresh_all()

    def lost(self):
        loan = selected(self.tree, self.rows, "loan")
        if loan and messagebox.askyesno("Lost", f"Mark '{loan['book']['title']}' as lost?"):
            lg.report_lost(loan)
            self.app.refresh_all()


class StudentsTab(ttk.Frame):
    """Librarian: students, what they owe, payments, registration."""

    def __init__(self, app):
        super().__init__(app.notebook, padding=10)
        self.app, self.rows = app, {}
        frame, self.tree = make_table(
            self, ["Reg. No", "Name", "Phone", "Department", "Books held",
                   "Owes (RWF)"], [100, 200, 110, 100, 90, 110], 16)
        frame.pack(fill="both", expand=True, pady=(0, 8))
        bar = ttk.Frame(self)
        bar.pack(fill="x")
        ttk.Button(bar, text="Record payment of recorded debts",
                   style="Accent.TButton", command=self.pay).pack(side="left")
        ttk.Button(bar, text="Register student",
                   command=self.register).pack(side="left", padx=6)

    def refresh(self):
        rows = []
        for reg, s in sd.students.items():
            owed = lg.total_owed(reg)
            rows.append(([reg, s["name"], s["phone"], s["department"],
                          len(lg.student_loans(reg)), f"{owed:,}"],
                         "late" if owed else "", reg))
        fill(self.tree, rows, self.rows)

    def pay(self):
        reg = selected(self.tree, self.rows, "student")
        if reg is None:
            return
        due = sd.debts.get(reg, 0)
        if due == 0:
            messagebox.showinfo("Payment", "No recorded debts for this student.\n"
                                "(Fines on unreturned books are paid after return.)")
        elif messagebox.askyesno("Payment", f"Record RWF {due:,} as paid by "
                                 f"{sd.students[reg]['name']}?"):
            lg.pay_debts(reg)
            self.app.refresh_all()

    def register(self):
        window = tk.Toplevel(self)
        window.title("Register a student")
        frame = ttk.Frame(window, padding=12)
        frame.pack()
        names = ["Registration No (9 digits)", "Full name", "Email", "Phone (07...)",
                 "Age", "Year (e.g. Year 2)", "Department"]
        vars_ = [tk.StringVar() for _ in names]
        for i, (label, var) in enumerate(zip(names, vars_)):
            ttk.Label(frame, text=label).grid(row=i, column=0, sticky="w", pady=4)
            ttk.Entry(frame, textvariable=var, width=34).grid(row=i, column=1, padx=8)

        def save():
            ok, text = lg.register_student(*[v.get().strip() for v in vars_])
            (messagebox.showinfo if ok else messagebox.showwarning)("Register", text)
            if ok:
                window.destroy()
                self.app.refresh_all()
        ttk.Button(frame, text="Save", style="Accent.TButton",
                   command=save).grid(row=len(names), column=1, sticky="e", pady=8)


class DonationsTab(ttk.Frame):
    """Librarian: approve or reject donated books."""

    def __init__(self, app):
        super().__init__(app.notebook, padding=10)
        self.app, self.rows = app, {}
        ttk.Label(self, text="Donated books waiting for approval",
                  font=("Segoe UI", 12, "bold"), foreground=NAVY).pack(anchor="w")
        frame, self.tree = make_table(
            self, ["Code", "Title", "Author", "Year", "Subject", "Cost (RWF)"],
            [70, 300, 160, 60, 100, 100], 10)
        frame.pack(fill="both", expand=True, pady=8)
        bar = ttk.Frame(self)
        bar.pack(fill="x")
        ttk.Button(bar, text="Approve", style="Accent.TButton",
                   command=self.approve).pack(side="left")
        ttk.Button(bar, text="Reject", command=self.reject).pack(side="left", padx=6)

    def refresh(self):
        fill(self.tree, [([b["code"], b["title"], b["author"], b["year"],
                           b["affiliation"], f"{b['cost']:,}"], "", b)
                         for b in bd.donated_books], self.rows)

    def approve(self):
        book = selected(self.tree, self.rows, "donated book")
        if book:
            lg.approve_donation(book)
            self.app.refresh_all()

    def reject(self):
        book = selected(self.tree, self.rows, "donated book")
        if book:
            lg.reject_donation(book)
            self.app.refresh_all()


class AlertsTab(ttk.Frame):
    """Librarian: lost-book reports sent to the librarians."""

    def __init__(self, app):
        super().__init__(app.notebook, padding=10)
        self.rows = {}
        ttk.Label(self, text="Lost-book reports sent to the librarians",
                  font=("Segoe UI", 12, "bold"), foreground=NAVY).pack(anchor="w")
        frame, self.tree = make_table(self, ["Date", "Report", "Sent to"],
                                      [100, 560, 260], 14)
        frame.pack(fill="both", expand=True, pady=8)

    def refresh(self):
        notes = list(reversed(ld.notifications))
        fill(self.tree, [([lg.date_text(n["date"]), n["text"], n["sent_to"]],
                          "Lost", n) for n in notes], self.rows)


class AnalysisTab(ttk.Frame):
    """Librarian: NumPy statistics and Matplotlib charts."""

    def __init__(self, app):
        super().__init__(app.notebook, padding=10)
        left = ttk.Frame(self)
        left.pack(side="left", fill="y", padx=(0, 10))
        ttk.Label(left, text="Library statistics (NumPy)",
                  font=("Segoe UI", 11, "bold"), foreground=NAVY).pack(anchor="w")
        self.stats = tk.Text(left, width=40, height=22, font="TkFixedFont",
                             bg=PAPER, relief="flat")
        self.stats.pack(pady=6)
        ttk.Button(left, text="Save charts as picture", style="Accent.TButton",
                   command=self.save).pack(anchor="w")
        self.figure = Figure(figsize=(8, 5.5), dpi=100)
        self.canvas = FigureCanvasTkAgg(self.figure, master=self)
        self.canvas.get_tk_widget().pack(side="left", fill="both", expand=True)

    def refresh(self):
        self.stats.config(state="normal")
        self.stats.delete("1.0", "end")
        for label, value in an.statistics():
            self.stats.insert("end", f"{label:<30}{value}\n")
        self.stats.config(state="disabled")
        an.draw_dashboard(self.figure)
        self.canvas.draw_idle()

    def save(self):
        path = filedialog.asksaveasfilename(defaultextension=".png",
                                            initialfile="library_analysis.png")
        if path:
            self.figure.savefig(path, dpi=150)
            messagebox.showinfo("Saved", "Charts saved:\n" + path)


# --------------------------------------------------------------- main app
class LibraryApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("UR-CST Library Portal")
        self.geometry("1120x700")
        self.minsize(980, 620)
        self.configure(bg=PAPER)
        self.user = None
        self.tabs = []
        self.notebook = None
        self.setup_style()
        lg.send_reminders()            # automatic job when the program starts
        self.show_login()
        self.after(60 * 60 * 1000, self.hourly_job)

    def setup_style(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure(".", font=FONT, background=PAPER, foreground=INK)
        style.configure("TFrame", background=PAPER)
        style.configure("TLabel", background=PAPER)
        style.configure("TNotebook", background=PAPER, borderwidth=0)
        style.configure("TNotebook.Tab", padding=(14, 7), font=("Segoe UI", 10, "bold"))
        style.map("TNotebook.Tab", background=[("selected", "white")],
                  foreground=[("selected", BLUE)])
        style.configure("Treeview", rowheight=26, background="white",
                        fieldbackground="white")
        style.configure("Treeview.Heading", background="#e3edf4",
                        foreground=NAVY, font=("Segoe UI", 10, "bold"))
        style.configure("TButton", padding=(12, 6))
        style.configure("Accent.TButton", background=BLUE, foreground="white",
                        font=("Segoe UI", 10, "bold"))
        style.map("Accent.TButton", background=[("active", NAVY)])
        style.configure("Header.TFrame", background=NAVY)
        style.configure("Header.TLabel", background=NAVY, foreground="white")

    def clear(self):
        for child in self.winfo_children():
            child.destroy()
        self.tabs, self.notebook = [], None

    # ----- login
    def show_login(self):
        self.clear()
        self.user = None
        outer = ttk.Frame(self)
        outer.pack(expand=True)
        card = tk.Frame(outer, bg="white", highlightbackground="#dbe4ec",
                        highlightthickness=1, padx=40, pady=30)
        card.pack()
        tk.Label(card, text="UR-CST Library Portal", bg="white", fg=NAVY,
                 font=("Segoe UI", 22, "bold")).pack()
        tk.Label(card, text="University of Rwanda - College of Science and "
                 "Technology", bg="white", fg="#64748b").pack(pady=(0, 18))
        self.role = tk.StringVar(value="Student")
        row = tk.Frame(card, bg="white")
        row.pack()
        for name in ("Student", "Librarian", "Guest"):
            tk.Radiobutton(row, text=name, value=name, variable=self.role,
                           bg="white", font=FONT, command=self.role_changed
                           ).pack(side="left", padx=10)
        self.hint = tk.Label(card, bg="white", fg=INK, font=FONT)
        self.hint.pack(pady=(14, 4))
        self.secret = tk.StringVar()
        self.entry = ttk.Entry(card, textvariable=self.secret, width=30, justify="center")
        self.entry.pack()
        self.entry.bind("<Return>", lambda e: self.login())
        ttk.Button(card, text="Enter", style="Accent.TButton",
                   command=self.login).pack(pady=16)
        tk.Label(card, bg="white", fg="#64748b", justify="center", text=(
            "Demo students: 222001001, 222001002, 222001003\n"
            "Librarian PIN: " + ld.LIBRARIAN_PIN)).pack()
        self.role_changed()

    def role_changed(self):
        role = self.role.get()
        self.secret.set("")
        self.entry.config(show="*" if role == "Librarian" else "",
                          state="disabled" if role == "Guest" else "normal")
        self.hint.config(text={"Student": "Registration number",
                               "Librarian": "Librarian PIN",
                               "Guest": "Guests may look and donate"}[role])

    def login(self):
        role, secret = self.role.get(), self.secret.get().strip()
        if role == "Student":
            if not lg.REG_NO_PATTERN.match(secret) or secret not in sd.students:
                messagebox.showwarning("Sign in", "Registration number not found.")
                return
            self.user = {"role": "student", "reg_no": secret,
                         "name": sd.students[secret]["name"]}
        elif role == "Librarian":
            if secret != ld.LIBRARIAN_PIN:
                messagebox.showwarning("Sign in", "Wrong PIN.")
                return
            self.user = {"role": "librarian", "reg_no": None,
                         "name": "Librarian"}
        else:
            self.user = {"role": "guest", "reg_no": None, "name": "Guest"}
        self.show_main()
        if self.user["role"] == "student":
            self.remind_on_login()

    # ----- main window
    def show_main(self):
        self.clear()
        header = ttk.Frame(self, style="Header.TFrame", padding=(18, 10))
        header.pack(fill="x")
        ttk.Label(header, text="UR-CST Library Portal", style="Header.TLabel",
                  font=("Segoe UI", 15, "bold")).pack(side="left")
        ttk.Button(header, text="Sign out", command=self.show_login).pack(side="right")
        self.clock = ttk.Label(header, style="Header.TLabel")
        self.clock.pack(side="right", padx=16)
        if self.user["role"] == "librarian":
            ttk.Button(header, text="Next day (demo)",
                       command=self.next_day).pack(side="right")
        ttk.Label(header, text=self.user["name"] + (
            f"  ({self.user['reg_no']})" if self.user["reg_no"] else ""),
            style="Header.TLabel").pack(side="right", padx=16)

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=12, pady=10)
        role = self.user["role"]
        if role == "student":
            plan = [("Library books", BooksTab(self, role)),
                    ("My books", MyBooksTab(self)),
                    ("What I pay", PaymentsTab(self)),
                    ("Messages", MessagesTab(self, role)),
                    ("E-books", EbooksTab(self)),
                    ("Donate", DonateTab(self))]
        elif role == "librarian":
            plan = [("Books", BooksTab(self, role)),
                    ("Loans", LoansTab(self)),
                    ("Students", StudentsTab(self)),
                    ("Donations", DonationsTab(self)),
                    ("Lost reports", AlertsTab(self)),
                    ("Messages", MessagesTab(self, role)),
                    ("Analysis", AnalysisTab(self))]
        else:
            plan = [("Books", BooksTab(self, role)),
                    ("E-books", EbooksTab(self)),
                    ("Donate", DonateTab(self))]
        for name, tab in plan:
            self.notebook.add(tab, text=name)
            self.tabs.append(tab)
        self.refresh_all()

    def refresh_all(self):
        self.clock.config(text="Date: " + lg.date_text(lg.today()))
        for tab in self.tabs:
            tab.refresh()

    # ----- automatic messages
    def hourly_job(self):
        if lg.send_reminders() and self.notebook:
            self.refresh_all()
        self.after(60 * 60 * 1000, self.hourly_job)

    def next_day(self):
        lg.advance_days(1)
        sent = lg.send_reminders()
        self.refresh_all()
        messagebox.showinfo("Next day", f"Date is now {lg.date_text(lg.today())}.\n"
                            f"{sent} reminder message(s) sent automatically.")

    def remind_on_login(self):
        """Pop-up for the student if a book is due in 3 days or is late."""
        lines = []
        for loan in lg.student_loans(self.user["reg_no"]):
            left = lg.days_left(loan)
            if left < 0:
                lines.append(f"LATE: {loan['book']['title']} - fine "
                             f"RWF {lg.fine_for(loan):,}")
            elif left <= max(lg.REMINDER_DAYS):
                lines.append(f"{loan['book']['title']} - due in {left} day(s)")
        if lines:
            messagebox.showwarning("Library reminder", "\n".join(lines))


if __name__ == "__main__":
    LibraryApp().mainloop()
