import uuid
import calendar
import datetime
import tkinter as tk
from tkinter import messagebox
import customtkinter as ctk

BG_MAIN, BG_CARD, BG_ELEM, BORDER = "#0B0F19", "#131A2A", "#1C2538", "#26324B"
BLUE, GREEN, PURPLE, CYAN, AMBER, RED = "#3B82F6", "#10B981", "#8B5CF6", "#06B6D4", "#F59E0B", "#EF4444"
TEXT_MAIN, TEXT_MUTED = "#F8FAFC", "#94A3B8"

CATEGORY_META = {
    "데일리": {"color": GREEN, "badge": "[데일리]"},
    "할일": {"color": PURPLE, "badge": "[할일]"},
    "주간": {"color": CYAN, "badge": "[주간]"},
    "월간": {"color": AMBER, "badge": "[월간]"},
    "일정": {"color": BLUE, "badge": "[일정]"},
    "직접입력": {"color": TEXT_MUTED, "badge": "[직접]"},
}

WEEKDAY_KO = "월화수목금토일"

EVT_MAP = chr(60) + "Map" + chr(62)
EVT_KEY = chr(60) + "KeyRelease" + chr(62)
EVT_CLICK = chr(60) + "Button-1" + chr(62)


def open_month_picker(parent, year, month, on_select):
    dialog = ctk.CTkToplevel(parent)
    dialog.title("연도와 월 선택")
    dialog.transient(parent)
    dialog.resizable(False, False)
    dialog.configure(fg_color=BG_CARD)

    fields = ctk.CTkFrame(dialog, fg_color="transparent")
    fields.pack(padx=18, pady=(16, 8))
    ctk.CTkLabel(fields, text="연도").grid(row=0, column=0, sticky="w")
    ctk.CTkLabel(fields, text="월").grid(row=0, column=1, sticky="w", padx=(10, 0))
    year_entry = ctk.CTkEntry(fields, width=108)
    year_entry.grid(row=1, column=0)
    year_entry.insert(0, str(year))
    month_menu = ctk.CTkOptionMenu(fields, width=86, values=[f"{m:02d}월" for m in range(1, 13)])
    month_menu.grid(row=1, column=1, padx=(10, 0))
    month_menu.set(f"{month:02d}월")
    error = ctk.CTkLabel(dialog, text="", text_color=RED)
    error.pack()

    def apply(event=None):
        try:
            selected_year = int(year_entry.get().strip())
            selected_month = int(month_menu.get()[:-1])
            datetime.date(selected_year, selected_month, 1)
        except ValueError:
            error.configure(text="연도는 1~9999 사이로 입력하세요.")
            return
        dialog.destroy()
        on_select(selected_year, selected_month)

    ctk.CTkButton(dialog, text="이동", width=82, command=apply).pack(pady=(2, 14))
    year_entry.bind("<Return>", apply)
    dialog.bind("<Escape>", lambda event: dialog.destroy())
    dialog.update_idletasks()
    x = parent.winfo_rootx() + (parent.winfo_width() - dialog.winfo_reqwidth()) // 2
    y = parent.winfo_rooty() + (parent.winfo_height() - dialog.winfo_reqheight()) // 2
    dialog.geometry(f"{x:+d}{y:+d}")
    dialog.wait_visibility()
    dialog.grab_set()
    year_entry.focus_set()
    year_entry.select_range(0, "end")


def date_in_month(date_str, year, month):
    day = datetime.date.fromisoformat(date_str).day
    return datetime.date(year, month, min(day, calendar.monthrange(year, month)[1])).isoformat()


def _format_date_kor(date_str: str) -> str:
    try:
        dt = datetime.date.fromisoformat(date_str)
        today = datetime.date.today()
        suffix = ""
        if dt == today:
            suffix = " · 오늘"
        elif dt == today - datetime.timedelta(days=1):
            suffix = " · 어제"
        return f"{dt.year}년 {dt.month:02d}월 {dt.day:02d}일 ({WEEKDAY_KO[dt.weekday()]}){suffix}"
    except Exception:
        return date_str


