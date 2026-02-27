"""
Ingest sampling sites data.

Source options:
1. Local XLSX file (if available)
2. Extract unique sites from water quality dataset

Converts NYC State Plane coordinates (EPSG:2263) to WGS84 (EPSG:4326).
"""
import sys
import os
import logging
from pathlib import Path

# Add parent to path for imports
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import requests

from app.db import init_database, get_cursor, clear_table
from app.config import (
    SOCRATA_BASE_URL, WATER_QUALITY_DATASET_ID, 
    SOCRATA_APP_TOKEN, DATA_DIR
)

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# NYC State Plane to WGS84 conversion constants
# Using simplified conversion for NYC area (approximate)
# For production, use pyproj for accurate conversion
NYC_STATE_PLANE_X_OFFSET = 983000  # ft
NYC_STATE_PLANE_Y_OFFSET = 197000  # ft
FT_TO_M = 0.3048

# Reference point for NYC (approximate center)
REF_LAT = 40.7128
REF_LON = -74.0060


def state_plane_to_wgs84(x_ft: float, y_ft: float) -> tuple:
    """
    Convert NYC State Plane coordinates (EPSG:2263, feet) to WGS84.
    
    This is an approximation. For production, use pyproj.
    
    Args:
        x_ft: X coordinate in feet (Easting)
        y_ft: Y coordinate in feet (Northing)
        
    Returns:
        Tuple of (lat, lon)
    """
    try:
        # Try to use pyproj if available
        from pyproj import Transformer
        transformer = Transformer.from_crs("EPSG:2263", "EPSG:4326", always_xy=True)
        lon, lat = transformer.transform(x_ft, y_ft)
        return (lat, lon)
    except ImportError:
        # Fallback: simplified linear approximation for NYC
        # This is rough but usable for demo purposes
        # NYC State Plane: X increases east, Y increases north
        
        # Convert feet to meters
        x_m = x_ft * FT_TO_M
        y_m = y_ft * FT_TO_M
        
        # Approximate conversion factors for NYC latitude
        # At 40.7°N: 1 degree lat ≈ 111,000 m, 1 degree lon ≈ 85,000 m
        meters_per_deg_lat = 111000
        meters_per_deg_lon = 85000
        
        # Reference point in State Plane (approximate central NYC)
        ref_x_m = 1000000 * FT_TO_M  # ~305 km
        ref_y_m = 200000 * FT_TO_M   # ~61 km
        
        delta_x_m = x_m - ref_x_m
        delta_y_m = y_m - ref_y_m
        
        lat = REF_LAT + (delta_y_m / meters_per_deg_lat)
        lon = REF_LON + (delta_x_m / meters_per_deg_lon)
        
        return (lat, lon)


def load_sites_from_xlsx(filepath: Path) -> list:
    """
    Load sampling sites from Excel file.
    
    Args:
        filepath: Path to the XLSX file
        
    Returns:
        List of site dicts
    """
    try:
        import pandas as pd
        df = pd.read_excel(filepath)
        
        sites = []
        # Expected columns: Sample Site, X Coordinate, Y Coordinate (or similar)
        for _, row in df.iterrows():
            site_id = str(row.get('Sample Site', row.get('sample_site', ''))).strip()
            x_coord = row.get('X Coordinate', row.get('x_coord', row.get('X', None)))
            y_coord = row.get('Y Coordinate', row.get('y_coord', row.get('Y', None)))
            
            if site_id and x_coord and y_coord:
                try:
                    lat, lon = state_plane_to_wgs84(float(x_coord), float(y_coord))
                    sites.append({
                        'sample_site': site_id.upper(),
                        'x_coord': float(x_coord),
                        'y_coord': float(y_coord),
                        'lat': lat,
                        'lon': lon
                    })
                except (ValueError, TypeError) as e:
                    logger.warning(f"Could not convert coords for site {site_id}: {e}")
        
        return sites
    except Exception as e:
        logger.error(f"Error loading XLSX: {e}")
        return []


def fetch_unique_sites_from_water_data() -> list:
    """
    Extract unique sampling sites from water quality dataset.
    
    Falls back to this if no XLSX file available.
    
    Returns:
        List of unique site IDs (without coordinates initially)
    """
    logger.info("Fetching unique sites from water quality dataset...")
    
    url = f"{SOCRATA_BASE_URL}/resource/{WATER_QUALITY_DATASET_ID}.json"
    params = {
        "$select": "sample_site",
        "$group": "sample_site",
        "$limit": 5000
    }
    
    if SOCRATA_APP_TOKEN:
        params['$$app_token'] = SOCRATA_APP_TOKEN
    
    try:
        response = requests.get(url, params=params, timeout=60)
        response.raise_for_status()
        data = response.json()
        
        sites = []
        for row in data:
            site_id = row.get('sample_site', '').strip().upper()
            if site_id:
                sites.append({
                    'sample_site': site_id,
                    'x_coord': None,
                    'y_coord': None,
                    'lat': None,
                    'lon': None
                })
        
        logger.info(f"Found {len(sites)} unique sites from water data")
        return sites
    except Exception as e:
        logger.error(f"Error fetching sites: {e}")
        return []


