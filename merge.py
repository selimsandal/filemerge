import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import os
from pathlib import Path

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
    DND_AVAILABLE = True
except ImportError:
    DND_AVAILABLE = False
    print("tkinterdnd2 not available. Install with: pip install tkinterdnd2")
    print("Falling back to file browser mode only.")

BINARY_SAMPLE_BYTES = 8192

def is_probably_binary(path: Path) -> bool:
    """
    Heuristic to detect binary files.
    - If chunk contains a null byte, treat as binary
    - Try utf-8 decode. If it fails, estimate control byte density
    """
    try:
        with open(path, "rb") as f:
            chunk = f.read(BINARY_SAMPLE_BYTES)
    except Exception:
        return True  # unreadable is treated as binary

    if not chunk:
        return False  # empty file is text

    if b"\x00" in chunk:
        return True

    try:
        chunk.decode("utf-8")
        return False
    except UnicodeDecodeError:
        # Count control characters excluding common whitespace
        control = sum(1 for b in chunk if b < 9 or (13 < b < 32))
        return (control / max(1, len(chunk))) > 0.30


def iter_readable_files(paths):
    """
    Yield Path objects for readable text files from a mix of files and folders.
    Directories are walked recursively. Symlinks are skipped to avoid loops.
    """
    seen = set()
    for p in map(Path, paths):
        if not p.exists():
            continue
        if p.is_symlink():
            continue
        if p.is_dir():
            for root, dirs, files in os.walk(p, topdown=True):
                # Skip symlinked dirs
                dirs[:] = [d for d in dirs if not Path(root, d).is_symlink()]
                for name in files:
                    fp = Path(root) / name
                    if fp.is_symlink():
                        continue
                    key = str(fp.resolve())
                    if key in seen:
                        continue
                    seen.add(key)
                    if not fp.is_file():
                        continue
                    if not is_probably_binary(fp):
                        yield fp
        else:
            key = str(p.resolve())
            if key in seen:
                continue
            seen.add(key)
            if p.is_file() and not is_probably_binary(p):
                yield p


