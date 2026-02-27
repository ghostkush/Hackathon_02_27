"""
Ingest water quality samples from NYC Open Data.

Source: Drinking Water Quality Distribution Monitoring Data (Socrata ID: bkwf-xfky)

Fetches water quality measurements, parses censored values, and stores in SQLite.
"""
import sys
import logging
from pathlib import Path
from datetime import datetime, timedelta

# Add parent to path for imports
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import requests

from app.db import init_database, get_cursor, clear_table
from app.config import SOCRATA_BASE_URL, WATER_QUALITY_DATASET_ID, SOCRATA_APP_TOKEN
from app.parsing import parse_water_value, clean_site_id, parse_date

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Batch size for fetching data
BATCH_SIZE = 10000
MAX_RECORDS = 100000  # Limit total records for demo


def fetch_water_data_batch(offset: int = 0, limit: int = BATCH_SIZE) -> list:
    """
    Fetch a batch of water quality data from Socrata.
    
    Args:
        offset: Starting record offset
        limit: Number of records to fetch
        
    Returns:
        List of sample records
    """
    url = f"{SOCRATA_BASE_URL}/resource/{WATER_QUALITY_DATASET_ID}.json"
    params = {
        "$limit": limit,
        "$offset": offset,
        "$order": "sample_date DESC"
    }
    
    if SOCRATA_APP_TOKEN:
        params['$$app_token'] = SOCRATA_APP_TOKEN
    
    try:
        response = requests.get(url, params=params, timeout=120)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        logger.error(f"Error fetching water data (offset={offset}): {e}")
        return []


def fetch_recent_water_data(days: int = 365) -> list:
    """
    Fetch water quality data from the last N days.
    
    Args:
        days: Number of days to look back
        
    Returns:
        List of sample records
    """
    start_date = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%dT00:00:00')
    
    url = f"{SOCRATA_BASE_URL}/resource/{WATER_QUALITY_DATASET_ID}.json"
    params = {
        "$where": f"sample_date >= '{start_date}'",
        "$limit": MAX_RECORDS,
        "$order": "sample_date DESC"
    }
    
    if SOCRATA_APP_TOKEN:
        params['$$app_token'] = SOCRATA_APP_TOKEN
    
    try:
        logger.info(f"Fetching water data since {start_date}...")
        response = requests.get(url, params=params, timeout=180)
        response.raise_for_status()
        data = response.json()
        logger.info(f"Fetched {len(data)} records")
        return data
    except requests.exceptions.RequestException as e:
        logger.error(f"Error fetching recent water data: {e}")
        return []


def fetch_all_water_data() -> list:
    """
    Fetch all available water quality data in batches.
    
    Returns:
        List of all sample records
    """
    all_records = []
    offset = 0
    
    while offset < MAX_RECORDS:
        logger.info(f"Fetching batch at offset {offset}...")
        batch = fetch_water_data_batch(offset=offset, limit=BATCH_SIZE)
        
        if not batch:
            break
        
        all_records.extend(batch)
        
        if len(batch) < BATCH_SIZE:
            break
        
        offset += BATCH_SIZE
    
    logger.info(f"Total records fetched: {len(all_records)}")
    return all_records


