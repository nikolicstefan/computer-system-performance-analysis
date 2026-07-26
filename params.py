import os

OUT_DIR = "output"
DIAGRAMS_DIR = "output/diagrams"
RESULTS_XLSX_PATH = os.path.join(OUT_DIR, "results.xlsx")
A_MAX_K_PNG_PATH = os.path.join(OUT_DIR, "a_max_K.png")
DOCUMENTATION_DOCX_PATH = os.path.join(OUT_DIR, "documentation.docx")
DOCUMENTATION_MD_PATH = os.path.join(OUT_DIR, "documentation.md")

S_CPU = 0.004 # in seconds
S_SDX = [0.010, 0.015, 0.015] # in seconds
S_UDX = 0.025 # in seconds

P_CPU_SDX = [0.20, 0.15, 0.10]
P_CPU_UD = 0.40
P_CPU_CPU = 0.15

P_SDX_CPU = 0.35
P_SDX_SDX = 0.25
P_SDX_UD = 0.40

K = range(2, 6)
R = [0.30, 0.55, 0.80, 1.00]

DEFAULT_SIMULATION_TIME = 30 # in minutes
DEFAULT_SIMULATION_RUNS = 100

NODE_NAMES = [
    "CPU",
    "SD1",
    "SD2",
    "SD3",
    "UD1",
    "UD2",
    "UD3",
    "UD4",
    "UD5",
]

IMG_SCALE = 0.4
