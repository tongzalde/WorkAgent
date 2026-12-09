import os
import re
import uuid
import ctypes
import datetime
import webbrowser
import tkinter as tk
import customtkinter as ctk

BG_MAIN, BG_CARD, BG_ELEM, BORDER = "#0B0F19", "#131A2A", "#1C2538", "#26324B"
BLUE, GREEN, PURPLE, CYAN, AMBER, RED = "#3B82F6", "#10B981", "#8B5CF6", "#06B6D4", "#F59E0B", "#EF4444"
TEXT_MAIN, TEXT_MUTED = "#F8FAFC", "#94A3B8"

NOTE_THEMES = {
    "yellow": {
        "name": "소프트 옐로우", "bar": "#FFF2AB", "bg": "#FFF7D1", "fg": "#292524",
        "muted": "#78716C", "border": "#EFE094", "divider": "#F3E6A6",
        "hl": "#FDE047", "link": "#1D4ED8", "icon": "#57534E", "scroll": "#E6D57E"
    },
    "green": {
        "name": "민트 그린", "bar": "#CCF3D8", "bg": "#E4F9EA", "fg": "#1E293B",
        "muted": "#64748B", "border": "#B8E6C6", "divider": "#C8EED4",
        "hl": "#86EFAC", "link": "#0369A1", "icon": "#475569", "scroll": "#A7DFB9"
    },
    "pink": {
        "name": "로즈 핑크", "bar": "#FAD4E6", "bg": "#FCE4F0", "fg": "#292524",
        "muted": "#78716C", "border": "#EFC0D6", "divider": "#F4CCE0",
        "hl": "#F9A8D4", "link": "#9D174D", "icon": "#57534E", "scroll": "#E7B4CD"
    },
    "purple": {
        "name": "라벤더 퍼플", "bar": "#E3D7FA", "bg": "#EFE8FC", "fg": "#1E293B",
        "muted": "#64748B", "border": "#D1C1F0", "divider": "#DDD0F5",
        "hl": "#D8B4FE", "link": "#6D28D9", "icon": "#475569", "scroll": "#C6B4EA"
    },
    "blue": {
        "name": "스카이 블루", "bar": "#CDE8FA", "bg": "#E2F2FC", "fg": "#1E293B",
        "muted": "#64748B", "border": "#B6DAF2", "divider": "#C7E4F7",
        "hl": "#7DD3FC", "link": "#1D4ED8", "icon": "#475569", "scroll": "#A7D1EE"
    },
    "gray": {
        "name": "쿨 그레이", "bar": "#E5E7EB", "bg": "#F3F4F6", "fg": "#1F2937",
        "muted": "#6B7280", "border": "#D1D5DB", "divider": "#E2E5E9",
        "hl": "#FDE047", "link": "#2563EB", "icon": "#4B5563", "scroll": "#C5CAD1"
    },
    "dark": {
        "name": "차콜 그레이", "bar": "#545454", "bg": "#5E5E5E", "fg": "#F5F5F5",
        "muted": "#D4D4D8", "border": "#4A4A4A", "divider": "#6E6E6E",
        "hl": "#A16207", "link": "#93C5FD", "icon": "#E4E4E7", "scroll": "#7A7A7A"
    },
}

URL_PATTERN = re.compile(r"(https?://[^\s<>\"'\)\]]+)")
SNAP_DIST = 14


def _apply_toolwindow_style(win):
    """작업표시줄 아이콘을 숨기고 독립 보조창 스타일 적용"""
    try:
        win.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(win.winfo_id())
        if not hwnd:
            hwnd = win.winfo_id()
        GWL_EXSTYLE = -20
        WS_EX_TOOLWINDOW = 0x00000080
        WS_EX_APPWINDOW = 0x00040000
        style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        style = (style | WS_EX_TOOLWINDOW) & ~WS_EX_APPWINDOW
        ctypes.windll.user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style)
    except Exception:
        pass


def _get_virtual_screen_bounds():
    """멀티모니터 전체 가상 화면 영역 반환"""
    try:
        user32 = ctypes.windll.user32
        left = user32.GetSystemMetrics(76)
        top = user32.GetSystemMetrics(77)
        width = user32.GetSystemMetrics(78)
        height = user32.GetSystemMetrics(79)
        if width > 0 and height > 0:
            return left, top, left + width, top + height
    except Exception:
        pass
    return 0, 0, 1920, 1080


