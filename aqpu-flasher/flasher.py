"""
AQPU Flasher — standalone chip programming utility.
Supports STM32 (UART bootloader), nRF52840 (pyocd/OpenOCD), RP2040 (UF2).
Open-source, zero cloud, works on a $1 USB-UART adapter.

Usage:
    python flasher.py
    or double-click flasher.py
"""
from __future__ import annotations

import os
import queue
import subprocess
import sys
import threading
import time
import tkinter as tk
import tkinter.filedialog as filedialog
import tkinter.ttk as ttk
from pathlib import Path
from typing import Optional

# ── Colour palette ─────────────────────────────────────────────────────────────
BG      = "#0d1117"
BG2     = "#161b22"
BG3     = "#21262d"
ACCENT  = "#00d4ff"
FG      = "#e6edf3"
FG2     = "#8b949e"
SUCCESS = "#3fb950"
ERROR   = "#f85149"
WARN    = "#d29922"

FONT_MONO  = ("Consolas", 10)
FONT_LABEL = ("Segoe UI", 10)
FONT_TITLE = ("Segoe UI", 12, "bold")
FONT_HERO  = ("Segoe UI", 11, "bold")

# ── Translations ────────────────────────────────────────────────────────────────
TRANSLATIONS: dict[str, dict[str, str]] = {
    "subtitle":        {"en": " — universal chip programmer",     "ua": " — прошивальник чіпів"},
    "sec_chip":        {"en": "1 · Select chip",                 "ua": "1 · Оберіть чіп"},
    "sec_conn":        {"en": "2 · Connection",                  "ua": "2 · Підключення"},
    "sec_fw":          {"en": "3 · Firmware file",               "ua": "3 · Файл прошивки"},
    "lbl_port":        {"en": "Port / drive",                    "ua": "Порт / диск"},
    "lbl_method":      {"en": "Flash method",                    "ua": "Метод прошивки"},
    "lbl_log":         {"en": "Log",                             "ua": "Журнал"},
    "btn_refresh":     {"en": "⟳ Refresh",                       "ua": "⟳ Оновити"},
    "btn_browse":      {"en": "Browse…",                         "ua": "Огляд…"},
    "btn_flash":       {"en": "⚡  FLASH",                        "ua": "⚡  ПРОШИТИ"},
    "btn_flashing":    {"en": "Flashing…",                       "ua": "Прошивка…"},
    "autodetect":      {"en": "Auto-detect…",                    "ua": "Авто-пошук…"},
    "scanning":        {"en": "Scanning…",                       "ua": "Сканування…"},
    "no_devices":      {"en": "No devices found",                "ua": "Пристрої не знайдено"},
    "devices":         {"en": "{n} device(s)",                   "ua": "Пристроїв: {n}"},
    "dlg_fw_title":    {"en": "Select firmware",                 "ua": "Оберіть файл прошивки"},
    "no_fw":           {"en": "No firmware selected.",           "ua": "Файл прошивки не обрано."},
    "file_not_found":  {"en": "File not found: {p}",             "ua": "Файл не знайдено: {p}"},
    "flash_busy":      {"en": "Flash already in progress.",      "ua": "Прошивка вже виконується."},
    # ── Log messages ─────────────────────────────────────────────────────────────
    "log_firmware":          {"en": "Firmware: {p}",                    "ua": "Прошивка: {p}"},
    "log_auto_found":        {"en": "Auto-found: {n}",                  "ua": "Знайдено: {n}"},
    "log_scan_err":          {"en": "Scan error: {e}",                  "ua": "Помилка сканування: {e}"},
    "log_start_flash":       {"en": "── Starting flash ──  chip={c}  method={m}", "ua": "── Початок прошивки ──  чіп={c}  метод={m}"},
    "log_unknown_method":    {"en": "Unknown method: {m}",              "ua": "Невідомий метод: {m}"},
    "log_flash_err":         {"en": "Flash error: {e}",                 "ua": "Помилка прошивки: {e}"},
    "log_no_port":           {"en": "No COM port selected.",            "ua": "Порт не обрано."},
    "log_no_port_com":       {"en": "No COM port selected (e.g. COM3).","ua": "Порт не обрано (напр. COM3)."},
    "log_connecting":        {"en": "Connecting to {p} @ 115200 baud…", "ua": "З'єднання з {p} @ 115200 baud…"},
    "log_sync_boot":         {"en": "Synchronising bootloader…",        "ua": "Синхронізація завантажувача…"},
    "log_stm32_done":        {"en": "✓ Done  chip_id=0x{cid:04X}  {b:,} bytes  {e:.0f} ms", "ua": "✓ Готово  chip_id=0x{cid:04X}  {b:,} байт  {e:.0f} мс"},
    "log_boot_err":          {"en": "Bootloader error: {e}",            "ua": "Помилка завантажувача: {e}"},
    "log_uart_err":          {"en": "UART error: {e}",                  "ua": "UART помилка: {e}"},
    "log_pyocd_missing":     {"en": "pyocd not installed. Run: pip install pyocd", "ua": "pyocd не встановлено. Виконайте: pip install pyocd"},
    "log_pyocd_target":      {"en": "pyocd: target={t}  probe={p}",     "ua": "pyocd: ціль={t}  зонд={p}"},
    "log_erasing":           {"en": "Erasing…",                        "ua": "Стирання…"},
    "log_programming":       {"en": "Programming…",                     "ua": "Запис…"},
    "log_done_reset":        {"en": "✓ Done — target reset",            "ua": "✓ Готово — пристрій скинуто"},
    "log_pyocd_err":         {"en": "pyocd error: {e}",                 "ua": "pyocd помилка: {e}"},
    "log_openocd_done":      {"en": "✓ OpenOCD finished OK",            "ua": "✓ OpenOCD завершено успішно"},
    "log_openocd_exit":      {"en": "OpenOCD exit code {c}",            "ua": "OpenOCD код виходу {c}"},
    "log_openocd_missing":   {"en": "openocd not found. Install from openocd.org or: choco install openocd", "ua": "openocd не знайдено. Встановіть з openocd.org або: choco install openocd"},
    "log_rp2040_looking":    {"en": "Looking for RP2040 bootloader drive…", "ua": "Пошук диска RP2040…"},
    "log_rp2040_not_found":  {"en": "RP2040 drive not found.\n→ Hold BOOTSEL while plugging USB, then retry.", "ua": "Диск RP2040 не знайдено.\n→ Утримуйте BOOTSEL при підключенні USB, потім повторіть."},
    "log_found_drive":       {"en": "Found drive: {d}",                 "ua": "Знайдено диск: {d}"},
    "log_uf2_done":          {"en": "✓ UF2 copied — board will reset automatically", "ua": "✓ UF2 скопійовано — плата перезавантажиться автоматично"},
    "log_uf2_err":           {"en": "UF2 copy error: {e}",              "ua": "Помилка копіювання UF2: {e}"},
    "log_esp_3part_fallback":{"en": "ESP-IDF 3-part needs bootloader.bin + partition_table.bin + app.bin\nin the same folder as the selected file.\nFalling back to single-binary mode.", "ua": "ESP-IDF 3-частини потребує bootloader.bin + partition_table.bin + app.bin\nу тій самій теці що і обраний файл.\nПереключення на режим одного файлу."},
    "log_esp_3part_info":    {"en": "ESP-IDF 3-part: boot={b} part={p} app={a}", "ua": "ESP-IDF 3-частини: boot={b} part={p} app={a}"},
    "log_esp_esptool":       {"en": "esptool → {p}  chip=auto  baud=460800  addr=0x0", "ua": "esptool → {p}  чіп=авто  baud=460800  адреса=0x0"},
    "log_esp_done":          {"en": "✓ Done  chip={c}  {b:,} bytes  {s:.1f}s", "ua": "✓ Готово  чіп={c}  {b:,} байт  {s:.1f}с"},
    "log_esp_fail":          {"en": "esptool reported failure — check log above.", "ua": "esptool повідомив про помилку — перевірте журнал вище."},
    "log_esp_fail2":         {"en": "esptool reported failure.", "ua": "esptool повідомив про помилку."},
    "log_esp_err":           {"en": "ESP flash error: {e}",             "ua": "ESP помилка прошивки: {e}"},
    "log_avr_no_avrdude":    {"en": "avrdude not found.\n  Windows: choco install avrdude  (or install Arduino IDE)\n  Linux:   sudo apt install avrdude\n  macOS:   brew install avrdude", "ua": "avrdude не знайдено.\n  Windows: choco install avrdude  (або встановіть Arduino IDE)\n  Linux:   sudo apt install avrdude\n  macOS:   brew install avrdude"},
    "log_avr_custom":        {"en": "Custom mode: using Arduino UNO defaults (m328p/arduino/115200).\nEdit the call in _flash_avr() to customise part/programmer/baud.", "ua": "Ручний режим: Arduino UNO за замовчуванням (m328p/arduino/115200).\nЗмініть виклик у _flash_avr() для налаштування part/programmer/baud."},
    "log_avr_preset":        {"en": "avrdude preset: {m!r} → {p}",      "ua": "avrdude пресет: {m!r} → {p}"},
    "log_avr_done":          {"en": "✓ Done  chip={c}  programmer={pr}  {b:,} bytes  verified={v}", "ua": "✓ Готово  чіп={c}  програматор={pr}  {b:,} байт  перевірено={v}"},
    "log_avr_fail":          {"en": "avrdude reported failure — check log above.", "ua": "avrdude повідомив про помилку — перевірте журнал вище."},
    "log_avr_err":           {"en": "AVR flash error: {e}",             "ua": "AVR помилка прошивки: {e}"},
}

