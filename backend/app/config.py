"""
Configuration constants for NYC Water Quality API.
"""
import os
from pathlib import Path

# Paths
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = BASE_DIR / "water.db"

# Server configuration
HOST = os.environ.get("HOST", "0.0.0.0")
PORT = int(os.environ.get("PORT", "8000"))

# CORS - comma-separated list of allowed origins
CORS_ORIGINS = os.environ.get(
    "CORS_ORIGINS", 
    "http://localhost:3000,http://127.0.0.1:3000,https://localhost:3000"
).split(",")

# Socrata API
SOCRATA_APP_TOKEN = os.environ.get("SOCRATA_APP_TOKEN", "")
SOCRATA_BASE_URL = "https://data.cityofnewyork.us"

# Dataset IDs
WATER_QUALITY_DATASET_ID = "bkwf-xfky"  # Drinking Water Quality Distribution Monitoring
MODZCTA_DATASET_ID = "pri4-ifjk"        # Modified ZIP Code Tabulation Areas

# Mapping parameters
K_NEAREST_SITES = 3
DISTANCE_SMOOTHING = 0.1  # km, prevents division by zero in IDW

# Time window parameters
PREFERRED_WINDOW_DAYS = 30
MIN_SAMPLES_30D = 10
FALLBACK_WINDOW_DAYS = 180
MAX_FALLBACK_ROWS = 500

# Coordinate systems
NYC_STATE_PLANE_EPSG = 2263  # NAD83 / New York Long Island (ftUS)
WGS84_EPSG = 4326

# Scoring thresholds
SCORE_PENALTIES = {
    "e_coli_max_critical": {"threshold": 1, "penalty": 50},
    "e_coli_mean_warning": {"threshold": 0.5, "penalty": 25},
    "coliform_max_critical": {"threshold": 10, "penalty": 20},
    "coliform_mean_warning": {"threshold": 1, "penalty": 10},
    "turbidity_max_critical": {"threshold": 1.0, "penalty": 15},
    "turbidity_mean_warning": {"threshold": 0.5, "penalty": 8},
    "chlorine_low": {"threshold": 0.2, "penalty": 8},
}

# Confidence thresholds
CONFIDENCE_HIGH_MAX_DAYS = 30
CONFIDENCE_HIGH_MIN_SAMPLES = 30
CONFIDENCE_MEDIUM_MAX_DAYS = 180
CONFIDENCE_MEDIUM_MIN_SAMPLES = 10

# Stale data penalties
STALE_DATA_PENALTY_MEDIUM = 5
STALE_DATA_PENALTY_LOW = 12
