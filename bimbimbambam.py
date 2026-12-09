from dataclasses import dataclass
from pathlib import Path
import queue
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

import esptool
from serial.tools import list_ports


CHIP_NAMES = {
    "ESP32": "esp32",
    "ESP32-C3": "esp32c3",
    "ESP32-S3": "esp32s3",
}
BACKGROUND = "#000000"
PANEL = "#ffffff"
INK = "#173333"
TEAL = "#176b68"
CORAL = "#e76f51"


@dataclass
class FirmwareImage:
    path: Path
    offset: str


def normalize_flash_offset(value):
    offset = int(value.strip(), 0)
    if offset < 0:
        raise ValueError("The flash address cannot be negative.")
    return hex(offset)


def build_esptool_arguments(chip, port, baud, images):
    arguments = ["--chip", chip, "--port", port, "--baud", str(baud), "write-flash"]
    for image in images:
        arguments.extend([normalize_flash_offset(image.offset), str(image.path)])
    return arguments


def build_worker_command(arguments):
    if getattr(sys, "frozen", False):
        return [sys.executable, "--flash-worker", *arguments]
    return [sys.executable, str(Path(__file__).resolve()), "--flash-worker", *arguments]


def run_flash_worker(arguments):
    try:
        esptool.main(arguments)
    except SystemExit as error:
        return error.code if isinstance(error.code, int) else 0
    except Exception as error:
        print(f"Flash failed: {error}", file=sys.stderr)
        return 1
    return 0


