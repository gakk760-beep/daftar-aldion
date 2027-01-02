import flet as ft
import sqlite3
from datetime import datetime
import urllib.parse

DB = "debts.db"

def init_db():
    c = sqlite3.connect(DB)
    c.execute("""CREATE TABLE IF NOT EXISTS people(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        phone TEXT,
        opening_balance REAL DEFAULT 0,
        created_at TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS transactions(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        person_id INTEGER,
        amount REAL,
        kind TEXT,
        note TEXT,
        ts TEXT)""")
    c.commit(); c.close()

def get_people():
    c = sqlite3.connect(DB)
    rows = c.execute("""SELECT p.id, p.name, p.phone,
        COALESCE(p.opening_balance,0) + COALESCE((SELECT SUM(CASE WHEN kind='debt' THEN amount ELSE -amount END) FROM transactions WHERE person_id=p.id),0) AS balance
        FROM people p ORDER BY p.id DESC""").fetchall()
    c.close(); return rows

def add_person(name, phone, opening):
    c = sqlite3.connect(DB)
    c.execute("INSERT INTO people(name,phone,opening_balance,created_at) VALUES(?,?,?,?)",
              (name, phone, opening, datetime.now().isoformat()))
    c.commit(); c.close()

def get_tx(pid):
    c = sqlite3.connect(DB)
    rows = c.execute("SELECT id,amount,kind,note,ts FROM transactions WHERE person_id=? ORDER BY id DESC",(pid,)).fetchall()
    c.close(); return rows

def add_tx(pid, amount, kind, note=""):
    c = sqlite3.connect(DB)
    c.execute("INSERT INTO transactions(person_id,amount,kind,note,ts) VALUES(?,?,?,?,?)",
              (pid, amount, kind, note, datetime.now().isoformat()))
    c.commit(); c.close()

def fmt(n):
    return f"{int(round(n)):,}"

