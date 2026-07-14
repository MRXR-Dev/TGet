"""
main_app.py
------------
The main app entry point. UI built with CustomTkinter, styled to
match the reference screenshot: dark theme, title with a play icon,
a glowing URL input box, a CHECK LINK button, and a result/error box.

Run:
    cd frontend
    python3 main_app.py
"""

import sys
import os
import threading
import customtkinter as ctk
from tkinter import filedialog

# Add the backend folder to the Python path so we can import its modules.
sys.path.append(os.path.join(os.path.dirname(__file__), "..", "backend"))

from downloader import check_video, download_video, VideoNotAccessibleError  # noqa: E402
from proxy_finder import find_working_proxy  # noqa: E402

# ---------- Colors and style, matching the reference screenshot ----------
BG_COLOR = "#0d1117"
CARD_COLOR = "#161b22"
ACCENT_CYAN = "#22d3ee"
ERROR_RED = "#ef4444"
TEXT_MUTED = "#8b949e"

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("dark-blue")


class YoutubeDownloaderApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("YouTube Downloader")
        self.geometry("820x640")
        self.configure(fg_color=BG_COLOR)

        self.video_info = None
        self.output_dir = os.path.expanduser("~/Downloads")

        self._build_header()
        self._build_url_input()
        self._build_result_area()

    # ---------------- Header section ----------------
    def _build_header(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(pady=(30, 10))

        title = ctk.CTkLabel(
            header,
            text="▶  YOUTUBE DOWNLOADER",
            font=ctk.CTkFont(size=26, weight="bold"),
            text_color="white",
        )
        title.pack()

        subtitle = ctk.CTkLabel(
            header,
            text="SIMPLE. POWERFUL. MODERN.",
            font=ctk.CTkFont(size=13),
            text_color=TEXT_MUTED,
        )
        subtitle.pack(pady=(5, 0))

    # ---------------- URL input section ----------------
    def _build_url_input(self):
        card = ctk.CTkFrame(self, fg_color=CARD_COLOR, corner_radius=14)
        card.pack(padx=40, pady=15, fill="x")

        self.url_entry = ctk.CTkEntry(
            card,
            placeholder_text="Enter YouTube video URL... (e.g. https://www.youtube.com/watch?v=dQw4w9WgXcQ)",
            height=48,
            corner_radius=10,
            border_width=2,
            border_color=ACCENT_CYAN,
            font=ctk.CTkFont(size=14),
        )
        self.url_entry.pack(padx=25, pady=(25, 15), fill="x")

        self.check_btn = ctk.CTkButton(
            card,
            text="CHECK LINK 🔍",
            height=45,
            width=220,
            corner_radius=10,
            fg_color=ACCENT_CYAN,
            hover_color="#0891b2",
            text_color="#0d1117",
            font=ctk.CTkFont(size=15, weight="bold"),
            command=self._on_check_link,
        )
        self.check_btn.pack(pady=(0, 10))

        self.status_label = ctk.CTkLabel(card, text="", font=ctk.CTkFont(size=12), text_color=TEXT_MUTED)
        self.status_label.pack(pady=(0, 20))

    # ---------------- Result / error section ----------------
    def _build_result_area(self):
        self.result_frame = ctk.CTkFrame(self, fg_color=CARD_COLOR, corner_radius=14)
        self.result_frame.pack(padx=40, pady=10, fill="both", expand=True)
        self._show_empty_state()

    def _clear_result_frame(self):
        for widget in self.result_frame.winfo_children():
            widget.destroy()

    def _show_empty_state(self):
        self._clear_result_frame()
        ctk.CTkLabel(
            self.result_frame,
            text="Link check results will appear here",
            text_color=TEXT_MUTED,
        ).pack(expand=True, pady=40)

    def _show_error(self, message: str):
        self._clear_result_frame()

        header = ctk.CTkFrame(self.result_frame, fg_color=ERROR_RED, corner_radius=10)
        header.pack(fill="x", padx=15, pady=(15, 0))
        ctk.CTkLabel(
            header,
            text="⚠️  ERROR: VIDEO NOT FOUND",
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color="white",
        ).pack(padx=15, pady=10, anchor="w")

        body = ctk.CTkFrame(self.result_frame, fg_color="#1c2128", corner_radius=10)
        body.pack(fill="x", padx=15, pady=15)
        ctk.CTkLabel(
            body,
            text=message,
            wraplength=680,
            justify="left",
            text_color="#f0f0f0",
        ).pack(padx=15, pady=15, anchor="w")

    def _show_video_info(self, info: dict):
        self._clear_result_frame()
        self.video_info = info

        ctk.CTkLabel(
            self.result_frame,
            text=info["title"],
            font=ctk.CTkFont(size=16, weight="bold"),
            wraplength=700,
        ).pack(padx=20, pady=(20, 5), anchor="w")

        meta = f"Channel: {info.get('uploader', '?')}  |  Duration: {info.get('duration', '?')}s"
        ctk.CTkLabel(self.result_frame, text=meta, text_color=TEXT_MUTED).pack(padx=20, anchor="w")

        # Build the quality dropdown options
        quality_labels = []
        for f in info["formats"]:
            size_mb = f"{f['filesize']/1024/1024:.1f}MB" if f.get("filesize") else "?"
            quality_labels.append(f"{f['format_id']} | {f['resolution']} | {f['ext']} | {size_mb}")

        if not quality_labels:
            quality_labels = ["best"]

        self.quality_combo = ctk.CTkComboBox(self.result_frame, values=quality_labels, width=400)
        self.quality_combo.pack(padx=20, pady=15, anchor="w")

        btn_row = ctk.CTkFrame(self.result_frame, fg_color="transparent")
        btn_row.pack(padx=20, pady=10, fill="x")

        ctk.CTkButton(
            btn_row,
            text="📁 Choose save folder",
            fg_color="#30363d",
            hover_color="#484f58",
            command=self._choose_folder,
        ).pack(side="left", padx=(0, 10))

        self.download_btn = ctk.CTkButton(
            btn_row,
            text="⬇ Download",
            fg_color=ACCENT_CYAN,
            hover_color="#0891b2",
            text_color="#0d1117",
            font=ctk.CTkFont(weight="bold"),
            command=self._on_download,
        )
        self.download_btn.pack(side="left")

        self.progress_bar = ctk.CTkProgressBar(self.result_frame)
        self.progress_bar.set(0)
        self.progress_bar.pack(padx=20, pady=20, fill="x")

    def _choose_folder(self):
        folder = filedialog.askdirectory()
        if folder:
            self.output_dir = folder

    # ---------------- Button logic (run on background threads so the UI doesn't freeze) ----------------
    def _on_check_link(self):
        url = self.url_entry.get().strip()
        if not url:
            self.status_label.configure(text="Please enter a link first.")
            return

        self.check_btn.configure(state="disabled", text="Checking...")
        self.status_label.configure(text="Searching for a proxy and connecting to YouTube...")
        threading.Thread(target=self._check_link_worker, args=(url,), daemon=True).start()

    def _check_link_worker(self, url):
        try:
            info = check_video(url)
            self.after(0, lambda: self._on_check_success(info))
        except VideoNotAccessibleError as e:
            # IMPORTANT: convert to string immediately. The exception
            # variable `e` is automatically cleared once the except
            # block ends, so referencing it inside a deferred lambda
            # (via self.after) later would raise NameError.
            error_message = str(e)
            self.after(0, lambda: self._on_check_failed(error_message))
        except Exception as e:
            error_message = f"Unexpected error: {e}"
            self.after(0, lambda: self._on_check_failed(error_message))

    def _on_check_success(self, info):
        self.check_btn.configure(state="normal", text="CHECK LINK 🔍")
        proxy_text = info.get("proxy_used") or "No proxy (direct connection)"
        self.status_label.configure(text=f"Connected via: {proxy_text}")
        self._show_video_info(info)

    def _on_check_failed(self, message):
        self.check_btn.configure(state="normal", text="CHECK LINK 🔍")
        self.status_label.configure(text="")
        self._show_error(
            "Could not find the video. The link might be wrong, the video might be "
            "private/removed, or your proxy client might not be running.\n\n"
            "Technical details:\n" + message
        )

    def _on_download(self):
        if not self.video_info:
            return
        format_id = self.quality_combo.get().split(" | ")[0]
        self.download_btn.configure(state="disabled", text="Downloading...")
        threading.Thread(
            target=self._download_worker,
            args=(self.url_entry.get().strip(), format_id),
            daemon=True,
        ).start()

    def _download_worker(self, url, format_id):
        def hook(d):
            if d["status"] == "downloading":
                total = d.get("total_bytes") or d.get("total_bytes_estimate")
                if total:
                    percent = d.get("downloaded_bytes", 0) / total
                    self.after(0, lambda: self.progress_bar.set(percent))

        try:
            path = download_video(url, self.output_dir, format_id, progress_hook=hook)
            self.after(0, lambda: self._on_download_done(path))
        except Exception as e:
            error_message = str(e)  # same fix as above: capture before the lambda fires
            self.after(0, lambda: self._on_download_failed(error_message))

    def _on_download_done(self, path):
        self.download_btn.configure(state="normal", text="⬇ Download")
        self.progress_bar.set(1)
        self.status_label.configure(text=f"✅ Download complete: {path}")

    def _on_download_failed(self, message):
        self.download_btn.configure(state="normal", text="⬇ Download")
        self.status_label.configure(text=f"❌ Download failed: {message}")


if __name__ == "__main__":
    app = YoutubeDownloaderApp()
    app.mainloop()
