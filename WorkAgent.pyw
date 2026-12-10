import os, sys, logging, threading
from logging.handlers import RotatingFileHandler

BASE_DIR = os.path.dirname(sys.executable if getattr(sys, 'frozen', False) else os.path.abspath(__file__))

# 시작 단계의 모듈 오류도 기록하도록 외부 모듈보다 먼저 설정
LOG = logging.getLogger("WorkAgent")
LOG.setLevel(logging.INFO)
LOG.propagate = False
LOG_FILE = None
for log_dir in (BASE_DIR, os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "NamsunWorkAgent")):
    try:
        os.makedirs(log_dir, exist_ok=True)
        candidate = os.path.join(log_dir, "workagent.log")
        handler = RotatingFileHandler(candidate, maxBytes=1024 * 1024, backupCount=3, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
        LOG.addHandler(handler)
        LOG_FILE = candidate
        break
    except OSError:
        continue
if LOG_FILE is None:
    LOG.addHandler(logging.NullHandler())


def log_unhandled(exc_type, exc_value, exc_traceback):
    LOG.error("처리되지 않은 프로그램 오류", exc_info=(exc_type, exc_value, exc_traceback))


def log_thread_error(args):
    if args.exc_type is not SystemExit:
        LOG.error("백그라운드 작업 오류", exc_info=(args.exc_type, args.exc_value, args.exc_traceback))


sys.excepthook = log_unhandled
threading.excepthook = log_thread_error
logging.getLogger("apscheduler").addHandler(LOG.handlers[0])
logging.getLogger("apscheduler").setLevel(logging.WARNING)
logging.getLogger("apscheduler").propagate = False
LOG.info("프로그램 실행 요청")

try:
    import json, socket, winreg, calendar, datetime, ctypes, winsound
    import tkinter as tk
    from tkinter import filedialog, messagebox
    import customtkinter as ctk
    from tkinterdnd2 import DND_FILES, TkinterDnD
    from apscheduler.schedulers.background import BackgroundScheduler
    import pystray
    from PIL import Image, ImageDraw, ImageGrab
    from excel_worker import EXCEL_TASKS, run_excel_task
    from sticky_notes import StickyNotesManager
    from work_log import WorkLogManager, date_in_month, open_month_picker
except Exception:
    LOG.exception("필수 구성요소 불러오기 실패")
    raise SystemExit(1)

DATA_FILE = os.path.join(BASE_DIR, "agent_data.json")
STASH_DIR = os.path.join(BASE_DIR, "stash_files")
APP_NAME = "MyWorkAgent"

DEFAULT_DOCS = [{
    "title": "전산장비 인수 및 반납 확인서",
    "btn": "인수반납확인서",
    "path": r"C:\Users\namsun\Desktop\업무\각종조사모음\20261106_it자산 파악\전산장비_인수및반납_확인서.docx"
}]

BG_MAIN, BG_CARD, BG_ELEM, BG_DRAG, BORDER = "#0B0F19", "#131A2A", "#1C2538", "#28354D", "#26324B"
BLUE, GREEN, PURPLE, CYAN, AMBER = "#3B82F6", "#10B981", "#8B5CF6", "#06B6D4", "#F59E0B"
TEXT_MAIN, TEXT_MUTED = "#F8FAFC", "#94A3B8"


def load_data():
    today_dt = datetime.date.today()
    today = today_dt.isoformat()
    week_key = f"{today_dt.isocalendar()[0]}-W{today_dt.isocalendar()[1]}"
    month_key = today[:7]

    if not os.path.exists(DATA_FILE):
        data = {
            "routines": [{"text": "[일일] 전산실 서버 점검", "done": False}, {"text": "[일일] 일일재고 보유 게시판에 올리기", "done": False}],
            "todos": [], "periodic": [], "reminders": [], "docs": DEFAULT_DOCS,
            "excel_order": [t["id"] for t in EXCEL_TASKS], "stash": [],
            "sticky_notes": [], "sticky_trash": [], "work_logs": [],
            "last_reset_date": today, "last_reset_week": week_key, "last_reset_month": month_key,
            "daily_alert_time": "09:00"
        }
        save_data(data)
        return data

    with open(DATA_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)

    data.setdefault("todos", [])
    data.setdefault("periodic", [])
    data.setdefault("docs", DEFAULT_DOCS)
    data.setdefault("excel_order", [])
    data.setdefault("stash", [])
    data.setdefault("sticky_notes", [])
    data.setdefault("sticky_trash", [])
    data.setdefault("work_logs", [])
    changed = False

    # excel_worker.py에 새로 추가된 작업 ID가 있으면 순서 목록에 자동 편입
    known_ids = {t["id"] for t in EXCEL_TASKS}
    cleaned_order = [eid for eid in data["excel_order"] if eid in known_ids]
    for t in EXCEL_TASKS:
        if t["id"] not in cleaned_order:
            cleaned_order.append(t["id"])
    if cleaned_order != data["excel_order"]:
        data["excel_order"] = cleaned_order
        changed = True

    if data.get("last_reset_date") != today:
        for r in data["routines"]: r["done"] = False
        data["last_reset_date"] = today
        changed = True

    if data.get("last_reset_week") != week_key:
        for p in data["periodic"]:
            if p.get("cycle") == "weekly": p["done"] = False
        data["last_reset_week"] = week_key
        changed = True

    if data.get("last_reset_month") != month_key:
        for p in data["periodic"]:
            if p.get("cycle") == "monthly": p["done"] = False
        data["last_reset_month"] = month_key
        changed = True

    if changed: save_data(data)
    return data


DATA_LOCK = threading.Lock()

def save_data(data):
    with DATA_LOCK:
        tmp_file = DATA_FILE + ".tmp"
        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_file, DATA_FILE)


def set_autostart(enable: bool):
    key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_ALL_ACCESS)
        if enable:
            pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
            run_script = os.path.join(BASE_DIR, "run.pyw")
            target = run_script if os.path.exists(run_script) else os.path.abspath(__file__)
            exe = f'"{pyw if os.path.exists(pyw) else "pythonw"}" "{target}"'
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, exe)
        else:
            try: winreg.DeleteValue(key, APP_NAME)
            except FileNotFoundError: pass
        winreg.CloseKey(key)
        return True
    except Exception:
        return False


def check_autostart():
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_READ)
        winreg.QueryValueEx(key, APP_NAME)
        winreg.CloseKey(key)
        return True
    except FileNotFoundError:
        return False


