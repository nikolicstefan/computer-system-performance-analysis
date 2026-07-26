import os

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from openpyxl import load_workbook
from openpyxl.drawing.image import Image
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

from params import *


def build_network(k):
    n = k + 4 # number of nodes in network (CPU + 3 system disks + k user disks)

    P = np.zeros((n, n)) # transition probability matrix P(n x n)

    # CPU row
    P[0, 0] = P_CPU_CPU
    P[0, 1:4] = P_CPU_SDX
    P[0, 4:] = P_CPU_UD / k

    # system disks rows
    for sd in range(1, 4):
        P[sd, 0] = P_SDX_CPU
        P[sd, sd] = P_SDX_SDX    
        P[sd, 4:] = P_SDX_UD / k    

    A = np.zeros(n) # external arrival rate vector A(1 x n)

    A[0] = 1.0

    S = np.zeros(n) # mean service time vector S(1 x n) (in seconds)

    S[0] = S_CPU
    S[1:4] = S_SDX
    S[4:n] = S_UDX

    return P, A, S


def calculate_Lr(P, A):
    I = np.identity(P.shape[0]) # identity matrix

    # throughput vector L(1 x n)
    # internal arrival rate vector B(1 x n)
    # relative throughput vector Lr(1 x n)
    # L = A + B
    # L = Lr * a
    # let A[0] = a = 1 => L = Lr
    # Lr = A + B
    # B = P^T * Lr
    # Lr = A + P^T * Lr
    # -P^T * Lr + I * Lr = A
    # (I - P^T) * Lr = A
    # Lr = (I - P^T)^-1 * A

    Lr = np.linalg.solve(I - P.T, A)

    return Lr


def calculate_a_max(Lr, S):
    # total external arrival rate a = A[0]
    # utilization vector U(n x 1), U[i] < 1
    # U[i] = L[i] * S[i] < 1
    # Lr[i] * a * S[i] < 1
    # a < 1 / (Lr[i] * S[i]) = a_limits[i]

    a_limits = []

    for i in range(len(Lr)):
        if Lr[i] > 0:
            a_limits.append(1 / (Lr[i] * S[i]))
        else:
            a_limits.append(float("inf"))

    a_max = min(a_limits)

    bottlenecks = [
        i
        for i, value in enumerate(a_limits)
        if np.isclose(value, a_max)
    ]

    return a_max, bottlenecks


def calculate_metrics_jackson(Lr, S, a):
    metrics = []

    J = 0.0 # mean number of jobs in system

    for i in range(len(Lr)):
        l_i = Lr[i] * a # throughput
        mu_i = 1 / S[i] # service rate
        u_i = l_i / mu_i # utilization

        if np.isclose(u_i, 1.0):
            J_i = np.inf
            J = np.inf
        else:
            J_i = u_i / (1 - u_i) # mean number of jobs

        if J != np.inf:
            J += J_i

        metrics.append({
            "throughput": l_i,
            "service_rate": mu_i,
            "utilization": u_i,
            "mean_jobs": J_i,
        })

    T = J / a # mean response time for system

    return metrics, T