class FileMergerGUI:
    def __init__(self):
        # Use TkinterDnD if available, otherwise regular Tk
        if DND_AVAILABLE:
            self.root = TkinterDnD.Tk()
        else:
            self.root = tk.Tk()

        self.root.title("File Merger - Reorderable List")
        self.root.geometry("800x600")
        self.root.minsize(600, 400)

        # Store file information
        self.file_list = []  # List of dictionaries with 'path', 'name', 'content'
        self.setup_ui()

    def setup_ui(self):
        # Main frame
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

        # Configure grid weights
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(0, weight=1)
        main_frame.rowconfigure(2, weight=1)

        # Title
        title_label = ttk.Label(main_frame, text="File Merger", font=("Arial", 16, "bold"))
        title_label.grid(row=0, column=0, columnspan=2, pady=(0, 10))

        # Instructions
        if DND_AVAILABLE:
            instruction_text = "Drag and drop files or folders below, or use Add Files / Add Folder. Reorder using arrow buttons."
        else:
            instruction_text = "Use Add Files or Add Folder. Reorder using arrow buttons."

        instruction_label = ttk.Label(main_frame, text=instruction_text)
        instruction_label.grid(row=1, column=0, columnspan=2, pady=(0, 10))

        # File list frame
        list_frame = ttk.Frame(main_frame)
        list_frame.grid(row=2, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), padx=(0, 10))
        list_frame.columnconfigure(0, weight=1)
        list_frame.rowconfigure(0, weight=1)

        # File listbox with scrollbar
        listbox_frame = ttk.Frame(list_frame)
        listbox_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        listbox_frame.columnconfigure(0, weight=1)
        listbox_frame.rowconfigure(0, weight=1)

        self.file_listbox = tk.Listbox(
            listbox_frame,
            font=("Consolas", 10),
            selectmode=tk.SINGLE
        )
        self.file_listbox.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

        # Scrollbar for listbox
        listbox_scrollbar = ttk.Scrollbar(listbox_frame, orient="vertical", command=self.file_listbox.yview)
        listbox_scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
        self.file_listbox.configure(yscrollcommand=listbox_scrollbar.set)

        # Enable drag and drop if available
        if DND_AVAILABLE:
            self.file_listbox.drop_target_register(DND_FILES)
            self.file_listbox.dnd_bind("<<Drop>>", self.on_drop)

        # Control buttons frame (right side)
        control_frame = ttk.Frame(main_frame)
        control_frame.grid(row=2, column=1, sticky=(tk.N, tk.S), padx=(10, 0))

        # File management buttons
        ttk.Label(control_frame, text="File Management", font=("Arial", 10, "bold")).pack(pady=(0, 5))
        ttk.Button(control_frame, text="Add Files", command=self.add_files).pack(fill=tk.X, pady=2)
        ttk.Button(control_frame, text="Add Folder", command=self.add_folder).pack(fill=tk.X, pady=2)
        ttk.Button(control_frame, text="Remove Selected", command=self.remove_selected).pack(fill=tk.X, pady=2)
        ttk.Button(control_frame, text="Clear All", command=self.clear_all).pack(fill=tk.X, pady=2)

        # Separator
        ttk.Separator(control_frame, orient="horizontal").pack(fill=tk.X, pady=10)

        # Reorder buttons
        ttk.Label(control_frame, text="Reorder Files", font=("Arial", 10, "bold")).pack(pady=(0, 5))
        ttk.Button(control_frame, text="Move Up ↑", command=self.move_up).pack(fill=tk.X, pady=2)
        ttk.Button(control_frame, text="Move Down ↓", command=self.move_down).pack(fill=tk.X, pady=2)

        # Separator
        ttk.Separator(control_frame, orient="horizontal").pack(fill=tk.X, pady=10)

        # Output buttons
        ttk.Label(control_frame, text="Output", font=("Arial", 10, "bold")).pack(pady=(0, 5))
        ttk.Button(control_frame, text="Save Merged", command=self.save_merged).pack(fill=tk.X, pady=2)
        ttk.Button(control_frame, text="Copy to Clipboard", command=self.copy_to_clipboard).pack(fill=tk.X, pady=2)
        ttk.Button(control_frame, text="Preview", command=self.preview_content).pack(fill=tk.X, pady=2)

        # Status label
        self.status_label = ttk.Label(main_frame, text="Ready to add files or folders...")
        self.status_label.grid(row=3, column=0, columnspan=2, pady=(10, 0))

    def on_drop(self, event):
        """Handle drag and drop events for files and folders"""
        raw = event.data
        files = self.root.tk.splitlist(raw)
        self.process_files(files)

    def add_files(self):
        """Open file dialog to select any files"""
        files = filedialog.askopenfilenames(
            title="Select files to merge",
            filetypes=[("All files", "*.*")]
        )
        if files:
            self.process_files(files)

    def add_folder(self):
        """Open folder dialog and add all readable files recursively"""
        folder = filedialog.askdirectory(title="Select folder to add")
        if folder:
            self.process_files([folder])

    def process_files(self, paths):
        """Process dropped or selected files and folders"""
        if not paths:
            return

        processed_count = 0
        skipped_count = 0
        duplicate_count = 0

        # Build a fast lookup of existing paths
        existing = set(f["path"] for f in self.file_list)

        collected = list(iter_readable_files(paths))
        for path in collected:
            spath = str(path)
            if spath in existing:
                duplicate_count += 1
                continue

            # Try multiple encodings for robustness
            content = None
            errors = []
            for enc in ("utf-8", "utf-16", "utf-16-le", "utf-16-be", "cp1252", "latin-1"):
                try:
                    with open(path, "r", encoding=enc) as f:
                        content = f.read()
                    break
                except Exception as e:
                    errors.append(str(e))

            if content is None:
                skipped_count += 1
                continue

            file_info = {
                "path": spath,
                "name": path.name,
                "content": content
            }
            self.file_list.append(file_info)
            existing.add(spath)
            self.file_listbox.insert(tk.END, f"{len(self.file_list)}. {path.name}")
            processed_count += 1

        # Update status
        total_files = len(self.file_list)
        status_msg = f"Total files: {total_files}"
        details = []
        if processed_count:
            details.append(f"Added {processed_count}")
        if duplicate_count:
            details.append(f"Duplicates {duplicate_count}")
        if skipped_count:
            details.append(f"Skipped {skipped_count}")
        if details:
            status_msg += " (" + ", ".join(details) + ")"
        self.status_label.config(text=status_msg)

    def remove_selected(self):
        """Remove the selected file from the list"""
        selection = self.file_listbox.curselection()
        if not selection:
            messagebox.showwarning("No Selection", "Please select a file to remove.")
            return

        index = selection[0]

        # Remove from data and listbox
        del self.file_list[index]
        self.file_listbox.delete(index)

        # Update numbering in listbox
        self.refresh_listbox_display()

        # Update status
        self.status_label.config(text=f"Total files: {len(self.file_list)}")

    def clear_all(self):
        """Clear all files"""
        if self.file_list and messagebox.askyesno("Confirm Clear", "Remove all files from the list?"):
            self.file_list.clear()
            self.file_listbox.delete(0, tk.END)
            self.status_label.config(text="Ready to add files or folders...")

    def move_up(self):
        """Move selected file up in the list"""
        selection = self.file_listbox.curselection()
        if not selection:
            messagebox.showwarning("No Selection", "Please select a file to move.")
            return

        index = selection[0]
        if index == 0:
            return  # Already at top

        # Swap in data list
        self.file_list[index], self.file_list[index - 1] = self.file_list[index - 1], self.file_list[index]

        # Refresh display and maintain selection
        self.refresh_listbox_display()
        self.file_listbox.selection_set(index - 1)

    def move_down(self):
        """Move selected file down in the list"""
        selection = self.file_listbox.curselection()
        if not selection:
            messagebox.showwarning("No Selection", "Please select a file to move.")
            return

        index = selection[0]
        if index == len(self.file_list) - 1:
            return  # Already at bottom

        # Swap in data list
        self.file_list[index], self.file_list[index + 1] = self.file_list[index + 1], self.file_list[index]

        # Refresh display and maintain selection
        self.refresh_listbox_display()
        self.file_listbox.selection_set(index + 1)

    def refresh_listbox_display(self):
        """Refresh the listbox display with current file order"""
        self.file_listbox.delete(0, tk.END)
        for i, file_info in enumerate(self.file_list, 1):
            self.file_listbox.insert(tk.END, f"{i}. {file_info['name']}")

    def generate_merged_content(self):
        """Generate the merged content from current file order"""
        if not self.file_list:
            return ""

        merged_parts = []
        for file_info in self.file_list:
            formatted_content = f"# {file_info['name']}\n{file_info['content']}\n\n"
            merged_parts.append(formatted_content)

        return "".join(merged_parts)

    def save_merged(self):
        """Save the merged content to a file"""
        if not self.file_list:
            messagebox.showwarning("No Files", "No files to merge. Please add some files first.")
            return

        file_path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[
                ("Text files", "*.txt"),
                ("Markdown files", "*.md"),
                ("All files", "*.*")
            ]
        )

        if file_path:
            try:
                merged_content = self.generate_merged_content()
                with open(file_path, "w", encoding="utf-8") as f:
                    f.write(merged_content)
                messagebox.showinfo("Success", f"Merged content saved to {file_path}")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to save file: {str(e)}")

    def copy_to_clipboard(self):
        """Copy merged content to clipboard"""
        if not self.file_list:
            messagebox.showwarning("No Files", "No files to copy. Please add some files first.")
            return

        merged_content = self.generate_merged_content()
        self.root.clipboard_clear()
        self.root.clipboard_append(merged_content)
        messagebox.showinfo("Success", "Merged content copied to clipboard!")

    def preview_content(self):
        """Show a preview of the merged content"""
        if not self.file_list:
            messagebox.showwarning("No Files", "No files to preview. Please add some files first.")
            return

        # Create preview window
        preview_window = tk.Toplevel(self.root)
        preview_window.title("Merged Content Preview")
        preview_window.geometry("800x600")

        # Add text widget with scrollbar
        frame = ttk.Frame(preview_window, padding="10")
        frame.pack(fill=tk.BOTH, expand=True)

        text_widget = tk.Text(frame, wrap=tk.WORD, font=("Consolas", 10))
        scrollbar = ttk.Scrollbar(frame, orient="vertical", command=text_widget.yview)
        text_widget.configure(yscrollcommand=scrollbar.set)

        text_widget.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # Insert merged content
        merged_content = self.generate_merged_content()
        text_widget.insert(tk.END, merged_content)
        text_widget.config(state=tk.DISABLED)  # Make read-only

    def run(self):
        """Start the GUI application"""
        self.root.mainloop()


def main():
    app = FileMergerGUI()
    app.run()


if __name__ == "__main__":
    main()