# ── Chip catalogue ─────────────────────────────────────────────────────────────
CHIPS = [
    {
        "id":       "stm32",
        "label":    "STM32",
        "sub":      "H743 / H7B0 / F429 / F103 …",
        "methods":  ["UART Bootloader", "SWD (pyocd)", "OpenOCD"],
        "ext":      [".bin", ".hex"],
        "color":    "#0078d7",
        "icon":     "🔵",
    },
    {
        "id":       "nrf52840",
        "label":    "nRF52840",
        "sub":      "DK / Dongle / custom",
        "methods":  ["SWD (pyocd)", "OpenOCD"],
        "ext":      [".hex", ".bin"],
        "color":    "#0088cc",
        "icon":     "🔷",
    },
    {
        "id":       "rp2040",
        "label":    "RP2040",
        "sub":      "Pico / Pico W / custom",
        "methods":  ["UF2 (USB drive)"],
        "ext":      [".uf2"],
        "color":    "#e64980",
        "icon":     "🟣",
    },
    {
        "id":       "esp32",
        "label":    "ESP32 / ESP8266",
        "sub":      "S3 · C3 · C6 · H2 · ESP8266",
        "methods":  [
            "esptool (auto-detect)",
            "esptool (ESP-IDF 3-part)",
        ],
        "ext":      [".bin"],
        "color":    "#e67e00",
        "icon":     "🟠",
    },
    {
        "id":       "avr",
        "label":    "AVR / Arduino",
        "sub":      "UNO · Nano · Mega · ATtiny",
        "methods":  [
            "Arduino UNO",
            "Arduino Nano (new bootloader)",
            "Arduino Nano (old bootloader)",
            "Arduino Mega 2560",
            "Arduino Leonardo / Micro",
            "ATtiny85 (USBasp)",
            "avrdude (custom…)",
        ],
        "ext":      [".hex", ".bin"],
        "color":    "#00979d",
        "icon":     "🟢",
    },
]


class FlasherApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("AQPU Flasher v1.0")
        self.configure(bg=BG)
        self.resizable(True, True)
        self.minsize(760, 560)
        self.geometry("920x640")

        # i18n
        self._lang: str = "en"          # "en" | "ua"
        self._tr: dict[str, tk.Widget] = {}   # key → widget (for retranslation)

        # State
        self._chip_idx: int = 0          # selected chip index
        self._firmware_path: str = ""
        self._log_queue: queue.Queue = queue.Queue()
        self._flash_thread: Optional[threading.Thread] = None
        self._detecting = False

        self._apply_styles()
        self._build_ui()
        self._select_chip(0)
        self._auto_find_firmware()

        # Kick off background port detection
        self.after(200, self._start_detect)
        self.after(100, self._poll_log)

    # ── Styles ─────────────────────────────────────────────────────────────────

    def _apply_styles(self):
        style = ttk.Style(self)
        style.theme_use("clam")

        style.configure(".",
            background=BG, foreground=FG,
            fieldbackground=BG3, bordercolor=BG3,
            troughcolor=BG3, relief="flat",
        )
        style.configure("TLabel",   background=BG,  foreground=FG,  font=FONT_LABEL)
        style.configure("Sub.TLabel", background=BG, foreground=FG2, font=("Segoe UI", 9))
        style.configure("Title.TLabel", background=BG, foreground=FG, font=FONT_TITLE)
        style.configure("Accent.TLabel", background=BG, foreground=ACCENT, font=FONT_HERO)
        style.configure("TCombobox",
            background=BG3, foreground=FG, fieldbackground=BG3,
            selectbackground=BG3, selectforeground=FG,
            bordercolor=BG3, arrowcolor=FG2,
        )
        style.map("TCombobox",
            fieldbackground=[("readonly", BG3)],
            background=[("readonly", BG3)],
        )
        style.configure("TFrame", background=BG)
        style.configure("Card.TFrame", background=BG2, relief="flat")
        style.configure("TProgressbar",
            troughcolor=BG3, background=ACCENT,
            bordercolor=BG3, lightcolor=ACCENT, darkcolor=ACCENT,
            thickness=8,
        )
        style.configure("TEntry",
            fieldbackground=BG3, foreground=FG, bordercolor=BG3, insertcolor=FG,
        )

    # ── i18n ────────────────────────────────────────────────────────────────────

    def _t(self, key: str, **kw) -> str:
        text = TRANSLATIONS.get(key, {}).get(self._lang, key)
        return text.format(**kw) if kw else text

    def _set_lang(self, lang: str):
        self._lang = lang
        # Update language toggle buttons
        for lcode in ("en", "ua"):
            btn = self._tr.get(f"langbtn_{lcode}")
            if btn:
                active = (lcode == lang)
                btn.config(
                    fg=ACCENT if active else FG2,
                    font=("Segoe UI", 9, "bold") if active else ("Segoe UI", 9),
                )
        # Retranslate all registered widgets
        for key, widget in self._tr.items():
            if key.startswith("langbtn_"):
                continue
            tr = TRANSLATIONS.get(key, {}).get(lang)
            if tr is not None:
                widget.config(text=tr)
        # Refresh flash button text (only if not currently flashing)
        if self._flash_thread and self._flash_thread.is_alive():
            self._flash_btn.config(text=self._t("btn_flashing"))
        else:
            self._flash_btn.config(text=self._t("btn_flash"))
        # Refresh port autodetect placeholder
        cur = self._port_var.get()
        other_placeholder = TRANSLATIONS["autodetect"]["en" if lang == "ua" else "ua"]
        if cur in (other_placeholder, ""):
            self._port_var.set(self._t("autodetect"))

    # ── UI construction ─────────────────────────────────────────────────────────

    def _build_ui(self):
        root = ttk.Frame(self)
        root.pack(fill="both", expand=True, padx=16, pady=12)

        # ── Header ──
        hdr = ttk.Frame(root)
        hdr.pack(fill="x", pady=(0, 10))
        ttk.Label(hdr, text="⚡ AQPU Flasher", style="Accent.TLabel").pack(side="left")
        sub_lbl = ttk.Label(hdr, text=self._t("subtitle"), style="Sub.TLabel")
        sub_lbl.pack(side="left", padx=(4, 0))
        self._tr["subtitle"] = sub_lbl

        # Language toggle — right side
        lang_frame = ttk.Frame(hdr)
        lang_frame.pack(side="right", padx=(0, 8))
        for lcode, display in (("en", "EN"), ("ua", "UA")):
            is_active = (lcode == self._lang)
            b = tk.Button(
                lang_frame, text=display,
                command=lambda lc=lcode: self._set_lang(lc),
                bg=BG, fg=ACCENT if is_active else FG2,
                activebackground=BG2, activeforeground=ACCENT,
                font=("Segoe UI", 9, "bold") if is_active else ("Segoe UI", 9),
                relief="flat", cursor="hand2", padx=6, pady=1,
                bd=0,
            )
            b.pack(side="left")
            self._tr[f"langbtn_{lcode}"] = b

        self._status_lbl = ttk.Label(hdr, text="", style="Sub.TLabel")
        self._status_lbl.pack(side="right")

        sep(root)

        # ── Chip selection ──
        sec_chip = ttk.Label(root, text=self._t("sec_chip"), style="Title.TLabel")
        sec_chip.pack(anchor="w", pady=(6, 4))
        self._tr["sec_chip"] = sec_chip
        card_row = ttk.Frame(root)
        card_row.pack(fill="x")
        self._chip_cards: list[tk.Frame] = []
        for i, chip in enumerate(CHIPS):
            card = self._make_chip_card(card_row, i, chip)
            card.pack(side="left", padx=(0, 8), fill="y")
            self._chip_cards.append(card)

        sep(root)

        # ── Connection / method ──
        sec_conn = ttk.Label(root, text=self._t("sec_conn"), style="Title.TLabel")
        sec_conn.pack(anchor="w", pady=(6, 4))
        self._tr["sec_conn"] = sec_conn
        conn_frame = ttk.Frame(root)
        conn_frame.pack(fill="x")

        # Port
        left = ttk.Frame(conn_frame)
        left.pack(side="left", fill="x", expand=True)
        port_lbl = ttk.Label(left, text=self._t("lbl_port"), style="Sub.TLabel")
        port_lbl.pack(anchor="w")
        self._tr["lbl_port"] = port_lbl
        port_row = ttk.Frame(left)
        port_row.pack(fill="x")
        self._port_var = tk.StringVar(value=self._t("autodetect"))
        self._port_cb = ttk.Combobox(port_row, textvariable=self._port_var,
                                     state="readonly", width=24, font=FONT_MONO)
        self._port_cb.pack(side="left")
        ref_btn = btn_small(port_row, self._t("btn_refresh"), self._start_detect)
        ref_btn.pack(side="left", padx=4)
        self._tr["btn_refresh"] = ref_btn

        # Method
        right = ttk.Frame(conn_frame)
        right.pack(side="left", padx=(24, 0))
        meth_lbl = ttk.Label(right, text=self._t("lbl_method"), style="Sub.TLabel")
        meth_lbl.pack(anchor="w")
        self._tr["lbl_method"] = meth_lbl
        self._method_var = tk.StringVar()
        self._method_cb = ttk.Combobox(right, textvariable=self._method_var,
                                       state="readonly", width=22, font=FONT_LABEL)
        self._method_cb.pack()
        self._update_method_list()

        sep(root)

        # ── Firmware ──
        sec_fw = ttk.Label(root, text=self._t("sec_fw"), style="Title.TLabel")
        sec_fw.pack(anchor="w", pady=(6, 4))
        self._tr["sec_fw"] = sec_fw
        fw_row = ttk.Frame(root)
        fw_row.pack(fill="x")
        self._fw_var = tk.StringVar(value="")
        fw_entry = ttk.Entry(fw_row, textvariable=self._fw_var, font=FONT_MONO, width=44)
        fw_entry.pack(side="left", fill="x", expand=True)
        browse_btn = btn_small(fw_row, self._t("btn_browse"), self._browse_firmware)
        browse_btn.pack(side="left", padx=(6, 0))
        self._tr["btn_browse"] = browse_btn

        sep(root)

        # ── Progress ──
        prog_frame = ttk.Frame(root)
        prog_frame.pack(fill="x", pady=(4, 0))
        self._progress = ttk.Progressbar(prog_frame, mode="determinate",
                                         length=200, maximum=100)
        self._progress.pack(fill="x")

        # ── Flash button ──
        self._flash_btn = tk.Button(
            root, text=self._t("btn_flash"),
            command=self._on_flash,
            bg=ACCENT, fg="#000000",
            activebackground="#00a8cc", activeforeground="#000000",
            font=("Segoe UI", 14, "bold"),
            relief="flat", cursor="hand2",
            padx=24, pady=10,
        )
        self._flash_btn.pack(pady=12)

        # ── Log console ──
        log_lbl = ttk.Label(root, text=self._t("lbl_log"), style="Sub.TLabel")
        log_lbl.pack(anchor="w")
        self._tr["lbl_log"] = log_lbl
        log_frame = ttk.Frame(root)
        log_frame.pack(fill="both", expand=True)
        scrollbar = ttk.Scrollbar(log_frame, orient="vertical")
        scrollbar.pack(side="right", fill="y")
        self._log = tk.Text(
            log_frame,
            bg=BG2, fg=FG, insertbackground=FG,
            font=FONT_MONO, relief="flat", bd=0,
            yscrollcommand=scrollbar.set,
            state="disabled", height=8,
        )
        self._log.pack(fill="both", expand=True)
        scrollbar.config(command=self._log.yview)

        # Configure text tags
        self._log.tag_config("ok",   foreground=SUCCESS)
        self._log.tag_config("err",  foreground=ERROR)
        self._log.tag_config("warn", foreground=WARN)
        self._log.tag_config("acc",  foreground=ACCENT)
        self._log.tag_config("dim",  foreground=FG2)

    # ── Chip card ──────────────────────────────────────────────────────────────

    def _make_chip_card(self, parent, idx: int, chip: dict) -> tk.Frame:
        card = tk.Frame(parent, bg=BG2, cursor="hand2",
                        bd=0, highlightthickness=2,
                        highlightbackground=BG3,
                        highlightcolor=chip["color"])
        card.pack_propagate(True)

        inner = tk.Frame(card, bg=BG2, padx=14, pady=10)
        inner.pack(fill="both", expand=True)

        tk.Label(inner, text=chip["icon"] + " " + chip["label"],
                 bg=BG2, fg=FG,
                 font=("Segoe UI", 12, "bold")).pack(anchor="w")
        tk.Label(inner, text=chip["sub"],
                 bg=BG2, fg=FG2,
                 font=("Segoe UI", 8)).pack(anchor="w")

        # Click anywhere on card to select
        for w in (card, inner) + tuple(inner.winfo_children()):
            w.bind("<Button-1>", lambda e, i=idx: self._select_chip(i))

        return card

    def _select_chip(self, idx: int):
        self._chip_idx = idx
        for i, card in enumerate(self._chip_cards):
            chip = CHIPS[i]
            card.configure(
                highlightbackground=chip["color"] if i == idx else BG3,
                highlightthickness=2 if i == idx else 1,
            )
        self._update_method_list()

    def _update_method_list(self):
        chip = CHIPS[self._chip_idx]
        methods = chip["methods"]
        self._method_cb["values"] = methods
        self._method_var.set(methods[0])

    # ── Firmware helpers ────────────────────────────────────────────────────────

    def _browse_firmware(self):
        chip = CHIPS[self._chip_idx]
        exts = chip["ext"]
        types = [("Firmware files", " ".join("*" + e for e in exts)),
                 ("All files", "*.*")]
        path = filedialog.askopenfilename(
            title=self._t("dlg_fw_title"),
            filetypes=types,
            initialdir=str(Path(__file__).parent / "firmware"),
        )
        if path:
            self._fw_var.set(path)
            self._log_write(self._t("log_firmware", p=path), "acc")

    def _auto_find_firmware(self):
        fw_dir = Path(__file__).parent / "firmware"
        if not fw_dir.exists():
            fw_dir.mkdir(exist_ok=True)
            return
        chip = CHIPS[self._chip_idx]
        for ext in chip["ext"]:
            found = list(fw_dir.glob("*" + ext))
            if found:
                self._fw_var.set(str(found[0]))
                self._log_write(self._t("log_auto_found", n=found[0].name), "dim")
                break

    # ── Port detection ──────────────────────────────────────────────────────────

    def _start_detect(self):
        if self._detecting:
            return
        self._detecting = True
        self._status_lbl.config(text=self._t("scanning"))
        threading.Thread(target=self._detect_worker, daemon=True).start()

    def _detect_worker(self):
        try:
            from core.serial_detect import scan_serial_ports, detect_rp2040_drive

            ports_info = scan_serial_ports()
            rp2040_drive = detect_rp2040_drive()

            options: list[str] = []
            for port, chip_name, chip_id in ports_info:
                options.append(f"{port}  ({chip_name})")
            if rp2040_drive:
                options.append(f"UF2:{rp2040_drive}  (RP2040 bootloader)")

            # Also list all ports even if not probed (no BOOT0)
            from core.serial_detect import list_all_ports
            for p in list_all_ports():
                already = any(p in o for o in options)
                if not already:
                    options.append(p)

            self._log_queue.put(("detect_done", options))
        except Exception as exc:
            self._log_queue.put(("detect_done", []))
            self._log_queue.put(("log", self._t("log_scan_err", e=exc), "warn"))
        finally:
            self._detecting = False

    # ── Flash dispatch ──────────────────────────────────────────────────────────

    def _on_flash(self):
        if self._flash_thread and self._flash_thread.is_alive():
            self._log_write(self._t("flash_busy"), "warn")
            return

        fw = self._fw_var.get().strip()
        if not fw:
            self._log_write(self._t("no_fw"), "err")
            return
        if not Path(fw).exists():
            self._log_write(self._t("file_not_found", p=fw), "err")
            return

        method = self._method_var.get()
        port_raw = self._port_var.get()
        _ad_en = TRANSLATIONS["autodetect"]["en"]
        _ad_ua = TRANSLATIONS["autodetect"]["ua"]
        port = port_raw.split()[0] if port_raw and port_raw not in (_ad_en, _ad_ua, "") else ""

        self._flash_btn.config(state="disabled", text=self._t("btn_flashing"))
        self._progress["value"] = 0
        self._log_write(self._t("log_start_flash", c=CHIPS[self._chip_idx]['label'], m=method), "acc")

        def worker():
            try:
                if method == "UF2 (USB drive)":
                    self._flash_rp2040(fw, port)
                elif method == "UART Bootloader":
                    self._flash_uart(fw, port)
                elif method == "SWD (pyocd)":
                    self._flash_pyocd(fw, port)
                elif method == "OpenOCD":
                    self._flash_openocd(fw, port)
                elif method.startswith("esptool"):
                    self._flash_esp(fw, port, method)
                elif method in (
                    "Arduino UNO", "Arduino Nano (new bootloader)",
                    "Arduino Nano (old bootloader)", "Arduino Mega 2560",
                    "Arduino Leonardo / Micro", "ATtiny85 (USBasp)",
                    "avrdude (custom…)",
                ):
                    self._flash_avr(fw, port, method)
                else:
                    self._log_queue.put(("log", self._t("log_unknown_method", m=method), "err"))
            except Exception as exc:
                self._log_queue.put(("log", self._t("log_flash_err", e=exc), "err"))
            finally:
                self._log_queue.put(("flash_done", None))

        self._flash_thread = threading.Thread(target=worker, daemon=True)
        self._flash_thread.start()

    # ── Flash methods ───────────────────────────────────────────────────────────

    def _flash_uart(self, fw_path: str, port: str):
        """STM32 UART bootloader (AN3155) — works with $1 USB-UART adapter."""
        if not port:
            self._log_queue.put(("log", self._t("log_no_port"), "err"))
            return

        from core.stm32_uart import STM32UART, STM32UARTError

        def progress_cb(done: int, total: int):
            pct = min(99, int(done / max(total, 1) * 100))
            self._log_queue.put(("progress", pct))

        self._log_queue.put(("log", self._t("log_connecting", p=port), None))
        try:
            with STM32UART(port) as f:
                self._log_queue.put(("log", self._t("log_sync_boot"), None))
                result = f.flash_firmware(fw_path, progress_cb)
                chip_id = result.get("chip_id", 0)
                elapsed = result.get("elapsed_ms", 0)
                written = result.get("bytes_written", 0)
                self._log_queue.put(("log",
                    self._t("log_stm32_done", cid=chip_id, b=written, e=elapsed),
                    "ok"))
                self._log_queue.put(("progress", 100))
        except STM32UARTError as exc:
            self._log_queue.put(("log", self._t("log_boot_err", e=exc), "err"))
        except Exception as exc:
            self._log_queue.put(("log", self._t("log_uart_err", e=exc), "err"))

    def _flash_pyocd(self, fw_path: str, port: str):
        """SWD flash via pyocd (ST-Link / CMSIS-DAP / J-Link)."""
        try:
            from pyocd.core.helpers import ConnectHelper
        except ImportError:
            self._log_queue.put(("log", self._t("log_pyocd_missing"), "err"))
            return

        chip = CHIPS[self._chip_idx]
        target_map = {
            "stm32":    "stm32h743vitx",
            "nrf52840": "nrf52840",
            "rp2040":   "rp2040",
        }
        target = target_map.get(chip["id"], "cortex_m")
        self._log_queue.put(("log", self._t("log_pyocd_target", t=target, p=port or "auto"), None))

        try:
            kwargs = {"target_override": target, "frequency": 4_000_000}
            if port:
                kwargs["unique_id"] = port

            with ConnectHelper.session_with_chosen_probe(**kwargs) as session:
                board = session.board
                target_obj = board.target
                self._log_queue.put(("log", self._t("log_erasing"), None))
                target_obj.mass_erase()
                self._log_queue.put(("progress", 30))

                from pyocd.flash.file_programmer import FileProgrammer
                self._log_queue.put(("log", self._t("log_programming"), None))

                def prog_cb(sent, total):
                    pct = 30 + int(sent / max(total, 1) * 65)
                    self._log_queue.put(("progress", pct))

                programmer = FileProgrammer(session, progress=prog_cb)
                programmer.program(fw_path)
                self._log_queue.put(("progress", 95))

                target_obj.reset()
                self._log_queue.put(("log", self._t("log_done_reset"), "ok"))
                self._log_queue.put(("progress", 100))

        except Exception as exc:
            self._log_queue.put(("log", self._t("log_pyocd_err", e=exc), "err"))

    def _flash_openocd(self, fw_path: str, port: str):
        """External OpenOCD subprocess fallback."""
        fw = Path(fw_path)
        ext = fw.suffix.lower()

        chip = CHIPS[self._chip_idx]
        iface_map = {
            "stm32":    "interface/stlink.cfg",
            "nrf52840": "interface/jlink.cfg",
            "rp2040":   "interface/cmsis-dap.cfg",
        }
        target_cfg_map = {
            "stm32":    "target/stm32h7x.cfg",
            "nrf52840": "target/nrf52.cfg",
            "rp2040":   "target/rp2040.cfg",
        }
        iface   = iface_map.get(chip["id"], "interface/stlink.cfg")
        tgt_cfg = target_cfg_map.get(chip["id"], "target/cortex_m.cfg")

        if ext == ".hex":
            flash_cmd = f'program "{fw_path}" verify reset'
        else:
            flash_cmd = f'program "{fw_path}" 0x08000000 verify reset'

        cmd = [
            "openocd",
            "-f", iface,
            "-f", tgt_cfg,
            "-c", flash_cmd,
            "-c", "exit",
        ]
        self._log_queue.put(("log", "OpenOCD: " + " ".join(cmd), "dim"))
        try:
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
            )
            for line in proc.stdout:
                line = line.rstrip()
                tag = "ok" if "** Programming Finished **" in line or "verified" in line.lower() else None
                self._log_queue.put(("log", line, tag))
                if "verified" in line.lower():
                    self._log_queue.put(("progress", 90))
            proc.wait()
            if proc.returncode == 0:
                self._log_queue.put(("log", self._t("log_openocd_done"), "ok"))
                self._log_queue.put(("progress", 100))
            else:
                self._log_queue.put(("log", self._t("log_openocd_exit", c=proc.returncode), "err"))
        except FileNotFoundError:
            self._log_queue.put(("log", self._t("log_openocd_missing"), "err"))

    def _flash_rp2040(self, fw_path: str, port: str):
        """RP2040 UF2 copy — hold BOOTSEL, plug USB, then flash."""
        from core.rp2040_uf2 import find_rp2040_drive, copy_uf2

        # Port field might contain "UF2:/path" when auto-detected
        drive: Optional[str] = None
        if port.startswith("UF2:"):
            drive = port[4:].split()[0]

        if not drive:
            self._log_queue.put(("log", self._t("log_rp2040_looking"), None))
            drive = find_rp2040_drive()

        if not drive:
            self._log_queue.put(("log", self._t("log_rp2040_not_found"), "err"))
            return

        self._log_queue.put(("log", self._t("log_found_drive", d=drive), "acc"))

        def prog_cb(pct: float):
            self._log_queue.put(("progress", int(pct)))

        try:
            copy_uf2(fw_path, drive, progress_cb=prog_cb)
            self._log_queue.put(("log", self._t("log_uf2_done"), "ok"))
            self._log_queue.put(("progress", 100))
        except Exception as exc:
            self._log_queue.put(("log", self._t("log_uf2_err", e=exc), "err"))

    def _flash_esp(self, fw_path: str, port: str, method: str):
        """ESP8266 / ESP32 family — esptool via subprocess."""
        from core.esp_flash import flash_esp, flash_esp_idf_parts, ESPFlashError

        if not port:
            self._log_queue.put(("log", self._t("log_no_port_com"), "err"))
            return

        def _progress(pct: float):
            self._log_queue.put(("progress", int(pct)))

        def _log(line: str):
            self._log_queue.put(("log", line, None))

        if method == "esptool (ESP-IDF 3-part)":
            fw_dir = Path(fw_path).parent
            boot  = fw_dir / "bootloader.bin"
            part  = fw_dir / "partition_table.bin"
            app   = fw_dir / "app.bin"
            if not (boot.exists() and part.exists() and app.exists()):
                self._log_queue.put(("log", self._t("log_esp_3part_fallback"), "warn"))
                method = "esptool (auto-detect)"
            else:
                self._log_queue.put(("log",
                    self._t("log_esp_3part_info", b=boot.name, p=part.name, a=app.name), None))
                try:
                    result = flash_esp_idf_parts(
                        port=port,
                        bootloader=str(boot),
                        partition_table=str(part),
                        app=str(app),
                        chip="auto",
                        baud=460800,
                        progress_cb=_progress,
                        log_cb=_log,
                    )
                    if result["success"]:
                        self._log_queue.put(("log",
                            self._t("log_esp_done", c=result['chip'],
                                    b=result['bytes_written'], s=result['elapsed_s']),
                            "ok"))
                        self._log_queue.put(("progress", 100))
                    else:
                        self._log_queue.put(("log", self._t("log_esp_fail2"), "err"))
                except ESPFlashError as exc:
                    self._log_queue.put(("log", str(exc), "err"))
                except Exception as exc:
                    self._log_queue.put(("log", self._t("log_esp_err", e=exc), "err"))
                return

        # Single merged binary (auto-detect chip)
        self._log_queue.put(("log", self._t("log_esp_esptool", p=port), None))
        try:
            result = flash_esp(
                port=port,
                firmware_path=fw_path,
                chip="auto",
                baud=460800,
                progress_cb=_progress,
                log_cb=_log,
            )
            if result["success"]:
                self._log_queue.put(("log",
                    self._t("log_esp_done", c=result['chip'],
                            b=result['bytes_written'], s=result['elapsed_s']),
                    "ok"))
                self._log_queue.put(("progress", 100))
            else:
                self._log_queue.put(("log", self._t("log_esp_fail"), "err"))
        except ESPFlashError as exc:
            self._log_queue.put(("log", str(exc), "err"))
        except Exception as exc:
            self._log_queue.put(("log", self._t("log_esp_err", e=exc), "err"))

    def _flash_avr(self, fw_path: str, port: str, method: str):
        """AVR / Arduino — avrdude via subprocess."""
        from core.avr_flash import (
            flash_avr, flash_avr_from_preset,
            find_avrdude, AVRFlashError, BOARD_PRESETS,
        )

        if not port:
            self._log_queue.put(("log", self._t("log_no_port_com"), "err"))
            return

        avrdude = find_avrdude()
        if not avrdude:
            self._log_queue.put(("log", self._t("log_avr_no_avrdude"), "err"))
            return

        def _progress(pct: float):
            self._log_queue.put(("progress", int(pct)))

        def _log(line: str):
            self._log_queue.put(("log", line, None))

        try:
            if method == "avrdude (custom…)":
                # Fallback: Arduino UNO defaults
                self._log_queue.put(("log", self._t("log_avr_custom"), "warn"))
                result = flash_avr(
                    port=port,
                    firmware_path=fw_path,
                    part="m328p",
                    programmer="arduino",
                    baud=115200,
                    avrdude_path=avrdude,
                    progress_cb=_progress,
                    log_cb=_log,
                )
            else:
                # method == board preset name
                self._log_queue.put(("log", self._t("log_avr_preset", m=method, p=port), None))
                result = flash_avr_from_preset(
                    preset_name=method,
                    port=port,
                    firmware_path=fw_path,
                    progress_cb=_progress,
                    log_cb=_log,
                )

            if result["success"]:
                self._log_queue.put(("log",
                    self._t("log_avr_done", c=result['part'], pr=result['programmer'],
                            b=result['bytes_written'], v=result['verified']),
                    "ok"))
                self._log_queue.put(("progress", 100))
            else:
                self._log_queue.put(("log", self._t("log_avr_fail"), "err"))

        except AVRFlashError as exc:
            self._log_queue.put(("log", str(exc), "err"))
        except Exception as exc:
            self._log_queue.put(("log", self._t("log_avr_err", e=exc), "err"))

    # ── Log / queue poll ────────────────────────────────────────────────────────

    def _poll_log(self):
        try:
            while True:
                item = self._log_queue.get_nowait()
                kind = item[0]

                if kind == "log":
                    _, msg, tag = item
                    self._log_write(msg, tag)

                elif kind == "progress":
                    self._progress["value"] = item[1]

                elif kind == "detect_done":
                    options = item[1]
                    if options:
                        self._port_cb["values"] = options
                        self._port_var.set(options[0])
                        self._status_lbl.config(text=self._t("devices", n=len(options)))
                    else:
                        self._port_cb["values"] = []
                        self._port_var.set("")
                        self._status_lbl.config(text=self._t("no_devices"))

                elif kind == "flash_done":
                    self._flash_btn.config(state="normal", text=self._t("btn_flash"))

        except queue.Empty:
            pass

        self.after(100, self._poll_log)

    def _log_write(self, text: str, tag: Optional[str] = None):
        self._log.config(state="normal")
        ts = time.strftime("%H:%M:%S")
        self._log.insert("end", f"[{ts}] ", "dim")
        self._log.insert("end", text + "\n", tag or "")
        self._log.see("end")
        self._log.config(state="disabled")


