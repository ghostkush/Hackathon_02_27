"""
Build ZIP to sampling site mapping.

For each NYC ZIP code, finds the K nearest sampling sites
and computes inverse distance weights.
"""
import sys
import logging
from pathlib import Path

# Add parent to path for imports
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.db import init_database, get_cursor, clear_table
from app.config import K_NEAREST_SITES
from app.mapping import get_all_sites, get_all_zips, find_nearest_sites

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def build_zip_site_mapping():
    """
    Build the mapping from ZIP codes to nearest sampling sites.
    
    For each ZIP centroid:
    1. Find K nearest sites
    2. Compute inverse distance weights
    3. Store in zip_site_map table
    """
    logger.info("Building ZIP to site mapping...")
    
    # Get all data
    sites = get_all_sites()
    zips = get_all_zips()
    
    if not sites:
        logger.error("No sites available! Run ingest_sites.py first.")
        sys.exit(1)
    
    if not zips:
        logger.error("No ZIP codes available! Run ingest_zips.py first.")
        sys.exit(1)
    
    logger.info(f"Processing {len(zips)} ZIP codes with {len(sites)} sites...")
    
    # Clear existing mapping
    clear_table('zip_site_map')
    
    # Build mapping for each ZIP
    mappings = []
    for z in zips:
        zip_code = z['zip']
        centroid_lat = z['centroid_lat']
        centroid_lon = z['centroid_lon']
        
        if centroid_lat is None or centroid_lon is None:
            logger.warning(f"ZIP {zip_code} has no centroid, skipping")
            continue
        
        # Find nearest sites
        nearest = find_nearest_sites(
            centroid_lat, 
            centroid_lon, 
            sites, 
            k=K_NEAREST_SITES
        )
        
        for site_info in nearest:
            mappings.append({
                'zip': zip_code,
                'sample_site': site_info['sample_site'],
                'distance_km': site_info['distance_km'],
                'weight': site_info['weight']
            })
    
    # Store mappings
    with get_cursor() as cursor:
        for m in mappings:
            cursor.execute("""
                INSERT INTO zip_site_map (zip, sample_site, distance_km, weight)
                VALUES (?, ?, ?, ?)
            """, (m['zip'], m['sample_site'], m['distance_km'], m['weight']))
    
    logger.info(f"Created {len(mappings)} ZIP-site mappings")
    
    # Log some stats
    with get_cursor() as cursor:
        cursor.execute("""
            SELECT COUNT(DISTINCT zip) as zip_count, 
                   COUNT(DISTINCT sample_site) as site_count,
                   AVG(distance_km) as avg_distance
            FROM zip_site_map
        """)
        stats = cursor.fetchone()
    
    logger.info(f"Mapping stats:")
    logger.info(f"  ZIP codes covered: {stats['zip_count']}")
    logger.info(f"  Sites used: {stats['site_count']}")
    logger.info(f"  Average distance: {stats['avg_distance']:.2f} km")


def main():
    """Main entry point."""
    init_database()
    build_zip_site_mapping()
    logger.info("ZIP-site mapping complete.")


if __name__ == "__main__":
    main()