def normalize_sample(raw_sample: dict) -> dict:
    """
    Normalize a raw sample record from the API.
    
    Args:
        raw_sample: Raw record from Socrata API
        
    Returns:
        Normalized sample dict ready for database
    """
    # Map API field names to our schema
    # Common field variations in the dataset
    sample_number = (
        raw_sample.get('sample_number') or
        raw_sample.get('samplenumber') or
        raw_sample.get('sample_no') or
        0
    )
    
    sample_date = parse_date(
        raw_sample.get('sample_date') or
        raw_sample.get('sampledate')
    )
    
    sample_time = str(
        raw_sample.get('sample_time') or
        raw_sample.get('sampletime') or
        ''
    ).strip()
    
    sample_site = clean_site_id(
        raw_sample.get('sample_site') or
        raw_sample.get('samplesite') or
        raw_sample.get('location')
    )
    
    sample_class = str(
        raw_sample.get('sample_class') or
        raw_sample.get('sampleclass') or
        ''
    ).strip()
    
    # Parse water quality measurements
    # Column names from NYC Open Data: residual_free_chlorine_mg_l, turbidity_ntu, etc.
    residual_free_chlorine = parse_water_value(
        raw_sample.get('residual_free_chlorine_mg_l') or
        raw_sample.get('residual_free_chlorine') or
        raw_sample.get('residualfreechlorine') or
        raw_sample.get('free_chlorine') or
        raw_sample.get('chlorine_residual')
    )
    
    turbidity = parse_water_value(
        raw_sample.get('turbidity_ntu') or
        raw_sample.get('turbidity')
    )
    
    fluoride = parse_water_value(
        raw_sample.get('fluoride_mg_l') or
        raw_sample.get('fluoride')
    )
    
    coliform_mpn = parse_water_value(
        raw_sample.get('coliform_quanti_tray_mpn_100ml') or
        raw_sample.get('coliform_cfus_100ml') or
        raw_sample.get('coliform_mpn') or
        raw_sample.get('coliform') or
        raw_sample.get('total_coliform')
    )
    
    e_coli_mpn = parse_water_value(
        raw_sample.get('e_coli_quanti_tray_mpn_100ml') or
        raw_sample.get('e_coli_cfus_100ml') or
        raw_sample.get('e_coli_mpn') or
        raw_sample.get('e_coli') or
        raw_sample.get('ecoli')
    )
    
    return {
        'sample_number': int(sample_number) if sample_number else 0,
        'sample_date': sample_date,
        'sample_time': sample_time,
        'sample_site': sample_site,
        'sample_class': sample_class,
        'residual_free_chlorine': residual_free_chlorine,
        'turbidity': turbidity,
        'fluoride': fluoride,
        'coliform_mpn': coliform_mpn,
        'e_coli_mpn': e_coli_mpn
    }


def store_samples(samples: list):
    """
    Store water samples in the database.
    
    Args:
        samples: List of normalized sample dicts
    """
    clear_table('water_samples')
    
    valid_count = 0
    with get_cursor() as cursor:
        for sample in samples:
            # Skip samples without site or date
            if not sample['sample_site'] or not sample['sample_date']:
                continue
            
            cursor.execute("""
                INSERT INTO water_samples 
                (sample_number, sample_date, sample_time, sample_site, sample_class,
                 residual_free_chlorine, turbidity, fluoride, coliform_mpn, e_coli_mpn)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                sample['sample_number'],
                sample['sample_date'],
                sample['sample_time'],
                sample['sample_site'],
                sample['sample_class'],
                sample['residual_free_chlorine'],
                sample['turbidity'],
                sample['fluoride'],
                sample['coliform_mpn'],
                sample['e_coli_mpn']
            ))
            valid_count += 1
    
    logger.info(f"Stored {valid_count} valid samples in database")


def main():
    """Main entry point for water data ingestion."""
    logger.info("Starting water quality data ingestion...")
    
    # Initialize database
    init_database()
    
    # Try recent data first (last 2 years for good coverage)
    raw_samples = fetch_recent_water_data(days=730)
    
    # Fall back to batch fetch if recent query fails
    if not raw_samples:
        logger.info("Recent data fetch failed, trying batch fetch...")
        raw_samples = fetch_all_water_data()
    
    if not raw_samples:
        logger.error("No water quality data fetched!")
        sys.exit(1)
    
    # Normalize samples
    logger.info("Normalizing samples...")
    samples = [normalize_sample(s) for s in raw_samples]
    
    # Store in database
    store_samples(samples)
    
    # Log summary
    with get_cursor() as cursor:
        cursor.execute("SELECT COUNT(*) as cnt FROM water_samples")
        count = cursor.fetchone()['cnt']
        
        cursor.execute("SELECT MIN(sample_date) as min_date, MAX(sample_date) as max_date FROM water_samples")
        dates = cursor.fetchone()
        
    logger.info(f"Water ingestion complete.")
    logger.info(f"  Total samples: {count}")
    logger.info(f"  Date range: {dates['min_date']} to {dates['max_date']}")


if __name__ == "__main__":
    main()