class FlashApp:
    def __init__(self, root):
        self.root = root
        self.root.title("BimBimBamBam ESP Buddy")
        self.root.geometry("780x720")
        self.root.minsize(700, 650)
        self.root.configure(bg=BACKGROUND)
        self.root.protocol("WM_DELETE_WINDOW", self.close)

        self.messages = queue.Queue()
        self.process = None
        self.next_image_id = 1
        self.image_paths = {}
        self.chip_value = tk.StringVar(value="ESP32")
        self.port_value = tk.StringVar()
        self.baud_value = tk.StringVar(value="460800")

        self._make_styles()
        self._make_layout()
        self.refresh_ports()
        self.root.after(100, self.read_messages)

    def _make_styles(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure(
            "TCombobox",
            fieldbackground=PANEL,
            background=PANEL,
            foreground=INK,
            padding=6,
        )
        style.configure(
            "Treeview",
            background=PANEL,
            fieldbackground=PANEL,
            foreground=INK,
            rowheight=28,
            borderwidth=0,
        )
        style.configure(
            "Treeview.Heading",
            background="#d4eee7",
            foreground=INK,
            font=("Segoe UI", 10, "bold"),
            padding=7,
        )
        style.map("Treeview", background=[("selected", "#b5e3d6")])

    def _make_layout(self):
        page = tk.Frame(self.root, bg=BACKGROUND, padx=22, pady=18)
        page.pack(fill="both", expand=True)

        header = tk.Frame(page, bg=BACKGROUND)
        header.pack(fill="x", pady=(0, 15))
        tk.Label(
            header,
            text="ESP BUDDY!",
            bg=BACKGROUND,
            fg=TEAL,
            font=("Segoe UI", 23, "bold"),
        ).pack(anchor="w")
        tk.Label(
            header,
            text="A little flasher for ESP32, C3 and S3 boards.",
            bg=BACKGROUND,
            fg=INK,
            font=("Segoe UI", 11),
        ).pack(anchor="w", pady=(2, 0))

        board_panel = self._panel(page, "1. Pick your board")
        board_row = tk.Frame(board_panel, bg=PANEL)
        board_row.pack(fill="x", padx=14, pady=(0, 12))
        self._label(board_row, "Chip").grid(row=0, column=0, sticky="w")
        self.chip_box = ttk.Combobox(
            board_row,
            textvariable=self.chip_value,
            values=list(CHIP_NAMES),
            state="readonly",
            width=16,
        )
        self.chip_box.grid(row=1, column=0, sticky="ew", padx=(0, 14), pady=(4, 0))

        self._label(board_row, "USB serial port").grid(row=0, column=1, sticky="w")
        self.port_box = ttk.Combobox(
            board_row,
            textvariable=self.port_value,
            state="readonly",
            width=18,
        )
        self.port_box.grid(row=1, column=1, sticky="ew", padx=(0, 8), pady=(4, 0))
        self._button(board_row, "Refresh ports", self.refresh_ports, color=TEAL).grid(
            row=1, column=2, sticky="ew", pady=(4, 0)
        )

        self._label(board_row, "Speed").grid(row=0, column=3, sticky="w", padx=(14, 0))
        self.baud_box = ttk.Combobox(
            board_row,
            textvariable=self.baud_value,
            values=("115200", "230400", "460800", "921600"),
            state="readonly",
            width=11,
        )
        self.baud_box.grid(row=1, column=3, sticky="ew", padx=(14, 0), pady=(4, 0))
        board_row.columnconfigure(1, weight=1)

        firmware_panel = self._panel(page, "2. Add firmware files")
        tk.Label(
            firmware_panel,
            text="Add each .bin and its address from the firmware instructions. A merged .bin is usually 0x0.",
            bg=PANEL,
            fg=INK,
            wraplength=680,
            justify="left",
            font=("Segoe UI", 9),
        ).pack(anchor="w", padx=14, pady=(0, 9))

        table_frame = tk.Frame(firmware_panel, bg=PANEL)
        table_frame.pack(fill="both", expand=True, padx=14)
        self.images_table = ttk.Treeview(
            table_frame,
            columns=("address", "file"),
            show="headings",
            height=5,
            selectmode="browse",
        )
        self.images_table.heading("address", text="Flash address")
        self.images_table.heading("file", text="Firmware file")
        self.images_table.column("address", width=140, stretch=False, anchor="w")
        self.images_table.column("file", width=500, anchor="w")
        self.images_table.pack(side="left", fill="both", expand=True)
        scroll = ttk.Scrollbar(table_frame, command=self.images_table.yview)
        scroll.pack(side="right", fill="y")
        self.images_table.configure(yscrollcommand=scroll.set)

        file_buttons = tk.Frame(firmware_panel, bg=PANEL)
        file_buttons.pack(fill="x", padx=14, pady=10)
        self._button(file_buttons, "Add .bin", self.add_firmware, color=TEAL).pack(
            side="left", padx=(0, 7)
        )
        self._button(file_buttons, "Change address", self.edit_address, color=TEAL).pack(
            side="left", padx=(0, 7)
        )
        self._button(file_buttons, "Remove selected", self.remove_firmware, color="#657a78").pack(
            side="left"
        )

        flash_panel = self._panel(page, "3. Flash it")
        flash_row = tk.Frame(flash_panel, bg=PANEL)
        flash_row.pack(fill="x", padx=14, pady=(0, 10))
        self.flash_button = self._button(flash_row, "FLASH MY BOARD", self.start_flash, color=CORAL)
        self.flash_button.pack(side="left")
        self.stop_button = self._button(flash_row, "Stop", self.stop_flash, color="#657a78")
        self.stop_button.pack(side="left", padx=(8, 0))
        self.stop_button.configure(state="disabled")
        self.status_label = tk.Label(
            flash_row,
            text="Ready when you are.",
            bg=PANEL,
            fg=TEAL,
            font=("Segoe UI", 10, "bold"),
        )
        self.status_label.pack(side="left", padx=12)

        self.output = tk.Text(
            flash_panel,
            height=7,
            wrap="word",
            state="disabled",
            bg="#183b3b",
            fg="#e5f5ee",
            insertbackground="#e5f5ee",
            relief="flat",
            padx=10,
            pady=8,
            font=("Consolas", 9),
        )
        self.output.pack(fill="both", expand=True, padx=14, pady=(0, 13))
        self._write_log("Plug in your board, pick the right port, then add the firmware files.")

    def _panel(self, parent, title):
        panel = tk.Frame(parent, bg=PANEL, highlightbackground="#c9e5dc", highlightthickness=1)
        panel.pack(fill="x", pady=(0, 12))
        tk.Label(
            panel,
            text=title,
            bg=PANEL,
            fg=INK,
            font=("Segoe UI", 12, "bold"),
        ).pack(anchor="w", padx=14, pady=(11, 8))
        return panel

    @staticmethod
    def _label(parent, text):
        return tk.Label(parent, text=text, bg=PANEL, fg=INK, font=("Segoe UI", 9, "bold"))

    @staticmethod
    def _button(parent, text, command, color):
        return tk.Button(
            parent,
            text=text,
            command=command,
            bg=color,
            fg="white",
            activebackground=color,
            activeforeground="white",
            relief="flat",
            borderwidth=0,
            padx=12,
            pady=8,
            cursor="hand2",
            font=("Segoe UI", 9, "bold"),
        )

    def refresh_ports(self):
        selected = self.port_value.get()
        ports = list(list_ports.comports())
        names = [port.device for port in ports]
        self.port_box.configure(values=names)
        if selected in names:
            self.port_value.set(selected)
        elif names:
            self.port_value.set(names[0])
        else:
            self.port_value.set("")
            self.status_label.configure(text="No port found. Plug in the board and refresh.")

    def add_firmware(self):
        selected_file = filedialog.askopenfilename(
            title="Choose a firmware .bin file",
            filetypes=(("Firmware files", "*.bin"), ("All files", "*.*")),
        )
        if not selected_file:
            return

        offset = simpledialog.askstring(
            "Flash address",
            "Enter this file's flash address (check the firmware instructions):",
            initialvalue="0x0",
            parent=self.root,
        )
        if offset is None:
            return
        try:
            normalized = normalize_flash_offset(offset)
        except ValueError:
            messagebox.showerror("Address not valid", "Use a number like 0x0, 0x8000, or 65536.")
            return

        image_id = f"firmware-{self.next_image_id}"
        self.next_image_id += 1
        image_path = Path(selected_file)
        self.image_paths[image_id] = image_path
        self.images_table.insert("", "end", iid=image_id, values=(normalized, image_path.name))
        self.images_table.selection_set(image_id)

    def edit_address(self):
        selected = self.images_table.selection()
        if not selected:
            messagebox.showinfo("Pick a file", "Select a firmware row first.")
            return
        image_id = selected[0]
        current_address = self.images_table.item(image_id, "values")[0]
        offset = simpledialog.askstring(
            "Change flash address",
            "Enter the address listed with this firmware file:",
            initialvalue=current_address,
            parent=self.root,
        )
        if offset is None:
            return
        try:
            normalized = normalize_flash_offset(offset)
        except ValueError:
            messagebox.showerror("Address not valid", "Use a number like 0x0, 0x8000, or 65536.")
            return
        _, file_name = self.images_table.item(image_id, "values")
        self.images_table.item(image_id, values=(normalized, file_name))

    def remove_firmware(self):
        for image_id in self.images_table.selection():
            self.images_table.delete(image_id)
            self.image_paths.pop(image_id, None)

    def start_flash(self):
        port = self.port_value.get()
        rows = self.images_table.get_children()
        if not port:
            messagebox.showwarning("No serial port", "Connect the ESP board and refresh the port list.")
            return
        if not rows:
            messagebox.showwarning("No firmware yet", "Add at least one .bin file first.")
            return

        images = []
        for image_id in rows:
            offset, _ = self.images_table.item(image_id, "values")
            image_path = self.image_paths[image_id]
            if not image_path.is_file():
                messagebox.showerror("File missing", f"Could not find {image_path}")
                return
            images.append(FirmwareImage(image_path, offset))

        offsets = [normalize_flash_offset(image.offset) for image in images]
        if len(offsets) != len(set(offsets)):
            keep_going = messagebox.askyesno(
                "Same address twice?",
                "Two files use the same flash address. That is usually a mistake. Flash anyway?",
            )
            if not keep_going:
                return

        arguments = build_esptool_arguments(
            CHIP_NAMES[self.chip_value.get()],
            port,
            self.baud_value.get(),
            images,
        )
        try:
            self.process = subprocess.Popen(
                build_worker_command(arguments),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except OSError as error:
            self.process = None
            messagebox.showerror("Could not start flasher", str(error))
            return

        self.flash_button.configure(state="disabled")
        self.stop_button.configure(state="normal")
        self.status_label.configure(text="Flashing... don't unplug it!")
        self._write_log(f"Starting esptool for {self.chip_value.get()} on {port}.")
        threading.Thread(target=self._read_process, args=(self.process,), daemon=True).start()

    def _read_process(self, process):
        if process.stdout is not None:
            for line in process.stdout:
                self.messages.put(("line", line.rstrip()))
        self.messages.put(("finished", process.wait()))

    def read_messages(self):
        try:
            while True:
                kind, value = self.messages.get_nowait()
                if kind == "line":
                    self._write_log(value)
                else:
                    self.process = None
                    self.flash_button.configure(state="normal")
                    self.stop_button.configure(state="disabled")
                    if value == 0:
                        self.status_label.configure(text="Done! Your board should restart.")
                    else:
                        self.status_label.configure(text="It stopped. Check the log above.")
                        self._write_log(f"Flasher exited with code {value}.")
        except queue.Empty:
            pass
        self.root.after(100, self.read_messages)

    def stop_flash(self):
        if self.process is not None and self.process.poll() is None:
            self.process.terminate()
            self._write_log("Stop requested.")

    def _write_log(self, text):
        self.output.configure(state="normal")
        self.output.insert("end", text + "\n")
        self.output.see("end")
        self.output.configure(state="disabled")

    def close(self):
        if self.process is not None and self.process.poll() is None:
            if not messagebox.askyesno(
                "Flashing is still running",
                "Closing now can leave the firmware incomplete. Stop and close anyway?",
            ):
                return
            self.process.terminate()
        self.root.destroy()


def launch_app():
    root = tk.Tk()
    FlashApp(root)
    root.mainloop()


if __name__ == "__main__":
    if "--flash-worker" in sys.argv:
        worker_index = sys.argv.index("--flash-worker")
        raise SystemExit(run_flash_worker(sys.argv[worker_index + 1:]))
    launch_app()
