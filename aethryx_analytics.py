"""Read local queue history and display recorded metrics without inferring missing values."""

from collections import Counter
from contextlib import closing
import csv
import json
import math
from pathlib import Path
import sqlite3
import tkinter as tk
from tkinter import filedialog, messagebox, ttk


def summarize_attempts(db_path, orchestra_root):
    if not db_path.is_file():
        return []
    totals = {}
    with closing(sqlite3.connect(db_path)) as database:
        rows = database.execute("SELECT job, number, parameters, status FROM attempts").fetchall()
    for job, number, raw, status in rows:
        engine = json.loads(raw).get("engine", "triposg")
        record = totals.setdefault(engine, {
            "engine": engine, "statuses": Counter(), "measured_attempts": 0,
            "elapsed_seconds": None, "peak_cuda_mib": None,
        })
        record["statuses"][status] += 1
        directory = orchestra_root / job / f"attempt-{number}"
        try:
            report = json.loads((directory / "provenance.json").read_text(encoding="utf-8"))
            duration = report["elapsed_seconds"]
        except (OSError, ValueError, KeyError):
            continue
        if type(duration) not in (int, float) or not math.isfinite(duration) or duration < 0:
            continue
        record["measured_attempts"] += 1
        record["elapsed_seconds"] = (record["elapsed_seconds"] or 0) + duration
        try:
            with (directory / "worker.log").open("rb") as stream:
                stream.seek(max(0, (directory / "worker.log").stat().st_size - 65536))
                metric = json.loads(stream.read().decode("utf-8", "replace").splitlines()[-1])
            value = float(metric["peak_allocated_mib"])
        except (OSError, ValueError, IndexError, KeyError, TypeError):
            continue
        if math.isfinite(value) and value >= 0:
            record["peak_cuda_mib"] = max(record["peak_cuda_mib"] or 0, value)
    return sorted(totals.values(), key=lambda record: record["engine"])


def export_attempts(rows, path):
    suffix = path.suffix.lower()
    if suffix not in (".json", ".csv"):
        raise ValueError("Elige JSON o CSV.")
    with path.open("x", encoding="utf-8", newline="") as stream:
        if suffix == ".json":
            json.dump(rows, stream, ensure_ascii=False, indent=2)
        else:
            writer = csv.DictWriter(stream, fieldnames=("engine", "measured_attempts",
                "elapsed_seconds", "peak_cuda_mib", "statuses"))
            writer.writeheader()
            writer.writerows({**row, "statuses": json.dumps(row["statuses"])} for row in rows)


def open_analytics(studio):
    from studio_project import generation_recovery_directory

    root = generation_recovery_directory()
    try:
        rows = summarize_attempts(root / "components.sqlite3", root / "Orchestra")
    except (OSError, ValueError, sqlite3.Error) as exc:
        messagebox.showerror("Estadísticas locales", str(exc), parent=studio)
        return
    dialog = tk.Toplevel(studio)
    dialog.title("Estadísticas locales de trabajos")
    dialog.transient(studio)
    columns = ("engine", "attempts", "complete", "failed", "cancelled", "interrupted", "seconds", "cuda")
    table = ttk.Treeview(dialog, columns=columns, show="headings", height=10)
    for key, title, width in zip(columns, ("Motor", "Intentos", "Completos", "Fallidos",
                                          "Cancelados", "Interrumpidos", "Tiempo medido (s)", "Pico CUDA (MiB)"),
                                 (175, 75, 80, 65, 85, 90, 120, 130)):
        table.heading(key, text=title)
        table.column(key, width=width)
    table.pack(fill="both", expand=True, padx=8, pady=8)
    for row in rows:
        counts = row["statuses"]
        measured = [f"{row[k]:.1f}" if row[k] is not None else "Sin medición"
                    for k in ("elapsed_seconds", "peak_cuda_mib")]
        table.insert("", "end", values=(row["engine"], sum(counts.values()),
                     sum(counts[key] for key in ("complete", "accepted", "rejected")),
                     counts["failed"], counts["cancelled"], counts["interrupted"], *measured))
    if rows:
        height = 25 * len(rows) + 6
        chart = tk.Canvas(dialog, width=656, height=height, background="#202631", highlightthickness=0)
        chart.pack(padx=8)
        maximum = max(sum(row["statuses"].values()) for row in rows)
        for index, row in enumerate(rows):
            y = index * 25 + 14
            total = sum(row["statuses"].values())
            chart.create_text(8, y, anchor="w", fill="#f0f4f5", text=row["engine"])
            chart.create_rectangle(182, y - 6, 182 + 420 * total / maximum, y + 6,
                                   fill="#5aab9c", outline="")
            chart.create_text(612, y, anchor="w", fill="#f0f4f5", text=str(total))

    def export():
        output = filedialog.asksaveasfilename(parent=dialog, defaultextension=".json",
            filetypes=[("JSON", "*.json"), ("CSV", "*.csv")])
        if not output:
            return
        try:
            export_attempts(rows, Path(output))
        except (OSError, ValueError) as exc:
            messagebox.showerror(dialog.title(), str(exc), parent=dialog)

    ttk.Button(dialog, text="Exportar JSON / CSV…", command=export).pack(pady=8)
