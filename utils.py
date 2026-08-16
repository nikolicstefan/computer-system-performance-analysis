import os

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from openpyxl import load_workbook
from openpyxl.drawing.image import Image
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

from params import A_MAX_K_PNG_PATH, IMG_SCALE, NODE_NAMES, RESULTS_XLSX_PATH

bold = Font(bold=True)

center = Alignment(
    horizontal="center",
    vertical="center",
)

right = Alignment(
    horizontal="right",
    vertical="center",
)

medium = Side(style="medium")

yellow_fill = PatternFill(
    fill_type="solid",
    start_color="FFFF00",
    end_color="FFFF00",
)


def build_Lr_row(k, Lr):
    row = {
        "K": k,
    }

    for i, name in enumerate(NODE_NAMES):
        if i < len(Lr):
            row[f"L'{name.lower()}"] = Lr[i]
        else:
            row[f"L'{name.lower()}"] = np.nan

    return row


def write_Lr_to_excel(sheet_name, rows):
    df = pd.DataFrame(rows)

    with pd.ExcelWriter(
        RESULTS_XLSX_PATH,
        engine="openpyxl",
        mode="a" if os.path.exists(RESULTS_XLSX_PATH) else "w",
        if_sheet_exists="replace" if os.path.exists(RESULTS_XLSX_PATH) else None,
    ) as writer:

        df.to_excel(
            writer,
            sheet_name=sheet_name,
            index=False,
        )

        ws = writer.sheets[sheet_name]

        for cell in ws[1]:
            cell.font = bold
            cell.alignment = center


def build_a_max_row(k, a_max, bottlenecks):
    return {
        "K": k,
        "a_max": a_max,
        "bottlenecks": ", ".join(
            NODE_NAMES[b] for b in bottlenecks
        ),
    }


def write_a_max_to_excel(sheet_name, rows):
    df = pd.DataFrame(rows)

    with pd.ExcelWriter(
        RESULTS_XLSX_PATH,
        engine="openpyxl",
        mode="a" if os.path.exists(RESULTS_XLSX_PATH) else "w",
        if_sheet_exists="replace" if os.path.exists(RESULTS_XLSX_PATH) else None,
    ) as writer:

        df.to_excel(
            writer,
            sheet_name=sheet_name,
            index=False,
        )

        ws = writer.sheets[sheet_name]

        ws.column_dimensions["C"].width = 28

        for cell in ws[1]:
            cell.font = bold
            cell.alignment = center

    plt.figure(figsize=(6, 4))

    plt.plot(
        df["K"],
        df["a_max"],
        marker="o",
    )

    plt.xlabel("K")
    plt.ylabel("a_max")
    plt.title("Dependence of maximum external arrival rate on number of user disks")
    plt.grid(True)

    plt.savefig(
        A_MAX_K_PNG_PATH,
        dpi=300,
        bbox_inches="tight",
    )

    plt.close()

    wb = load_workbook(RESULTS_XLSX_PATH)
    ws = wb[sheet_name]
    img = Image(A_MAX_K_PNG_PATH)
    img.width *= IMG_SCALE
    img.height *= IMG_SCALE
    ws.add_image(img, "E2")
    wb.save(RESULTS_XLSX_PATH)


def build_metrics_row(k, r, a_max, a, T, metrics, bottlenecks):
    row = {
        "K": k,
        "r": r,
        "a_max": a_max,
        "a": a,
        "T": T,
        "bottlenecks": bottlenecks,
    }

    for i, name in enumerate(NODE_NAMES):
        if i < len(metrics):
            row[f"U{name.lower()}"] = metrics[i]["utilization"]
        else:
            row[f"U{name.lower()}"] = np.nan

    for i, name in enumerate(NODE_NAMES):
        if i < len(metrics):
            row[f"L{name.lower()}"] = metrics[i]["throughput"]
        else:
            row[f"L{name.lower()}"] = np.nan

    for i, name in enumerate(NODE_NAMES):
        if i < len(metrics):
            row[f"J{name.lower()}"] = metrics[i]["mean_jobs"]
        else:
            row[f"J{name.lower()}"] = np.nan

    return row


def write_metrics_to_excel(sheet_name, rows):
    df = pd.DataFrame(rows)

    with pd.ExcelWriter(
        RESULTS_XLSX_PATH,
        engine="openpyxl",
        mode="a" if os.path.exists(RESULTS_XLSX_PATH) else "w",
        if_sheet_exists="replace" if os.path.exists(RESULTS_XLSX_PATH) else None,
    ) as writer:

        df.drop(columns=["bottlenecks"], errors="ignore").to_excel(
            writer,
            sheet_name=sheet_name,
            index=False,
        )

        ws = writer.sheets[sheet_name]

        header = list(df.drop(columns=["bottlenecks"], errors="ignore").columns)

        column_map = {
            name: i + 1
            for i, name in enumerate(header)
        }

        for col in ("A", "B"):
            ws.column_dimensions[col].width = 8

        for metrics_row in range(1, ws.max_row + 1):
            cell = ws.cell(row=metrics_row, column=4)
            cell.border = Border(right=medium)

        for cell in ws[1]:
            cell.font = bold
            cell.alignment = center
            cell.border = Border(
                bottom=medium,
                right=cell.border.right
            )

        for metrics_row in ws.iter_rows(min_row=2, min_col=5):
            for cell in metrics_row:
                cell.number_format = "0.0000"
                cell.alignment = right

        if "bottlenecks" in df.columns:
            for metrics_row, bottlenecks in enumerate(df["bottlenecks"], start=2):
                for b in bottlenecks:
                    name = NODE_NAMES[b]
                    column = column_map[f"U{name.lower()}"]
                    cell = ws.cell(row=metrics_row, column=column)
                    cell.fill = yellow_fill
                    cell.font = bold


def build_relative_error_rows(simulation_rows):
    rows = []

    analytical_rows = pd.read_excel(
        RESULTS_XLSX_PATH,
        sheet_name="Analytical_Metrics_Jackson",
    ).to_dict("records")

    for a_row, s_row in zip(analytical_rows, simulation_rows):
        row = {
            "K": a_row["K"],
            "r": a_row["r"],
        }

        for key in a_row:
            if key in ("K", "r", "a", "a_max"):
                row[key] = a_row[key]
                continue

            if key == "bottlenecks":
                continue

            a = a_row[key]
            s = s_row[key]

            if pd.isna(a) or np.isinf(a) or np.isclose(a, 0):
                row[key] = np.nan
            else:
                row[key] = abs(s - a) / abs(a) * 100

        rows.append(row)

    return rows