class SlidePopup(ctk.CTkToplevel):
    """우측 하단 스무스 슬라이드-인 커스텀 알림 카드"""
    def __init__(self, master, title, msg, accent=BLUE, slot_idx=0, on_close=None, on_open=None, on_snooze=None):
        super().__init__(master)
        self.on_close_cb = on_close
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.configure(fg_color=accent)

        self.w = 370
        line_cnt = max(2, msg.count("\n") + 1 + len(msg) // 34)
        self.h = min(290, 128 + line_cnt * 19)

        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        self.target_x = sw - self.w - 18
        self.target_y = sh - 56 - self.h - (slot_idx * (self.h + 12))
        self.cur_y = sh + 10
        self.geometry(f"{self.w}x{self.h}+{self.target_x}+{self.cur_y}")

        card = ctk.CTkFrame(self, fg_color=BG_CARD, corner_radius=12, border_width=1, border_color=BORDER)
        card.pack(fill="both", expand=True, padx=2, pady=2)

        top = ctk.CTkFrame(card, fg_color="transparent")
        top.pack(fill="x", padx=14, pady=(11, 4))

        ctk.CTkLabel(top, text="●", font=("Segoe UI", 11), text_color=accent).pack(side="left", padx=(0, 6))
        ctk.CTkLabel(top, text=title, font=("맑은 고딕", 13, "bold"), text_color=TEXT_MAIN).pack(side="left")
        ctk.CTkLabel(top, text=datetime.datetime.now().strftime("%H:%M"), font=("Segoe UI", 11), text_color=TEXT_MUTED).pack(side="right")

        body = ctk.CTkLabel(
            card, text=msg, font=("맑은 고딕", 12), text_color="#E2E8F0",
            justify="left", anchor="nw", wraplength=self.w - 34
        )
        body.pack(fill="both", expand=True, padx=16, pady=(2, 8))

        btn_row = ctk.CTkFrame(card, fg_color="transparent")
        btn_row.pack(fill="x", padx=14, pady=(0, 12))

        ctk.CTkButton(
            btn_row, text="확인", width=76, height=30, corner_radius=8,
            fg_color=accent, hover_color="#2563EB", text_color="#FFFFFF" if accent != GREEN else "#042F1E",
            font=("맑은 고딕", 12, "bold"), command=self.close_popup
        ).pack(side="right")

        if on_open:
            ctk.CTkButton(
                btn_row, text="창 열기", width=68, height=30, corner_radius=8,
                fg_color=BG_ELEM, hover_color=BORDER, text_color=TEXT_MAIN,
                font=("맑은 고딕", 11, "bold"),
                command=lambda: (on_open(), self.close_popup())
            ).pack(side="right", padx=(0, 6))

        if on_snooze:
            ctk.CTkButton(
                btn_row, text="10분 뒤 다시", width=84, height=30, corner_radius=8,
                fg_color=BG_ELEM, hover_color=BORDER, text_color=TEXT_MUTED,
                font=("맑은 고딕", 11),
                command=lambda: (on_snooze(), self.close_popup())
            ).pack(side="left")

        self._animate_in()

    def _animate_in(self):
        if not self.winfo_exists():
            return
        if self.cur_y > self.target_y:
            step = max(6, int((self.cur_y - self.target_y) * 0.35))
            self.cur_y = max(self.target_y, self.cur_y - step)
            self.geometry(f"{self.w}x{self.h}+{self.target_x}+{self.cur_y}")
            self.after(12, self._animate_in)

    def move_to_slot(self, slot_idx):
        if not self.winfo_exists():
            return
        sh = self.winfo_screenheight()
        self.target_y = sh - 56 - self.h - (slot_idx * (self.h + 12))
        self.geometry(f"{self.w}x{self.h}+{self.target_x}+{self.target_y}")

    def close_popup(self):
        if self.on_close_cb:
            self.on_close_cb(self)
        if self.winfo_exists():
            self.destroy()


class WorkAgentApp(ctk.CTk, TkinterDnD.DnDWrapper):
    def __init__(self):
        super().__init__()
        self.TkdndVersion = TkinterDnD._require(self)
        self.title("NAMSUN WORKSPACE")
        self.geometry("1120x780")
        self.configure(fg_color=BG_MAIN)
        ctk.set_appearance_mode("dark")

        self.app_icon_img = self._create_brand_icon()
        ico_path = os.path.join(BASE_DIR, "namsun_workspace.ico")
        if not os.path.exists(ico_path):
            self.app_icon_img.save(ico_path, format="ICO", sizes=[(16, 16), (32, 32), (48, 48), (64, 64)])
        self.iconbitmap(ico_path)
        self.after(200, lambda: self.iconbitmap(ico_path))

        self.data = load_data()
        now = datetime.date.today()
        self.cur_year, self.cur_month, self.selected_date = now.year, now.month, now.isoformat()
        self.drag_state = {"key": None, "idx": None}
        self.drop_labels = {}
        self.active_popups = []
        self.protocol("WM_DELETE_WINDOW", self.withdraw)

        self.sticky_mgr = StickyNotesManager(self, self.data, save_data)
        self.worklog_mgr = WorkLogManager(self, self.data, save_data)
        self.setup_ui()
        self.setup_tray()
        self.after(150, self.sticky_mgr.restore_open_notes)

        self.scheduler = BackgroundScheduler()
        self.scheduler.add_job(self.check_schedules, "interval", seconds=30)
        self.scheduler.start()
        threading.Thread(target=self._listen_single_instance, daemon=True).start()

    def report_callback_exception(self, exc_type, exc_value, exc_traceback):
        LOG.error("화면 처리 오류", exc_info=(exc_type, exc_value, exc_traceback))

    def _create_brand_icon(self):
        img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([4, 4, 60, 60], radius=16, fill="#0088FF")
        d.rounded_rectangle([20, 20, 44, 44], radius=6, fill="#1E1E1E")
        return img

    # ================= [커스텀 슬라이드 알림 매니저] =================
    def show_slide_alert(self, title, msg, accent=BLUE, allow_snooze=False):
        def _spawn():
            try:
                winsound.MessageBeep(winsound.MB_ICONASTERISK)
            except Exception:
                pass

            self.active_popups = [p for p in self.active_popups if p.winfo_exists()]
            slot = len(self.active_popups)

            def on_close(p):
                if p in self.active_popups:
                    self.active_popups.remove(p)
                for i, rem_p in enumerate(self.active_popups):
                    rem_p.move_to_slot(i)

            def on_open():
                self.deiconify()
                self.lift()
                self.focus_force()

            snooze_fn = None
            if allow_snooze:
                snooze_fn = lambda: self.after(10 * 60 * 1000, lambda: self.show_slide_alert(title, msg, accent, True))

            popup = SlidePopup(
                self, title=title, msg=msg, accent=accent, slot_idx=slot,
                on_close=on_close, on_open=on_open, on_snooze=snooze_fn
            )
            self.active_popups.append(popup)

        self.after(0, _spawn)

    def setup_ui(self):
        header = ctk.CTkFrame(self, fg_color=BG_CARD, corner_radius=14, border_width=1, border_color=BORDER)
        header.pack(fill="x", padx=20, pady=(14, 8))
        today = datetime.date.today()
        date_str = f"{today.year}년 {today.month}월 {today.day}일 ({'월화수목금토일'[today.weekday()]})"

        t_box = ctk.CTkFrame(header, fg_color="transparent")
        t_box.pack(side="left", padx=20, pady=10)
        ctk.CTkLabel(t_box, text="NAMSUN WORKSPACE", font=("Segoe UI", 11, "bold"), text_color=BLUE).pack(anchor="w")
        ctk.CTkLabel(t_box, text=date_str, font=("맑은 고딕", 18, "bold"), text_color=TEXT_MAIN).pack(anchor="w")

        self.tab_btn = ctk.CTkSegmentedButton(
            header, values=["📅 일정", "📁 업무기록", "📄 문서", "📊 엑셀", "📌 임시보관", "📝 포스트잇"],
            font=("맑은 고딕", 13, "bold"), height=36, corner_radius=10,
            fg_color=BG_MAIN, selected_color=BLUE, selected_hover_color="#2563EB",
            unselected_color=BG_MAIN, unselected_hover_color=BG_ELEM,
            command=self.switch_tab
        )
        self.tab_btn.set("📅 일정")
        self.tab_btn.pack(side="left", padx=18)

        c_box = ctk.CTkFrame(header, fg_color="transparent")
        c_box.pack(side="right", padx=20, pady=10)
        self.autostart_var = tk.BooleanVar(value=check_autostart())
        ctk.CTkSwitch(c_box, text="시작프로그램", variable=self.autostart_var, font=("맑은 고딕", 12), text_color=TEXT_MUTED, progress_color=BLUE, command=lambda: set_autostart(self.autostart_var.get())).pack(side="right", padx=(15, 0))
        ctk.CTkButton(c_box, text="저장", width=50, height=28, corner_radius=8, fg_color=BG_ELEM, hover_color=BLUE, font=("맑은 고딕", 12), command=self.save_alert_time).pack(side="right", padx=(6, 0))
        self.alert_entry = ctk.CTkEntry(c_box, width=62, height=28, corner_radius=8, justify="center", fg_color=BG_MAIN, border_color=BORDER, font=("Segoe UI", 12, "bold"))
        self.alert_entry.insert(0, self.data.get("daily_alert_time", "09:00"))
        self.alert_entry.pack(side="right", padx=(6, 0))
        ctk.CTkLabel(c_box, text="모닝 브리핑", font=("맑은 고딕", 12), text_color=TEXT_MUTED).pack(side="right")

        self.content_area = ctk.CTkFrame(self, fg_color="transparent")
        self.content_area.pack(fill="both", expand=True, padx=20, pady=(4, 16))

        self.tabs = {
            "📅 일정": ctk.CTkFrame(self.content_area, fg_color="transparent"),
            "📁 업무기록": ctk.CTkFrame(self.content_area, fg_color="transparent"),
            "📄 문서": ctk.CTkFrame(self.content_area, fg_color="transparent"),
            "📊 엑셀": ctk.CTkFrame(self.content_area, fg_color="transparent"),
            "📌 임시보관": ctk.CTkFrame(self.content_area, fg_color="transparent"),
            "📝 포스트잇": ctk.CTkFrame(self.content_area, fg_color="transparent"),
        }

        self._build_schedule_tab(self.tabs["📅 일정"])
        self.worklog_mgr.build_tab(self.tabs["📁 업무기록"])
        self._build_document_tab(self.tabs["📄 문서"])
        self._build_excel_tab(self.tabs["📊 엑셀"])
        self._build_stash_tab(self.tabs["📌 임시보관"])
        self.sticky_mgr.build_management_tab(self.tabs["📝 포스트잇"])
        self.switch_tab("📅 일정")

    def switch_tab(self, name):
        for frame in self.tabs.values():
            frame.pack_forget()
        self.tabs[name].pack(fill="both", expand=True)

    # ================= [드래그 순서 변경 + 시각 피드백 핸들러] =================
    def _get_scroll_by_key(self, key):
        return {
            "routines": self.r_scroll,
            "todos": self.t_scroll,
            "periodic": self.per_scroll,
            "docs": self.doc_scroll,
            "excel_order": self.excel_scroll,
            "stash": self.stash_scroll,
        }[key]

    def _render_by_key(self, key):
        if key in ("routines", "todos"):
            self.render_list(key)
        elif key == "periodic":
            self.render_periodic()
        elif key == "docs":
            self.render_documents()
        elif key == "excel_order":
            self.render_excels()
        elif key == "stash":
            self.render_stash()

    def _bind_drag(self, widgets, key, idx):
        for w in widgets:
            w.bind("<ButtonPress-1>", lambda e, k=key, i=idx: self._on_drag_start(k, i))
            w.bind("<B1-Motion>", lambda e, k=key: self._on_drag_motion(e, k))
            w.bind("<ButtonRelease-1>", lambda e, k=key: self._on_drag_end(k))

    def _on_drag_start(self, key, idx):
        self.drag_state = {"key": key, "idx": idx}
        for w in self._get_scroll_by_key(key).winfo_children():
            if getattr(w, "_orig_idx", None) == idx:
                w.configure(fg_color=BG_DRAG, border_width=1.5, border_color=BLUE)
                break

    def _on_drag_end(self, key):
        if self.drag_state["key"] == key:
            if job := self.drag_state.get("job"):
                self.after_cancel(job)
            self.drag_state = {"key": None, "idx": None}
            save_data(self.data)
            self._render_by_key(key)

    def _swap_drag_at(self, key, y_root):
        cards = [w for w in self._get_scroll_by_key(key).winfo_children() if hasattr(w, "_orig_idx")]
        target_pos = next((i for i, c in enumerate(cards) if c.winfo_rooty() <= y_root <= c.winfo_rooty() + c.winfo_height()), None)
        cur_pos = next((i for i, c in enumerate(cards) if c._orig_idx == self.drag_state["idx"]), None)
        if target_pos is not None and cur_pos is not None and target_pos != cur_pos:
            ci, ti = cards[cur_pos]._orig_idx, cards[target_pos]._orig_idx
            self.data[key][ci], self.data[key][ti] = self.data[key][ti], self.data[key][ci]
            self.drag_state["idx"] = ti
            cards[cur_pos]._orig_idx, cards[target_pos]._orig_idx = ti, ci
            cards[cur_pos], cards[target_pos] = cards[target_pos], cards[cur_pos]
            for c in cards:
                c.pack_forget()
                c.pack(fill="x", pady=6 if key == "docs" else (5 if key == "stash" else 3))

    def _drag_autoscroll(self, key):
        self.drag_state["job"] = None
        if self.drag_state["key"] != key or self.drag_state["idx"] is None:
            return
        sc = self._get_scroll_by_key(key)
        vp = sc._parent_canvas
        top, py = vp.winfo_rooty(), self.winfo_pointery()
        step = -2 if py < top + 18 else (2 if py > top + vp.winfo_height() - 18 else 0)
        if step:
            vp.yview_scroll(step, "units")
            self.update_idletasks()
            self._swap_drag_at(key, py)
            self.drag_state["job"] = self.after(20, lambda: self._drag_autoscroll(key))

    def _on_drag_motion(self, event, key):
        if self.drag_state["key"] != key or self.drag_state["idx"] is None:
            return
        self._swap_drag_at(key, event.y_root)
        if not self.drag_state.get("job"):
            self._drag_autoscroll(key)
    def _card_style(self, key, idx, default_border_w=0, default_border_c=BORDER):
        is_dragging = (self.drag_state["key"] == key and self.drag_state["idx"] == idx)
        if is_dragging:
            return {"fg_color": BG_DRAG, "border_width": 1.5, "border_color": BLUE}
        return {"fg_color": BG_ELEM, "border_width": default_border_w, "border_color": default_border_c}

    # ================= [탭 1: 일정 탭] =================
    def _build_schedule_tab(self, parent):
        parent.grid_columnconfigure((0, 1), weight=1)
        parent.grid_rowconfigure(0, weight=1)

        left_col = ctk.CTkFrame(parent, fg_color="transparent")
        left_col.grid(row=0, column=0, sticky="nsew", padx=(0, 8), pady=2)
        left_col.grid_rowconfigure((0, 1), weight=1)
        left_col.grid_columnconfigure(0, weight=1)

        self.r_lbl, self.r_bar, self.r_scroll, self.r_entry = self._build_list_card(left_col, 0, "데일리 체크리스트 (매일 초기화)", GREEN, BLUE, "매일 반복할 고정 업무 추가...", "routines", True)
        self.t_lbl, _, self.t_scroll, self.t_entry = self._build_list_card(left_col, 1, "해야 할 업무 리스트 (상시 유지)", PURPLE, PURPLE, "처리해야 할 일반 업무 추가...", "todos", False)
        self.render_list("routines")
        self.render_list("todos")

        right_col = ctk.CTkFrame(parent, fg_color="transparent")
        right_col.grid(row=0, column=1, sticky="nsew", padx=(8, 0), pady=2)
        right_col.grid_rowconfigure(0, weight=3)
        right_col.grid_rowconfigure(1, weight=2)
        right_col.grid_columnconfigure(0, weight=1)

        cal_card = ctk.CTkFrame(right_col, fg_color=BG_CARD, corner_radius=14, border_width=1, border_color=BORDER)
        cal_card.grid(row=0, column=0, sticky="nsew", pady=(0, 6))
        cal_hdr = ctk.CTkFrame(cal_card, fg_color="transparent")
        cal_hdr.pack(fill="x", padx=18, pady=(12, 4))
        self.month_lbl = ctk.CTkButton(
            cal_hdr, text="", width=84, height=26, corner_radius=8,
            fg_color="transparent", hover_color=BG_ELEM, text_color=TEXT_MAIN,
            font=("Segoe UI", 15, "bold"),
            command=lambda: open_month_picker(self, self.cur_year, self.cur_month, self.select_month)
        )
        self.month_lbl.pack(side="left")
        self.all_reminders_var = tk.BooleanVar(master=self, value=False)
        ctk.CTkCheckBox(
            cal_hdr, text="전체 날짜 보기", variable=self.all_reminders_var,
            checkbox_width=17, checkbox_height=17, height=20, border_width=2,
            font=("맑은 고딕", 11), command=self.render_reminders,
        ).pack(side="left", padx=(12, 0))

        for sym, d in [("›", 1), ("‹", -1)]:
            ctk.CTkButton(cal_hdr, text=sym, width=28, height=26, corner_radius=8, fg_color=BG_ELEM, hover_color=BLUE, command=lambda delta=d: self.change_month(delta)).pack(side="right", padx=(4, 0))

        ctk.CTkButton(
            cal_hdr, text="오늘로 이동", width=86, height=26, corner_radius=8,
            fg_color=BG_ELEM, hover_color=BORDER, text_color=TEXT_MUTED,
            font=("맑은 고딕", 12), command=self.go_today
        ).pack(side="right", padx=(4, 0))

        self.cal_grid = ctk.CTkFrame(cal_card, fg_color=BG_MAIN, corner_radius=10)
        self.cal_grid.pack(fill="x", padx=16, pady=2)

        rem_options = ctk.CTkFrame(cal_card, fg_color="transparent")
        rem_options.pack(fill="x", padx=(24, 16), pady=(6, 0))
        self.reminder_date_label = ctk.CTkLabel(
            rem_options, text="", font=("맑은 고딕", 12, "bold"), text_color=TEXT_MAIN,
        )
        self.reminder_date_label.pack(side="left")
        rem_bar = ctk.CTkFrame(cal_card, fg_color="transparent")
        rem_bar.pack(fill="x", padx=16, pady=(6, 4))
        self.hour_cb = ctk.CTkComboBox(rem_bar, values=[f"{h:02d}" for h in range(7, 19)], width=58, height=30, corner_radius=8, fg_color=BG_MAIN, border_color=BORDER, button_color=BG_ELEM)
        self.hour_cb.set("14"); self.hour_cb.pack(side="left", padx=(0, 4))
        self.min_cb = ctk.CTkComboBox(rem_bar, values=[f"{m:02d}" for m in range(0, 60, 5)], width=58, height=30, corner_radius=8, fg_color=BG_MAIN, border_color=BORDER, button_color=BG_ELEM)
        self.min_cb.set("00"); self.min_cb.pack(side="left", padx=(0, 6))
        self.rem_entry = ctk.CTkEntry(rem_bar, height=30, corner_radius=8, placeholder_text="선택한 날짜에 알림 추가...", fg_color=BG_MAIN, border_color=BORDER, font=("맑은 고딕", 12))
        self.rem_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.rem_entry.bind("<Return>", lambda e: self.add_reminder())
        ctk.CTkButton(rem_bar, text="등록", width=50, height=30, corner_radius=8, fg_color=BLUE, hover_color="#2563EB", font=("맑은 고딕", 12, "bold"), command=self.add_reminder).pack(side="right")

        self.rem_scroll = ctk.CTkScrollableFrame(cal_card, fg_color="transparent", height=85)
        self.rem_scroll.pack(fill="both", expand=True, padx=12, pady=(2, 10))
        self.render_reminders()

        per_card = ctk.CTkFrame(right_col, fg_color=BG_CARD, corner_radius=14, border_width=1, border_color=BORDER)
        per_card.grid(row=1, column=0, sticky="nsew", pady=(6, 0))
        p_top = ctk.CTkFrame(per_card, fg_color="transparent")
        p_top.pack(fill="x", padx=18, pady=(12, 4))
        ctk.CTkLabel(p_top, text="주간 · 월간 정기 업무", font=("맑은 고딕", 14, "bold"), text_color=TEXT_MAIN).pack(side="left")
        self.per_lbl = ctk.CTkLabel(p_top, text="", font=("맑은 고딕", 11, "bold"), text_color=CYAN)
        self.per_lbl.pack(side="right")

        self.per_scroll = ctk.CTkScrollableFrame(per_card, fg_color="transparent")
        self.per_scroll.pack(fill="both", expand=True, padx=12, pady=2)
        self.render_periodic()

        p_add = ctk.CTkFrame(per_card, fg_color="transparent")
        p_add.pack(fill="x", padx=16, pady=(4, 12))
        self.per_entry = ctk.CTkEntry(p_add, height=32, corner_radius=8, placeholder_text="정기 업무 입력 후 주간/월간 선택...", fg_color=BG_MAIN, border_color=BORDER, font=("맑은 고딕", 12))
        self.per_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))
        ctk.CTkButton(p_add, text="+ 주간", width=56, height=32, corner_radius=8, fg_color=CYAN, hover_color="#0891B2", text_color="#042F2E", font=("맑은 고딕", 12, "bold"), command=lambda: self.add_periodic("weekly")).pack(side="left", padx=(0, 4))
        ctk.CTkButton(p_add, text="+ 월간", width=56, height=32, corner_radius=8, fg_color=AMBER, hover_color="#D97706", text_color="#451A03", font=("맑은 고딕", 12, "bold"), command=lambda: self.add_periodic("monthly")).pack(side="right")

    # ================= [탭 2: 문서 탭] =================
    def _build_document_tab(self, parent):
        wrap = ctk.CTkFrame(parent, fg_color=BG_CARD, corner_radius=14, border_width=1, border_color=BORDER)
        wrap.pack(fill="both", expand=True, pady=2)

        hdr = ctk.CTkFrame(wrap, fg_color="transparent")
        hdr.pack(fill="x", padx=24, pady=(20, 10))

        title_col = ctk.CTkFrame(hdr, fg_color="transparent")
        title_col.pack(side="left")
        ctk.CTkLabel(title_col, text="자주 쓰는 업무 양식 · 문서", font=("맑은 고딕", 17, "bold"), text_color=TEXT_MAIN).pack(anchor="w")
        ctk.CTkLabel(title_col, text="버튼을 클릭하면 실행되며, 왼쪽 ⠿ 핸들을 드래그해 순서를 바꿀 수 있습니다.", font=("맑은 고딕", 12), text_color=TEXT_MUTED).pack(anchor="w", pady=(2, 0))

        ctk.CTkButton(
            hdr, text="+ 문서 추가", width=110, height=36, corner_radius=9,
            fg_color=BLUE, hover_color="#2563EB", font=("맑은 고딕", 13, "bold"),
            command=self.add_document
        ).pack(side="right")

        search_bar = ctk.CTkFrame(wrap, fg_color="transparent")
        search_bar.pack(fill="x", padx=24, pady=(0, 8))
        self.doc_search = ctk.CTkEntry(
            search_bar, height=36, corner_radius=10,
            placeholder_text="🔍  문서 제목 또는 파일명으로 검색...",
            fg_color=BG_MAIN, border_color=BORDER, font=("맑은 고딕", 12)
        )
        self.doc_search.pack(fill="x")
        self.doc_search.bind("<KeyRelease>", lambda e: self.render_documents())

        self.doc_scroll = ctk.CTkScrollableFrame(wrap, fg_color="transparent")
        self.doc_scroll.pack(fill="both", expand=True, padx=20, pady=(2, 16))
        self.render_documents()

    def render_documents(self):
        for w in self.doc_scroll.winfo_children():
            w.destroy()

        query = self.doc_search.get().strip().lower() if hasattr(self, "doc_search") else ""

        for idx, doc in enumerate(self.data["docs"]):
            if query and query not in doc["title"].lower() and query not in doc["path"].lower():
                continue

            style = self._card_style("docs", idx, default_border_w=1)
            card = ctk.CTkFrame(self.doc_scroll, corner_radius=12, **style)
            card._orig_idx = idx
            card.pack(fill="x", pady=6)

            grip = ctk.CTkLabel(card, text="⠿", font=("Segoe UI", 16), text_color=TEXT_MUTED, cursor="fleur", width=24)
            grip.pack(side="left", padx=(14, 4), pady=14)

            info = ctk.CTkFrame(card, fg_color="transparent")
            info.pack(side="left", fill="both", expand=True, padx=8, pady=14)
            lbl_t = ctk.CTkLabel(info, text=doc["title"], font=("맑은 고딕", 15, "bold"), text_color=TEXT_MAIN)
            lbl_t.pack(anchor="w")
            lbl_p = ctk.CTkLabel(info, text=doc["path"], font=("Segoe UI", 11), text_color=BLUE)
            lbl_p.pack(anchor="w", pady=(2, 0))

            btns = ctk.CTkFrame(card, fg_color="transparent")
            btns.pack(side="right", padx=14, pady=12)

            ctk.CTkButton(
                btns, text="✕", width=30, height=38, corner_radius=8,
                fg_color="transparent", hover_color="#7F1D1D", text_color=TEXT_MUTED,
                command=lambda i=idx: self.delete_document(i)
            ).pack(side="right", padx=(6, 0))

            ctk.CTkButton(
                btns, text="폴더 열기", width=90, height=38, corner_radius=9,
                fg_color=BG_CARD, hover_color=BORDER, text_color=TEXT_MUTED, font=("맑은 고딕", 12),
                command=lambda p=os.path.dirname(doc["path"]): self.open_path(p)
            ).pack(side="right", padx=(6, 0))

            ctk.CTkButton(
                btns, text="문서 열기", width=130, height=38, corner_radius=9,
                fg_color=BLUE, hover_color="#2563EB", font=("맑은 고딕", 13, "bold"),
                command=lambda p=doc["path"]: self.open_path(p)
            ).pack(side="right")

            self._bind_drag([card, grip, info, lbl_t, lbl_p], "docs", idx)

    def add_document(self):
        path = filedialog.askopenfilename(title="추가할 업무 문서 선택")
        if not path:
            return
        fname = os.path.splitext(os.path.basename(path))[0]
        clean_name = fname.replace("_", " ")
        self.data["docs"].append({
            "title": clean_name,
            "btn": clean_name[:10] + (".." if len(clean_name) > 10 else ""),
            "path": path
        })
        save_data(self.data)
        self.render_documents()

    def delete_document(self, idx):
        del self.data["docs"][idx]
        save_data(self.data)
        self.render_documents()

    def open_path(self, target, missing_message="파일 또는 폴더를 찾을 수 없습니다"):
        if os.path.exists(target):
            os.startfile(target)
        else:
            messagebox.showerror("경로 오류", f"{missing_message}\n{target}")

    # ================= [탭 3: 엑셀 탭 (excel_worker.py 자동 연동)] =================
    def _build_excel_tab(self, parent):
        wrap = ctk.CTkFrame(parent, fg_color=BG_CARD, corner_radius=14, border_width=1, border_color=BORDER)
        wrap.pack(fill="both", expand=True, pady=2)

        hdr = ctk.CTkFrame(wrap, fg_color="transparent")
        hdr.pack(fill="x", padx=24, pady=(20, 10))
        ctk.CTkLabel(hdr, text="엑셀 자동화 작업실", font=("맑은 고딕", 17, "bold"), text_color=TEXT_MAIN).pack(anchor="w")
        ctk.CTkLabel(hdr, text="왼쪽 ⠿ 핸들을 드래그해 작업 카드 순서를 변경할 수 있습니다.", font=("맑은 고딕", 12), text_color=TEXT_MUTED).pack(anchor="w", pady=(2, 0))

        search_bar = ctk.CTkFrame(wrap, fg_color="transparent")
        search_bar.pack(fill="x", padx=24, pady=(0, 8))
        self.excel_search = ctk.CTkEntry(
            search_bar, height=36, corner_radius=10,
            placeholder_text="🔍  엑셀 작업명 또는 처리 규칙으로 검색...",
            fg_color=BG_MAIN, border_color=BORDER, font=("맑은 고딕", 12)
        )
        self.excel_search.pack(fill="x")
        self.excel_search.bind("<KeyRelease>", lambda e: self.render_excels())

        self.excel_scroll = ctk.CTkScrollableFrame(wrap, fg_color="transparent")
        self.excel_scroll.pack(fill="both", expand=True, padx=20, pady=(2, 16))
        self.render_excels()

    def render_excels(self):
        for w in self.excel_scroll.winfo_children():
            w.destroy()
        self.drop_labels.clear()

        query = self.excel_search.get().strip().lower() if hasattr(self, "excel_search") else ""
        task_map = {t["id"]: t for t in EXCEL_TASKS}

        for idx, eid in enumerate(self.data["excel_order"]):
            item = task_map.get(eid)
            if not item:
                continue
            if query and query not in item["title"].lower() and query not in item["desc"].lower():
                continue

            style = self._card_style("excel_order", idx, default_border_w=1)
            box = ctk.CTkFrame(self.excel_scroll, corner_radius=12, **style)
            box._orig_idx = idx
            box.pack(fill="x", pady=6)

            top_bar = ctk.CTkFrame(box, fg_color="transparent")
            top_bar.pack(fill="x", padx=16, pady=(12, 6))

            grip = ctk.CTkLabel(top_bar, text="⠿", font=("Segoe UI", 16), text_color=TEXT_MUTED, cursor="fleur", width=22)
            grip.pack(side="left", padx=(0, 6))
            title_lbl = ctk.CTkLabel(top_bar, text=item["title"], font=("맑은 고딕", 14, "bold"), text_color=GREEN)
            title_lbl.pack(side="left")

            row = ctk.CTkFrame(box, fg_color="transparent")
            row.pack(fill="x", padx=18, pady=(0, 16))

            dz = ctk.CTkFrame(row, height=110, corner_radius=10, fg_color="#0D241C", border_width=1.5, border_color=GREEN)
            dz.pack(side="left", fill="both", expand=True, padx=(0, 12))
            dz.pack_propagate(False)
            dz.drop_target_register(DND_FILES)
            dz.dnd_bind("<<Drop>>", lambda e, tid=eid: self.execute_excel(e.data.strip().strip("{}"), tid))

            lbl = ctk.CTkLabel(
                dz, text=item["desc"],
                font=("맑은 고딕", 12, "bold"), text_color="#6EE7B7", cursor="hand2"
            )
            lbl.pack(expand=True, fill="both")
            lbl.bind("<Button-1>", lambda e, tid=eid: self.select_excel(tid))
            self.drop_labels[eid] = lbl

            ctk.CTkButton(
                row, text="파일 선택", width=160, height=110, corner_radius=10,
                fg_color=GREEN, hover_color="#059669", text_color="#042F1E", font=("맑은 고딕", 13, "bold"),
                command=lambda tid=eid: self.select_excel(tid)
            ).pack(side="right")

            self._bind_drag([box, top_bar, grip, title_lbl], "excel_order", idx)

    # ================= [탭 4: 임시보관함] =================
    def _build_stash_tab(self, parent):
        wrap = ctk.CTkFrame(parent, fg_color=BG_CARD, corner_radius=14, border_width=1, border_color=BORDER)
        wrap.pack(fill="both", expand=True, pady=2)

        wrap.drop_target_register(DND_FILES)
        wrap.dnd_bind("<<Drop>>", self._on_stash_drop)

        hdr = ctk.CTkFrame(wrap, fg_color="transparent")
        hdr.pack(fill="x", padx=24, pady=(18, 8))

        t_col = ctk.CTkFrame(hdr, fg_color="transparent")
        t_col.pack(side="left")
        ctk.CTkLabel(t_col, text="임시 보관함", font=("맑은 고딕", 17, "bold"), text_color=TEXT_MAIN).pack(anchor="w")
        ctk.CTkLabel(t_col, text="텍스트 입력(Enter) · 캡처 붙여넣기(Ctrl+V) · 파일 드래그 · 왼쪽 ⠿ 드래그로 순서 변경", font=("맑은 고딕", 12), text_color=TEXT_MUTED).pack(anchor="w", pady=(2, 0))

        ctk.CTkButton(
            hdr, text="전체 비우기", width=90, height=32, corner_radius=8,
            fg_color=BG_ELEM, hover_color="#7F1D1D", text_color=TEXT_MUTED, font=("맑은 고딕", 12),
            command=self.clear_stash
        ).pack(side="right")

        self.stash_scroll = ctk.CTkScrollableFrame(wrap, fg_color="transparent")
        self.stash_scroll.pack(fill="both", expand=True, padx=20, pady=(4, 8))

        input_bar = ctk.CTkFrame(wrap, fg_color=BG_MAIN, corner_radius=12, border_width=1, border_color=BORDER)
        input_bar.pack(fill="x", padx=20, pady=(4, 16))

        ctk.CTkButton(
            input_bar, text="📎", width=38, height=36, corner_radius=8,
            fg_color=BG_ELEM, hover_color=BLUE, font=("Segoe UI", 15),
            command=self.add_stash_file_dialog
        ).pack(side="left", padx=(8, 4), pady=8)

        self.stash_entry = ctk.CTkEntry(
            input_bar, height=36, border_width=0, fg_color="transparent",
            placeholder_text="메모를 입력하고 Enter... (캡처 이미지 Ctrl+V 붙여넣기 가능)",
            font=("맑은 고딕", 13)
        )
        self.stash_entry.pack(side="left", fill="x", expand=True, padx=6, pady=8)
        self.stash_entry.bind("<Return>", lambda e: self.add_stash_text())
        self.stash_entry.bind("<Control-v>", self._on_stash_paste)
        self.stash_entry.bind("<Control-V>", self._on_stash_paste)

        ctk.CTkButton(
            input_bar, text="보내기", width=76, height=36, corner_radius=8,
            fg_color=BLUE, hover_color="#2563EB", font=("맑은 고딕", 13, "bold"),
            command=self.add_stash_text
        ).pack(side="right", padx=(4, 8), pady=8)

        self._stash_img_refs = []
        self.render_stash()

    def render_stash(self):
        for w in self.stash_scroll.winfo_children():
            w.destroy()
        self._stash_img_refs.clear()

        items = self.data.get("stash", [])
        if not items:
            ctk.CTkLabel(
                self.stash_scroll,
                text="\n\n보관된 항목이 없습니다.\n자주 쓰는 텍스트, 캡처 이미지(Ctrl+V), 임시 파일을 던져두세요.",
                font=("맑은 고딕", 13), text_color=TEXT_MUTED
            ).pack(pady=60)
            return

        for rev_i, item in enumerate(reversed(items)):
            orig_idx = len(items) - 1 - rev_i
            itype = item.get("type", "text")

            style = self._card_style("stash", orig_idx, default_border_w=1)
            card = ctk.CTkFrame(self.stash_scroll, corner_radius=10, **style)
            card._orig_idx = orig_idx
            card.pack(fill="x", pady=5)

            top = ctk.CTkFrame(card, fg_color="transparent")
            top.pack(fill="x", padx=14, pady=(8, 2))

            grip = ctk.CTkLabel(top, text="⠿", font=("Segoe UI", 14), text_color=TEXT_MUTED, cursor="fleur", width=20)
            grip.pack(side="left", padx=(0, 4))

            badge_map = {"text": ("📝 메모", CYAN), "image": ("🖼️ 캡처", PURPLE), "file": ("📁 파일", GREEN)}
            b_text, b_col = badge_map.get(itype, ("📝 메모", CYAN))
            badge_lbl = ctk.CTkLabel(top, text=b_text, font=("맑은 고딕", 11, "bold"), text_color=b_col)
            badge_lbl.pack(side="left")
            time_lbl = ctk.CTkLabel(top, text=item.get("time", ""), font=("Segoe UI", 11), text_color=TEXT_MUTED)
            time_lbl.pack(side="left", padx=(8, 0))

            ctk.CTkButton(
                top, text="✕", width=24, height=22, corner_radius=6,
                fg_color="transparent", hover_color="#7F1D1D", text_color=TEXT_MUTED,
                command=lambda i=orig_idx: self.delete_stash(i)
            ).pack(side="right")

            self._bind_drag([card, top, grip, badge_lbl, time_lbl], "stash", orig_idx)

            body = ctk.CTkFrame(card, fg_color="transparent")
            body.pack(fill="x", padx=14, pady=(2, 10))

            if itype == "text":
                lbl = ctk.CTkLabel(
                    body, text=item["content"], font=("맑은 고딕", 13),
                    text_color=TEXT_MAIN, justify="left", wraplength=730, anchor="w"
                )
                lbl.pack(side="left", fill="x", expand=True)

                btn = ctk.CTkButton(
                    body, text="복사", width=64, height=30, corner_radius=7,
                    fg_color=BG_CARD, hover_color=BLUE, font=("맑은 고딕", 12, "bold")
                )
                btn.configure(command=lambda t=item["content"], b=btn: self._copy_stash_text(t, b))
                btn.pack(side="right", padx=(6, 0))

                edit_btn = ctk.CTkButton(
                    body, text="✎", width=32, height=30, corner_radius=7,
                    fg_color=BG_CARD, hover_color=BORDER, text_color=TEXT_MUTED, font=("Segoe UI", 13)
                )

                def start_edit(b=body, l=lbl, eb=edit_btn, cb=btn, idx=orig_idx, txt=item["content"]):
                    l.pack_forget()
                    eb.pack_forget()
                    cb.pack_forget()
                    ent = ctk.CTkEntry(b, height=32, font=("맑은 고딕", 13), fg_color=BG_MAIN, border_color=BLUE)
                    ent.insert(0, txt)
                    ent.pack(side="left", fill="x", expand=True, padx=(0, 6))
                    ent.focus_set()

                    def save_edit(e=None):
                        nv = ent.get().strip()
                        if nv and nv != txt:
                            self.data["stash"][idx]["content"] = nv
                            save_data(self.data)
                        self.render_stash()

                    ent.bind("<Return>", save_edit)
                    ent.bind("<Escape>", lambda e: self.render_stash())
                    ctk.CTkButton(
                        b, text="저장", width=54, height=30, corner_radius=7,
                        fg_color=BLUE, font=("맑은 고딕", 12, "bold"), command=save_edit
                    ).pack(side="right")

                edit_btn.configure(command=start_edit)
                edit_btn.pack(side="right", padx=(10, 0))

            elif itype == "image":
                img_path = item["path"]
                if os.path.exists(img_path):
                    try:
                        pil_img = Image.open(img_path)
                        pil_img.thumbnail((320, 140))
                        ctk_img = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=pil_img.size)
                        self._stash_img_refs.append(ctk_img)
                        img_lbl = ctk.CTkLabel(body, image=ctk_img, text="", cursor="hand2")
                        img_lbl.pack(side="left")
                        img_lbl.bind("<Button-1>", lambda e, p=img_path: self.open_path(p, missing_message="원본 파일을 찾을 수 없습니다"))
                    except Exception:
                        ctk.CTkLabel(body, text=os.path.basename(img_path), text_color=TEXT_MAIN).pack(side="left")
                else:
                    ctk.CTkLabel(body, text="(삭제된 이미지 파일)", text_color="#F87171").pack(side="left")

                ctk.CTkButton(
                    body, text="원본 열기", width=84, height=30, corner_radius=7,
                    fg_color=BLUE, hover_color="#2563EB", font=("맑은 고딕", 12, "bold"),
                    command=lambda p=img_path: self.open_path(p, missing_message="원본 파일을 찾을 수 없습니다")
                ).pack(side="right")

            elif itype == "file":
                fpath = item["path"]
                info = ctk.CTkFrame(body, fg_color="transparent")
                info.pack(side="left", fill="x", expand=True)
                ctk.CTkLabel(info, text=os.path.basename(fpath), font=("맑은 고딕", 13, "bold"), text_color=TEXT_MAIN).pack(anchor="w")
                ctk.CTkLabel(info, text=fpath, font=("Segoe UI", 11), text_color=TEXT_MUTED).pack(anchor="w")

                ctk.CTkButton(
                    body, text="폴더", width=56, height=30, corner_radius=7,
                    fg_color=BG_CARD, hover_color=BORDER, text_color=TEXT_MUTED, font=("맑은 고딕", 12),
                    command=lambda p=os.path.dirname(fpath): self.open_path(p)
                ).pack(side="right", padx=(6, 0))
                ctk.CTkButton(
                    body, text="열기", width=64, height=30, corner_radius=7,
                    fg_color=GREEN, hover_color="#059669", text_color="#042F1E", font=("맑은 고딕", 12, "bold"),
                    command=lambda p=fpath: self.open_path(p, missing_message="원본 파일을 찾을 수 없습니다")
                ).pack(side="right")

    def _now_stamp(self):
        return datetime.datetime.now().strftime("%m-%d %H:%M")

    def add_stash_text(self):
        txt = self.stash_entry.get().strip()
        if not txt:
            return
        self.data["stash"].append({"type": "text", "content": txt, "time": self._now_stamp()})
        save_data(self.data)
        self.stash_entry.delete(0, "end")
        self.render_stash()

    def _on_stash_paste(self, event=None):
        clip = ImageGrab.grabclipboard()
        if isinstance(clip, Image.Image):
            os.makedirs(STASH_DIR, exist_ok=True)
            fname = f"capture_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
            fpath = os.path.join(STASH_DIR, fname)
            clip.save(fpath, "PNG")
            self.data["stash"].append({"type": "image", "path": fpath, "time": self._now_stamp()})
            save_data(self.data)
            self.render_stash()
            return "break"
        elif isinstance(clip, list) and clip:
            for p in clip:
                if os.path.exists(p):
                    self.data["stash"].append({"type": "file", "path": p, "time": self._now_stamp()})
            save_data(self.data)
            self.render_stash()
            return "break"

    def _on_stash_drop(self, event):
        paths = self.tk.splitlist(event.data)
        added = False
        for p in paths:
            p = p.strip("{}")
            if os.path.exists(p):
                ext = os.path.splitext(p)[1].lower()
                itype = "image" if ext in (".png", ".jpg", ".jpeg", ".gif", ".bmp") else "file"
                self.data["stash"].append({"type": itype, "path": p, "time": self._now_stamp()})
                added = True
        if added:
            save_data(self.data)
            self.render_stash()

    def add_stash_file_dialog(self):
        paths = filedialog.askopenfilenames(title="임시 보관할 파일 선택")
        if not paths:
            return
        for p in paths:
            ext = os.path.splitext(p)[1].lower()
            itype = "image" if ext in (".png", ".jpg", ".jpeg", ".gif", ".bmp") else "file"
            self.data["stash"].append({"type": itype, "path": p, "time": self._now_stamp()})
        save_data(self.data)
        self.render_stash()

    def _copy_stash_text(self, text, btn):
        self.clipboard_clear()
        self.clipboard_append(text)
        btn.configure(text="복사됨!", fg_color=GREEN, text_color="#042F1E")
        self.after(1000, lambda: btn.configure(text="복사", fg_color=BG_CARD, text_color=TEXT_MAIN) if btn.winfo_exists() else None)

    def delete_stash(self, idx):
        item = self.data["stash"].pop(idx)
        if item.get("type") == "image" and item.get("path", "").startswith(STASH_DIR):
            try:
                os.remove(item["path"])
            except OSError:
                pass
        save_data(self.data)
        self.render_stash()

    def clear_stash(self):
        if not self.data.get("stash"):
            return
        if messagebox.askyesno("전체 비우기", "임시 보관함의 모든 항목을 삭제할까요?"):
            for item in self.data["stash"]:
                if item.get("type") == "image" and item.get("path", "").startswith(STASH_DIR):
                    try:
                        os.remove(item["path"])
                    except OSError:
                        pass
            self.data["stash"] = []
            save_data(self.data)
            self.render_stash()

    # ================= [공통: 읽기전용(복붙가능) 텍스트 + ✎ 인라인 수정 + 업무기록 버튼 헬퍼] =================
    def _create_editable_row(self, parent, text, text_color, bg_color, on_save, on_delete, on_log=None):
        entry = ctk.CTkEntry(
            parent,
            font=("맑은 고딕", 12),
            text_color=text_color,
            fg_color=bg_color,
            border_width=0,
            height=26
        )
        entry.insert(0, text)
        entry.configure(state="readonly")
        entry.pack(side="left", fill="x", expand=True, padx=(2, 4), pady=4)

        def enable_edit():
            entry.configure(state="normal", fg_color=BG_MAIN, border_width=1, border_color=BLUE)
            entry.focus_set()
            entry.select_range(0, "end")

        def commit_edit(event=None):
            if entry.cget("state") == "normal":
                new_val = entry.get().strip()
                if new_val and new_val != text:
                    on_save(new_val)
                else:
                    entry.delete(0, "end")
                    entry.insert(0, text)
                    entry.configure(state="readonly", fg_color=bg_color, border_width=0)

        entry.bind("<Return>", commit_edit)
        entry.bind("<FocusOut>", commit_edit)

        ctk.CTkButton(
            parent, text="✕", width=24, height=24, corner_radius=6,
            fg_color="transparent", hover_color="#7F1D1D", text_color=TEXT_MUTED,
            command=on_delete
        ).pack(side="right", padx=(2, 6))

        ctk.CTkButton(
            parent, text="✎", width=24, height=24, corner_radius=6,
            fg_color="transparent", hover_color=BORDER, text_color=TEXT_MUTED,
            font=("Segoe UI", 13), command=enable_edit
        ).pack(side="right", padx=(2, 0))

        if on_log:
            log_btn = ctk.CTkButton(
                parent, text="기록", width=42, height=24, corner_radius=6,
                fg_color=BG_CARD, hover_color=BLUE, text_color=TEXT_MUTED,
                font=("맑은 고딕", 11, "bold")
            )

            def trigger_log(b=log_btn):
                cur_txt = entry.get().strip() or text
                on_log(cur_txt)
                b.configure(text="기록됨", width=48, fg_color=GREEN, hover_color=GREEN, text_color="#042F1E")
                self.after(
                    1000,
                    lambda: b.configure(text="기록", width=42, fg_color=BG_CARD, hover_color=BLUE, text_color=TEXT_MUTED)
                    if b.winfo_exists() else None
                )

            log_btn.configure(command=trigger_log)
            log_btn.pack(side="right", padx=(2, 2))

        return entry

    # ================= [공통 리스트 & 캘린더 로직] =================
    def _build_list_card(self, parent, row, title, accent, btn_col, placeholder, key, has_bar):
        card = ctk.CTkFrame(parent, fg_color=BG_CARD, corner_radius=14, border_width=1, border_color=BORDER)
        card.grid(row=row, column=0, sticky="nsew", pady=(0, 6) if row == 0 else (6, 0))
        top = ctk.CTkFrame(card, fg_color="transparent")
        top.pack(fill="x", padx=18, pady=(12, 4))
        ctk.CTkLabel(top, text=title, font=("맑은 고딕", 14, "bold"), text_color=TEXT_MAIN).pack(side="left")
        stat_lbl = ctk.CTkLabel(top, text="", font=("맑은 고딕", 12, "bold"), text_color=accent)
        stat_lbl.pack(side="right")
        bar = None
        if has_bar:
            bar = ctk.CTkProgressBar(card, height=5, corner_radius=3, fg_color=BG_ELEM, progress_color=accent)
            bar.pack(fill="x", padx=18, pady=(0, 6))
        scroll = ctk.CTkScrollableFrame(card, fg_color="transparent")
        scroll.pack(fill="both", expand=True, padx=12, pady=2)
        box = ctk.CTkFrame(card, fg_color="transparent")
        box.pack(fill="x", padx=16, pady=(4, 12))
        entry = ctk.CTkEntry(box, height=32, corner_radius=8, placeholder_text=placeholder, fg_color=BG_MAIN, border_color=BORDER, font=("맑은 고딕", 12))
        entry.pack(side="left", fill="x", expand=True, padx=(0, 6))
        entry.bind("<Return>", lambda e: self.add_item(key))
        ctk.CTkButton(box, text="+ 추가", width=60, height=32, corner_radius=8, fg_color=btn_col, font=("맑은 고딕", 12, "bold"), command=lambda: self.add_item(key)).pack(side="right")
        return stat_lbl, bar, scroll, entry

    def render_list(self, key):
        is_r = (key == "routines")
        scroll, accent = (self.r_scroll, GREEN) if is_r else (self.t_scroll, PURPLE)
        cat_name = "데일리" if is_r else "할일"
        for w in scroll.winfo_children(): w.destroy()
        items = self.data[key]
        done = sum(1 for x in items if x["done"])
        if is_r:
            ratio = (done / len(items)) if items else 0
            self.r_bar.set(ratio); self.r_lbl.configure(text=f"{int(ratio*100)}% ({done}/{len(items)})")
        else:
            self.t_lbl.configure(text=f"{len(items) - done}건 남음")
        for idx, item in enumerate(items):
            style = self._card_style(key, idx)
            c = ctk.CTkFrame(scroll, corner_radius=8, **style); c._orig_idx = idx; c.pack(fill="x", pady=3)
            grip = ctk.CTkLabel(c, text="⠿", font=("Segoe UI", 13), text_color=TEXT_MUTED, cursor="fleur", width=18)
            grip.pack(side="left", padx=(8, 2), pady=6)
            var = tk.BooleanVar(value=item["done"])
            ctk.CTkCheckBox(
                c, text="", width=22, variable=var,
                fg_color=accent, hover_color=accent, corner_radius=6,
                command=lambda i=idx, v=var: (self.data[key][i].update({"done": v.get()}), save_data(self.data), self.render_list(key))
            ).pack(side="left", padx=(4, 0), pady=6)
            self._create_editable_row(
                parent=c,
                text=item["text"],
                text_color=TEXT_MUTED if item["done"] else TEXT_MAIN,
                bg_color=style["fg_color"],
                on_save=lambda val, i=idx: (self.data[key][i].update({"text": val}), save_data(self.data), self.render_list(key)),
                on_delete=lambda i=idx: (self.data[key].pop(i), save_data(self.data), self.render_list(key)),
                on_log=lambda txt, cat=cat_name: self.worklog_mgr.add_quick_log(title=txt, category=cat)
            )
            self._bind_drag([c, grip], key, idx)

    def add_item(self, key):
        entry = self.r_entry if key == "routines" else self.t_entry
        if txt := entry.get().strip():
            self.data[key].append({"text": txt, "done": False}); save_data(self.data); entry.delete(0, "end"); self.render_list(key)

    def render_periodic(self):
        for w in self.per_scroll.winfo_children(): w.destroy()
        items = self.data["periodic"]
        undone = sum(1 for x in items if not x["done"])
        self.per_lbl.configure(text=f"{undone}건 남음 (매주 월 / 매월 1일 초기화)")
        for idx, item in enumerate(items):
            is_w = (item.get("cycle") == "weekly")
            col = CYAN if is_w else AMBER
            tag = "[주간]" if is_w else "[월간]"
            cat_name = "주간" if is_w else "월간"
            style = self._card_style("periodic", idx)
            c = ctk.CTkFrame(self.per_scroll, corner_radius=8, **style); c._orig_idx = idx; c.pack(fill="x", pady=3)
            grip = ctk.CTkLabel(c, text="⠿", font=("Segoe UI", 13), text_color=TEXT_MUTED, cursor="fleur", width=18)
            grip.pack(side="left", padx=(8, 0), pady=6)
            badge = ctk.CTkLabel(c, text=tag, font=("맑은 고딕", 11, "bold"), text_color=col, width=40)
            badge.pack(side="left", padx=(2, 2), pady=6)
            var = tk.BooleanVar(value=item["done"])
            ctk.CTkCheckBox(
                c, text="", width=22, variable=var,
                fg_color=col, hover_color=col, corner_radius=6,
                command=lambda i=idx, v=var: (self.data["periodic"][i].update({"done": v.get()}), save_data(self.data), self.render_periodic())
            ).pack(side="left", padx=(4, 0), pady=6)
            self._create_editable_row(
                parent=c,
                text=item["text"],
                text_color=TEXT_MUTED if item["done"] else TEXT_MAIN,
                bg_color=style["fg_color"],
                on_save=lambda val, i=idx: (self.data["periodic"][i].update({"text": val}), save_data(self.data), self.render_periodic()),
                on_delete=lambda i=idx: (self.data["periodic"].pop(i), save_data(self.data), self.render_periodic()),
                on_log=lambda txt, cat=cat_name: self.worklog_mgr.add_quick_log(title=txt, category=cat)
            )
            self._bind_drag([c, grip, badge], "periodic", idx)

    def add_periodic(self, cycle):
        if txt := self.per_entry.get().strip():
            self.data["periodic"].append({"text": txt, "cycle": cycle, "done": False})
            save_data(self.data); self.per_entry.delete(0, "end"); self.render_periodic()

    def change_month(self, delta):
        m = self.cur_month + delta
        year = self.cur_year + (m - 1) // 12
        if not 1 <= year <= 9999:
            return
        self.cur_year, self.cur_month = year, (m - 1) % 12 + 1
        self.render_calendar()

    def select_month(self, year, month):
        self.selected_date = date_in_month(self.selected_date, year, month)
        self.cur_year, self.cur_month = year, month
        self.render_reminders()

    def go_today(self):
        today = datetime.date.today()
        self.cur_year, self.cur_month = today.year, today.month
        self.selected_date = today.isoformat()
        self.render_reminders()

    def render_calendar(self):
        for w in self.cal_grid.winfo_children(): w.destroy()
        self.month_lbl.configure(text=f"{self.cur_year}. {self.cur_month:02d} ▾")
        selected = datetime.date.fromisoformat(self.selected_date)
        self.reminder_date_label.configure(text=f"{selected.month}월 {selected.day}일에 등록")
        rem_dates = {r["time"][:10] for r in self.data["reminders"]}
        today_str = datetime.date.today().isoformat()
        for col, d in enumerate("월화수목금토일"):
            self.cal_grid.grid_columnconfigure(col, weight=1)
            ctk.CTkLabel(self.cal_grid, text=d, font=("맑은 고딕", 11, "bold"), text_color="#EF4444" if col == 6 else (BLUE if col == 5 else TEXT_MUTED)).grid(row=0, column=col, pady=(4, 1))
        for r_i, week in enumerate(calendar.monthcalendar(self.cur_year, self.cur_month), 1):
            for c_i, day in enumerate(week):
                if not day: continue
                ds = f"{self.cur_year:04d}-{self.cur_month:02d}-{day:02d}"
                sel, tod = (ds == self.selected_date), (ds == today_str)
                ctk.CTkButton(self.cal_grid, text=f"{day}•" if ds in rem_dates else str(day), width=34, height=24, corner_radius=7, fg_color=BLUE if sel else (BG_ELEM if tod else "transparent"), hover_color=BG_ELEM, text_color="#FFF" if sel else ("#F87171" if c_i == 6 else TEXT_MAIN), font=("Segoe UI", 11, "bold" if (sel or tod) else "normal"), command=lambda d=ds: (setattr(self, "selected_date", d), self.render_reminders())).grid(row=r_i, column=c_i, padx=2, pady=1)

    def render_reminders(self):
        for w in self.rem_scroll.winfo_children(): w.destroy()
        show_all = self.all_reminders_var.get()
        for i, item in sorted(enumerate(self.data["reminders"]), key=lambda x: x[1]["time"]):
            if not show_all and item["time"][:10] != self.selected_date:
                continue
            c = ctk.CTkFrame(self.rem_scroll, fg_color=BG_ELEM, corner_radius=8); c.pack(fill="x", pady=2)
            ctk.CTkLabel(c, text=item["time"][5:], font=("Segoe UI", 11, "bold"), text_color=TEXT_MUTED if item.get("notified") else BLUE, width=82).pack(side="left", padx=(8, 4), pady=5)
            rem_time = item["time"]
            self._create_editable_row(
                parent=c,
                text=item["text"],
                text_color=TEXT_MUTED if item.get("notified") else TEXT_MAIN,
                bg_color=BG_ELEM,
                on_save=lambda val, idx=i: (self.data["reminders"][idx].update({"text": val}), save_data(self.data), self.render_reminders()),
                on_delete=lambda idx=i: (self.data["reminders"].pop(idx), save_data(self.data), self.render_reminders()),
                on_log=lambda txt, rt=rem_time: self.worklog_mgr.add_quick_log(title=txt, category="일정", detail=f"일정 시각: {rt}")
            )
        self.rem_scroll.update_idletasks()
        self.rem_scroll._parent_canvas.yview_moveto(0)
        self.render_calendar()

    def add_reminder(self):
        if txt := self.rem_entry.get().strip():
            self.data["reminders"].append({"time": f"{self.selected_date} {self.hour_cb.get()}:{self.min_cb.get()}", "text": txt, "notified": False})
            save_data(self.data); self.rem_entry.delete(0, "end"); self.render_reminders()

    def select_excel(self, eid="inventory"):
        if p := filedialog.askopenfilename(title="엑셀 파일 선택", filetypes=[("Excel Files", "*.xls *.xlsx *.xlsm")]):
            self.execute_excel(p, eid)

    def execute_excel(self, path, eid="inventory"):
        if path and not path.lower().endswith((".xls", ".xlsx", ".xlsm")):
            return messagebox.showwarning("파일 형식 오류", "엑셀 파일(.xls, .xlsx)만 처리할 수 있습니다.")
        lbl = self.drop_labels.get(eid)
        if lbl:
            lbl.configure(text="⏳  백그라운드에서 엑셀 정리 및 변환 중...")
            self.update()
        def worker():
            try:
                LOG.info("엑셀 변환 시작: %s", eid)
                out = run_excel_task(eid, input_path=path, base_dir=BASE_DIR)
                LOG.info("엑셀 변환 완료: %s", eid)
                self.after(0, lambda: (
                    self._reset_drop(eid),
                    self.show_slide_alert("엑셀 변환 완료", f"저장이 완료되었습니다.\n파일: {os.path.basename(out)}", accent=GREEN)
                ))
            except Exception as e:
                LOG.exception("엑셀 변환 실패: %s", eid)
                self.after(0, lambda msg=str(e): (self._reset_drop(eid), messagebox.showerror("오류 발생", msg)))
        threading.Thread(target=worker, daemon=True).start()

    def _reset_drop(self, eid="inventory"):
        lbl = self.drop_labels.get(eid)
        item = next((x for x in EXCEL_TASKS if x["id"] == eid), None)
        if lbl and item:
            lbl.configure(text=item["desc"])

    def save_alert_time(self):
        t = self.alert_entry.get().strip()
        try:
            datetime.datetime.strptime(t, "%H:%M")
            self.data["daily_alert_time"] = t; save_data(self.data)
            messagebox.showinfo("저장 완료", f"매일 모닝 브리핑 시간이 {t}으로 설정되었습니다.")
        except ValueError:
            messagebox.showerror("형식 오류", "HH:MM 형식으로 입력하세요. (예: 09:00)")

    def setup_tray(self):
        menu = pystray.Menu(
            pystray.MenuItem("대시보드 열기", lambda: self.after(0, self.deiconify), default=True),
            pystray.MenuItem("새 포스트잇 만들기", lambda: self.after(0, self.sticky_mgr.create_note)),
            pystray.MenuItem("모든 포스트잇 앞으로", lambda: self.after(0, self.sticky_mgr.bring_all_front)),
            pystray.MenuItem("남은 업무 보기", self.notify_today),
            pystray.MenuItem("종료", self.quit_app)
        )
        self.tray = pystray.Icon("WorkAgent", self.app_icon_img, "NAMSUN WORKSPACE", menu)
        threading.Thread(target=self.tray.run, daemon=True).start()

    def quit_app(self):
        LOG.info("프로그램 종료 요청")
        self.tray.stop(); self.scheduler.shutdown(wait=False); self.after(0, self.destroy)

    def notify_today(self):
        r = [x["text"] for x in self.data["routines"] if not x["done"]]
        t = [x["text"] for x in self.data["todos"] if not x["done"]]
        p = [f"{'[주간]' if x['cycle']=='weekly' else '[월간]'}{x['text']}" for x in self.data["periodic"] if not x["done"]]
        lines = ([f"[일일] {', '.join(r)}"] if r else []) + ([f"[정기] {', '.join(p)}"] if p else []) + ([f"[할일] {', '.join(t)}"] if t else [])
        self.show_slide_alert(
            "📋 오늘의 업무 브리핑",
            "\n".join(lines) if lines else "남은 업무가 없습니다! 🎉",
            accent=BLUE,
            allow_snooze=bool(lines)
        )

    def check_schedules(self):
        now = datetime.datetime.now()
        if now.strftime("%H:%M") == self.data.get("daily_alert_time", "09:00") and now.second < 30:
            self.notify_today()
        now_full, updated = now.strftime("%Y-%m-%d %H:%M"), False
        for rem in self.data["reminders"]:
            if not rem.get("notified") and rem["time"] <= now_full:
                self.show_slide_alert(
                    "⏰ 일정 리마인더",
                    f"{rem['text']}\n예정 시각: {rem['time']}",
                    accent=BLUE,
                    allow_snooze=True
                )
                rem["notified"] = True
                updated = True
        if updated:
            save_data(self.data)
            self.after(0, self.render_reminders)

    def _listen_single_instance(self):
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.bind(("127.0.0.1", 49215)); srv.listen(1)
        while True:
            conn, _ = srv.accept()
            if conn.recv(16) == b"SHOW": self.after(0, lambda: (self.deiconify(), self.lift(), self.focus_force()))
            conn.close()


if __name__ == "__main__":
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Namsun.WorkAgent.App.1")
    try:
        s = socket.create_connection(("127.0.0.1", 49215), timeout=0.5); s.sendall(b"SHOW"); s.close(); sys.exit(0)
    except OSError: pass
    app = WorkAgentApp()
    LOG.info("프로그램 초기화 완료")
    app.mainloop()
    LOG.info("프로그램 종료")