if __name__ == "__main__":
    Lr_rows = []
    a_max_rows = []
    metrics_rows = []

    for k in K:
        P, A, S = build_network(k)
        Lr = calculate_Lr(P, A)
        a_max, bottlenecks = calculate_a_max(Lr, S)

        Lr_row = {
            "K": k,
        }

        for i, name in enumerate(NODE_NAMES):
            if i < len(Lr):
                Lr_row[f"L'{name.lower()}"] = Lr[i]
            else:
                Lr_row[f"L'{name.lower()}"] = np.nan

        Lr_rows.append(Lr_row)

        a_max_rows.append({
            "K": k,
            "a_max": a_max,
            "bottlenecks": ", ".join(
                NODE_NAMES[b] for b in bottlenecks
            ),
        })

        for r in R:
            a = r * a_max
            metrics, T = calculate_metrics_jackson(Lr, S, a)

            metrics_row = {
                "K": k,
                "r": r,
                "a_max": a_max,
                "a": a,
                "T": T,
                "bottlenecks": bottlenecks,
            }

            for i, name in enumerate(NODE_NAMES):
                if i < len(metrics):
                    metrics_row[f"U{name.lower()}"] = metrics[i]["utilization"]
                else:
                    metrics_row[f"U{name.lower()}"] = np.nan

            for i, name in enumerate(NODE_NAMES):
                if i < len(metrics):
                    metrics_row[f"L{name.lower()}"] = metrics[i]["throughput"]
                else:
                    metrics_row[f"L{name.lower()}"] = np.nan

            for i, name in enumerate(NODE_NAMES):
                if i < len(metrics):
                    metrics_row[f"J{name.lower()}"] = metrics[i]["mean_jobs"]
                else:
                    metrics_row[f"J{name.lower()}"] = np.nan

            metrics_rows.append(metrics_row)

    os.makedirs(OUT_DIR, exist_ok=True)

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

    Lr_df = pd.DataFrame(Lr_rows)

    with pd.ExcelWriter(
        RESULTS_XLSX_PATH,
        engine="openpyxl",
        mode="a" if os.path.exists(RESULTS_XLSX_PATH) else "w",
        if_sheet_exists="replace" if os.path.exists(RESULTS_XLSX_PATH) else None,
    ) as writer:

        Lr_df.to_excel(
            writer,
            sheet_name="(Analytical) Throughputs",
            index=False,
        )

        ws = writer.sheets["(Analytical) Throughputs"]

        for cell in ws[1]:
            cell.font = bold
            cell.alignment = center

    a_max_df = pd.DataFrame(a_max_rows)

    with pd.ExcelWriter(
        RESULTS_XLSX_PATH,
        engine="openpyxl",
        mode="a" if os.path.exists(RESULTS_XLSX_PATH) else "w",
        if_sheet_exists="replace" if os.path.exists(RESULTS_XLSX_PATH) else None,
    ) as writer:

        a_max_df.to_excel(
            writer,
            sheet_name="(Analytical) a_max(K)",
            index=False,
        )

        ws = writer.sheets["(Analytical) a_max(K)"]

        ws.column_dimensions["C"].width = 28

        for cell in ws[1]:
            cell.font = bold
            cell.alignment = center

    plt.figure(figsize=(6, 4))

    plt.plot(
        a_max_df["K"],
        a_max_df["a_max"],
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
    ws = wb["(Analytical) a_max(K)"]
    img = Image(A_MAX_K_PNG_PATH)
    img.width *= IMG_SCALE
    img.height *= IMG_SCALE
    ws.add_image(img, "E2")
    wb.save(RESULTS_XLSX_PATH)

    metrics_df = pd.DataFrame(metrics_rows)

    with pd.ExcelWriter(
        RESULTS_XLSX_PATH,
        engine="openpyxl",
        mode="a" if os.path.exists(RESULTS_XLSX_PATH) else "w",
        if_sheet_exists="replace" if os.path.exists(RESULTS_XLSX_PATH) else None,
    ) as writer:

        metrics_df.drop(columns=["bottlenecks"]).to_excel(
            writer,
            sheet_name="(Analytical) Metrics (Jackson)",
            index=False,
        )

        ws = writer.sheets["(Analytical) Metrics (Jackson)"]

        header = list(metrics_df.drop(columns=["bottlenecks"]).columns)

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

        for metrics_row, bottlenecks in enumerate(metrics_df["bottlenecks"], start=2):
            for b in bottlenecks:
                name = NODE_NAMES[b]
                column = column_map[f"U{name.lower()}"]
                cell = ws.cell(row=metrics_row, column=column)
                cell.fill = yellow_fill
                cell.font = bold

    print("Analytical results saved to ./output.")
