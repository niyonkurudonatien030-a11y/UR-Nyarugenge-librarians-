# library_analysis.py
"""Analysis of the library with NumPy (numbers) and Matplotlib (charts).

draw_dashboard(fig) draws 4 charts on a Matplotlib Figure. The GUI shows that
figure inside a window; run this file alone to save it as a PNG picture.
"""
import numpy as np
from matplotlib.figure import Figure

import books_data as bd
import students_data as sd
import library_logic as lg

# One colour per status, used the same way in every chart
COLOR = {"Available": "#2a9d8f", "Borrowed": "#e9a23b", "Lost": "#b42318"}
INK = "#243447"
GRID = "#dbe4ec"


def subject_counts():
    """Return subjects and NumPy arrays: available, borrowed, lost per subject."""
    avail = [b["affiliation"] for b in bd.available_books]
    borrowed = [l["book"]["affiliation"] for l in bd.borrowed_books]
    lost = [l["book"]["affiliation"] for l in bd.lost_books]
    subjects = sorted(set(avail + borrowed + lost))

    def count(names):
        arr = np.array(names)
        return np.array([int(np.sum(arr == s)) for s in subjects])
    return subjects, count(avail), count(borrowed), count(lost)


def cost_by_subject():
    """Average book cost (RWF) of every subject, using np.mean."""
    all_books = (bd.available_books + [l["book"] for l in bd.borrowed_books]
                 + [l["book"] for l in bd.lost_books])
    subjects = sorted({b["affiliation"] for b in all_books})
    means = [np.mean([b["cost"] for b in all_books if b["affiliation"] == s])
             for s in subjects]
    return subjects, np.array(means)


def statistics():
    """Main library numbers as a list of (label, value) pairs."""
    all_books = (bd.available_books + [l["book"] for l in bd.borrowed_books]
                 + [l["book"] for l in bd.lost_books])
    costs = np.array([b["cost"] for b in all_books])
    years = np.array([b["year"] for b in all_books])
    n_avail, n_borrowed, n_lost = (len(bd.available_books),
                                   len(bd.borrowed_books), len(bd.lost_books))
    total = len(all_books)
    fines = sum(lg.accruing_fines(r) for r in sd.students)
    debts = sum(sd.debts.values())
    return [
        ("Book titles in the library", total),
        ("Available now", n_avail),
        ("Borrowed now", n_borrowed),
        ("Lost", n_lost),
        ("Share of books on loan", f"{100 * n_borrowed / total:.1f} %"),
        ("Total value of books (RWF)", f"{int(np.sum(costs)):,}"),
        ("Mean book cost (RWF)", f"{np.mean(costs):,.0f}"),
        ("Median book cost (RWF)", f"{np.median(costs):,.0f}"),
        ("Std. deviation of cost (RWF)", f"{np.std(costs):,.0f}"),
        ("Average publication year", f"{np.mean(years):.0f}"),
        ("Fines running now (RWF)", f"{fines:,}"),
        ("Unpaid debts recorded (RWF)", f"{debts:,}"),
        ("Messages sent", len(sd.messages)),
    ]


def _style(ax, title):
    ax.set_title(title, loc="left", fontsize=10, fontweight="bold", color=INK)
    ax.tick_params(colors=INK, labelsize=8)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def draw_dashboard(fig):
    """Draw the four charts on the Figure fig."""
    fig.clear()
    fig.set_facecolor("white")
    axes = fig.subplots(2, 2)
    ax1, ax2, ax3, ax4 = axes.ravel()

    # 1. Books per subject, split by status (stacked bars)
    subjects, avail, borrowed, lost = subject_counts()
    x = np.arange(len(subjects))
    ax1.bar(x, avail, color=COLOR["Available"], label="Available",
            edgecolor="white", linewidth=1.5)
    ax1.bar(x, borrowed, bottom=avail, color=COLOR["Borrowed"],
            label="Borrowed", edgecolor="white", linewidth=1.5)
    ax1.bar(x, lost, bottom=avail + borrowed, color=COLOR["Lost"],
            label="Lost", edgecolor="white", linewidth=1.5)
    ax1.set_xticks(x)
    ax1.set_xticklabels(subjects, rotation=35, ha="right")
    ax1.yaxis.get_major_locator().set_params(integer=True)
    ax1.legend(fontsize=7, frameon=False)
    _style(ax1, "Books per subject")

    # 2. Share of books by status (donut)
    sizes = np.array([avail.sum(), borrowed.sum(), lost.sum()])
    names = ["Available", "Borrowed", "Lost"]
    keep = sizes > 0
    ax2.pie(sizes[keep], colors=[COLOR[n] for n, k in zip(names, keep) if k],
            labels=[f"{n}\n{s}" for n, s, k in zip(names, sizes, keep) if k],
            startangle=90, counterclock=False, textprops={"fontsize": 8,
            "color": INK}, wedgeprops={"width": 0.42, "edgecolor": "white",
                                       "linewidth": 2})
    ax2.set_title("Where the books are", loc="left", fontsize=10,
                  fontweight="bold", color=INK)

    # 3. Average cost per subject (horizontal bars, sorted with NumPy)
    subj, means = cost_by_subject()
    order = np.argsort(means)
    ax3.barh(np.array(subj)[order], means[order] / 1000, color="#176b87")
    ax3.set_xlabel("Average cost (thousand RWF)", fontsize=8, color=INK)
    _style(ax3, "Average book cost per subject")
    ax3.grid(axis="x", color=GRID, linewidth=0.8)
    ax3.grid(axis="y", visible=False)

    # 4. Days left (+) or late (-) for every borrowed book
    loans = bd.borrowed_books
    if loans:
        left = np.array([lg.days_left(l) for l in loans])
        labels = [f"{l['book']['code']}\n{l['reg_no'][-3:]}" for l in loans]
        colors = [COLOR["Lost"] if d < 0 else COLOR["Borrowed"] for d in left]
        ax4.bar(labels, left, color=colors)
        ax4.axhline(0, color=INK, linewidth=1)
        for i, d in enumerate(left):
            note = f"{d} left" if d >= 0 else f"fine {-d * lg.FINE_PER_DAY:,}"
            ax4.annotate(note, (i, d), ha="center", fontsize=7, color=INK,
                         va="bottom" if d >= 0 else "top",
                         xytext=(0, 3 if d >= 0 else -3),
                         textcoords="offset points")
        ax4.margins(y=0.25)
        ax4.set_ylabel("Days (negative = late)", fontsize=8, color=INK)
    else:
        ax4.text(0.5, 0.5, "No borrowed books", ha="center", color=INK)
        ax4.set_axis_off()
    _style(ax4, "Borrowed books: days left or late")
    fig.tight_layout(pad=1.6)
    return fig


def save_dashboard(path="library_analysis.png"):
    """Save the dashboard as a PNG picture (for the project report)."""
    fig = Figure(figsize=(11, 7))
    draw_dashboard(fig)
    fig.savefig(path, dpi=150)
    return path


if __name__ == "__main__":
    for label, value in statistics():
        print(f"{label:<34}{value}")
    print("Saved:", save_dashboard())
