import os

import numpy as np

from network import build_network
from params import OUT_DIR, K, R
from utils import (
    build_a_max_row,
    build_Lr_row,
    build_metrics_row,
    write_a_max_to_excel,
    write_Lr_to_excel,
    write_metrics_to_excel,
)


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
            j_i = np.inf
            J = np.inf
        else:
            j_i = u_i / (1 - u_i) # mean number of jobs

        if J != np.inf:
            J += j_i

        metrics.append({
            "throughput": l_i,
            "utilization": u_i,
            "mean_jobs": j_i,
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

        Lr_row = build_Lr_row(k, Lr)
        Lr_rows.append(Lr_row)

        a_max_row = build_a_max_row(k, a_max, bottlenecks)
        a_max_rows.append(a_max_row)

        for r in R:
            a = r * a_max
            metrics, T = calculate_metrics_jackson(Lr, S, a)

            metrics_row = build_metrics_row(k, r, a_max, a, T, metrics, bottlenecks)
            metrics_rows.append(metrics_row)

    os.makedirs(OUT_DIR, exist_ok=True)

    write_Lr_to_excel("Analytical_Throughputs", Lr_rows)
    write_a_max_to_excel("Analytical_a_max_K", a_max_rows)
    write_metrics_to_excel("Analytical_Metrics_Jackson", metrics_rows)

    print("Analytical results saved to ./output.")
