from __future__ import annotations

import ctypes
import os
from pathlib import Path
import queue
import sys
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox

import customtkinter as ctk
from PIL import Image
try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
except Exception:
    DND_FILES = None
    TkinterDnD = None

from pdf_inch_converter.analysis import DimensionAnalysis
from pdf_inch_converter.extract import analyze_pdf
from pdf_inch_converter.pdf_ops import convert_pdf


APP_TITLE = "PDF Inch Converter"
APP_SUBTITLE = "Convert CAD furniture drawing dimensions to inch labels."
ANALYZE_FIRST_HINT = "Click Analyze PDF before generating."


def resource_path(relative_path: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / relative_path


def set_windows_app_id() -> None:
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("defeike.pdf-inch-converter")
    except Exception:
        return


def build_success_message(output_pdf: Path, log_path: Path, converted_count: int) -> str:
    return "Conversion complete"


def first_pdf_from_drop_data(drop_data: str) -> Path | None:
    try:
        items = tk.Tcl().splitlist(drop_data)
    except tk.TclError:
        items = drop_data.split()
    for item in items:
        path = Path(str(item).strip("{}"))
        if path.suffix.lower() == ".pdf":
            return path
    return None


class InchConverterApp(ctk.CTk):
    def __init__(self) -> None:
        set_windows_app_id()
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("960x720")
        self.minsize(820, 660)
        self.configure(fg_color="#f5f5f7")
        self.input_path = tk.StringVar()
        self.source_unit_choice = tk.StringVar(value="Millimeters")
        self.status = tk.StringVar(value="Ready")
        self.detail = tk.StringVar(value="Choose a CAD PDF drawing to begin.")
        self.output_path = tk.StringVar(value="No output yet.")
        self.output_pdf: Path | None = None
        self.log_path: Path | None = None
        self.analysis: DimensionAnalysis | None = None
        self.page_sizes: list[tuple[float, float]] | None = None
        self.analyzed_path: Path | None = None
        self.toast: ctk.CTkFrame | None = None
        self.worker_queue: queue.Queue[tuple[str, object]] = queue.Queue()
        self.worker_running = False
        self._set_window_icon()
        self._build_ui()
        self.after(120, self._poll_worker_queue)

    def _set_window_icon(self) -> None:
        icon = resource_path("assets/pdf-inch-converter-icon.ico")
        if icon.exists():
            try:
                self.iconbitmap(str(icon))
            except Exception:
                pass

    def _build_ui(self) -> None:
        ctk.set_appearance_mode("light")
        ctk.set_default_color_theme("blue")

        shell = ctk.CTkFrame(self, fg_color="#f5f5f7", corner_radius=0)
        shell.pack(fill="both", expand=True, padx=34, pady=30)
        shell.grid_columnconfigure(0, weight=1)
        shell.grid_rowconfigure(2, weight=1)

        self._build_header(shell)
        self._build_file_panel(shell)
        self._build_log_panel(shell)

    def _build_header(self, parent: ctk.CTkFrame) -> None:
        header = ctk.CTkFrame(parent, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 28))
        header.grid_columnconfigure(1, weight=1)
        header.grid_columnconfigure(2, weight=0)

        icon_path = resource_path("assets/pdf-inch-converter-icon.png")
        if icon_path.exists():
            icon_image = ctk.CTkImage(Image.open(icon_path), size=(74, 74))
            ctk.CTkLabel(header, image=icon_image, text="").grid(row=0, column=0, rowspan=2, sticky="w", padx=(0, 18))

        ctk.CTkLabel(
            header,
            text=APP_TITLE,
            font=ctk.CTkFont(family="Segoe UI", size=34, weight="bold"),
            text_color="#1d1d1f",
        ).grid(row=0, column=1, sticky="sw")
        ctk.CTkLabel(
            header,
            text=APP_SUBTITLE,
            font=ctk.CTkFont(family="Segoe UI", size=15),
            text_color="#6e6e73",
        ).grid(row=1, column=1, sticky="nw", pady=(3, 0))

        unit_group = ctk.CTkFrame(header, fg_color="transparent")
        unit_group.grid(row=0, column=2, rowspan=2, sticky="ne", pady=(2, 0))
        unit_group.grid_columnconfigure(1, weight=0)

        ctk.CTkLabel(
            unit_group,
            text="Source unit",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            text_color="#1d1d1f",
        ).grid(row=0, column=0, sticky="e", padx=(0, 10))

        self.unit_switch = ctk.CTkSegmentedButton(
            unit_group,
            values=["Millimeters", "Centimeters"],
            variable=self.source_unit_choice,
            height=36,
            corner_radius=999,
            fg_color="#f0f0f3",
            selected_color="#1d1d1f",
            selected_hover_color="#3a3a3c",
            unselected_color="#f0f0f3",
            unselected_hover_color="#e2e2e7",
            text_color="#ffffff",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.source_unit_changed,
        )
        self.unit_switch.grid(row=0, column=1, sticky="e")
        self._refresh_unit_switch_text_colors()

    def _build_file_panel(self, parent: ctk.CTkFrame) -> None:
        panel = ctk.CTkFrame(parent, fg_color="#ffffff", corner_radius=18, border_width=1, border_color="#e6e6eb")
        panel.grid(row=1, column=0, sticky="ew", pady=(0, 18))
        panel.grid_columnconfigure(0, weight=1)
        self.file_panel = panel

        ctk.CTkLabel(
            panel,
            text="Drawing file",
            font=ctk.CTkFont(family="Segoe UI", size=16, weight="bold"),
            text_color="#1d1d1f",
        ).grid(row=0, column=0, sticky="w", padx=24, pady=(22, 8))

        path_row = ctk.CTkFrame(panel, fg_color="transparent")
        path_row.grid(row=1, column=0, sticky="ew", padx=24)
        path_row.grid_columnconfigure(0, weight=1)

        self.path_entry = ctk.CTkEntry(
            path_row,
            textvariable=self.input_path,
            height=44,
            corner_radius=12,
            border_width=1,
            border_color="#d2d2d7",
            fg_color="#fbfbfd",
            text_color="#1d1d1f",
            placeholder_text="Select a PDF drawing...",
            font=ctk.CTkFont(family="Segoe UI", size=13),
        )
        self.path_entry.grid(row=0, column=0, sticky="ew", padx=(0, 12))

        ctk.CTkButton(
            path_row,
            text="Choose",
            width=108,
            height=44,
            corner_radius=999,
            fg_color="#1d1d1f",
            hover_color="#3a3a3c",
            command=self.choose_pdf,
        ).grid(row=0, column=1)

        action_row = ctk.CTkFrame(panel, fg_color="transparent")
        action_row.grid(row=2, column=0, sticky="ew", padx=24, pady=(18, 20))
        action_row.grid_columnconfigure(1, weight=1)

        self.analyze_button = ctk.CTkButton(
            action_row,
            text="Analyze PDF",
            height=48,
            width=138,
            corner_radius=999,
            fg_color="#1d1d1f",
            hover_color="#3a3a3c",
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            command=self.analyze_selected_pdf,
        )
        self.analyze_button.grid(row=0, column=0, sticky="w")

        self.generate_button = ctk.CTkButton(
            action_row,
            text="Generate inch PDF",
            height=48,
            width=178,
            corner_radius=999,
            fg_color="#0071e3",
            hover_color="#0077ed",
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            state="disabled",
            command=self.generate,
        )
        self.generate_button.grid(row=0, column=0, sticky="w", padx=(154, 0))

        ctk.CTkLabel(
            action_row,
            textvariable=self.status,
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            text_color="#1d1d1f",
        ).grid(row=0, column=1, sticky="e")
        ctk.CTkLabel(
            action_row,
            textvariable=self.detail,
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color="#6e6e73",
        ).grid(row=1, column=1, sticky="e", pady=(3, 0))

        output_panel = ctk.CTkFrame(panel, fg_color="#f5f5f7", corner_radius=14)
        output_panel.grid(row=3, column=0, sticky="ew", padx=24, pady=(0, 20))
        output_panel.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            output_panel,
            text="Output path",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color="#6e6e73",
        ).grid(row=0, column=0, sticky="w", padx=16, pady=(12, 2))
        ctk.CTkLabel(
            output_panel,
            textvariable=self.output_path,
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color="#1d1d1f",
            wraplength=560,
            justify="left",
        ).grid(row=1, column=0, sticky="w", padx=16, pady=(0, 12))

        output_buttons = ctk.CTkFrame(output_panel, fg_color="transparent")
        output_buttons.grid(row=0, column=1, rowspan=2, sticky="e", padx=14, pady=12)

        self.open_pdf_button = ctk.CTkButton(
            output_buttons,
            text="Open PDF",
            width=104,
            height=36,
            corner_radius=999,
            fg_color="#ffffff",
            hover_color="#e8e8ed",
            border_width=1,
            border_color="#d2d2d7",
            text_color="#1d1d1f",
            state="disabled",
            command=self.open_output_pdf,
        )
        self.open_pdf_button.grid(row=0, column=0, padx=(0, 8))

        self.open_folder_button = ctk.CTkButton(
            output_buttons,
            text="Open folder",
            width=118,
            height=36,
            corner_radius=999,
            fg_color="#ffffff",
            hover_color="#e8e8ed",
            border_width=1,
            border_color="#d2d2d7",
            text_color="#1d1d1f",
            state="disabled",
            command=self.open_output_folder,
        )
        self.open_folder_button.grid(row=0, column=1)
        self._enable_drag_drop(panel, self.path_entry)

    def _build_log_panel(self, parent: ctk.CTkFrame) -> None:
        panel = ctk.CTkFrame(parent, fg_color="#ffffff", corner_radius=18, border_width=1, border_color="#e6e6eb")
        panel.grid(row=2, column=0, sticky="nsew")
        panel.grid_columnconfigure(0, weight=1)
        panel.grid_rowconfigure(1, weight=1, minsize=170)

        ctk.CTkLabel(
            panel,
            text="Run log",
            font=ctk.CTkFont(family="Segoe UI", size=16, weight="bold"),
            text_color="#1d1d1f",
        ).grid(row=0, column=0, sticky="w", padx=24, pady=(18, 8))

        self.log_box = ctk.CTkTextbox(
            panel,
            corner_radius=12,
            fg_color="#fbfbfd",
            border_width=1,
            border_color="#e6e6eb",
            text_color="#1d1d1f",
            font=ctk.CTkFont(family="Consolas", size=12),
            wrap="word",
        )
        self.log_box.grid(row=1, column=0, sticky="nsew", padx=24, pady=(0, 18))
        self._set_log("No conversion yet.\n\nDrag a PDF here or choose a file. Your generated PDF and CSV log will appear here.")

    def choose_pdf(self) -> None:
        path = filedialog.askopenfilename(
            title="Choose PDF drawing",
            filetypes=[("PDF files", "*.pdf"), ("All files", "*.*")],
        )
        if path:
            self.select_pdf(Path(path))

    def select_pdf(self, path: Path) -> None:
        self.input_path.set(str(path))
        self.status.set("File selected")
        self.detail.set(f"{path.name} - source unit: {self._source_unit_label()}")
        self.output_path.set("No output yet.")
        self.analysis = None
        self.page_sizes = None
        self.analyzed_path = None
        self.output_pdf = None
        self.log_path = None
        self.generate_button.configure(state="disabled")
        self.open_pdf_button.configure(state="disabled")
        self.open_folder_button.configure(state="disabled")
        self._set_log(
            "Selected:\n"
            f"{path}\n\n"
            f"Source unit: {self._source_unit_label()}\n"
            f"{ANALYZE_FIRST_HINT}"
        )

    def source_unit_changed(self, _: str | None = None) -> None:
        self._refresh_unit_switch_text_colors()
        raw_path = self.input_path.get().strip()
        if raw_path:
            self.detail.set(f"{Path(raw_path).name} - source unit: {self._source_unit_label()}")
        if self.analysis is not None:
            self._append_log(f"\nSource unit changed to {self._source_unit_label()}. Generate PDF will use this unit.")

    def analyze_selected_pdf(self) -> None:
        raw_path = self.input_path.get().strip()
        if not raw_path:
            messagebox.showwarning("Missing PDF", "Please choose a PDF drawing first.")
            return
        if self.worker_running:
            return

        pdf_path = Path(raw_path)
        file_size_mb = pdf_path.stat().st_size / (1024 * 1024) if pdf_path.exists() else 0
        self.worker_running = True
        self.analyze_button.configure(state="disabled", text="Analyzing...")
        self.generate_button.configure(state="disabled")
        self.status.set("Analyzing")
        self.detail.set("Parsing in background. You can leave this window open.")
        self._set_log(
            "Analysis started.\n\n"
            f"File: {pdf_path}\n"
            f"Size: {file_size_mb:.1f} MB\n"
            "Progress will appear here page by page.\n"
        )

        thread = threading.Thread(target=self._analyze_worker, args=(pdf_path,), daemon=True)
        thread.start()

    def generate(self) -> None:
        raw_path = self.input_path.get().strip()
        if not raw_path:
            messagebox.showwarning("Missing PDF", "Please choose a PDF drawing first.")
            return
        if self.analysis is None or self.page_sizes is None or self.analyzed_path != Path(raw_path):
            messagebox.showwarning("Analyze first", ANALYZE_FIRST_HINT)
            return
        if self.worker_running:
            return

        self.worker_running = True
        self.generate_button.configure(state="disabled", text="Generating...")
        self.analyze_button.configure(state="disabled")
        self.status.set("Converting")
        self.detail.set("Generating in background. Large PDFs may take a few minutes.")
        self._set_log(
            "Generation started.\n\n"
            f"File: {raw_path}\n"
            f"Source unit: {self._source_unit_label()}\n"
            "Please keep this window open.\n"
        )
        thread = threading.Thread(
            target=self._generate_worker,
            args=(Path(raw_path), self.analysis, self.page_sizes, self._source_unit(), self._source_unit_label()),
            daemon=True,
        )
        thread.start()

    def _analyze_worker(self, pdf_path: Path) -> None:
        start = time.time()
        try:
            analysis, page_sizes = analyze_pdf(
                pdf_path,
                progress_callback=lambda page, total: self.worker_queue.put(("analyze_progress", (page, total))),
            )
        except Exception as exc:
            self.worker_queue.put(("analyze_error", (pdf_path, str(exc))))
            return
        self.worker_queue.put(("analyze_success", (pdf_path, analysis, page_sizes, time.time() - start)))

    def _generate_worker(
        self,
        pdf_path: Path,
        analysis: DimensionAnalysis,
        page_sizes: list[tuple[float, float]],
        source_unit: str,
        source_unit_label: str,
    ) -> None:
        start = time.time()
        try:
            result = convert_pdf(
                pdf_path,
                analysis=analysis,
                page_sizes=page_sizes,
                source_unit=source_unit,
            )
        except Exception as exc:
            self.worker_queue.put(("generate_error", (pdf_path, str(exc))))
            return
        self.worker_queue.put(("generate_success", (result, source_unit_label, time.time() - start)))

    def _poll_worker_queue(self) -> None:
        try:
            while True:
                kind, payload = self.worker_queue.get_nowait()
                if kind == "analyze_progress":
                    page, total = payload
                    self.status.set(f"Analyzing {page}/{total}")
                    self.detail.set("Reading PDF text layer.")
                    if page == 1 or page == total or page % 5 == 0:
                        self._append_log(f"\nPage {page}/{total} parsed.")
                elif kind == "analyze_success":
                    pdf_path, analysis, page_sizes, elapsed = payload
                    self._finish_analysis_success(pdf_path, analysis, page_sizes, elapsed)
                elif kind == "analyze_error":
                    pdf_path, message = payload
                    self._finish_analysis_error(pdf_path, message)
                elif kind == "generate_success":
                    result, source_unit_label, elapsed = payload
                    self._finish_generation_success(result, source_unit_label, elapsed)
                elif kind == "generate_error":
                    pdf_path, message = payload
                    self._finish_generation_error(pdf_path, message)
        except queue.Empty:
            pass
        self.after(120, self._poll_worker_queue)

    def _finish_analysis_success(
        self,
        pdf_path: Path,
        analysis: DimensionAnalysis,
        page_sizes: list[tuple[float, float]],
        elapsed: float,
    ) -> None:
        self.worker_running = False
        self.analysis = analysis
        self.page_sizes = page_sizes
        self.analyzed_path = pdf_path
        self.status.set(f"{analysis.converted_count} labels ready")
        self.detail.set(f"{analysis.excluded_count} candidates excluded. Parsed in {elapsed:.1f}s.")
        self.analyze_button.configure(state="normal", text="Analyze PDF")
        if self.input_path.get().strip() == str(pdf_path):
            self.generate_button.configure(state="normal")
        self._set_log(
            "Analysis complete.\n\n"
            f"Time: {elapsed:.1f}s\n"
            f"{analysis.summary()}\n\n"
            "Generate uses this analyzed conversion region. Re-run Analyze PDF after choosing another file."
        )

    def _finish_analysis_error(self, pdf_path: Path, message: str) -> None:
        self.worker_running = False
        self.analysis = None
        self.page_sizes = None
        self.analyzed_path = None
        self.status.set("Analysis failed")
        self.detail.set("No conversion regions were saved.")
        self.analyze_button.configure(state="normal", text="Analyze PDF")
        self.generate_button.configure(state="disabled")
        self._append_log(f"\n\nAnalysis failed:\n{message}\n")
        messagebox.showerror("Analysis failed", message)

    def _finish_generation_success(self, result: object, source_unit_label: str, elapsed: float) -> None:
        self.worker_running = False
        self.output_pdf = result.output_pdf
        self.log_path = result.log_path
        self.status.set(f"{result.converted_count} labels converted")
        self.detail.set(f"Output is ready. Generated in {elapsed:.1f}s.")
        self.output_path.set(str(result.output_pdf))
        self.open_pdf_button.configure(state="normal")
        self.open_folder_button.configure(state="normal")
        self.generate_button.configure(state="normal", text="Generate inch PDF")
        self.analyze_button.configure(state="normal")
        success_message = build_success_message(result.output_pdf, result.log_path, result.converted_count)
        self._set_log(
            "Output PDF:\n"
            f"{result.output_pdf}\n\n"
            "Conversion log:\n"
            f"{result.log_path}\n\n"
            f"Source unit: {source_unit_label}\n"
            f"Converted labels: {result.converted_count}\n"
            f"Time: {elapsed:.1f}s\n"
        )
        self._show_toast(success_message)

    def _finish_generation_error(self, pdf_path: Path, message: str) -> None:
        self.worker_running = False
        self.status.set("Conversion failed")
        self.detail.set("No output was created.")
        self.generate_button.configure(state="normal", text="Generate inch PDF")
        self.analyze_button.configure(state="normal")
        self._append_log(f"\n\nGeneration failed:\n{message}\n")
        messagebox.showerror("Conversion failed", message)

    def open_output_pdf(self) -> None:
        if not self.output_pdf or not self.output_pdf.exists():
            messagebox.showwarning("Output not found", "Please generate a PDF first.")
            return
        os.startfile(self.output_pdf)

    def open_output_folder(self) -> None:
        if not self.output_pdf or not self.output_pdf.exists():
            messagebox.showwarning("Output not found", "Please generate a PDF first.")
            return
        os.startfile(self.output_pdf.parent)

    def _set_log(self, text: str) -> None:
        self.log_box.configure(state="normal")
        self.log_box.delete("1.0", tk.END)
        self.log_box.insert(tk.END, text)
        self.log_box.tag_remove("sel", "1.0", tk.END)
        self.log_box.see(tk.END)
        self.log_box.configure(state="disabled")

    def _append_log(self, text: str) -> None:
        self.log_box.configure(state="normal")
        self.log_box.insert(tk.END, text)
        self.log_box.tag_remove("sel", "1.0", tk.END)
        self.log_box.see(tk.END)
        self.log_box.configure(state="disabled")

    def _source_unit(self) -> str:
        return "cm" if self.source_unit_choice.get() == "Centimeters" else "mm"

    def _source_unit_label(self) -> str:
        return "centimeters" if self._source_unit() == "cm" else "millimeters"

    def _refresh_unit_switch_text_colors(self) -> None:
        current = self.source_unit_choice.get()
        for value, button in getattr(self.unit_switch, "_buttons_dict", {}).items():
            button.configure(text_color="#ffffff" if value == current else "#3a3a3c")

    def _enable_drag_drop(self, *widgets: tk.Widget) -> None:
        if DND_FILES is None or TkinterDnD is None:
            return
        try:
            TkinterDnD._require(self)
            for widget in widgets:
                widget.drop_target_register(DND_FILES)
                widget.dnd_bind("<<Drop>>", self._handle_drop)
            if hasattr(self, "log_box"):
                self._append_log("\nDrag-and-drop is enabled.")
        except Exception:
            if hasattr(self, "log_box"):
                self._append_log("\nDrag-and-drop is unavailable on this system. Use Choose instead.")

    def _handle_drop(self, event: object) -> str:
        path = first_pdf_from_drop_data(getattr(event, "data", ""))
        if path is None:
            self._show_toast("Please drop a PDF file")
            return "break"
        self.select_pdf(path)
        return "break"

    def _show_toast(self, message: str) -> None:
        if self.toast is not None:
            self.toast.destroy()

        self.toast = ctk.CTkFrame(
            self,
            fg_color="#1d1d1f",
            corner_radius=999,
            border_width=0,
        )
        self.toast.place(relx=0.5, y=-60, anchor="n")

        label = ctk.CTkLabel(
            self.toast,
            text=message,
            text_color="#ffffff",
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
        )
        label.pack(padx=28, pady=12)
        self._animate_toast_in(0)

    def _animate_toast_in(self, step: int) -> None:
        if self.toast is None:
            return
        y = -60 + int((80 * min(step, 8)) / 8)
        self.toast.place_configure(y=y)
        if step < 8:
            self.after(18, lambda: self._animate_toast_in(step + 1))
        else:
            self.after(3000, lambda: self._animate_toast_out(0))

    def _animate_toast_out(self, step: int) -> None:
        if self.toast is None:
            return
        colors = ["#1d1d1f", "#3a3a3c", "#6e6e73", "#a1a1a6", "#d2d2d7", "#e8e8ed", "#f5f5f7"]
        color = colors[min(step, len(colors) - 1)]
        self.toast.configure(fg_color=color)
        for child in self.toast.winfo_children():
            if isinstance(child, ctk.CTkLabel):
                child.configure(text_color=color if step >= len(colors) - 2 else "#ffffff")
        if step < len(colors) - 1:
            self.after(80, lambda: self._animate_toast_out(step + 1))
        else:
            self.toast.destroy()
            self.toast = None


def main() -> None:
    app = InchConverterApp()
    app.mainloop()


if __name__ == "__main__":
    main()