# ── Helper widgets ──────────────────────────────────────────────────────────────

def sep(parent):
    tk.Frame(parent, bg=BG3, height=1).pack(fill="x", pady=8)


def btn_small(parent, text: str, command) -> tk.Button:
    return tk.Button(
        parent, text=text, command=command,
        bg=BG3, fg=FG, activebackground=BG2, activeforeground=FG,
        font=("Segoe UI", 9), relief="flat", cursor="hand2",
        padx=8, pady=3,
    )


# ── CLI batch mode ──────────────────────────────────────────────────────────────

def _cli_flash_one(chip: str, port: str, firmware: str, method: str = "") -> bool:
    """Flash one board in CLI mode. Returns True on success."""
    import csv, json, hashlib, datetime

    fw_path = Path(firmware)
    if not fw_path.exists():
        print(f"  [ERR] Firmware not found: {fw_path}")
        return False

    chip = chip.lower()
    print(f"  Chip: {chip}  Port: {port}  Firmware: {fw_path.name}")

    result = {"success": False}

    try:
        if chip == "stm32":
            from core.stm32_uart import flash_stm32_uart
            if not method or method in ("uart", "uart bootloader", ""):
                r = flash_stm32_uart(port, str(fw_path),
                                     log_cb=lambda m: print(f"    {m}"),
                                     progress_cb=lambda p: None)
                result = r
            else:
                print(f"  [WARN] method '{method}' for STM32 requires pyocd/openocd — skipping")
                return False

        elif chip in ("esp32", "esp8266", "esp"):
            from core.esp_flash import flash_esp
            r = flash_esp(port, fw_path,
                          log_cb=lambda m: print(f"    {m}"),
                          progress_cb=lambda p: None)
            result = r

        elif chip in ("avr", "arduino"):
            from core.avr_flash import flash_avr_from_preset
            preset = method if method else "Arduino UNO"
            r = flash_avr_from_preset(preset, port, fw_path,
                                      log_cb=lambda m: print(f"    {m}"),
                                      progress_cb=lambda p: None)
            result = r

        elif chip == "rp2040":
            from core.rp2040_uf2 import find_rp2040_drive, copy_uf2
            drive = port if port.startswith("/") or (len(port) == 2 and port[1] == ":") else find_rp2040_drive()
            if not drive:
                print("  [ERR] RP2040 bootloader drive not found")
                return False
            copy_uf2(str(fw_path), drive)
            result = {"success": True}

        elif chip in ("nrf52840", "nrf"):
            print("  [WARN] nRF52840 requires pyocd — run: pyocd flash --target nrf52840 " + firmware)
            return False

        else:
            print(f"  [ERR] Unknown chip: {chip}")
            return False

    except Exception as exc:
        print(f"  [ERR] {exc}")
        return False

    ok = result.get("success", False)
    print(f"  {'✓ OK' if ok else '✗ FAIL'}")
    return ok


