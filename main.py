import cv2
import tkinter as tk
from tkinter import ttk, messagebox
from PIL import Image, ImageTk
import sqlite3
from datetime import datetime
import random

from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm

# ============================================================
#  DESIGN TOKENS
# ============================================================
# Palette — Medical Professional (navy / sky / slate)
C_NAVY        = "#0F1F3D"   # sidebar, header accents
C_NAVY_LIGHT  = "#1A3260"   # sidebar hover
C_SKY         = "#2980D9"   # primary action
C_SKY_LIGHT   = "#3B95F0"   # hover
C_SKY_PALE    = "#EBF4FF"   # subtle fills

C_BG          = "#F0F2F7"   # page background
C_SURFACE     = "#FFFFFF"   # cards, panels
C_BORDER      = "#DDE2EC"   # dividers, input borders
C_BORDER_MED  = "#B8C2D8"   # stronger border

C_TEXT        = "#1A202C"   # primary text
C_TEXT_SUB    = "#64748B"   # secondary / muted
C_TEXT_HINT   = "#A0AEC0"   # placeholder / hint

C_SUCCESS     = "#16A34A"
C_SUCCESS_BG  = "#DCFCE7"
C_ERROR       = "#DC2626"
C_ERROR_BG    = "#FEE2E2"
C_WARNING     = "#D97706"
C_WARNING_BG  = "#FEF3C7"

# Typography
FONT          = "Segoe UI"
FONT_MONO     = "Consolas"

# Sizing
SIDEBAR_W     = 230
HEADER_H      = 56
RADIUS        = 6  # Tkinter doesn't natively support border-radius, but used for reference

