"""
Ingest NYC MODZCTA (Modified ZIP Code Tabulation Areas) data.

Source: NYC Open Data - MODZCTA dataset (Socrata ID: pri4-ifjk)

Computes polygon centroids for each ZIP code and stores them.
"""
import sys
import json
import logging
from pathlib import Path

# Add parent to path for imports
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import requests

from app.db import init_database, get_cursor, clear_table
from app.config import SOCRATA_BASE_URL, MODZCTA_DATASET_ID, SOCRATA_APP_TOKEN

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def compute_polygon_centroid(coordinates: list) -> tuple:
    """
    Compute the centroid of a polygon or multipolygon.
    
    Uses simple average of all coordinate points.
    For production, use Shapely for proper centroid calculation.
    
    Args:
        coordinates: GeoJSON coordinates array
        
    Returns:
        Tuple of (lat, lon)
    """
    all_lons = []
    all_lats = []
    
    def extract_coords(coords):
        """Recursively extract coordinates from nested arrays."""
        if isinstance(coords, list):
            if len(coords) >= 2 and isinstance(coords[0], (int, float)):
                # This is a coordinate pair [lon, lat]
                all_lons.append(coords[0])
                all_lats.append(coords[1])
            else:
                for item in coords:
                    extract_coords(item)
    
    extract_coords(coordinates)
    
    if all_lons and all_lats:
        return (sum(all_lats) / len(all_lats), sum(all_lons) / len(all_lons))
    return (None, None)


def compute_proper_centroid(geometry: dict) -> tuple:
    """
    Compute centroid using Shapely if available.
    
    Args:
        geometry: GeoJSON geometry dict
        
    Returns:
        Tuple of (lat, lon)
    """
    try:
        from shapely.geometry import shape
        geom = shape(geometry)
        centroid = geom.centroid
        return (centroid.y, centroid.x)  # lat, lon
    except ImportError:
        # Fall back to simple average
        return compute_polygon_centroid(geometry.get('coordinates', []))
    except Exception as e:
        logger.warning(f"Shapely centroid error: {e}")
        return compute_polygon_centroid(geometry.get('coordinates', []))


def fetch_modzcta_data() -> list:
    """
    Fetch MODZCTA polygon data from NYC Open Data.
    
    Returns:
        List of ZIP records with geometry
    """
    logger.info("Fetching MODZCTA data from NYC Open Data...")
    
    # Use GeoJSON endpoint
    url = f"{SOCRATA_BASE_URL}/resource/{MODZCTA_DATASET_ID}.geojson"
    params = {"$limit": 500}
    
    if SOCRATA_APP_TOKEN:
        params['$$app_token'] = SOCRATA_APP_TOKEN
    
    try:
        response = requests.get(url, params=params, timeout=120)
        response.raise_for_status()
        geojson = response.json()
        
        features = geojson.get('features', [])
        logger.info(f"Fetched {len(features)} MODZCTA features")
        return features
        
    except requests.exceptions.RequestException as e:
        logger.error(f"Error fetching MODZCTA data: {e}")
        
        # Try JSON endpoint as fallback
        logger.info("Trying JSON endpoint as fallback...")
        try:
            url = f"{SOCRATA_BASE_URL}/resource/{MODZCTA_DATASET_ID}.json"
            params['$limit'] = 500
            response = requests.get(url, params=params, timeout=120)
            response.raise_for_status()
            return response.json()
        except Exception as e2:
            logger.error(f"Fallback also failed: {e2}")
            return []


def extract_zip_from_feature(feature: dict) -> dict:
    """
    Extract ZIP code and compute centroid from a GeoJSON feature.
    
    Args:
        feature: GeoJSON feature dict
        
    Returns:
        Dict with zip, centroid_lat, centroid_lon
    """
    properties = feature.get('properties', feature)
    geometry = feature.get('geometry')
    
    # Try different field names for ZIP code
    zip_code = (
        properties.get('modzcta') or 
        properties.get('MODZCTA') or
        properties.get('zcta') or
        properties.get('ZCTA') or
        properties.get('zipcode') or
        properties.get('label') or
        ''
    )
    
    # Clean ZIP code
    zip_code = str(zip_code).strip()
    if not zip_code or not zip_code.isdigit():
        return None
    
    # Compute centroid
    if geometry:
        lat, lon = compute_proper_centroid(geometry)
    else:
        # Try to get coordinates directly from properties
        lat = properties.get('latitude') or properties.get('lat')
        lon = properties.get('longitude') or properties.get('lon') or properties.get('long')
        
        if lat and lon:
            lat, lon = float(lat), float(lon)
        else:
            lat, lon = None, None
    
    if lat is None or lon is None:
        logger.warning(f"Could not compute centroid for ZIP {zip_code}")
        return None
    
    return {
        'zip': zip_code,
        'centroid_lat': lat,
        'centroid_lon': lon
    }


def store_zips(zips: list):
    """
    Store ZIP codes in the database.
    
    Args:
        zips: List of ZIP dicts
    """
    clear_table('zips')
    
    with get_cursor() as cursor:
        for z in zips:
            cursor.execute("""
                INSERT OR REPLACE INTO zips 
                (zip, centroid_lat, centroid_lon)
                VALUES (?, ?, ?)
            """, (z['zip'], z['centroid_lat'], z['centroid_lon']))
    
    logger.info(f"Stored {len(zips)} ZIP codes in database")


def main():
    """Main entry point for ZIP ingestion."""
    logger.info("Starting ZIP code ingestion...")
    
    # Initialize database
    init_database()
    
    # Fetch MODZCTA data
    features = fetch_modzcta_data()
    
    if not features:
        logger.error("No MODZCTA data fetched!")
        sys.exit(1)
    
    # Extract ZIP codes and centroids
    zips = []
    for feature in features:
        zip_data = extract_zip_from_feature(feature)
        if zip_data:
            zips.append(zip_data)
    
    # Remove duplicates (keep first occurrence)
    seen = set()
    unique_zips = []
    for z in zips:
        if z['zip'] not in seen:
            seen.add(z['zip'])
            unique_zips.append(z)
    
    if unique_zips:
        store_zips(unique_zips)
        logger.info(f"ZIP ingestion complete. {len(unique_zips)} ZIP codes loaded.")
    else:
        logger.error("No valid ZIP codes extracted!")
        sys.exit(1)


if __name__ == "__main__":
    main()
