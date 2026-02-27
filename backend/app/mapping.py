"""
ZIP code to sampling site mapping utilities.
"""
import math
import logging
from typing import List, Dict, Tuple, Optional

from app.db import get_cursor
from app.config import K_NEAREST_SITES, DISTANCE_SMOOTHING

logger = logging.getLogger(__name__)


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Calculate the great circle distance in kilometers between two points
    on the earth (specified in decimal degrees).
    
    Args:
        lat1, lon1: First point coordinates
        lat2, lon2: Second point coordinates
        
    Returns:
        Distance in kilometers
    """
    R = 6371.0  # Earth's radius in km
    
    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    delta_lat = math.radians(lat2 - lat1)
    delta_lon = math.radians(lon2 - lon1)
    
    a = (math.sin(delta_lat / 2) ** 2 + 
         math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(delta_lon / 2) ** 2)
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    
    return R * c


def compute_idw_weight(distance_km: float) -> float:
    """
    Compute inverse distance weight.
    
    Args:
        distance_km: Distance in kilometers
        
    Returns:
        Weight value (higher for closer sites)
    """
    return 1.0 / (distance_km + DISTANCE_SMOOTHING)


def get_all_sites() -> List[Dict]:
    """
    Get all sampling sites with coordinates.
    
    Returns:
        List of site dicts with sample_site, lat, lon
    """
    with get_cursor() as cursor:
        cursor.execute("""
            SELECT sample_site, lat, lon 
            FROM sites 
            WHERE lat IS NOT NULL AND lon IS NOT NULL
        """)
        return [dict(row) for row in cursor.fetchall()]


def get_all_zips() -> List[Dict]:
    """
    Get all ZIP codes with centroids.
    
    Returns:
        List of zip dicts with zip, centroid_lat, centroid_lon
    """
    with get_cursor() as cursor:
        cursor.execute("""
            SELECT zip, centroid_lat, centroid_lon 
            FROM zips 
            WHERE centroid_lat IS NOT NULL AND centroid_lon IS NOT NULL
        """)
        return [dict(row) for row in cursor.fetchall()]


def find_nearest_sites(
    zip_lat: float, 
    zip_lon: float, 
    sites: List[Dict], 
    k: int = K_NEAREST_SITES
) -> List[Dict]:
    """
    Find K nearest sampling sites to a ZIP centroid.
    
    Args:
        zip_lat, zip_lon: ZIP centroid coordinates
        sites: List of all sites with lat/lon
        k: Number of nearest sites to return
        
    Returns:
        List of k nearest sites with distance and weight
    """
    site_distances = []
    
    for site in sites:
        distance = haversine_km(zip_lat, zip_lon, site['lat'], site['lon'])
        weight = compute_idw_weight(distance)
        site_distances.append({
            'sample_site': site['sample_site'],
            'distance_km': round(distance, 4),
            'weight': round(weight, 4)
        })
    
    # Sort by distance and take k nearest
    site_distances.sort(key=lambda x: x['distance_km'])
    return site_distances[:k]


def get_sites_for_zip(zip_code: str) -> List[Dict]:
    """
    Get the mapped nearest sites for a ZIP code.
    
    Args:
        zip_code: NYC ZIP code
        
    Returns:
        List of site mappings with sample_site, distance_km, weight
    """
    with get_cursor() as cursor:
        cursor.execute("""
            SELECT sample_site, distance_km, weight
            FROM zip_site_map
            WHERE zip = ?
            ORDER BY distance_km
        """, (zip_code,))
        return [dict(row) for row in cursor.fetchall()]


def is_valid_nyc_zip(zip_code: str) -> bool:
    """
    Check if a ZIP code is in our NYC MODZCTA dataset.
    
    Args:
        zip_code: ZIP code to check
        
    Returns:
        True if valid NYC ZIP
    """
    with get_cursor() as cursor:
        cursor.execute("SELECT 1 FROM zips WHERE zip = ?", (zip_code,))
        return cursor.fetchone() is not None


def get_zip_centroid(zip_code: str) -> Optional[Tuple[float, float]]:
    """
    Get the centroid coordinates for a ZIP code.
    
    Args:
        zip_code: NYC ZIP code
        
    Returns:
        Tuple of (lat, lon) or None if not found
    """
    with get_cursor() as cursor:
        cursor.execute(
            "SELECT centroid_lat, centroid_lon FROM zips WHERE zip = ?",
            (zip_code,)
        )
        row = cursor.fetchone()
        if row:
            return (row['centroid_lat'], row['centroid_lon'])
        return None
