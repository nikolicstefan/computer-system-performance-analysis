import numpy as np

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