def _cli_batch(csv_path: str):
    """Process a CSV batch file and flash each board in sequence."""
    import csv, datetime, json

    path = Path(csv_path)
    if not path.exists():
        print(f"CSV not found: {csv_path}")
        sys.exit(1)

    rows = []
    with open(path, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for r in reader:
            rows.append(r)

    total = len(rows)
    print(f"AQPU Flasher — batch mode — {total} unit(s)")
    print("=" * 56)

    ok_count = 0
    log_entries = []
    start_all = time.time()

    for i, row in enumerate(rows, 1):
        chip     = row.get("chip", "").strip()
        port     = row.get("port", "").strip()
        firmware = row.get("firmware", "").strip()
        method   = row.get("method", "").strip()

        print(f"\n► Unit {i:04d}/{total}  {port}  {chip}")
        t0 = time.time()
        success = _cli_flash_one(chip, port, firmware, method)
        elapsed = time.time() - t0

        ok_count += success
        log_entries.append({
            "unit": i,
            "chip": chip,
            "port": port,
            "firmware": firmware,
            "success": success,
            "elapsed_s": round(elapsed, 2),
            "timestamp": datetime.datetime.now().isoformat(),
        })

    elapsed_total = time.time() - start_all
    avg = elapsed_total / total if total else 0

    print("\n" + "=" * 56)
    print(f"Flashed: {ok_count}/{total}  Failed: {total - ok_count}  Avg: {avg:.1f}s/unit")

    # Write audit log
    log_file = path.stem + f"_log_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.ndjson"
    with open(log_file, "w", encoding="utf-8") as fh:
        for entry in log_entries:
            fh.write(json.dumps(entry) + "\n")
    print(f"Audit log: {log_file}")

    sys.exit(0 if ok_count == total else 1)


def _cli_single(args):
    """Flash a single board from command-line arguments."""
    chip     = args.chip
    port     = args.port
    firmware = args.firmware
    method   = getattr(args, "method", "") or ""

    print(f"AQPU Flasher — single flash")
    print(f"  Chip: {chip}  Port: {port}  Firmware: {firmware}")
    ok = _cli_flash_one(chip, port, firmware, method)
    sys.exit(0 if ok else 1)


# ── Entry point ─────────────────────────────────────────────────────────────────

def main():
    import argparse

    parser = argparse.ArgumentParser(
        prog="aqpu-flasher",
        description="AQPU Flasher — universal chip programmer",
    )
    parser.add_argument("--chip",     help="Chip family: stm32 | esp32 | avr | rp2040 | nrf52840")
    parser.add_argument("--port",     help="Serial port or UF2 drive path (e.g. COM3, /dev/ttyUSB0)")
    parser.add_argument("--firmware", help="Path to firmware file (.bin / .hex / .uf2)")
    parser.add_argument("--method",   help="Flash method or AVR preset (e.g. 'Arduino UNO')", default="")
    parser.add_argument("--batch",    help="CSV file for batch manufacturing mode")

    args = parser.parse_args()

    # Batch mode
    if args.batch:
        _cli_batch(args.batch)
        return

    # Single CLI flash
    if args.chip and args.port and args.firmware:
        _cli_single(args)
        return

    # GUI mode — default
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass

    app = FlasherApp()

    app.update_idletasks()
    w, h = app.winfo_width(), app.winfo_height()
    sw, sh = app.winfo_screenwidth(), app.winfo_screenheight()
    app.geometry(f"{w}x{h}+{(sw-w)//2}+{(sh-h)//2}")

    app.mainloop()


if __name__ == "__main__":
    main()