class HoverTooltip:
    """위젯에 마우스를 올리면 표시되는 깔끔한 미니 말풍선 툴팁"""

    def __init__(self, widget, text_or_fn, delay=350):
        self.widget = widget
        self.text_or_fn = text_or_fn
        self.delay = delay
        self._job = None
        self._tip = None

        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Leave>", self._hide, add="+")
        widget.bind("<ButtonPress-1>", self._hide, add="+")

    def _schedule(self, event=None):
        self._cancel()
        self._job = self.widget.after(self.delay, self._show)

    def _cancel(self):
        if self._job:
            self.widget.after_cancel(self._job)
            self._job = None

    def _show(self):
        if not self.widget.winfo_exists():
            return
        text = self.text_or_fn() if callable(self.text_or_fn) else self.text_or_fn
        if not text:
            return

        self._hide()
        self._tip = tk.Toplevel(self.widget)
        self._tip.overrideredirect(True)
        self._tip.attributes("-topmost", True)

        lbl = tk.Label(
            self._tip, text=text, font=("맑은 고딕", 9),
            bg="#1E293B", fg="#F8FAFC", padx=8, pady=4,
            relief="solid", bd=1
        )
        lbl.configure(highlightbackground="#334155", highlightthickness=1)
        lbl.pack()

        self._tip.update_idletasks()
        tw = self._tip.winfo_reqwidth()
        th = self._tip.winfo_reqheight()

        wx = self.widget.winfo_rootx() + (self.widget.winfo_width() // 2) - (tw // 2)
        wy = self.widget.winfo_rooty() + self.widget.winfo_height() + 5

        vl, vt, vr, vb = _get_virtual_screen_bounds()
        wx = max(vl + 4, min(wx, vr - tw - 4))
        if wy + th > vb - 4:
            wy = self.widget.winfo_rooty() - th - 5

        self._tip.geometry(f"+{wx}+{wy}")

    def _hide(self, event=None):
        self._cancel()
        if self._tip and self._tip.winfo_exists():
            self._tip.destroy()
        self._tip = None


class ModernAlphaSlider(tk.Canvas):
    """얇고 깔끔한 커스텀 투명도 트랙바"""

    def __init__(self, master, initial_pct=97, on_change=None):
        super().__init__(master, height=22, bd=0, highlightthickness=0, cursor="hand2")
        self.pct = max(50, min(100, int(initial_pct)))
        self.on_change = on_change
        self.track_bg = "#E5E7EB"
        self.fill_bg = "#3B82F6"
        self.knob_bg = "#FFFFFF"
        self.knob_border = "#94A3B8"

        self.bind("<Configure>", lambda e: self._redraw())
        self.bind("<ButtonPress-1>", self._on_drag)
        self.bind("<B1-Motion>", self._on_drag)

    def set_colors(self, bg, track, fill, knob, knob_border):
        self.configure(bg=bg)
        self.track_bg = track
        self.fill_bg = fill
        self.knob_bg = knob
        self.knob_border = knob_border
        self._redraw()

    def _on_drag(self, event):
        w = max(40, self.winfo_width())
        pad = 8
        usable = max(1, w - pad * 2)
        ratio = max(0.0, min(1.0, (event.x - pad) / usable))
        new_pct = int(round(50 + ratio * 50))
        if new_pct != self.pct:
            self.pct = new_pct
            self._redraw()
            if self.on_change:
                self.on_change(self.pct)

    def _redraw(self):
        self.delete("all")
        w = self.winfo_width()
        h = self.winfo_height()
        if w < 20:
            return
        cy = h // 2
        pad = 8
        usable = w - pad * 2
        ratio = (self.pct - 50) / 50.0
        kx = pad + int(usable * ratio)

        self.create_line(pad, cy, w - pad, cy, width=4, fill=self.track_bg, capstyle="round")
        if kx > pad:
            self.create_line(pad, cy, kx, cy, width=4, fill=self.fill_bg, capstyle="round")
        r = 6
        self.create_oval(
            kx - r, cy - r, kx + r, cy + r,
            fill=self.knob_bg, outline=self.knob_border, width=1.5
        )


class AutoScrollbar(tk.Frame):
    """본문이 넘칠 때 마우스 위치에 따라 스크롤바 표시를 바꾼다."""

    def __init__(self, master):
        super().__init__(master, width=15, bd=0, highlightthickness=0)
        self._range = (0.0, 1.0)
        self._pressed = False
        self._pointer_job = None
        self._thumb_color = "#737373"
        self._compact = tk.Canvas(self, bd=0, highlightthickness=0)
        self._compact.place(relwidth=1, relheight=1)
        self._compact.bind("<Configure>", self._draw_compact)
        self._bar = tk.Scrollbar(
            self, orient="vertical", takefocus=False, bd=0, highlightthickness=0,
        )
        self._bar.bind("<ButtonPress-1>", self._start_interaction)
        self._bar.bind("<ButtonRelease-1>", self._end_interaction)
        self.bind("<Enter>", self._expand)
        self.bind("<Unmap>", self._collapse)
        self.bind("<Destroy>", self._cancel_pointer_check)

    def set(self, first, last):
        self._range = float(first), float(last)
        self._bar.set(first, last)
        if self._range == (0.0, 1.0):
            self._collapse()
            self.grid_remove()
            return
        if not self.winfo_manager():
            self.grid()
        self._draw_compact()

    def set_command(self, command):
        self._bar.configure(command=command)

    def set_colors(self, background, dark):
        self._thumb_color = "#BDBDBD" if dark else "#737373"
        self._compact.configure(bg=background)
        self._bar.configure(
            bg="#A3A3A3" if dark else "#737373",
            activebackground="#BDBDBD" if dark else "#525252",
            troughcolor="#494949" if dark else "#EEEEEE",
        )
        self._draw_compact()

    def _draw_compact(self, event=None):
        self._compact.delete("thumb")
        height = self._compact.winfo_height()
        width = self._compact.winfo_width()
        if height < 2 or self._range == (0.0, 1.0):
            return
        first, last = self._range
        thumb_height = min(height, max(14, round((last - first) * height)))
        top = round(first / (1 - last + first) * (height - thumb_height))
        self._compact.create_rectangle(
            width - 4, top, width - 2, top + thumb_height,
            fill=self._thumb_color, outline="", tags="thumb",
        )

    def _expand(self, event=None):
        if self._range == (0.0, 1.0) or self._pointer_job is not None:
            return
        self._bar.place(relwidth=1, relheight=1)
        self._bar.lift()
        self._pointer_job = self.after(50, self._check_pointer)

    def _check_pointer(self):
        self._pointer_job = None
        x, y = self.winfo_pointerxy()
        left, top = self.winfo_rootx(), self.winfo_rooty()
        inside = (left <= x < left + self.winfo_width()
                  and top <= y < top + self.winfo_height())
        if inside or self._is_dragging():
            self._pointer_job = self.after(50, self._check_pointer)
        else:
            self._collapse()

    def _is_dragging(self):
        if os.name == "nt":
            # 윈도우 기본 스크롤바가 버튼 해제 이벤트를 처리할 수 있다.
            left_button = 0x01
            if ctypes.windll.user32.GetSystemMetrics(23):
                left_button = 0x02
            return bool(ctypes.windll.user32.GetAsyncKeyState(left_button) & 0x8000)
        return self._pressed

    def _collapse(self, event=None):
        self._cancel_pointer_check()
        self._pressed = False
        self._bar.place_forget()

    def _cancel_pointer_check(self, event=None):
        if self._pointer_job is not None:
            self.after_cancel(self._pointer_job)
            self._pointer_job = None

    def _start_interaction(self, event):
        self._pressed = True

    def _end_interaction(self, event):
        self._pressed = False


class StickyNoteWindow(ctk.CTkToplevel):
    """상용급 파스텔 포스트잇 창 (차콜 그레이 다크 · 색상 선택 시 자동 닫힘)"""

    MIN_W, MIN_H = 230, 190
    SHADE_H = 34
    EDGE_MARGIN = 12
    CORNER_MARGIN = 18

    def __init__(self, master, manager, note_data):
        super().__init__(master)
        self.manager = manager
        self.note = note_data
        self._save_job = None
        self._hide_chrome_job = None
        self._is_loading = True
        self._chrome_visible = True

        self.overrideredirect(True)
        self.attributes("-topmost", bool(self.note.get("pinned", True)))
        self.attributes("-alpha", float(self.note.get("alpha", 0.97)))

        if self.note.get("theme") == "mint":
            self.note["theme"] = "green"
        elif self.note.get("theme") == "sky":
            self.note["theme"] = "blue"

        self.note.setdefault("theme", "yellow")
        self.note.setdefault("x", 180)
        self.note.setdefault("y", 180)
        self.note.setdefault("w", 290)
        self.note.setdefault("h", 310)
        self.note.setdefault("shaded", False)
        self.note.setdefault("font_size", 11)
        self.note.setdefault("text", "")
        self.note.setdefault("tags", {})

        self._clamp_to_screen()
        cur_h = self.SHADE_H if self.note["shaded"] else self.note["h"]
        self.geometry(f"{self.note['w']}x{cur_h}+{self.note['x']}+{self.note['y']}")

        self._drag_mode = None
        self._start_rx = 0
        self._start_ry = 0
        self._start_geom = (0, 0, 0, 0)
        self._menu_open = False

        self._build_ui()
        self._bind_tooltips()
        self._apply_theme()
        self._restore_content()
        self._is_loading = False

        self.after(30, lambda: _apply_toolwindow_style(self))
        self.bind("<Control-n>", lambda e: self.manager.create_note())
        self.bind("<Control-N>", lambda e: self.manager.create_note())

        self.bind("<Motion>", self._on_global_motion, add="+")
        self.bind("<FocusIn>", self._on_window_focus_in)
        self.bind("<FocusOut>", self._on_window_focus_out)

    def _clamp_to_screen(self):
        vl, vt, vr, vb = _get_virtual_screen_bounds()
        w = max(self.MIN_W, int(self.note.get("w", 290)))
        h = max(self.MIN_H, int(self.note.get("h", 310)))
        x = int(self.note.get("x", 180))
        y = int(self.note.get("y", 180))
        x = max(vl, min(x, vr - 80))
        y = max(vt, min(y, vb - 40))
        self.note["x"], self.note["y"], self.note["w"], self.note["h"] = x, y, w, h

    def _build_ui(self):
        self.outer = tk.Frame(self, bd=1, highlightthickness=0)
        self.outer.pack(fill="both", expand=True)

        # 1. 커스텀 상단 타이틀바
        self.title_bar = tk.Frame(self.outer, height=self.SHADE_H)
        self.title_bar.pack(fill="x", side="top")
        self.title_bar.pack_propagate(False)

        self.btn_new = tk.Button(
            self.title_bar, text="＋", bd=0, relief="flat", cursor="hand2",
            font=("Segoe UI", 11), width=3, command=self.manager.create_note
        )
        self.btn_new.pack(side="left", fill="y", padx=(2, 0))

        self.title_lbl = tk.Label(
            self.title_bar, text="", anchor="w", font=("맑은 고딕", 9, "bold"), padx=4
        )
        self.title_lbl.pack(side="left", fill="both", expand=True)

        self.btn_close = tk.Button(
            self.title_bar, text="✕", bd=0, relief="flat", cursor="hand2",
            font=("Segoe UI", 10), width=3, command=self.hide_note
        )
        self.btn_close.pack(side="right", fill="y", padx=(0, 2))

        self.btn_menu = tk.Button(
            self.title_bar, text="⋯", bd=0, relief="flat", cursor="hand2",
            font=("Segoe UI", 12, "bold"), width=3, command=self.toggle_dropdown_menu
        )
        self.btn_menu.pack(side="right", fill="y")

        self.btn_shade = tk.Button(
            self.title_bar, text="▾" if self.note["shaded"] else "▴",
            bd=0, relief="flat", cursor="hand2", font=("Segoe UI", 10, "bold"), width=3,
            command=self.toggle_shade
        )
        self.btn_shade.pack(side="right", fill="y")

        self.btn_pin = tk.Button(
            self.title_bar, text="📌", bd=0, relief="flat", cursor="hand2",
            font=("Segoe UI Emoji", 9), width=3, command=self.toggle_pin
        )
        self.btn_pin.pack(side="right", fill="y")

        # 2. 드롭다운 패널
        self.dropdown_panel = tk.Frame(self.outer, bd=0)

        self.swatch_row = tk.Frame(self.dropdown_panel, height=34)
        self.swatch_row.pack(fill="x")
        self.swatch_row.pack_propagate(False)

        self._swatch_btns = {}
        for t_key, t_val in NOTE_THEMES.items():
            b = tk.Button(
                self.swatch_row, text="", bd=0, relief="flat", cursor="hand2",
                bg=t_val["bar"], activebackground=t_val["border"],
                font=("Segoe UI", 10, "bold"),
                fg="#FFFFFF" if t_key == "dark" else t_val["fg"],
                command=lambda k=t_key: self.set_theme(k)
            )
            b.pack(side="left", fill="both", expand=True)
            self._swatch_btns[t_key] = b

        self.alpha_row = tk.Frame(self.dropdown_panel, height=34)
        self.alpha_row.pack(fill="x", padx=12, pady=(6, 2))
        self.alpha_row.pack_propagate(False)

        self.alpha_lbl = tk.Label(self.alpha_row, text="투명도", font=("맑은 고딕", 9))
        self.alpha_lbl.pack(side="left", padx=(0, 6))

        init_pct = int(round(float(self.note.get("alpha", 0.97)) * 100))
        self.alpha_val_lbl = tk.Label(self.alpha_row, text=f"{init_pct}%", font=("Segoe UI", 9, "bold"), width=4, anchor="e")
        self.alpha_val_lbl.pack(side="right", padx=(4, 0))

        self.alpha_slider = ModernAlphaSlider(
            self.alpha_row, initial_pct=init_pct, on_change=self._on_alpha_pct_change
        )
        self.alpha_slider.pack(side="left", fill="x", expand=True)

        self.menu_sep = tk.Frame(self.dropdown_panel, height=1)
        self.menu_sep.pack(fill="x", pady=4)

        self.btn_menu_list = tk.Button(
            self.dropdown_panel, text="☰   노트 목록 허브 열기", anchor="w", padx=14, pady=7,
            bd=0, relief="flat", cursor="hand2", font=("맑은 고딕", 9),
            command=self._open_hub_from_note
        )
        self.btn_menu_list.pack(fill="x")

        self.btn_menu_trash = tk.Button(
            self.dropdown_panel, text="🗑   메모 삭제 (휴지통)", anchor="w", padx=14, pady=7,
            bd=0, relief="flat", cursor="hand2", font=("맑은 고딕", 9),
            command=lambda: self.manager.move_to_trash(self.note["id"])
        )
        self.btn_menu_trash.pack(fill="x", pady=(0, 4))

        self.dropdown_bottom_line = tk.Frame(self.dropdown_panel, height=1)
        self.dropdown_bottom_line.pack(fill="x")

        # 3. 본문 영역
        self.body_wrap = tk.Frame(self.outer)
        if not self.note["shaded"]:
            self.body_wrap.pack(fill="both", expand=True)

        # 하단 구분선 + 서식 툴바
        self.bottom_wrap = tk.Frame(self.body_wrap, height=34)
        self.bottom_wrap.pack(fill="x", side="bottom")
        self.bottom_wrap.pack_propagate(False)

        self.toolbar_divider = tk.Frame(self.bottom_wrap, height=1)
        self.toolbar_divider.pack(fill="x", side="top")

        self.toolbar = tk.Frame(self.bottom_wrap)
        self.toolbar.pack(fill="both", expand=True)

        tool_specs = [
            ("B", ("맑은 고딕", 10, "bold"), "굵게 (Ctrl+B)", lambda: self.toggle_tag("bold")),
            ("U", ("맑은 고딕", 10, "underline"), "밑줄 (Ctrl+U)", lambda: self.toggle_tag("underline")),
            ("ab", ("맑은 고딕", 9, "overstrike"), "취소선", lambda: self.toggle_tag("strike")),
            ("🖍", ("Segoe UI Emoji", 9), "형광펜 강조", lambda: self.toggle_tag("highlight")),
            ("•", ("Segoe UI", 13, "bold"), "글머리기호 추가/제거", self.toggle_bullet_line),
            ("A+", ("Segoe UI", 9), "글자 크게", lambda: self.change_font_size(1)),
            ("A-", ("Segoe UI", 9), "글자 작게", lambda: self.change_font_size(-1)),
        ]
        self._tool_btns = []
        self._tool_tips = []
        for idx, (sym, fnt, tip_txt, cmd) in enumerate(tool_specs):
            tb = tk.Button(
                self.toolbar, text=sym, bd=0, relief="flat", cursor="hand2",
                font=fnt, width=3, command=cmd
            )
            tb.pack(side="left", padx=(8 if idx == 0 else 2, 2), pady=3)
            self._tool_btns.append(tb)
            self._tool_tips.append((tb, tip_txt))

        # 본문과 우측 자동 스크롤바
        self.editor_box = tk.Frame(self.body_wrap)
        self.editor_box.pack(fill="both", expand=True)

        self.editor_box.columnconfigure(0, weight=1)
        self.editor_box.rowconfigure(0, weight=1)
        self.v_scroll = AutoScrollbar(self.editor_box)
        self.v_scroll.grid(row=0, column=1, sticky="ns")
        self.v_scroll.grid_remove()
        self.text = tk.Text(
            self.editor_box, bd=0, relief="flat", wrap="word",
            undo=True, autoseparators=True, maxundo=-1,
            padx=14, pady=10, spacing1=2, spacing3=3, highlightthickness=0,
            yscrollcommand=self.v_scroll.set
        )
        self.v_scroll.set_command(self.text.yview)
        self.text.grid(row=0, column=0, sticky="nsew")

        # 키보드 단축키
        self.text.bind("<KeyRelease>", self._on_text_modified)
        self.text.bind("<Control-z>", self._on_undo)
        self.text.bind("<Control-Z>", self._on_undo)
        self.text.bind("<Control-y>", self._on_redo)
        self.text.bind("<Control-Y>", self._on_redo)
        self.text.bind("<Control-Shift-Z>", self._on_redo)
        self.text.bind("<Control-b>", lambda e: (self.toggle_tag("bold"), "break")[1])
        self.text.bind("<Control-B>", lambda e: (self.toggle_tag("bold"), "break")[1])
        self.text.bind("<Control-u>", lambda e: (self.toggle_tag("underline"), "break")[1])
        self.text.bind("<Control-U>", lambda e: (self.toggle_tag("underline"), "break")[1])
        self.text.bind("<Return>", self._on_return_key)
        self.text.bind("<Button-1>", self._on_text_click)

        # 타이틀바 이동 & 더블클릭 접기
        for w in (self.title_bar, self.title_lbl):
            w.bind("<ButtonPress-1>", self._on_title_press)
            w.bind("<B1-Motion>", self._on_title_motion)
            w.bind("<ButtonRelease-1>", self._end_move_resize)
            w.bind("<Double-Button-1>", lambda e: self.toggle_shade())

        # 경계선 리사이즈 시작 & 활성화 클릭 연결
        for w in (self.outer, self.title_bar, self.title_lbl, self.toolbar, self.bottom_wrap, self.editor_box, self.text):
            w.bind("<ButtonPress-1>", self._try_start_edge_resize, add="+")
            w.bind("<B1-Motion>", self._do_resize, add="+")
            w.bind("<ButtonRelease-1>", self._end_move_resize, add="+")

    def _bind_tooltips(self):
        HoverTooltip(self.btn_new, "새 포스트잇 만들기 (Ctrl+N)")
        HoverTooltip(self.btn_pin, lambda: "항상 위 고정 해제" if self.note.get("pinned", True) else "항상 위 고정")
        HoverTooltip(self.btn_shade, lambda: "포스트잇 펼치기" if self.note.get("shaded", False) else "제목 줄만 남기고 접기")
        HoverTooltip(self.btn_menu, "색상 · 투명도 · 메뉴")
        HoverTooltip(self.btn_close, "바탕화면에서 숨기기 (목록에 보관)")

        for k, sb in self._swatch_btns.items():
            HoverTooltip(sb, NOTE_THEMES[k]["name"])
        for tb, tip_txt in self._tool_tips:
            HoverTooltip(tb, tip_txt)

    def _apply_theme(self):
        t = NOTE_THEMES.get(self.note.get("theme", "yellow"), NOTE_THEMES["yellow"])
        fsize = int(self.note.get("font_size", 11))
        is_dark = (self.note.get("theme") == "dark")

        self.outer.configure(bg=t["border"])
        self.title_bar.configure(bg=t["bar"])
        self.title_lbl.configure(bg=t["bar"], fg=t["fg"])

        for btn in (self.btn_new, self.btn_shade, self.btn_menu, self.btn_close):
            btn.configure(bg=t["bar"], fg=t["icon"], activebackground=t["bg"], activeforeground=t["fg"])

        pin_bg = t["bg"] if self.note.get("pinned", True) else t["bar"]
        self.btn_pin.configure(bg=pin_bg, fg=t["icon"], activebackground=t["bg"])

        # 드롭다운 패널
        panel_bg = "#323234" if is_dark else "#FFFFFF"
        panel_fg = "#F4F4F5" if is_dark else "#1F2937"
        panel_hover = "#424245" if is_dark else "#F3F4F6"
        sep_col = "#48484C" if is_dark else "#E5E7EB"

        self.dropdown_panel.configure(bg=panel_bg)
        self.swatch_row.configure(bg=panel_bg)
        for k, sb in self._swatch_btns.items():
            sb.configure(text="✓" if k == self.note.get("theme") else "")

        self.alpha_row.configure(bg=panel_bg)
        self.alpha_lbl.configure(bg=panel_bg, fg=panel_fg)
        self.alpha_val_lbl.configure(bg=panel_bg, fg="#93C5FD" if is_dark else BLUE)
        self.alpha_slider.set_colors(
            bg=panel_bg,
            track="#52525B" if is_dark else "#E2E8F0",
            fill=BLUE,
            knob="#F8FAFC" if is_dark else "#FFFFFF",
            knob_border=BLUE
        )

        self.menu_sep.configure(bg=sep_col)
        self.dropdown_bottom_line.configure(bg=sep_col)

        self.btn_menu_list.configure(bg=panel_bg, fg=panel_fg, activebackground=panel_hover, activeforeground=panel_fg)
        self.btn_menu_trash.configure(bg=panel_bg, fg="#F87171" if is_dark else "#EF4444", activebackground=panel_hover, activeforeground="#FCA5A5" if is_dark else "#DC2626")

        # 본문 & 스크롤바 & 하단 툴바
        self.body_wrap.configure(bg=t["bg"])
        self.editor_box.configure(bg=t["bg"])
        self.v_scroll.set_colors(t["bg"], is_dark)
        self.bottom_wrap.configure(bg=t["bg"])
        self.toolbar_divider.configure(bg=t["divider"])
        self.toolbar.configure(bg=t["bg"])

        for tb in self._tool_btns:
            tb.configure(bg=t["bg"], fg=t["icon"], activebackground=t["bar"], activeforeground=t["fg"])

        self.text.configure(
            bg=t["bg"], fg=t["fg"], insertbackground=t["fg"],
            selectbackground=t["bar"], selectforeground=t["fg"],
            font=("맑은 고딕", fsize)
        )
        self.text.tag_configure("bold", font=("맑은 고딕", fsize, "bold"))
        self.text.tag_configure("underline", underline=True)
        self.text.tag_configure("strike", font=("맑은 고딕", fsize, "overstrike"), foreground=t["muted"])
        self.text.tag_configure("highlight", background=t["hl"])
        self.text.tag_configure("url", foreground=t["link"], underline=True)
        self.text.tag_configure("bullet", font=("맑은 고딕", fsize, "bold"), foreground=t["icon"])

        self._refresh_title_preview()
        if not self._chrome_visible:
            self._set_chrome_visible(False)

    def _refresh_title_preview(self):
        if self.note.get("shaded"):
            raw = self.text.get("1.0", "end-1c").strip()
            first_line = "포스트잇"
            for ln in raw.splitlines():
                s = ln.strip()
                if s and not set(s) <= {"-", "=", "_", "*", "~"}:
                    first_line = s
                    break
            if len(first_line) > 18:
                first_line = first_line[:18] + "…"
            self.title_lbl.configure(text=first_line)
        else:
            self.title_lbl.configure(text="")

    # ================= [포커스 기반 주변 위젯 자동 숨김 / 표시] =================
    def _on_window_focus_in(self, event=None):
        if self._hide_chrome_job:
            self.after_cancel(self._hide_chrome_job)
            self._hide_chrome_job = None
        self._set_chrome_visible(True)

    def _on_window_focus_out(self, event=None):
        if self._hide_chrome_job:
            self.after_cancel(self._hide_chrome_job)
        self._hide_chrome_job = self.after(140, self._check_and_hide_chrome)

    def _check_and_hide_chrome(self):
        self._hide_chrome_job = None
        if not self.winfo_exists():
            return
        if self._menu_open or self._drag_mode or self.note.get("shaded"):
            return
        focused = self.focus_get()
        if focused is not None and focused.winfo_toplevel() == self:
            return
        self._set_chrome_visible(False)

    def _set_chrome_visible(self, visible: bool):
        self._chrome_visible = visible
        t = NOTE_THEMES.get(self.note.get("theme", "yellow"), NOTE_THEMES["yellow"])

        if visible:
            self.title_bar.configure(bg=t["bar"])
            self.title_lbl.configure(bg=t["bar"])
            if not self.btn_new.winfo_ismapped():
                self.btn_new.pack(side="left", fill="y", padx=(2, 0), before=self.title_lbl)
                self.btn_close.pack(side="right", fill="y", padx=(0, 2))
                self.btn_menu.pack(side="right", fill="y")
                self.btn_shade.pack(side="right", fill="y")
                self.btn_pin.pack(side="right", fill="y")
            if not self.toolbar_divider.winfo_ismapped():
                self.toolbar_divider.pack(fill="x", side="top")
                self.toolbar.pack(fill="both", expand=True)
        else:
            self.title_bar.configure(bg=t["bg"])
            self.title_lbl.configure(bg=t["bg"])
            for w in (self.btn_new, self.btn_pin, self.btn_shade, self.btn_menu, self.btn_close):
                w.pack_forget()
            self.toolbar_divider.pack_forget()
            self.toolbar.pack_forget()

    # ================= [서식 편집기 · 실행취소(Ctrl+Z) · 글머리기호] =================
    def _on_undo(self, event=None):
        try:
            self.text.edit_undo()
            self._highlight_special_tokens()
            self._refresh_title_preview()
            self._schedule_save()
        except tk.TclError:
            pass
        return "break"

    def _on_redo(self, event=None):
        try:
            self.text.edit_redo()
            self._highlight_special_tokens()
            self._refresh_title_preview()
            self._schedule_save()
        except tk.TclError:
            pass
        return "break"

    def toggle_tag(self, tag_name):
        try:
            start, end = self.text.index("sel.first"), self.text.index("sel.last")
        except tk.TclError:
            return
        if tag_name in self.text.tag_names(start):
            self.text.tag_remove(tag_name, start, end)
        else:
            self.text.tag_add(tag_name, start, end)
        self._schedule_save()

    def change_font_size(self, delta):
        cur = int(self.note.get("font_size", 11))
        self.note["font_size"] = max(9, min(22, cur + delta))
        self._apply_theme()
        self._schedule_save()

    def toggle_bullet_line(self):
        self.text.edit_separator()
        try:
            s_line = int(self.text.index("sel.first").split(".")[0])
            e_line = int(self.text.index("sel.last").split(".")[0])
        except tk.TclError:
            s_line = e_line = int(self.text.index("insert").split(".")[0])

        all_bulleted = all(
            self.text.get(f"{ln}.0", f"{ln}.2") == "• "
            for ln in range(s_line, e_line + 1)
        )
        for ln in range(s_line, e_line + 1):
            if all_bulleted:
                self.text.delete(f"{ln}.0", f"{ln}.2")
            elif self.text.get(f"{ln}.0", f"{ln}.2") != "• ":
                self.text.insert(f"{ln}.0", "• ")

        self.text.edit_separator()
        self._highlight_special_tokens()
        self._schedule_save()

    def _on_return_key(self, event):
        line_no = self.text.index("insert").split(".")[0]
        line_txt = self.text.get(f"{line_no}.0", f"{line_no}.end")
        if line_txt.startswith("• "):
            self.text.edit_separator()
            if line_txt.strip() == "•":
                self.text.delete(f"{line_no}.0", f"{line_no}.end")
                return "break"
            self.text.insert("insert", "\n• ")
            self._highlight_special_tokens()
            self._schedule_save()
            return "break"
        return None

    def _on_text_click(self, event):
        self.focus_force()
        self.text.focus_set()
        self._set_chrome_visible(True)

        if self._menu_open:
            self._close_dropdown_menu()

        idx = self.text.index(f"@{event.x},{event.y}")
        if "url" in self.text.tag_names(idx):
            ranges = self.text.tag_ranges("url")
            for i in range(0, len(ranges), 2):
                if self.text.compare(ranges[i], "<=", idx) and self.text.compare(idx, "<=", ranges[i + 1]):
                    url = self.text.get(ranges[i], ranges[i + 1])
                    webbrowser.open(url)
                    return "break"
        return None

    def _highlight_special_tokens(self):
        self.text.tag_remove("url", "1.0", "end")
        self.text.tag_remove("bullet", "1.0", "end")
        content = self.text.get("1.0", "end-1c")
        for line_i, line in enumerate(content.splitlines(), 1):
            if line.startswith("• "):
                self.text.tag_add("bullet", f"{line_i}.0", f"{line_i}.1")
            for m in URL_PATTERN.finditer(line):
                self.text.tag_add("url", f"{line_i}.{m.start()}", f"{line_i}.{m.end()}")

    def _on_text_modified(self, event=None):
        if self._is_loading:
            return
        if event and event.keysym in ("space", "Return", "BackSpace", "Delete"):
            self.text.edit_separator()
        self._highlight_special_tokens()
        self._refresh_title_preview()
        self._schedule_save()

    # ================= [드롭다운 메뉴 · 테마 · 투명도 · 핀 · 쉐이드] =================
    def toggle_dropdown_menu(self):
        if self.note["shaded"]:
            self.toggle_shade()
        if self._menu_open:
            self._close_dropdown_menu()
        else:
            self._menu_open = True
            self.dropdown_panel.pack(fill="x", after=self.title_bar)

    def _close_dropdown_menu(self):
        self._menu_open = False
        self.dropdown_panel.pack_forget()

    def _open_hub_from_note(self):
        self._close_dropdown_menu()
        app = self.manager.app
        app.deiconify()
        app.lift()
        app.focus_force()
        app.tab_btn.set("📝 포스트잇")
        app.switch_tab("📝 포스트잇")

    def set_theme(self, theme_key):
        self.note["theme"] = theme_key
        self._apply_theme()
        self._close_dropdown_menu()
        self._schedule_save()

    def _on_alpha_pct_change(self, pct):
        alpha = max(0.5, min(1.0, pct / 100.0))
        self.note["alpha"] = alpha
        self.attributes("-alpha", alpha)
        self.alpha_val_lbl.configure(text=f"{pct}%")
        if not self._is_loading:
            self._schedule_save()

    def toggle_pin(self):
        pinned = not bool(self.note.get("pinned", True))
        self.note["pinned"] = pinned
        self.attributes("-topmost", pinned)
        self._apply_theme()
        self._schedule_save()

    def toggle_shade(self):
        if self._menu_open:
            self._close_dropdown_menu()
        shaded = not bool(self.note.get("shaded", False))
        self.note["shaded"] = shaded
        if shaded:
            self.body_wrap.pack_forget()
            self.btn_shade.configure(text="▾")
            self.geometry(f"{self.note['w']}x{self.SHADE_H}+{self.note['x']}+{self.note['y']}")
            self._set_chrome_visible(True)
        else:
            self.body_wrap.pack(fill="both", expand=True)
            self.btn_shade.configure(text="▴")
            self.geometry(f"{self.note['w']}x{self.note['h']}+{self.note['x']}+{self.note['y']}")
        self._refresh_title_preview()
        self._schedule_save()

    def hide_note(self):
        if self._menu_open:
            self._close_dropdown_menu()
        self.note["visible"] = False
        self._flush_save()
        self.withdraw()
        self.manager.on_note_state_changed()

    # ================= [여유로운 8방향 리사이즈 & 자석 스냅 이동] =================
    def _detect_edge_dir_screen(self, rx, ry):
        if self.note.get("shaded") or not self.winfo_exists():
            return None
        wx, wy = self.winfo_rootx(), self.winfo_rooty()
        ww, wh = self.winfo_width(), self.winfo_height()
        lx, ly = rx - wx, ry - wy

        if lx < -4 or ly < -4 or lx > ww + 4 or ly > wh + 4:
            return None

        cm = self.CORNER_MARGIN
        em = self.EDGE_MARGIN

        if lx <= cm and ly <= cm:
            return "nw"
        if lx >= ww - cm and ly <= cm:
            return "ne"
        if lx <= cm and ly >= wh - cm:
            return "sw"
        if lx >= ww - cm and ly >= wh - cm:
            return "se"

        if ly <= em:
            return "n"
        if ly >= wh - em:
            return "s"
        if lx <= em:
            return "w"
        if lx >= ww - em:
            return "e"
        return None

    def _on_global_motion(self, event):
        if not self.winfo_exists() or self.state() == "withdrawn" or self._drag_mode:
            return
        try:
            rx, ry = self.winfo_pointerxy()
            w_under = self.winfo_containing(rx, ry)
            if not w_under or w_under.winfo_toplevel() != self:
                return
        except Exception:
            return

        d = self._detect_edge_dir_screen(rx, ry)
        cursor_map = {
            "nw": "size_nw_se", "se": "size_nw_se",
            "ne": "size_ne_sw", "sw": "size_ne_sw",
            "n": "size_ns", "s": "size_ns",
            "w": "size_we", "e": "size_we",
        }
        target_cur = cursor_map.get(d, "")
        for w in (self.outer, self.title_bar, self.title_lbl, self.toolbar):
            if str(w.cget("cursor")) != target_cur:
                w.configure(cursor=target_cur)
        text_cur = target_cur if target_cur else "xterm"
        if str(self.text.cget("cursor")) != text_cur:
            self.text.configure(cursor=text_cur)

    def _try_start_edge_resize(self, event):
        self.focus_force()
        self._set_chrome_visible(True)
        rx, ry = self.winfo_pointerxy()
        d = self._detect_edge_dir_screen(rx, ry)
        if d:
            self._start_resize_direct(d)
            return "break"
        return None

    def _start_resize_direct(self, d):
        self.lift()
        self._drag_mode = d
        self._start_rx, self._start_ry = self.winfo_pointerxy()
        self._start_geom = (self.winfo_x(), self.winfo_y(), self.winfo_width(), self.winfo_height())

    def _on_title_press(self, event):
        self.focus_force()
        self._set_chrome_visible(True)
        rx, ry = self.winfo_pointerxy()
        d = self._detect_edge_dir_screen(rx, ry)
        if d:
            self._start_resize_direct(d)
            return
        self.lift()
        self._drag_mode = "move"
        self._start_rx, self._start_ry = rx, ry
        self._start_geom = (self.winfo_x(), self.winfo_y(), self.winfo_width(), self.winfo_height())

    def _on_title_motion(self, event):
        if self._drag_mode == "move":
            rx, ry = self.winfo_pointerxy()
            dx = rx - self._start_rx
            dy = ry - self._start_ry
            nx = self._start_geom[0] + dx
            ny = self._start_geom[1] + dy
            w, h = self._start_geom[2], self._start_geom[3]
            nx, ny = self._apply_magnetic_snap(nx, ny, w, h)
            self.geometry(f"{w}x{h}+{nx}+{ny}")
            self.note["x"], self.note["y"] = nx, ny
        elif self._drag_mode:
            self._do_resize(event)

    def _do_resize(self, event):
        d = self._drag_mode
        if not d or d == "move":
            return
        rx, ry = self.winfo_pointerxy()
        dx = rx - self._start_rx
        dy = ry - self._start_ry
        sx, sy, sw, sh = self._start_geom
        nx, ny, nw, nh = sx, sy, sw, sh

        if "e" in d:
            nw = max(self.MIN_W, sw + dx)
        if "s" in d:
            nh = max(self.MIN_H, sh + dy)
        if "w" in d:
            nw = max(self.MIN_W, sw - dx)
            nx = sx + (sw - nw)
        if "n" in d:
            nh = max(self.MIN_H, sh - dy)
            ny = sy + (sh - nh)

        self.geometry(f"{nw}x{nh}+{nx}+{ny}")
        self.note["x"], self.note["y"], self.note["w"], self.note["h"] = nx, ny, nw, nh

    def _end_move_resize(self, event):
        if self._drag_mode:
            self._drag_mode = None
            self._schedule_save()

    def _apply_magnetic_snap(self, nx, ny, w, h):
        vl, vt, vr, vb = _get_virtual_screen_bounds()
        if abs(nx - vl) <= SNAP_DIST:
            nx = vl
        elif abs((nx + w) - vr) <= SNAP_DIST:
            nx = vr - w
        if abs(ny - vt) <= SNAP_DIST:
            ny = vt
        elif abs((ny + h) - vb) <= SNAP_DIST:
            ny = vb - h

        for other_id, other_win in self.manager.windows.items():
            if other_id == self.note["id"] or not other_win.winfo_exists() or other_win.state() == "withdrawn":
                continue
            ox, oy = other_win.winfo_x(), other_win.winfo_y()
            ow, oh = other_win.winfo_width(), other_win.winfo_height()

            if abs(nx - (ox + ow)) <= SNAP_DIST:
                nx = ox + ow
            elif abs((nx + w) - ox) <= SNAP_DIST:
                nx = ox - w
            elif abs(nx - ox) <= SNAP_DIST:
                nx = ox

            if abs(ny - (oy + oh)) <= SNAP_DIST:
                ny = oy + oh
            elif abs((ny + h) - oy) <= SNAP_DIST:
                ny = oy - h
            elif abs(ny - oy) <= SNAP_DIST:
                ny = oy

        return nx, ny

    # ================= [직렬화 & 자동 저장] =================
    def _restore_content(self):
        self.text.delete("1.0", "end")
        self.text.insert("1.0", self.note.get("text", ""))
        self.text.edit_reset()
        saved_tags = self.note.get("tags", {})
        for tag_name in ("bold", "underline", "strike", "highlight"):
            for start, end in saved_tags.get(tag_name, []):
                try:
                    self.text.tag_add(tag_name, start, end)
                except tk.TclError:
                    pass
        self._highlight_special_tokens()
        self._refresh_title_preview()

    def _serialize_content(self):
        self.note["text"] = self.text.get("1.0", "end-1c")
        tags_out = {}
        for tag_name in ("bold", "underline", "strike", "highlight"):
            ranges = self.text.tag_ranges(tag_name)
            pairs = []
            for i in range(0, len(ranges), 2):
                pairs.append([str(ranges[i]), str(ranges[i + 1])])
            tags_out[tag_name] = pairs
        self.note["tags"] = tags_out
        self.note["updated_at"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

    def _schedule_save(self):
        if self._save_job:
            self.after_cancel(self._save_job)
        self._save_job = self.after(450, self._flush_save)

    def _flush_save(self):
        self._save_job = None
        if self.winfo_exists():
            self._serialize_content()
        self.manager.persist()


def _format_hub_preview(raw_text, max_lines=8, max_line_chars=160):
    """구분선(--- 등)을 제외하고 실제 메모 내용을 여러 줄로 깔끔하게 추출"""
    meaningful = []
    for ln in raw_text.splitlines():
        s = ln.strip()
        if not s:
            continue
        if len(s) >= 3 and set(s) <= {"-", "=", "_", "*", "~", "─", "━"}:
            continue
        meaningful.append(s if len(s) <= max_line_chars else s[:max_line_chars] + "…")
        if len(meaningful) >= max_lines:
            break

    if not meaningful:
        return "(빈 포스트잇)"

    return "\n".join(meaningful)


def _format_search_preview(lines, index, match, max_lines=8, context_chars=45):
    """선택한 일치 위치와 가까운 본문을 최대 여덟 줄로 보여준다."""
    line = lines[index]

    before = [
        line.strip() for line in lines[:index]
        if line.strip().strip("-=_*~─━").strip()
    ]
    after = [
        line.strip() for line in lines[index + 1:]
        if line.strip().strip("-=_*~─━").strip()
    ]
    other_lines = max_lines - 1
    before_count = min(len(before), max(other_lines // 2, other_lines - len(after)))
    after_count = other_lines - before_count

    start = max(0, match.start() - context_chars)
    end = min(len(line), match.end() + context_chars)
    matched_line = ("…" if start else "") + line[start:end].strip()
    if end < len(line):
        matched_line += "…"
    return "\n".join(before[len(before) - before_count:] + [matched_line] + after[:after_count])


class StickyNotesManager:
    """포스트잇 생명주기 및 메인 관리 보드 허브 컨트롤러"""

    def __init__(self, app, data, save_fn):
        self.app = app
        self.data = data
        self.save_fn = save_fn
        self.data.setdefault("sticky_notes", [])
        self.data.setdefault("sticky_trash", [])
        self.windows = {}
        self.board_scroll = None
        self._board_view = None
        self._board_dirty = False
        self._board_refresh_job = None
        self.search_entry = None
        self.filter_var = None
        self.stat_lbl = None

    def restore_open_notes(self):
        for note in self.data["sticky_notes"]:
            if note.get("visible", True):
                self._open_window(note)

    def _open_window(self, note):
        nid = note["id"]
        win = self.windows.get(nid)
        if win and win.winfo_exists():
            win.deiconify()
            win.lift()
            return win
        win = StickyNoteWindow(self.app, self, note)
        self.windows[nid] = win
        return win

    def create_note(self, theme="yellow"):
        offset = (len(self.windows) % 8) * 26
        now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
        note = {
            "id": str(uuid.uuid4())[:8],
            "text": "",
            "tags": {},
            "theme": theme,
            "x": 220 + offset,
            "y": 160 + offset,
            "w": 290,
            "h": 310,
            "alpha": 0.97,
            "pinned": True,
            "shaded": False,
            "visible": True,
            "font_size": 11,
            "updated_at": now_str,
        }
        self.data["sticky_notes"].append(note)
        self.persist()
        win = self._open_window(note)
        win.after(50, lambda: (win.lift(), win.focus_force(), win.text.focus_set()))
        self.refresh_board()
        return win

    def show_note(self, nid):
        note = next((n for n in self.data["sticky_notes"] if n["id"] == nid), None)
        if not note:
            return
        note["visible"] = True
        self.persist()
        win = self._open_window(note)
        win.lift()
        win.focus_force()
        self.refresh_board()

    def hide_all(self):
        for note in self.data["sticky_notes"]:
            note["visible"] = False
            win = self.windows.get(note["id"])
            if win and win.winfo_exists():
                win._serialize_content()
                win.withdraw()
        self.persist()
        self.refresh_board()

    def show_all(self):
        for note in self.data["sticky_notes"]:
            note["visible"] = True
            win = self._open_window(note)
            win.lift()
        self.persist()
        self.refresh_board()

    def bring_all_front(self):
        for note in self.data["sticky_notes"]:
            if note.get("visible", True):
                win = self._open_window(note)
                win.lift()

    def move_to_trash(self, nid):
        idx = next((i for i, n in enumerate(self.data["sticky_notes"]) if n["id"] == nid), None)
        if idx is None:
            return
        win = self.windows.pop(nid, None)
        if win and win.winfo_exists():
            win._serialize_content()
            win.destroy()
        note = self.data["sticky_notes"].pop(idx)
        note["deleted_at"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
        self.data["sticky_trash"].insert(0, note)
        self.persist()
        self.refresh_board()

    def restore_from_trash(self, nid):
        idx = next((i for i, n in enumerate(self.data["sticky_trash"]) if n["id"] == nid), None)
        if idx is None:
            return
        note = self.data["sticky_trash"].pop(idx)
        note.pop("deleted_at", None)
        note["visible"] = True
        self.data["sticky_notes"].append(note)
        self.persist()
        self._open_window(note)
        self.refresh_board()

    def delete_forever(self, nid):
        self.data["sticky_trash"] = [n for n in self.data["sticky_trash"] if n["id"] != nid]
        self.persist()
        self.refresh_board()

    def empty_trash(self):
        self.data["sticky_trash"] = []
        self.persist()
        self.refresh_board()

    def persist(self):
        self.save_fn(self.data)
        self.refresh_board()

    def on_note_state_changed(self):
        self.refresh_board()

    # ================= [5번째 탭: 포스트잇 관리 보드 UI] =================
    def build_management_tab(self, parent):
        wrap = ctk.CTkFrame(parent, fg_color=BG_CARD, corner_radius=14, border_width=1, border_color=BORDER)
        wrap.pack(fill="both", expand=True, pady=2)

        hdr = ctk.CTkFrame(wrap, fg_color="transparent")
        hdr.pack(fill="x", padx=24, pady=(18, 10))

        t_col = ctk.CTkFrame(hdr, fg_color="transparent")
        t_col.pack(side="left")
        ctk.CTkLabel(t_col, text="바탕화면 포스트잇 관리 허브", font=("맑은 고딕", 17, "bold"), text_color=TEXT_MAIN).pack(anchor="w")
        self.stat_lbl = ctk.CTkLabel(
            t_col,
            text="우측 상단 ✕ 버튼으로 숨긴 포스트잇을 다시 꺼내거나 휴지통에서 복구할 수 있습니다.",
            font=("맑은 고딕", 12), text_color=TEXT_MUTED
        )
        self.stat_lbl.pack(anchor="w", pady=(2, 0))

        btn_box = ctk.CTkFrame(hdr, fg_color="transparent")
        btn_box.pack(side="right")

        ctk.CTkButton(
            btn_box, text="+ 새 포스트잇", width=116, height=34, corner_radius=9,
            fg_color=AMBER, hover_color="#D97706", text_color="#451A03", font=("맑은 고딕", 13, "bold"),
            command=self.create_note
        ).pack(side="right", padx=(6, 0))

        ctk.CTkButton(
            btn_box, text="모두 보이기", width=86, height=34, corner_radius=9,
            fg_color=BG_ELEM, hover_color=BLUE, font=("맑은 고딕", 12),
            command=self.show_all
        ).pack(side="right", padx=(6, 0))

        ctk.CTkButton(
            btn_box, text="모두 숨기기", width=86, height=34, corner_radius=9,
            fg_color=BG_ELEM, hover_color=BORDER, text_color=TEXT_MUTED, font=("맑은 고딕", 12),
            command=self.hide_all
        ).pack(side="right")

        ctrl_bar = ctk.CTkFrame(wrap, fg_color="transparent")
        ctrl_bar.pack(fill="x", padx=24, pady=(0, 10))

        self.filter_var = ctk.CTkSegmentedButton(
            ctrl_bar, values=["전체", "바탕화면 표시중", "숨김 보관함", "휴지통"],
            font=("맑은 고딕", 12, "bold"), height=32, corner_radius=8,
            fg_color=BG_MAIN, selected_color=BLUE, unselected_color=BG_MAIN,
            command=lambda _: self.refresh_board()
        )
        self.filter_var.set("전체")
        self.filter_var.pack(side="left", padx=(0, 10))

        self.search_entry = ctk.CTkEntry(
            ctrl_bar, height=32, corner_radius=9,
            placeholder_text="🔍  포스트잇 내용 키워드 검색...",
            fg_color=BG_MAIN, border_color=BORDER, font=("맑은 고딕", 12)
        )
        self.search_entry.pack(side="left", fill="x", expand=True)
        self.search_entry.bind("<KeyRelease>", lambda e: self.refresh_board())

        self.board_scroll = ctk.CTkScrollableFrame(wrap, fg_color="transparent")
        self.board_scroll.pack(fill="both", expand=True, padx=20, pady=(2, 16))
        self._board_view = wrap
        tk.Misc.bind(wrap, "<Map>", self._schedule_board_refresh, add="+")
        self.refresh_board()

    def refresh_board(self):
        self._board_dirty = True
        self._schedule_board_refresh()

    def _board_is_visible(self):
        view = self._board_view
        return view is not None and view.winfo_exists() and view.winfo_viewable()

    def _schedule_board_refresh(self, event=None):
        if self._board_dirty and self._board_refresh_job is None and self._board_is_visible():
            self._board_refresh_job = self.app.after_idle(self._refresh_visible_board)

    def _refresh_visible_board(self):
        self._board_refresh_job = None
        if not self._board_is_visible():
            return
        self._board_dirty = False

        for w in self.board_scroll.winfo_children():
            w.destroy()

        mode = self.filter_var.get() if self.filter_var else "전체"
        query = self.search_entry.get().strip() if self.search_entry else ""
        pattern = re.compile(re.escape(query), re.IGNORECASE) if query else None

        active_notes = self.data.get("sticky_notes", [])
        trash_notes = self.data.get("sticky_trash", [])
        open_cnt = sum(1 for n in active_notes if n.get("visible", True))
        if self.stat_lbl:
            self.stat_lbl.configure(
                text=f"전체 {len(active_notes)}개 (표시중 {open_cnt}개 · 숨김 {len(active_notes) - open_cnt}개 · 휴지통 {len(trash_notes)}개)"
            )

        if mode == "휴지통":
            if trash_notes:
                top_row = ctk.CTkFrame(self.board_scroll, fg_color="transparent")
                top_row.pack(fill="x", pady=(0, 6))
                ctk.CTkButton(
                    top_row, text="휴지통 비우기", width=100, height=28, corner_radius=7,
                    fg_color="#7F1D1D", hover_color="#991B1B", font=("맑은 고딕", 11, "bold"),
                    command=self.empty_trash
                ).pack(side="right")

            items = [n for n in trash_notes if pattern is None or pattern.search(n.get("text", ""))]
            if not items:
                ctk.CTkLabel(self.board_scroll, text=("\n조건에 맞는 포스트잇이 없습니다." if trash_notes else "\n휴지통이 비어 있습니다."), font=("맑은 고딕", 13), text_color=TEXT_MUTED).pack(pady=40)
                return

            for note in items:
                self._render_board_card(note, is_trash=True, pattern=pattern)
            return

        items = []
        for n in active_notes:
            vis = n.get("visible", True)
            if mode == "바탕화면 표시중" and not vis:
                continue
            if mode == "숨김 보관함" and vis:
                continue
            if pattern is not None and pattern.search(n.get("text", "")) is None:
                continue
            items.append(n)

        if not items:
            ctk.CTkLabel(
                self.board_scroll,
                text="\n조건에 맞는 포스트잇이 없습니다.\n상단 '+ 새 포스트잇' 버튼으로 바탕화면에 메모를 띄워보세요.",
                font=("맑은 고딕", 13), text_color=TEXT_MUTED
            ).pack(pady=40)
            return

        for note in reversed(items):
            self._render_board_card(note, pattern=pattern)

    def _render_board_card(self, note, is_trash=False, pattern=None):
        t = NOTE_THEMES.get(note.get("theme", "yellow"), NOTE_THEMES["yellow"])
        card = ctk.CTkFrame(self.board_scroll, fg_color=BG_ELEM, corner_radius=11, border_width=1, border_color=BORDER)
        card.pack(fill="x", pady=6)

        stripe = ctk.CTkFrame(card, width=8, height=156, corner_radius=4, fg_color=t["bar"])
        stripe.pack(side="left", fill="y", padx=(8, 12), pady=10)

        info = ctk.CTkFrame(card, fg_color="transparent")
        info.pack(side="left", fill="both", expand=True, pady=12)

        meta = ctk.CTkFrame(info, fg_color="transparent")
        meta.pack(fill="x")

        if is_trash:
            status_txt, status_col = "🗑️ 삭제됨", "#F87171"
        elif note.get("visible", True):
            status_txt, status_col = "🟢 바탕화면 표시중", GREEN
        else:
            status_txt, status_col = "💤 숨김 보관중", TEXT_MUTED

        ctk.CTkLabel(meta, text=status_txt, font=("맑은 고딕", 11, "bold"), text_color=status_col).pack(side="left")
        if note.get("pinned", True) and not is_trash:
            ctk.CTkLabel(meta, text="📌 고정", font=("맑은 고딕", 11), text_color=AMBER).pack(side="left", padx=(8, 0))
        stamp = note.get("deleted_at") if is_trash else note.get("updated_at", "")
        ctk.CTkLabel(meta, text=stamp, font=("Segoe UI", 11), text_color=TEXT_MUTED).pack(side="left", padx=(10, 0))

        actions = ctk.CTkFrame(card, fg_color="transparent")
        actions.pack(side="right", padx=14, pady=12, before=info)

        raw_text = note.get("text", "")
        if pattern is None:
            ctk.CTkLabel(
                info, text=_format_hub_preview(raw_text), font=("맑은 고딕", 12),
                text_color=TEXT_MAIN, justify="left", anchor="w", wraplength=740,
            ).pack(fill="x", pady=(6, 0))
        else:
            lines = raw_text.splitlines()
            matches = [
                (line_index, match)
                for line_index, line in enumerate(lines)
                for match in pattern.finditer(line)
            ]
            if matches:
                self._build_search_preview(info, actions, lines, matches, pattern)

        btns = ctk.CTkFrame(actions, fg_color="transparent")
        btns.pack(anchor="e")

        nid = note["id"]
        if is_trash:
            ctk.CTkButton(
                btns, text="영구 삭제", width=76, height=32, corner_radius=8,
                fg_color="transparent", hover_color="#7F1D1D", text_color="#F87171", font=("맑은 고딕", 12),
                command=lambda i=nid: self.delete_forever(i)
            ).pack(side="right", padx=(6, 0))
            ctk.CTkButton(
                btns, text="복원하기", width=84, height=32, corner_radius=8,
                fg_color=GREEN, hover_color="#059669", text_color="#042F1E", font=("맑은 고딕", 12, "bold"),
                command=lambda i=nid: self.restore_from_trash(i)
            ).pack(side="right")
        else:
            ctk.CTkButton(
                btns, text="휴지통", width=64, height=32, corner_radius=8,
                fg_color="transparent", hover_color="#7F1D1D", text_color=TEXT_MUTED, font=("맑은 고딕", 12),
                command=lambda i=nid: self.move_to_trash(i)
            ).pack(side="right", padx=(6, 0))
            ctk.CTkButton(
                btns, text="열기 / 찾기", width=92, height=32, corner_radius=8,
                fg_color=BLUE, hover_color="#2563EB", font=("맑은 고딕", 12, "bold"),
                command=lambda i=nid: self.show_note(i)
            ).pack(side="right")

    def _build_search_preview(self, info, actions, lines, matches, pattern):
        preview_text = tk.Text(
            info, height=1, width=54, wrap="word", font=("맑은 고딕", 9),
            bg=BG_ELEM, fg=TEXT_MAIN, relief="flat", bd=0,
            highlightthickness=0, padx=0, pady=0, takefocus=False,
        )
        preview_text.tag_configure("match", background="#FDE047", foreground="#1F2937")
        total = len(matches)
        current = 0

        def fit_preview(event=None):
            widget = preview_text
            rows = widget.tk.call(widget._w, "count", "-update", "-displaylines", "1.0", "end")
            if rows and int(rows) != int(widget.cget("height")):
                widget.configure(height=int(rows))

        def show_match():
            line_index, match = matches[current]
            preview = _format_search_preview(lines, line_index, match)
            preview_text.configure(state="normal", height=preview.count("\n") + 1)
            preview_text.delete("1.0", "end")
            preview_text.insert("1.0", preview)
            for line_number, line in enumerate(preview.split("\n"), 1):
                for found in pattern.finditer(line):
                    first = preview_text.tk.call("string", "length", line[:found.start()])
                    last = preview_text.tk.call("string", "length", line[:found.end()])
                    preview_text.tag_add("match", f"{line_number}.{first}", f"{line_number}.{last}")
            preview_text.configure(state="disabled")
            preview_text.yview_moveto(0)
            if preview_text.winfo_ismapped():
                fit_preview()
            if total > 1:
                position.configure(text=f"{current + 1} / {total}")
                previous.configure(state="normal" if current > 0 else "disabled")
                following.configure(state="normal" if current + 1 < total else "disabled")

        def move_match(step):
            nonlocal current
            current += step
            show_match()

        pager = ctk.CTkFrame(actions, fg_color="transparent")
        pager.pack(anchor="e", pady=(0, 12))
        ctk.CTkLabel(
            pager, text=f"{total}곳 일치", text_color=TEXT_MUTED, font=("맑은 고딕", 12),
        ).pack(side="left")
        if total > 1:
            previous = ctk.CTkButton(
                pager, text="‹", width=31, height=29, fg_color=BG_CARD, font=("맑은 고딕", 14),
                command=lambda: move_match(-1),
            )
            previous.pack(side="left", padx=(8, 0))
            position = ctk.CTkLabel(pager, width=53, text_color=TEXT_MAIN, font=("맑은 고딕", 14))
            position.pack(side="left")
            following = ctk.CTkButton(
                pager, text="›", width=31, height=29, fg_color=BG_CARD, font=("맑은 고딕", 14),
                command=lambda: move_match(1),
            )
            following.pack(side="left")

        preview_text.bind("<Configure>", fit_preview)
        preview_text.pack(fill="x", pady=(6, 0))
        show_match()

