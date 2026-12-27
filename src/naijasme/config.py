"""Central configuration constants, numerical tolerances, and reproducibility defaults."""

from pathlib import Path

APP_NAME = "NaijaSME Optimizer"
APP_TITLE = "NaijaSME Optimizer: Mathematical Decision Intelligence for Small Business Inventory Optimization"
APP_TAGLINE = "Make Every Naira Count. Optimize Every Decision."
APP_VERSION = "1.0.0"

# Project paths
PACKAGE_DIR = Path(__file__).resolve().parent
SRC_DIR = PACKAGE_DIR.parent
PROJECT_ROOT = SRC_DIR.parent
DATA_DIR = PROJECT_ROOT / "data"
RESEARCH_DIR = PROJECT_ROOT / "research"
OUTPUTS_DIR = PROJECT_ROOT / "outputs"
WEB_DIR = PACKAGE_DIR / "web"

# Time and calendar conventions
DAYS_PER_YEAR = 365.0
DEFAULT_PERIOD_DAYS = 7.0
DEFAULT_HORIZON_PERIODS = 4

# Reproducibility and statistical defaults
DEFAULT_SEED = 42
DEFAULT_MONTE_CARLO_RUNS = 1000
MAX_MONTE_CARLO_RUNS = 10000
DEFAULT_SERVICE_LEVEL = 0.95
MIN_SERVICE_LEVEL = 0.50
MAX_SERVICE_LEVEL = 0.9999

# Numerical tolerances for MILP and independent verification
NUMERICAL_TOL = 1e-6
INTEGRALITY_TOL = 1e-6
OBJECTIVE_ABS_TOL = 1e-4
OBJECTIVE_REL_TOL = 1e-6
MIP_REL_GAP = 1e-6
DEFAULT_SOLVER_TIME_LIMIT_SEC = 30.0
MAX_SOLVER_TIME_LIMIT_SEC = 120.0

# API and upload security guards
MAX_CSV_UPLOAD_BYTES = 2 * 1024 * 1024  # 2 MiB
MAX_PRODUCTS_ALLOWED = 200
MAX_PERIODS_ALLOWED = 52
API_REQUEST_TIMEOUT_SEC = 60.0

# Default synthetic SME operating constraints (illustrative NGN and m^3)
DEFAULT_WEEKLY_BUDGET_NGN = 800000.0
DEFAULT_STORAGE_CAPACITY_M3 = 1.20