# ============================================================
#  DATABASE
# ============================================================
conn   = sqlite3.connect("hospital_visus.db")
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS patients (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT,
    patient_id TEXT
)
""")
cursor.execute("""
CREATE TABLE IF NOT EXISTS exams (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER,
    date TEXT,
    eye TEXT,
    visus TEXT
)
""")
conn.commit()

# ============================================================
#  CAMERA
# ============================================================
def init_camera():
    for i in range(3):
        cap = cv2.VideoCapture(i)
        if cap.isOpened():
            return cap
    return None

cap = init_camera()
face_cascade = cv2.CascadeClassifier(
    cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
)

# ============================================================
#  TEST STATE
# ============================================================
LETTERS = ["E","F","P","T","O","Z","L","D"]
SNELLEN = ["6/60","6/36","6/24","6/18","6/12","6/6"]
SIZES   = [118, 96, 78, 60, 44, 30]

level   = 0
correct = 0
wrong   = 0
current_letter = random.choice(LETTERS)
current_eye    = "-"
test_active    = False

selected_patient_db_id = None
selected_patient_name  = ""
selected_patient_code  = ""

# ============================================================
#  ROOT WINDOW
# ============================================================
root = tk.Tk()
root.title("VisionSys Pro — Hospital Visual Acuity System")
root.geometry("1360x780")
root.minsize(1100, 680)
root.configure(bg=C_BG)

# ============================================================
#  HELPERS — styled widget factories
# ============================================================

def make_label(parent, text="", size=11, weight="normal",
               color=C_TEXT, bg=C_SURFACE, **kw):
    return tk.Label(parent, text=text,
                    font=(FONT, size, weight),
                    fg=color, bg=bg, **kw)

def make_entry(parent, placeholder="", width=28):
    """Create a styled entry widget with placeholder support."""
    e = tk.Entry(parent,
                 font=(FONT, 11),
                 fg=C_TEXT_HINT,
                 bg=C_SURFACE,
                 relief="flat",
                 insertbackground=C_TEXT,
                 bd=0,
                 width=width)

    def on_focus_in(_):
        if e.get() == placeholder:
            e.delete(0, "end")
            e.config(fg=C_TEXT)

    def on_focus_out(_):
        if e.get().strip() == "":
            e.insert(0, placeholder)
            e.config(fg=C_TEXT_HINT)

    e.insert(0, placeholder)
    e.bind("<FocusIn>",  on_focus_in)
    e.bind("<FocusOut>", on_focus_out)
    e._placeholder = placeholder
    return e

def entry_value(e):
    """Return real value or '' if still showing placeholder."""
    val = e.get().strip()
    return "" if val == e._placeholder else val

def labeled_entry(parent, label_text, placeholder="", width=30):
    """Create a bordered, labeled entry frame. Returns (frame, entry)."""
    wrapper = tk.Frame(parent, bg=C_SURFACE,
                       highlightbackground=C_BORDER,
                       highlightthickness=1)
    if label_text:
        tk.Label(wrapper, text=label_text,
                 font=(FONT, 9), fg=C_TEXT_SUB,
                 bg=C_SURFACE).pack(anchor="w", padx=10, pady=(7, 0))
    e = make_entry(wrapper, placeholder=placeholder, width=width)
    e.pack(fill="x", padx=10, pady=(2, 7))
    return wrapper, e

def make_divider(parent, bg=C_BORDER, height=1, pady=0):
    f = tk.Frame(parent, bg=bg, height=height)
    f.pack(fill="x", pady=pady)

def make_badge(parent, text, bg, fg, size=9):
    return tk.Label(parent, text=text,
                    font=(FONT, size, "bold"),
                    bg=bg, fg=fg,
                    padx=6, pady=2)

def primary_btn(parent, text, cmd, bg=C_SKY, fg="white", size=11):
    b = tk.Button(parent, text=text,
                  command=cmd,
                  font=(FONT, size, "bold"),
                  bg=bg, fg=fg,
                  activebackground=C_SKY_LIGHT,
                  activeforeground="white",
                  relief="flat",
                  cursor="hand2",
                  padx=16, pady=8)
    return b

def ghost_btn(parent, text, cmd):
    return tk.Button(parent, text=text,
                     command=cmd,
                     font=(FONT, 10),
                     bg=C_BG, fg=C_TEXT_SUB,
                     activebackground=C_BORDER,
                     relief="flat",
                     cursor="hand2",
                     padx=12, pady=6)

def card(parent, **kw):
    return tk.Frame(parent, bg=C_SURFACE,
                    highlightbackground=C_BORDER,
                    highlightthickness=1, **kw)

def section_title(parent, text, bg=C_SURFACE):
    make_label(parent, text, size=12, weight="bold",
               color=C_TEXT, bg=bg).pack(anchor="w",
                                         padx=20, pady=(16,4))
    make_divider(parent, bg=C_BORDER, height=1, pady=0)

# ============================================================
#  SIDEBAR
# ============================================================
sidebar = tk.Frame(root, bg=C_NAVY, width=SIDEBAR_W)
sidebar.pack(side="left", fill="y")
sidebar.pack_propagate(False)

# Logo block
logo_frame = tk.Frame(sidebar, bg=C_NAVY, pady=20)
logo_frame.pack(fill="x")

tk.Label(logo_frame, text="⊕",
         font=(FONT, 22, "bold"),
         fg=C_SKY, bg=C_NAVY).pack()
tk.Label(logo_frame, text="VisionSys Pro",
         font=(FONT, 13, "bold"),
         fg="white", bg=C_NAVY).pack()
tk.Label(logo_frame, text="Hospital Visual Acuity",
         font=(FONT, 8),
         fg="#7A94BA", bg=C_NAVY).pack()

tk.Frame(sidebar, bg=C_NAVY_LIGHT, height=1).pack(fill="x", padx=20, pady=4)

# Nav state
_active_nav = {"btn": None}

def nav_btn(text, icon, cmd, page_name):
    frame = tk.Frame(sidebar, bg=C_NAVY, cursor="hand2")
    inner = tk.Frame(frame, bg=C_NAVY)
    inner.pack(fill="x", padx=8, pady=2)

    tk.Label(inner, text=icon, font=(FONT, 11),
             fg="#7A94BA", bg=C_NAVY, width=2).pack(side="left")
    lbl = tk.Label(inner, text=text, font=(FONT, 10),
                   fg="#C8D6EC", bg=C_NAVY, anchor="w")
    lbl.pack(side="left", padx=4)

    def activate():
        # Reset previous
        if _active_nav["btn"]:
            old_frame, old_inner, old_lbl = _active_nav["btn"]
            old_frame.config(bg=C_NAVY)
            old_inner.config(bg=C_NAVY)
            old_lbl.config(bg=C_NAVY, fg="#C8D6EC")
            for w in old_inner.winfo_children():
                w.config(bg=C_NAVY)

        # Set active
        frame.config(bg=C_NAVY_LIGHT)
        inner.config(bg=C_NAVY_LIGHT)
        lbl.config(bg=C_NAVY_LIGHT, fg="white")
        for w in inner.winfo_children():
            w.config(bg=C_NAVY_LIGHT)

        _active_nav["btn"] = (frame, inner, lbl)
        cmd()

    for w in [frame, inner, lbl] + inner.winfo_children():
        try: w.bind("<Button-1>", lambda e, f=activate: f())
        except: pass

    frame.pack(fill="x", padx=8)
    frame._activate = activate
    return frame

# ============================================================
#  MAIN AREA
# ============================================================
main_area = tk.Frame(root, bg=C_BG)
main_area.pack(side="right", fill="both", expand=True)

# ---- Header bar ----
header_bar = tk.Frame(main_area, bg=C_SURFACE,
                      highlightbackground=C_BORDER,
                      highlightthickness=1,
                      height=HEADER_H)
header_bar.pack(fill="x")
header_bar.pack_propagate(False)

page_title_lbl = tk.Label(header_bar, text="Dashboard",
                           font=(FONT, 15, "bold"),
                           fg=C_TEXT, bg=C_SURFACE)
page_title_lbl.pack(side="left", padx=24)

status_pill = tk.Label(header_bar, text="● Sistem Siap",
                       font=(FONT, 9),
                       fg=C_SUCCESS, bg=C_SUCCESS_BG,
                       padx=10, pady=4)
status_pill.pack(side="right", padx=16)

date_lbl = tk.Label(header_bar,
                    text=datetime.now().strftime("%d %B %Y"),
                    font=(FONT, 9), fg=C_TEXT_SUB, bg=C_SURFACE)
date_lbl.pack(side="right", padx=8)

def set_status(txt, kind="normal"):
    colors_map = {
        "success": (C_SUCCESS, C_SUCCESS_BG),
        "error":   (C_ERROR,   C_ERROR_BG),
        "warning": (C_WARNING, C_WARNING_BG),
        "normal":  (C_TEXT_SUB, C_BG),
    }
    fg, bg = colors_map.get(kind, colors_map["normal"])
    status_pill.config(text=f"● {txt}", fg=fg, bg=bg)

# ============================================================
#  PAGE CONTAINER
# ============================================================
container = tk.Frame(main_area, bg=C_BG)
container.pack(fill="both", expand=True)

pages = {}

def show_page(name, title=""):
    for p in pages.values():
        p.pack_forget()
    pages[name].pack(fill="both", expand=True)
    page_title_lbl.config(text=title or name.capitalize())

# ============================================================
#  PAGE: DASHBOARD
# ============================================================
dash_page = tk.Frame(container, bg=C_BG)
pages["dashboard"] = dash_page

# Stat cards row
stat_row = tk.Frame(dash_page, bg=C_BG)
stat_row.pack(fill="x", padx=24, pady=20)

def stat_card(parent, title, value_var, accent=C_SKY):
    c = tk.Frame(parent, bg=C_SURFACE,
                 highlightbackground=C_BORDER,
                 highlightthickness=1)
    c.pack(side="left", padx=8, ipadx=24, ipady=16, fill="both", expand=True)

    # Left accent stripe
    stripe = tk.Frame(c, bg=accent, width=4)
    stripe.pack(side="left", fill="y")

    inner = tk.Frame(c, bg=C_SURFACE)
    inner.pack(side="left", padx=16, pady=14)

    tk.Label(inner, text=title, font=(FONT, 9),
             fg=C_TEXT_SUB, bg=C_SURFACE).pack(anchor="w")
    val_lbl = tk.Label(inner, textvariable=value_var,
                        font=(FONT, 28, "bold"),
                        fg=C_TEXT, bg=C_SURFACE)
    val_lbl.pack(anchor="w")
    return c

stat_patients = tk.StringVar(value="0")
stat_exams    = tk.StringVar(value="0")
stat_today    = tk.StringVar(value="0")

stat_card(stat_row, "Total Pasien Terdaftar", stat_patients, C_SKY)
stat_card(stat_row, "Total Pemeriksaan",       stat_exams,    C_SUCCESS)
stat_card(stat_row, "Pemeriksaan Hari Ini",    stat_today,    C_WARNING)

def update_stats():
    cursor.execute("SELECT COUNT(*) FROM patients")
    stat_patients.set(str(cursor.fetchone()[0]))
    cursor.execute("SELECT COUNT(*) FROM exams")
    stat_exams.set(str(cursor.fetchone()[0]))
    today = datetime.now().strftime("%Y-%m-%d")
    cursor.execute("SELECT COUNT(*) FROM exams WHERE date LIKE ?", (f"{today}%",))
    stat_today.set(str(cursor.fetchone()[0]))

# Recent exams table on dashboard
dash_recent_frame = card(dash_page)
dash_recent_frame.pack(fill="both", expand=True, padx=24, pady=(0,20))

section_title(dash_recent_frame, "Pemeriksaan Terbaru")

style = ttk.Style()
style.theme_use("clam")
style.configure("Dashboard.Treeview",
                background=C_SURFACE,
                foreground=C_TEXT,
                rowheight=36,
                fieldbackground=C_SURFACE,
                font=(FONT, 10),
                borderwidth=0)
style.configure("Dashboard.Treeview.Heading",
                background=C_BG,
                foreground=C_TEXT_SUB,
                font=(FONT, 9, "bold"),
                relief="flat",
                borderwidth=0)
style.map("Dashboard.Treeview",
          background=[("selected", C_SKY_PALE)],
          foreground=[("selected", C_TEXT)])

cols_dash = ("Tanggal", "Pasien", "ID Pasien", "Mata", "Visus")
dash_tree = ttk.Treeview(dash_recent_frame, columns=cols_dash,
                          show="headings", style="Dashboard.Treeview",
                          height=8)
for c in cols_dash:
    dash_tree.heading(c, text=c)
    dash_tree.column(c, anchor="w", width=160)
dash_tree.pack(fill="both", expand=True, padx=2)

# ============================================================
#  PAGE: TEST VISUS
# ============================================================
test_page = tk.Frame(container, bg=C_BG)
pages["test"] = test_page

test_body = tk.Frame(test_page, bg=C_BG)
test_body.pack(fill="both", expand=True, padx=16, pady=12)

# ---- LEFT: Camera + Snellen letter ----
left_panel = card(test_body)
left_panel.pack(side="left", fill="both", expand=True, padx=(0,8))

section_title(left_panel, "Kamera & Tampilan Huruf")

cam_inner = tk.Frame(left_panel, bg=C_SURFACE)
cam_inner.pack(fill="both", expand=True, padx=12, pady=8)

video_label = tk.Label(cam_inner, bg="#0A0E1A",
                       relief="flat", borderwidth=0)
video_label.pack(pady=(4,8), fill="x")

letter_label = tk.Label(cam_inner, text="",
                         font=("Arial", 120, "bold"),
                         bg=C_SURFACE, fg=C_TEXT)
letter_label.pack(pady=8)

level_bar_frame = tk.Frame(cam_inner, bg=C_SURFACE)
level_bar_frame.pack(fill="x", padx=16, pady=(4,12))

level_dots = []
for i in range(6):
    dot = tk.Label(level_bar_frame, text="●",
                   font=(FONT, 10),
                   fg=C_BORDER, bg=C_SURFACE)
    dot.pack(side="left", padx=4)
    level_dots.append(dot)

def update_level_dots(lv):
    for i, dot in enumerate(level_dots):
        dot.config(fg=C_SKY if i <= lv else C_BORDER)

# ---- RIGHT: Control panel ----
right_panel = tk.Frame(test_body, bg=C_BG, width=320)
right_panel.pack(side="right", fill="y")
right_panel.pack_propagate(False)

# Patient card
patient_card = card(right_panel)
patient_card.pack(fill="x", pady=(0,10))

section_title(patient_card, "Data Pasien")

p_inner = tk.Frame(patient_card, bg=C_SURFACE)
p_inner.pack(fill="x", padx=16, pady=(8,4))

ef_name, entry_name = labeled_entry(p_inner, "Nama Pasien", "Nama Lengkap", width=30)
ef_name.pack(fill="x", pady=(0,8))

ef_code, entry_code = labeled_entry(p_inner, "ID Pasien", "P-001", width=30)
ef_code.pack(fill="x", pady=(0,8))

def save_patient():
    global selected_patient_db_id, selected_patient_name, selected_patient_code
    name = entry_value(entry_name)
    code = entry_value(entry_code)
    if not name or not code:
        messagebox.showerror("Input Tidak Lengkap",
                             "Mohon isi Nama dan ID Pasien terlebih dahulu.")
        return
    cursor.execute("INSERT INTO patients(name,patient_id) VALUES(?,?)", (name, code))
    conn.commit()
    selected_patient_db_id = cursor.lastrowid
    selected_patient_name  = name
    selected_patient_code  = code
    patient_status_lbl.config(text=f"✓  {name}  ({code})",
                               fg=C_SUCCESS, bg=C_SURFACE)
    set_status(f"Pasien {name} tersimpan", "success")
    update_stats()

btn_save_patient = primary_btn(p_inner, "  Simpan Pasien  ", save_patient)
btn_save_patient.pack(anchor="w", pady=(4,12))

patient_status_lbl = tk.Label(p_inner, text="Belum ada pasien dipilih",
                               font=(FONT, 9, "italic"),
                               fg=C_TEXT_HINT, bg=C_SURFACE)
patient_status_lbl.pack(anchor="w", pady=(0,12))

# Test control card
test_card = card(right_panel)
test_card.pack(fill="x", pady=(0,10))

section_title(test_card, "Kontrol Tes")

t_inner = tk.Frame(test_card, bg=C_SURFACE)
t_inner.pack(fill="x", padx=16, pady=12)

# Eye selection & info
eye_info_lbl = tk.Label(t_inner, text="Pilih mata untuk memulai tes",
                         font=(FONT, 9), fg=C_TEXT_SUB, bg=C_SURFACE)
eye_info_lbl.pack(anchor="w", pady=(0,8))

eye_btn_row = tk.Frame(t_inner, bg=C_SURFACE)
eye_btn_row.pack(fill="x", pady=(0,4))

def start_test(eye):
    global current_eye, test_active, level, correct, wrong
    if selected_patient_db_id is None:
        messagebox.showerror("Pasien Belum Dipilih",
                             "Simpan data pasien terlebih dahulu.")
        return
    current_eye  = eye
    test_active  = True
    level        = 0
    correct      = 0
    wrong        = 0
    current_letter_refresh()
    eye_info_lbl.config(text=f"Sedang tes  →  Mata {eye}",
                        fg=C_SKY, font=(FONT, 9, "bold"))
    visus_badge.config(text=f"Visus  {SNELLEN[level]}",
                       fg=C_SKY, bg=C_SKY_PALE)
    update_level_dots(0)
    set_status(f"Tes dimulai — Mata {eye}", "normal")

def current_letter_refresh():
    letter_label.config(text=current_letter,
                        font=("Arial", SIZES[level], "bold"))

btn_left_eye  = primary_btn(eye_btn_row, "👁 Mata Kiri",
                             lambda: start_test("Kiri"),
                             bg=C_NAVY, fg="white", size=10)
btn_left_eye.pack(side="left", padx=(0,6))

btn_right_eye = primary_btn(eye_btn_row, "👁 Mata Kanan",
                              lambda: start_test("Kanan"),
                              bg=C_NAVY, fg="white", size=10)
btn_right_eye.pack(side="left")

make_divider(t_inner, bg=C_BORDER, height=1, pady=8)

# Visus + score display
score_row = tk.Frame(t_inner, bg=C_SURFACE)
score_row.pack(fill="x")

visus_badge = tk.Label(score_row, text="Visus  —",
                        font=(FONT, 11, "bold"),
                        fg=C_TEXT_SUB, bg=C_BG,
                        padx=12, pady=4)
visus_badge.pack(side="left")

score_lbl = tk.Label(score_row, text="✓ 0   ✗ 0",
                      font=(FONT_MONO, 10),
                      fg=C_TEXT_SUB, bg=C_SURFACE)
score_lbl.pack(side="right")

make_divider(t_inner, bg=C_BORDER, height=1, pady=8)

result_lbl = tk.Label(t_inner, text="",
                       font=(FONT, 10, "bold"),
                       bg=C_SURFACE)
result_lbl.pack(anchor="w")

def finish_test():
    global test_active
    if not test_active and selected_patient_db_id is None:
        return
    result = SNELLEN[level]
    cursor.execute("""
    INSERT INTO exams(patient_id,date,eye,visus)
    VALUES(?,?,?,?)
    """, (selected_patient_db_id,
          datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
          current_eye, result))
    conn.commit()
    load_data()
    update_stats()
    set_status(f"Selesai — Mata {current_eye}  →  {result}", "success")
    visus_badge.config(text=f"Hasil: {result}", fg=C_SUCCESS, bg=C_SUCCESS_BG)
    eye_info_lbl.config(text=f"Tes selesai — Mata {current_eye}",
                        fg=C_TEXT_SUB, font=(FONT, 9))
    result_lbl.config(text=f"Visus Mata {current_eye}: {result}",
                       fg=C_SUCCESS)
    test_active = False

btn_finish = ghost_btn(t_inner, "  Selesai / Simpan Hasil  ", finish_test)
btn_finish.pack(anchor="w", pady=(8,4))

def key_input(e):
    global current_letter, level, correct, wrong
    if not test_active:
        return
    if e.char.upper() == current_letter:
        correct += 1
        set_status("✔  Benar", "success")
        if correct >= 2 and level < 5:
            level  += 1
            correct = 0
            update_level_dots(level)
    else:
        wrong += 1
        set_status("✖  Salah", "error")
        if wrong >= 2:
            finish_test()
            return
    current_letter = random.choice(LETTERS)
    current_letter_refresh()
    visus_badge.config(text=f"Visus  {SNELLEN[level]}", fg=C_SKY, bg=C_SKY_PALE)
    score_lbl.config(text=f"✓ {correct}   ✗ {wrong}")

# Instructions card
instr_card = card(right_panel)
instr_card.pack(fill="x")

section_title(instr_card, "Petunjuk")

for line in [
    "1. Simpan data pasien",
    "2. Pilih mata yang dites",
    "3. Ketik huruf yang tampil di layar",
    "4. 2 benar → naik level",
    "5. 2 salah → tes selesai otomatis",
]:
    tk.Label(instr_card, text=line, font=(FONT, 9), fg=C_TEXT_SUB,
             bg=C_SURFACE, anchor="w").pack(anchor="w", padx=20, pady=1)

tk.Label(instr_card, text="", bg=C_SURFACE).pack(pady=4)

# ============================================================
#  PAGE: RIWAYAT
# ============================================================
history_page = tk.Frame(container, bg=C_BG)
pages["history"] = history_page

hist_card = card(history_page)
hist_card.pack(fill="both", expand=True, padx=24, pady=16)

# Toolbar
hist_toolbar = tk.Frame(hist_card, bg=C_SURFACE)
hist_toolbar.pack(fill="x", padx=16, pady=12)

make_label(hist_toolbar, "Riwayat Pemeriksaan", size=12, weight="bold",
           bg=C_SURFACE).pack(side="left")

def export_pdf():
    selected = hist_tree.selection()
    if not selected:
        messagebox.showerror("Pilih Baris",
                             "Pilih salah satu baris riwayat terlebih dahulu.")
        return
    data = hist_tree.item(selected[0])["values"]

    doc    = SimpleDocTemplate("laporan_visus.pdf",
                               rightMargin=2*cm, leftMargin=2*cm,
                               topMargin=2*cm, bottomMargin=2*cm)
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle("title",
                                  parent=styles["Title"],
                                  fontSize=16,
                                  spaceAfter=6)
    sub_style   = ParagraphStyle("sub",
                                  parent=styles["Normal"],
                                  fontSize=9,
                                  textColor=colors.HexColor("#64748B"))

    elements = [
        Paragraph("Laporan Pemeriksaan Visus", title_style),
        Paragraph("Hospital Visual Acuity System — VisionSys Pro", sub_style),
        Spacer(1, 18),
    ]

    table_data = [
        ["Field", "Keterangan"],
        ["Tanggal Pemeriksaan", data[0]],
        ["Nama Pasien",         data[1]],
        ["ID Pasien",           data[2]],
        ["Mata",                data[3]],
        ["Hasil Visus",         data[4]],
    ]

    tbl = Table(table_data, colWidths=[5*cm, 10*cm])
    tbl.setStyle(TableStyle([
        ("BACKGROUND",  (0,0), (-1,0), colors.HexColor("#0F1F3D")),
        ("TEXTCOLOR",   (0,0), (-1,0), colors.white),
        ("FONTNAME",    (0,0), (-1,0), "Helvetica-Bold"),
        ("FONTSIZE",    (0,0), (-1,0), 10),
        ("ROWBACKGROUNDS", (0,1), (-1,-1),
         [colors.white, colors.HexColor("#F0F2F7")]),
        ("GRID",        (0,0), (-1,-1), 0.5, colors.HexColor("#DDE2EC")),
        ("FONTSIZE",    (0,1), (-1,-1), 10),
        ("LEFTPADDING", (0,0), (-1,-1), 10),
        ("TOPPADDING",  (0,0), (-1,-1), 7),
        ("BOTTOMPADDING",(0,0),(-1,-1), 7),
    ]))

    elements.append(tbl)
    doc.build(elements)
    messagebox.showinfo("Export Berhasil",
                        "File laporan_visus.pdf berhasil dibuat.")

primary_btn(hist_toolbar, "  ↓  Export PDF  ", export_pdf,
            bg=C_SUCCESS).pack(side="right")

make_divider(hist_card, bg=C_BORDER, height=1)

# Treeview
style.configure("History.Treeview",
                background=C_SURFACE,
                foreground=C_TEXT,
                rowheight=38,
                fieldbackground=C_SURFACE,
                font=(FONT, 10),
                borderwidth=0)
style.configure("History.Treeview.Heading",
                background=C_BG,
                foreground=C_TEXT_SUB,
                font=(FONT, 9, "bold"),
                relief="flat",
                borderwidth=0,
                padding=(8,8))
style.map("History.Treeview",
          background=[("selected", C_SKY_PALE)],
          foreground=[("selected", C_TEXT)])

hist_cols = ("Tanggal", "Pasien", "ID Pasien", "Mata", "Visus")
hist_tree = ttk.Treeview(hist_card, columns=hist_cols,
                          show="headings",
                          style="History.Treeview")
hist_tree.tag_configure("stripe", background=C_BG)

col_widths = {"Tanggal": 180, "Pasien": 180, "ID Pasien": 120,
              "Mata": 100, "Visus": 100}
for c in hist_cols:
    hist_tree.heading(c, text=c)
    hist_tree.column(c, anchor="w", width=col_widths.get(c, 140))

scrollbar = ttk.Scrollbar(hist_card, orient="vertical",
                           command=hist_tree.yview)
hist_tree.configure(yscrollcommand=scrollbar.set)
scrollbar.pack(side="right", fill="y", padx=(0,4), pady=4)
hist_tree.pack(fill="both", expand=True, padx=4, pady=4)

def load_data():
    for i in hist_tree.get_children():
        hist_tree.delete(i)
    for i in dash_tree.get_children():
        dash_tree.delete(i)

    cursor.execute("""
    SELECT exams.date, patients.name, patients.patient_id, exams.eye, exams.visus
    FROM exams
    JOIN patients ON exams.patient_id = patients.id
    ORDER BY exams.id DESC
    """)
    rows = cursor.fetchall()
    for idx, row in enumerate(rows):
        tag = "stripe" if idx % 2 else ""
        hist_tree.insert("", "end", values=row, tags=(tag,))
    for row in rows[:10]:
        dash_tree.insert("", "end", values=row)

# ============================================================
#  NAVIGATION WIRING
# ============================================================
nav_dashboard = nav_btn("Dashboard", "⊞",
                         lambda: show_page("dashboard","Dashboard"),
                         "dashboard")
nav_test      = nav_btn("Tes Visus",  "◎",
                         lambda: show_page("test","Tes Visual Acuity"),
                         "test")
nav_history   = nav_btn("Riwayat",    "≡",
                         lambda: [show_page("history","Riwayat Pemeriksaan"),
                                  load_data()],
                         "history")

# Footer on sidebar
tk.Frame(sidebar, bg=C_NAVY_LIGHT, height=1).pack(side="bottom",
                                                    fill="x", padx=20, pady=4)
tk.Label(sidebar, text="v2.0  •  Hospital Edition",
         font=(FONT, 7), fg="#4A6080", bg=C_NAVY).pack(side="bottom", pady=8)

# ============================================================
#  CAMERA UPDATE LOOP
# ============================================================
def update_cam():
    if cap is None:
        root.after(33, update_cam)
        return
    ret, frame = cap.read()
    if ret:
        gray  = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = face_cascade.detectMultiScale(gray, 1.1, 4)
        too_close = False
        for (x,y,w,h) in faces:
            if w > 180:
                too_close = True
            cv2.rectangle(frame,(x,y),(x+w,y+h),(41,128,185),2)

        if test_active:
            if too_close:
                letter_label.config(text="")
                set_status("⚠  Terlalu dekat ke kamera", "warning")
            else:
                letter_label.config(text=current_letter)

        frame   = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        img     = Image.fromarray(frame)
        imgtk   = ImageTk.PhotoImage(img)
        video_label.imgtk = imgtk
        video_label.config(image=imgtk)

    root.after(16, update_cam)

# ============================================================
#  STARTUP
# ============================================================
root.bind("<Key>", key_input)

load_data()
update_stats()

# Activate first nav item
nav_dashboard._activate()
show_page("dashboard", "Dashboard")
update_cam()

root.mainloop()

if cap:
    cap.release()
cv2.destroyAllWindows()
conn.close()