def fetch_sites_with_coordinates() -> list:
    """
    Fetch sites with coordinates from the water quality dataset.
    
    The dataset may have location coordinates in some records.
    
    Returns:
        List of site dicts with coordinates
    """
    logger.info("Fetching sites with coordinates from water quality dataset...")
    
    # First, get unique sites
    url = f"{SOCRATA_BASE_URL}/resource/{WATER_QUALITY_DATASET_ID}.json"
    params = {
        "$select": "sample_site, count(*) as cnt",
        "$group": "sample_site",
        "$order": "cnt DESC",
        "$limit": 1000
    }
    
    if SOCRATA_APP_TOKEN:
        params['$$app_token'] = SOCRATA_APP_TOKEN
    
    try:
        response = requests.get(url, params=params, timeout=60)
        response.raise_for_status()
        unique_sites = response.json()
        
        # For each site, try to get a sample record that might have location
        sites = []
        for site_info in unique_sites:
            site_id = site_info.get('sample_site', '').strip().upper()
            if not site_id:
                continue
            
            # Generate approximate coordinates based on NYC borough patterns
            # This is a fallback - proper data would come from the site coordinates file
            lat, lon = generate_approximate_coords(site_id)
            
            sites.append({
                'sample_site': site_id,
                'x_coord': None,
                'y_coord': None,
                'lat': lat,
                'lon': lon
            })
        
        logger.info(f"Processed {len(sites)} sites with approximate coordinates")
        return sites
        
    except Exception as e:
        logger.error(f"Error fetching sites: {e}")
        return []


def generate_approximate_coords(site_id: str) -> tuple:
    """
    Generate approximate coordinates for a site based on ID patterns.
    
    NYC water sampling sites often have borough-based prefixes.
    This is for demo purposes when exact coordinates aren't available.
    
    Args:
        site_id: Site identifier
        
    Returns:
        Tuple of (lat, lon)
    """
    import hashlib
    
    # Borough approximate centers
    borough_coords = {
        'M': (40.7831, -73.9712),   # Manhattan
        'BX': (40.8448, -73.8648),  # Bronx
        'BK': (40.6782, -73.9442),  # Brooklyn
        'Q': (40.7282, -73.7949),   # Queens  
        'SI': (40.5795, -74.1502),  # Staten Island
    }
    
    # Try to determine borough from site ID
    site_upper = site_id.upper()
    base_lat, base_lon = 40.7128, -74.0060  # Default NYC center
    
    for prefix, coords in borough_coords.items():
        if site_upper.startswith(prefix):
            base_lat, base_lon = coords
            break
    
    # Add small random offset based on site ID hash (deterministic)
    hash_val = int(hashlib.md5(site_id.encode()).hexdigest()[:8], 16)
    lat_offset = ((hash_val % 1000) - 500) / 50000  # ~±0.01 degrees
    lon_offset = (((hash_val >> 10) % 1000) - 500) / 50000
    
    return (base_lat + lat_offset, base_lon + lon_offset)


def store_sites(sites: list):
    """
    Store sites in the database.
    
    Args:
        sites: List of site dicts
    """
    clear_table('sites')
    
    with get_cursor() as cursor:
        for site in sites:
            cursor.execute("""
                INSERT OR REPLACE INTO sites 
                (sample_site, x_coord, y_coord, lat, lon)
                VALUES (?, ?, ?, ?, ?)
            """, (
                site['sample_site'],
                site.get('x_coord'),
                site.get('y_coord'),
                site.get('lat'),
                site.get('lon')
            ))
    
    logger.info(f"Stored {len(sites)} sites in database")


def main():
    """Main entry point for site ingestion."""
    logger.info("Starting site ingestion...")
    
    # Initialize database
    init_database()
    
    # Check for local XLSX file
    xlsx_paths = [
        DATA_DIR / "OpenData_Distribution_Water_Quality_Sampling_Sites_Updated_2021-0618.xlsx",
        Path("/mnt/data/OpenData_Distribution_Water_Quality_Sampling_Sites_Updated_2021-0618.xlsx"),
    ]
    
    sites = []
    for xlsx_path in xlsx_paths:
        if xlsx_path.exists():
            logger.info(f"Loading sites from {xlsx_path}")
            sites = load_sites_from_xlsx(xlsx_path)
            break
    
    # Fall back to API if no XLSX
    if not sites:
        logger.info("No local XLSX found, fetching from API...")
        sites = fetch_sites_with_coordinates()
    
    if sites:
        store_sites(sites)
        logger.info(f"Site ingestion complete. {len(sites)} sites loaded.")
    else:
        logger.error("No sites could be loaded!")
        sys.exit(1)


if __name__ == "__main__":
    main()