def main(page: ft.Page):
    page.title = "دفتر الديون"
    page.rtl = True
    page.theme_mode = ft.ThemeMode.LIGHT
    page.bgcolor = "#FDF6E3"
    page.padding = 0
    page.scroll = ft.ScrollMode.AUTO
    init_db()

    state = {"filter": "all", "query": ""}
    stats_row = ft.Row(spacing=8)
    people_list = ft.Column(spacing=10)
    search = ft.TextField(hint_text="🔍 ابحث بالاسم أو الهاتف...", border_radius=14,
                          bgcolor="white", border_color="#E0D9C7",
                          on_change=lambda e: (state.update(query=e.control.value), refresh()))

    def refresh():
        rows = get_people()
        total = sum(r[3] for r in rows if r[3] > 0)
        today = datetime.now().strftime("%Y-%m-%d")
        today_paid = 0
        c = sqlite3.connect(DB)
        for amt, ts in c.execute("SELECT amount,ts FROM transactions WHERE kind='payment'"):
            if ts[:10] == today: today_paid += amt
        c.close()
        stats_row.controls = [
            stat_card("مجموع الديون", fmt(total), "#C62828"),
            stat_card("دفعات اليوم", fmt(today_paid), "#2E7D32"),
            stat_card("عدد الأشخاص", str(len(rows)), "#0F6E5C"),
        ]
        q = state["query"].strip()
        items = []
        for pid, name, phone, bal in rows:
            if q and q not in (name or "") and q not in (phone or ""): continue
            if state["filter"]=="debt" and bal<=0: continue
            if state["filter"]=="paid" and bal>0: continue
            items.append(person_card(pid, name, phone, bal))
        people_list.controls = items or [ft.Text("لا يوجد أشخاص بعد — اضغط '+ شخص جديد'", color="grey")]
        page.update()

    def stat_card(title, val, color):
        return ft.Container(
            content=ft.Column([
                ft.Text(title, size=11, color="grey"),
                ft.Text(val, size=20, weight=ft.FontWeight.BOLD, color=color),
                ft.Text("ل.س", size=10, color="grey")],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=2),
            padding=10, bgcolor="white", border_radius=14, expand=True,
            border=ft.Border.all(1, "#E0D9C7"))

    def person_card(pid, name, phone, bal):
        color = "#C62828" if bal > 0 else "#2E7D32"
        status = "عليه" if bal > 0 else "خالص ✓"
        avatar = ft.CircleAvatar(bgcolor="#D6EAF8", content=ft.Text(name[:1] if name else "؟", color="#1F618D"))
        return ft.Container(
            content=ft.Row([
                avatar,
                ft.Column([
                    ft.Text(name, size=16, weight=ft.FontWeight.BOLD),
                    ft.Text(phone or "—", size=12, color="grey")],
                    expand=True, horizontal_alignment=ft.CrossAxisAlignment.END),
                ft.Column([
                    ft.Text(fmt(bal), size=18, color=color, weight=ft.FontWeight.BOLD),
                    ft.Text(status, size=10, color=color)],
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER)],
                vertical_alignment=ft.CrossAxisAlignment.CENTER, spacing=8),
            padding=14, bgcolor="white", border_radius=16,
            border=ft.Border.all(1, "#E0D9C7"),
            on_click=lambda e, p=pid, n=name, ph=phone, b=bal: open_person(p, n, ph, b))

    def add_person_dialog(e=None):
        name_f = ft.TextField(label="الاسم *", hint_text="مثال: أبو محمد", border_color="#0F6E5C")
        phone_f = ft.TextField(label="رقم الهاتف (اختياري)", hint_text="09xxxxxxxx", keyboard_type=ft.KeyboardType.PHONE)
        bal_f = ft.TextField(label="رصيد سابق (اختياري)", value="0", keyboard_type=ft.KeyboardType.NUMBER)
        def save(e):
            if not name_f.value.strip(): return
            try: op = float(bal_f.value or 0)
            except: op = 0
            add_person(name_f.value.strip(), phone_f.value.strip(), op)
            dlg.open = False; page.update(); refresh()
        dlg = ft.AlertDialog(
            modal=True, bgcolor="#FDF6E3",
            title=ft.Text("شخص جديد", weight=ft.FontWeight.BOLD, color="#0F6E5C"),
            content=ft.Column([name_f, phone_f, bal_f], tight=True, spacing=10),
            actions=[ft.TextButton("إلغاء", on_click=lambda e:(page.pop_dialog(),page.update())),
                     ft.Button("إضافة", bgcolor="#0F6E5C", color="white", on_click=save)])
        page.overlay.append(dlg); dlg.open=True; page.update()

    def open_person(pid, name, phone, bal):
        tx_col = ft.Column(spacing=8)
        def render():
            txs = get_tx(pid)
            tx_col.controls = [
                ft.Container(
                    content=ft.Row([
                        ft.Text(f"{'+' if k=='debt' else '-'}{fmt(a)}",
                                color="#C62828" if k=='debt' else "#2E7D32",
                                size=17, weight=ft.FontWeight.BOLD),
                        ft.Column([
                            ft.Text(n or ("دين" if k=='debt' else "دفعة"), size=13),
                            ft.Text(ts[:16], size=10, color="grey")], expand=True)],
                        spacing=8),
                    padding=10, bgcolor="white", border_radius=10,
                    border=ft.Border.all(1, "#E0D9C7"))
                for _,a,k,n,ts in txs
            ] or [ft.Text("لا حركات بعد", color="grey")]
            page.update()

        def ask_tx(kind):
            f = ft.TextField(label="المبلغ (ل.س)", keyboard_type=ft.KeyboardType.NUMBER, border_color="#0F6E5C")
            note = ft.TextField(label="البيان (اختياري)", hint_text="مثال: كيس رز")
            def ok(e):
                try: amt = float(f.value)
                except: return
                if amt<=0: return
                add_tx(pid, amt, kind, note.value.strip() or ("دين جديد" if kind=='debt' else "دفعة"))
                dlg.open=False; page.update(); render()
            dlg = ft.AlertDialog(
                bgcolor="#FDF6E3",
                title=ft.Text("دين جديد" if kind=='debt' else "تسجيل دفعة"),
                content=ft.Column([f, note], tight=True, spacing=10),
                actions=[ft.TextButton("إلغاء", on_click=lambda e:(page.pop_dialog(),page.update())),
                         ft.Button("حفظ", bgcolor="#0F6E5C", color="white", on_click=ok)])
            page.overlay.append(dlg); dlg.open=True; page.update()

        def send_whatsapp(e):
            if not phone: 
                page.snack_bar = ft.SnackBar(ft.Text("لا يوجد رقم هاتف لهذا الشخص"))
                page.snack_bar.open = True; page.update(); return
            msg = f"مرحباً {name}،\nالرصيد الحالي: {fmt(bal)} ل.س\nشكراً لتعاملك معنا 🌹"
            ph = phone.replace("+","").replace(" ","").replace("-","")
            if ph.startswith("0"): ph = "963" + ph[1:]
            url = f"https://wa.me/{ph}?text={urllib.parse.quote(msg)}"
            page.launch_url(url)

        view = ft.Column([
            ft.Container(
                ft.Row([
                    ft.IconButton(ft.Icons.ARROW_BACK, icon_color="white", on_click=lambda e: (page.views.pop() if len(page.views) > 1 else None if len(page.views) > 1 else None, page.update())),
                    ft.Text(name, size=20, weight=ft.FontWeight.BOLD, color="white"),
                    ft.IconButton(ft.Icons.PHONE, icon_color="white", on_click=lambda e: page.launch_url(f"tel:{phone}") if phone else None),
                    ft.IconButton(ft.Icons.CHAT, icon_color="white", on_click=send_whatsapp)],
                    alignment=ft.MainAxisAlignment.START),
                bgcolor="#0F6E5C", padding=10),
            ft.Container(
                ft.Column([
                    ft.Text("الرصيد الحالي", size=13, color="white70"),
                    ft.Text(f"{fmt(bal)} ل.س", size=28, color="white", weight=ft.FontWeight.BOLD)],
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=4),
                bgcolor="#0F6E5C", padding=16, margin=ft.Margin.all(12),
                border_radius=16, alignment=ft.Alignment.CENTER),
            ft.Row([
                ft.Button("+ دين جديد", bgcolor="#C62828", color="white",
                                  style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=12)),
                                  on_click=lambda e: ask_tx("debt")),
                ft.Button("- تسجيل دفعة", bgcolor="#2E7D32", color="white",
                                  style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=12)),
                                  on_click=lambda e: ask_tx("payment"))],
                alignment=ft.MainAxisAlignment.CENTER, spacing=10),
            ft.Divider(),
            tx_col
        ], spacing=10, scroll=ft.ScrollMode.AUTO)
        if not page.views:
            page.views.append(ft.View("/", [ft.Text("")]))
        page.views.append(ft.View("/person", [ft.Container(view, padding=10, bgcolor="#FDF6E3", expand=True)]))
        render(); page.update()

    # ==== الشاشة الرئيسية ====
    header = ft.Container(
        ft.Row([
            ft.Column([
                ft.Text("📒 دفتر الديون", color="white", size=22, weight=ft.FontWeight.BOLD),
                ft.Text("إدارة ديون العملاء", color="white70", size=12)]),
        ], alignment=ft.MainAxisAlignment.START),
        bgcolor="#0F6E5C", padding=16)

    filter_row = ft.Row(spacing=8, scroll=ft.ScrollMode.AUTO)

    def fbtn(label, key):
        active = state["filter"] == key
        return ft.Button(label,
            bgcolor="#0F6E5C" if active else "white",
            color="white" if active else "black",
            style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=20)),
            on_click=lambda e: (state.update(filter=key), refresh()))

    filter_row.controls = [fbtn("الكل","all"), fbtn("عليهم دين","debt"), fbtn("خالصين","paid")]

    content = ft.Column([
        header,
        ft.Container(ft.Column([
            stats_row, filter_row, search, people_list
        ], spacing=12), padding=12)
    ], spacing=0)

    page.add(ft.SafeArea(content, expand=True))
    page.floating_action_button = ft.FloatingActionButton(
        content=ft.Icon(ft.Icons.PERSON_ADD, color="white"),
        bgcolor="#0F6E5C",
        on_click=add_person_dialog)
    refresh()

ft.run(main)