class WorkLogManager:
    """달력 기반 날짜별 업무기록 조회/작성 및 일정 탭 빠른 기록 연동 컨트롤러"""

    def __init__(self, app, data, save_fn):
        self.app = app
        self.data = data
        self.save_fn = save_fn
        self.data.setdefault("work_logs", [])

        today = datetime.date.today()
        self.cur_year = today.year
        self.cur_month = today.month
        self.selected_date = today.isoformat()
        self.selected_log_id = None

        self._tab_view = None
        self._dirty = False
        self._refresh_job = None
        self._search_job = None

        self.stat_lbl = None
        self.month_lbl = None
        self.cal_grid = None
        self.sel_date_lbl = None
        self.search_all_var = None
        self.search_entry = None
        self.list_scroll = None

        self.detail_date_lbl = None
        self.detail_cat_cb = None
        self.detail_title_entry = None
        self.detail_text = None
        self.btn_save_detail = None
        self.btn_delete_detail = None

    # ================= [일정 탭 막대 버튼에서 호출하는 빠른 저장 메서드] =================
    def add_quick_log(self, title: str, category: str = "일반", detail: str = "", target_date: str = None):
        now = datetime.datetime.now()
        use_date = target_date or now.date().isoformat()
        clean_cat = category if category in CATEGORY_META else "직접입력"
        entry = {
            "id": str(uuid.uuid4())[:8],
            "date": use_date,
            "time": now.strftime("%H:%M"),
            "category": clean_cat,
            "title": title.strip(),
            "detail": detail.strip(),
            "updated_at": now.strftime("%Y-%m-%d %H:%M"),
        }
        self.data["work_logs"].append(entry)
        self.selected_log_id = entry["id"]
        self.persist()
        return entry

    def persist(self):
        self.save_fn(self.data)
        self.refresh_view()

    # ================= [업무기록 탭 메인 UI 구성] =================
    def build_tab(self, parent):
        wrap = ctk.CTkFrame(parent, fg_color=BG_CARD, corner_radius=14, border_width=1, border_color=BORDER)
        wrap.pack(fill="both", expand=True, pady=2)

        # 상단 헤더
        hdr = ctk.CTkFrame(wrap, fg_color="transparent")
        hdr.pack(fill="x", padx=24, pady=(16, 8))

        t_col = ctk.CTkFrame(hdr, fg_color="transparent")
        t_col.pack(side="left")
        ctk.CTkLabel(t_col, text="날짜별 업무기록 보관소", font=("맑은 고딕", 17, "bold"), text_color=TEXT_MAIN).pack(anchor="w")
        self.stat_lbl = ctk.CTkLabel(
            t_col,
            text="달력에서 날짜를 선택해 해당 날짜의 업무기록을 조회하고 상세 내역을 관리하세요.",
            font=("맑은 고딕", 12), text_color=TEXT_MUTED
        )
        self.stat_lbl.pack(anchor="w", pady=(2, 0))

        btn_box = ctk.CTkFrame(hdr, fg_color="transparent")
        btn_box.pack(side="right")

        ctk.CTkButton(
            btn_box, text="+ 선택 날짜에 기록 추가", width=156, height=34, corner_radius=9,
            fg_color=BLUE, hover_color="#2563EB", font=("맑은 고딕", 13, "bold"),
            command=self.create_new_log_on_selected_date
        ).pack(side="right", padx=(6, 0))

        # 본문 2단 분할 (좌: 달력 + 해당일 기록 목록 / 우: 상세 내용 편집기)
        body = ctk.CTkFrame(wrap, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=20, pady=(4, 16))
        body.grid_columnconfigure(0, weight=11)
        body.grid_columnconfigure(1, weight=10)
        body.grid_rowconfigure(0, weight=1)

        # ---------------- [왼쪽 패널: 달력 + 기록 리스트] ----------------
        left_panel = ctk.CTkFrame(body, fg_color=BG_MAIN, corner_radius=12, border_width=1, border_color=BORDER)
        left_panel.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        cal_hdr = ctk.CTkFrame(left_panel, fg_color="transparent")
        cal_hdr.pack(fill="x", padx=16, pady=(12, 4))

        self.month_lbl = ctk.CTkButton(
            cal_hdr, text="", width=84, height=26, corner_radius=8,
            fg_color="transparent", hover_color=BG_ELEM, text_color=TEXT_MAIN,
            font=("Segoe UI", 15, "bold"),
            command=lambda: open_month_picker(self.app, self.cur_year, self.cur_month, self.select_month)
        )
        self.month_lbl.pack(side="left")

        ctk.CTkLabel(cal_hdr, text="• 기록 있음", font=("맑은 고딕", 11), text_color=GREEN).pack(side="left", padx=(10, 0))

        for sym, d in [("›", 1), ("‹", -1)]:
            ctk.CTkButton(
                cal_hdr, text=sym, width=28, height=26, corner_radius=8,
                fg_color=BG_ELEM, hover_color=BLUE,
                command=lambda delta=d: self.change_month(delta)
            ).pack(side="right", padx=(4, 0))

        ctk.CTkButton(
            cal_hdr, text="오늘로 이동", width=86, height=26, corner_radius=8,
            fg_color=BG_ELEM, hover_color=BORDER, text_color=TEXT_MUTED, font=("맑은 고딕", 12),
            command=self.go_today
        ).pack(side="right", padx=(4, 0))

        self.cal_grid = ctk.CTkFrame(left_panel, fg_color=BG_CARD, corner_radius=10)
        self.cal_grid.pack(fill="x", padx=14, pady=(2, 8))

        filter_top = ctk.CTkFrame(left_panel, fg_color="transparent")
        filter_top.pack(fill="x", padx=16, pady=(2, 4))

        self.sel_date_lbl = ctk.CTkLabel(
            filter_top, text="", font=("맑은 고딕", 13, "bold"), text_color=BLUE
        )
        self.sel_date_lbl.pack(side="left")

        self.search_all_var = tk.BooleanVar(master=self.app, value=False)
        ctk.CTkCheckBox(
            filter_top, text="전체 날짜에서 검색", variable=self.search_all_var,
            font=("맑은 고딕", 11), text_color=TEXT_MUTED,
            command=lambda: self._render_visible(refresh_calendar=False)
        ).pack(side="right")

        self.search_entry = ctk.CTkEntry(
            left_panel, height=30, corner_radius=8,
            placeholder_text="🔍  업무 제목 또는 상세 내역 검색...",
            fg_color=BG_CARD, border_color=BORDER, font=("맑은 고딕", 12)
        )
        self.search_entry.pack(fill="x", padx=14, pady=(0, 6))
        self.search_entry.bind(EVT_KEY, self._on_search_key)
        self.search_entry.bind("<Return>", lambda e: self._run_search_now())

        self.list_scroll = ctk.CTkScrollableFrame(left_panel, fg_color="transparent")
        self.list_scroll.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        # ---------------- [오른쪽 패널: 상세 내용 편집기] ----------------
        right_panel = ctk.CTkFrame(body, fg_color=BG_MAIN, corner_radius=12, border_width=1, border_color=BORDER)
        right_panel.grid(row=0, column=1, sticky="new", padx=(8, 0))

        r_top = ctk.CTkFrame(right_panel, fg_color="transparent")
        r_top.pack(fill="x", padx=18, pady=(16, 8))

        self.detail_date_lbl = ctk.CTkLabel(
            r_top, text="기록을 선택하세요", font=("맑은 고딕", 13, "bold"), text_color=CYAN
        )
        self.detail_date_lbl.pack(side="left")

        self.btn_delete_detail = ctk.CTkButton(
            r_top, text="삭제", width=62, height=32, corner_radius=7,
            fg_color="transparent", hover_color="#7F1D1D", text_color="#F87171",
            font=("맑은 고딕", 12), command=self.delete_selected_log, state="disabled"
        )
        self.btn_delete_detail.pack(side="right")

        meta_row = ctk.CTkFrame(right_panel, fg_color="transparent")
        meta_row.pack(fill="x", padx=18, pady=(0, 8))

        self.detail_cat_cb = ctk.CTkComboBox(
            meta_row, values=["데일리", "할일", "주간", "월간", "일정", "직접입력"],
            width=100, height=34, corner_radius=8,
            fg_color=BG_CARD, border_color=BORDER, button_color=BG_ELEM,
            font=("맑은 고딕", 12, "bold"), command=self._on_category_selected
        )
        self.detail_cat_cb.set("")
        self.detail_cat_cb.pack(side="left", padx=(0, 8))

        self.detail_title_entry = ctk.CTkEntry(
            meta_row, height=34, corner_radius=8,
            placeholder_text="업무 제목을 입력하세요...",
            fg_color=BG_CARD, border_color=BORDER, font=("맑은 고딕", 13, "bold")
        )
        self.detail_title_entry.pack(side="left", fill="x", expand=True)

        ctk.CTkLabel(
            right_panel, text="상세 처리 내역 · 메모 (나중에 다시 확인할 내용 기록)",
            font=("맑은 고딕", 12, "bold"), text_color=TEXT_MUTED
        ).pack(anchor="w", padx=20, pady=(4, 4))

        self.detail_text = ctk.CTkTextbox(
            right_panel, corner_radius=10, height=260,
            fg_color=BG_CARD, border_width=1, border_color=BORDER,
            text_color=TEXT_MAIN, font=("맑은 고딕", 13), wrap="word"
        )
        self.detail_text.pack(fill="x", padx=18, pady=(0, 10))

        r_bot = ctk.CTkFrame(right_panel, fg_color="transparent")
        r_bot.pack(fill="x", padx=18, pady=(0, 16))

        ctk.CTkLabel(
            r_bot, text="※ 수정 후 우측 '내용 저장' 버튼을 눌러 반영하세요.",
            font=("맑은 고딕", 11), text_color=TEXT_MUTED
        ).pack(side="left")

        self.btn_save_detail = ctk.CTkButton(
            r_bot, text="내용 저장", width=96, height=34, corner_radius=8,
            fg_color=GREEN, hover_color="#059669", text_color="#042F1E",
            font=("맑은 고딕", 13, "bold"), command=self.save_selected_log, state="disabled"
        )
        self.btn_save_detail.pack(side="right")

        self._tab_view = wrap
        tk.Misc.bind(wrap, EVT_MAP, self._schedule_refresh, add="+")
        self.refresh_view()

    # ================= [검색 디바운스 제어] =================
    def _on_search_key(self, event=None):
        if self._search_job is not None:
            self.app.after_cancel(self._search_job)
        self._search_job = self.app.after(350, self._run_search_now)

    def _run_search_now(self):
        if self._search_job is not None:
            try:
                self.app.after_cancel(self._search_job)
            except Exception:
                pass
            self._search_job = None
        self._render_visible(preserve_detail=True, refresh_calendar=False)

    # ================= [달력 제어 및 렌더링] =================
    def change_month(self, delta: int):
        m = self.cur_month + delta
        year = self.cur_year + (m - 1) // 12
        if not 1 <= year <= 9999:
            return
        self.cur_year = year
        self.cur_month = (m - 1) % 12 + 1
        self._render_calendar()

    def select_month(self, year, month):
        self.selected_date = date_in_month(self.selected_date, year, month)
        self.cur_year, self.cur_month = year, month
        self._render_visible()

    def go_today(self):
        today = datetime.date.today()
        self.cur_year = today.year
        self.cur_month = today.month
        self.selected_date = today.isoformat()
        if self.search_all_var:
            self.search_all_var.set(False)
        self._render_visible()

    def select_date(self, date_str: str):
        self.selected_date = date_str
        if self.search_all_var and self.search_all_var.get():
            self.search_all_var.set(False)
        self._render_visible()

    def _render_calendar(self):
        if not self.cal_grid:
            return
        for w in self.cal_grid.winfo_children():
            w.destroy()

        self.month_lbl.configure(text=f"{self.cur_year}. {self.cur_month:02d} ▾")
        log_dates = {x.get("date", "") for x in self.data.get("work_logs", [])}
        today_str = datetime.date.today().isoformat()

        for col, d in enumerate(WEEKDAY_KO):
            self.cal_grid.grid_columnconfigure(col, weight=1)
            col_color = "#EF4444" if col == 6 else (BLUE if col == 5 else TEXT_MUTED)
            ctk.CTkLabel(
                self.cal_grid, text=d, font=("맑은 고딕", 11, "bold"), text_color=col_color
            ).grid(row=0, column=col, pady=(5, 2))

        for r_i, week in enumerate(calendar.monthcalendar(self.cur_year, self.cur_month), 1):
            for c_i, day in enumerate(week):
                if not day:
                    continue
                ds = f"{self.cur_year:04d}-{self.cur_month:02d}-{day:02d}"
                is_sel = (ds == self.selected_date)
                is_tod = (ds == today_str)
                has_log = (ds in log_dates)

                btn_text = f"{day}•" if has_log else str(day)
                fg = BLUE if is_sel else (BG_ELEM if is_tod else "transparent")
                tc = "#FFFFFF" if is_sel else (GREEN if has_log else ("#F87171" if c_i == 6 else TEXT_MAIN))

                ctk.CTkButton(
                    self.cal_grid, text=btn_text, width=34, height=26, corner_radius=7,
                    fg_color=fg, hover_color=BG_ELEM, text_color=tc,
                    font=("Segoe UI", 11, "bold" if (is_sel or is_tod or has_log) else "normal"),
                    command=lambda d=ds: self.select_date(d)
                ).grid(row=r_i, column=c_i, padx=2, pady=2)

    # ================= [목록 및 상세 패널 렌더링] =================
    def refresh_view(self):
        self._dirty = True
        self._schedule_refresh()

    def _is_visible(self):
        v = self._tab_view
        return v is not None and v.winfo_exists() and v.winfo_viewable()

    def _schedule_refresh(self, event=None):
        if self._dirty and self._refresh_job is None and self._is_visible():
            self._refresh_job = self.app.after_idle(self._render_visible)

    def _reset_scroll(self):
        if self.list_scroll and hasattr(self.list_scroll, "_parent_canvas"):
            try:
                canvas = self.list_scroll._parent_canvas
                canvas.update_idletasks()
                canvas.configure(scrollregion=canvas.bbox("all"))
                canvas.yview_moveto(0)
            except Exception:
                pass

    def _render_visible(self, preserve_detail=False, refresh_calendar=True, reset_scroll=True):
        self._refresh_job = None
        if not self._is_visible():
            return
        self._dirty = False

        if refresh_calendar:
            self._render_calendar()

        for w in self.list_scroll.winfo_children():
            w.destroy()

        if reset_scroll:
            self._reset_scroll()

        logs = self.data.get("work_logs", [])
        search_all = bool(self.search_all_var.get()) if self.search_all_var else False
        query = self.search_entry.get().strip().lower() if self.search_entry else ""
        MAX_DISPLAY = 30

        day_logs = [x for x in logs if x.get("date") == self.selected_date]
        if self.stat_lbl:
            self.stat_lbl.configure(
                text=f"전체 누적 {len(logs)}건  ·  선택한 날짜({self.selected_date}) 기록 {len(day_logs)}건"
            )

        if self.sel_date_lbl:
            if search_all:
                self.sel_date_lbl.configure(text="🔎 전체 날짜 검색 결과")
            else:
                self.sel_date_lbl.configure(text=f"📅 {_format_date_kor(self.selected_date)}")

        filtered = []
        for item in logs:
            if not search_all and item.get("date") != self.selected_date:
                continue
            if query:
                hay = f"{item.get('title', '')} {item.get('detail', '')} {item.get('category', '')}".lower()
                if query not in hay:
                    continue
            filtered.append(item)

        filtered.sort(key=lambda x: (x.get("date", ""), x.get("time", "")), reverse=True)

        if not filtered:
            self.selected_log_id = None
            empty_msg = (
                "\n검색 조건과 일치하는 업무기록이 없습니다."
                if query else
                f"\n{self.selected_date}에 기록된 업무가 없습니다.\n상단 '+ 선택 날짜에 기록 추가' 버튼으로 직접 남길 수 있습니다."
            )
            ctk.CTkLabel(
                self.list_scroll, text=empty_msg,
                font=("맑은 고딕", 12), text_color=TEXT_MUTED
            ).pack(pady=36)
            self._sync_detail_panel(None)
            if reset_scroll:
                self.app.after_idle(self._reset_scroll)
            return

        visible_items = filtered[:MAX_DISPLAY]
        if not any(x["id"] == self.selected_log_id for x in visible_items):
            self.selected_log_id = visible_items[0]["id"]
            preserve_detail = False

        for item in visible_items:
            is_sel = (item["id"] == self.selected_log_id)
            card = ctk.CTkFrame(
                self.list_scroll,
                fg_color="#1E293B" if is_sel else BG_ELEM,
                corner_radius=9,
                border_width=1.5 if is_sel else 1,
                border_color=BLUE if is_sel else BORDER,
                cursor="hand2"
            )
            card.pack(fill="x", pady=3)

            top = ctk.CTkFrame(card, fg_color="transparent")
            top.pack(fill="x", padx=12, pady=(7, 2))

            cat = item.get("category", "직접입력")
            meta = CATEGORY_META.get(cat, {"badge": f"[{cat}]", "color": TEXT_MUTED})

            badge_lbl = ctk.CTkLabel(top, text=meta["badge"], font=("맑은 고딕", 11, "bold"), text_color=meta["color"])
            badge_lbl.pack(side="left")

            stamp_txt = f"{item.get('date', '')} {item.get('time', '')}" if search_all else item.get("time", "")
            time_lbl = ctk.CTkLabel(top, text=stamp_txt, font=("Segoe UI", 11), text_color=TEXT_MUTED)
            time_lbl.pack(side="left", padx=(6, 0))

            ctk.CTkButton(
                top, text="삭제", width=50, height=28, corner_radius=6,
                fg_color="transparent", hover_color="#7F1D1D", text_color="#F87171",
                font=("맑은 고딕", 12), command=lambda lid=item["id"]: self.delete_log(lid)
            ).pack(side="right")

            title_lbl, enable_edit = self._build_editable_title(card, item)

            edit_button = ctk.CTkButton(
                top, text="✎", width=30, height=28, corner_radius=6,
                fg_color="transparent", hover_color=BORDER, text_color=BLUE,
                font=("Segoe UI Symbol", 16), command=enable_edit
            )

            edit_button.pack(side="right", padx=(0, 4))

            if item.get("detail"):
                memo_dot = ctk.CTkLabel(top, text="• 상세메모", font=("맑은 고딕", 10, "bold"), text_color=GREEN)
                memo_dot.pack(side="right", padx=(0, 8))

            for w in (card, top, badge_lbl, time_lbl, title_lbl):
                w.bind(EVT_CLICK, lambda e, lid=item["id"]: self.select_log(lid))

        hidden_count = len(filtered) - MAX_DISPLAY
        if hidden_count > 0:
            ctk.CTkLabel(
                self.list_scroll,
                text=f"외 {hidden_count}건이 더 있습니다. 검색어를 입력해 결과를 좁혀보세요.",
                font=("맑은 고딕", 11),
                text_color=TEXT_MUTED
            ).pack(pady=(10, 14))

        if not preserve_detail:
            selected_item = next((x for x in visible_items if x["id"] == self.selected_log_id), None)
            self._sync_detail_panel(selected_item)

        if reset_scroll:
            self.app.after_idle(self._reset_scroll)

    def select_log(self, log_id: str):
        self.selected_log_id = log_id
        self._render_visible(refresh_calendar=False, reset_scroll=False)

    def _build_editable_title(self, card, item):
        title = ctk.CTkLabel(
            card, text=item.get("title", "(제목 없음)"),
            font=("맑은 고딕", 13, "bold"), text_color=TEXT_MAIN,
            anchor="w", justify="left", wraplength=420
        )
        title.pack(fill="x", padx=12, pady=(0, 8))
        editor_holder = [None]

        def close_edit():
            ed = editor_holder[0]
            if ed is not None and ed.winfo_exists():
                ed.pack_forget()
            title.configure(text=item.get("title", "(제목 없음)"))
            title.pack(fill="x", padx=12, pady=(0, 8))

        def commit_edit(event=None):
            ed = editor_holder[0]
            if ed is None or not ed.winfo_exists() or not ed.winfo_manager():
                return
            new_title = ed.get().strip()
            old_title = item.get("title", "")
            close_edit()
            if not new_title or new_title == old_title:
                return
            updated_at = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
            previous = item.copy()
            item.update(title=new_title, updated_at=updated_at)
            try:
                self.save_fn(self.data)
            except OSError as exc:
                item.update(previous)
                if "updated_at" not in previous:
                    item.pop("updated_at")
                messagebox.showerror("저장 실패", f"업무기록을 저장할 수 없습니다.\n{exc}", parent=self.app)
                return
            title.configure(text=new_title)
            if self.selected_log_id == item["id"] and self.detail_title_entry.get() == old_title:
                self.detail_title_entry.delete(0, "end")
                self.detail_title_entry.insert(0, new_title)
            if self.search_entry.get().strip():
                self.app.after_idle(lambda: self._render_visible(preserve_detail=True, refresh_calendar=False, reset_scroll=False))

        def enable_edit():
            ed = editor_holder[0]
            if ed is None or not ed.winfo_exists():
                ed = ctk.CTkEntry(
                    card, height=28, fg_color=BG_MAIN, border_color=BLUE,
                    font=("맑은 고딕", 13, "bold")
                )
                ed.bind("<Return>", commit_edit)
                ed.bind("<FocusOut>", commit_edit)
                ed.bind("<Escape>", lambda event: close_edit())
                editor_holder[0] = ed
            if not ed.winfo_manager():
                title.pack_forget()
                ed.delete(0, "end")
                ed.insert(0, item.get("title", ""))
                ed.pack(fill="x", padx=12, pady=(0, 8))
            ed.focus_set()
            ed.select_range(0, "end")

        return title, enable_edit

    def _on_category_selected(self, category):
        if category == "직접입력":
            self.detail_cat_cb.set("")
            self.detail_cat_cb.focus_set()

    def _sync_detail_panel(self, item):
        if not self.detail_title_entry:
            return
        button_state = "normal" if item else "disabled"
        self.btn_save_detail.configure(state=button_state)
        self.btn_delete_detail.configure(state=button_state)
        if not item:
            self.detail_date_lbl.configure(text=f"📅 {self.selected_date} · 선택된 기록 없음")
            self.detail_cat_cb.set("")
            self.detail_title_entry.delete(0, "end")
            self.detail_text.delete("1.0", "end")
            return

        self.detail_date_lbl.configure(text=f"📅 {item.get('date', '')}  ⏰ {item.get('time', '')}")
        category = item.get("category", "직접입력")
        self.detail_cat_cb.set("" if category == "직접입력" else category)
        self.detail_title_entry.delete(0, "end")
        self.detail_title_entry.insert(0, item.get("title", ""))
        self.detail_text.delete("1.0", "end")
        self.detail_text.insert("1.0", item.get("detail", ""))

    # ================= [생성 · 수정 · 삭제 · 클립보드 요약] =================
    def create_new_log_on_selected_date(self):
        if self.search_all_var and self.search_all_var.get():
            self.search_all_var.set(False)
        entry = self.add_quick_log(
            title="새 업무 기록",
            category="직접입력",
            detail="",
            target_date=self.selected_date
        )
        self._render_visible()
        if self.detail_title_entry:
            self.detail_title_entry.focus_set()
            self.detail_title_entry.select_range(0, "end")
        return entry

    def save_selected_log(self):
        if not self.selected_log_id:
            return
        item = next((x for x in self.data.get("work_logs", []) if x["id"] == self.selected_log_id), None)
        if not item:
            return
        new_title = self.detail_title_entry.get().strip()
        if not new_title:
            messagebox.showwarning("입력 확인", "업무 제목을 입력하세요.")
            return
        item["category"] = self.detail_cat_cb.get().strip() or "직접입력"
        item["title"] = new_title
        item["detail"] = self.detail_text.get("1.0", "end-1c").strip()
        item["updated_at"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
        self.persist()

        if self.btn_save_detail and self.btn_save_detail.winfo_exists():
            self.btn_save_detail.configure(text="저장됨 ✓")
            self.app.after(
                1000,
                lambda: self.btn_save_detail.configure(text="내용 저장")
                if self.btn_save_detail and self.btn_save_detail.winfo_exists() else None
            )

    def delete_selected_log(self):
        if self.selected_log_id:
            self.delete_log(self.selected_log_id)

    def delete_log(self, log_id):
        logs = self.data.get("work_logs", [])
        idx = next((i for i, item in enumerate(logs) if item["id"] == log_id), None)
        if idx is None:
            return
        item = logs.pop(idx)
        try:
            self.save_fn(self.data)
        except OSError as exc:
            logs.insert(idx, item)
            messagebox.showerror("삭제 실패", f"업무기록을 저장할 수 없습니다.\n{exc}", parent=self.app)
            return
        if self.selected_log_id == log_id:
            self.selected_log_id = None
            self.refresh_view()
        else:
            self._render_visible(preserve_detail=True, reset_scroll=False)
