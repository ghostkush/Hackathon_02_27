"""
Build ZIP summary table with precomputed scores.

Computes water quality scores for all ZIP codes and stores
them in the zip_summary table for fast API access.
"""
import sys
import json
import logging
from pathlib import Path
from datetime import datetime

# Add parent to path for imports
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.db import init_database, get_cursor, clear_table
from app.scoring import get_water_quality_for_zip
from app.mapping import get_sites_for_zip

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def build_all_summaries():
    """
    Compute and store water quality summaries for all ZIP codes.
    """
    logger.info("Building ZIP summaries...")
    
    # Get all ZIP codes
    with get_cursor() as cursor:
        cursor.execute("SELECT zip FROM zips")
        all_zips = [row['zip'] for row in cursor.fetchall()]
    
    if not all_zips:
        logger.error("No ZIP codes found! Run ingest_zips.py first.")
        sys.exit(1)
    
    logger.info(f"Computing summaries for {len(all_zips)} ZIP codes...")
    
    # Clear existing summaries
    clear_table('zip_summary')
    
    # Process each ZIP
    success_count = 0
    error_count = 0
    updated_at = datetime.now().isoformat()
    
    for i, zip_code in enumerate(all_zips):
        if (i + 1) % 50 == 0:
            logger.info(f"Progress: {i + 1}/{len(all_zips)} ZIP codes processed")
        
        try:
            # Get water quality assessment
            assessment = get_water_quality_for_zip(zip_code)
            
            if assessment:
                # Store summary
                with get_cursor() as cursor:
                    cursor.execute("""
                        INSERT INTO zip_summary 
                        (zip, score, confidence, used_days, as_of_start, as_of_end,
                         metrics_json, recommendations_json, sample_count_total, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        zip_code,
                        assessment['score'],
                        assessment['confidence'],
                        assessment['window']['used_days'],
                        assessment['as_of']['start'],
                        assessment['as_of']['end'],
                        json.dumps(assessment['metrics']),
                        json.dumps(assessment['recommendations']),
                        assessment['metrics']['sample_count_total'],
                        updated_at
                    ))
                
                success_count += 1
            else:
                logger.debug(f"No data for ZIP {zip_code}")
                error_count += 1
                
        except Exception as e:
            logger.warning(f"Error processing ZIP {zip_code}: {e}")
            error_count += 1
    
    logger.info(f"Summary building complete:")
    logger.info(f"  Successful: {success_count}")
    logger.info(f"  No data/errors: {error_count}")
    
    # Log score distribution
    with get_cursor() as cursor:
        cursor.execute("""
            SELECT 
                COUNT(*) as total,
                AVG(score) as avg_score,
                MIN(score) as min_score,
                MAX(score) as max_score,
                SUM(CASE WHEN confidence = 'high' THEN 1 ELSE 0 END) as high_conf,
                SUM(CASE WHEN confidence = 'medium' THEN 1 ELSE 0 END) as med_conf,
                SUM(CASE WHEN confidence = 'low' THEN 1 ELSE 0 END) as low_conf
            FROM zip_summary
        """)
        stats = cursor.fetchone()
    
    if stats['total'] > 0:
        logger.info(f"Score statistics:")
        logger.info(f"  Total ZIPs with data: {stats['total']}")
        logger.info(f"  Average score: {stats['avg_score']:.1f}")
        logger.info(f"  Score range: {stats['min_score']} - {stats['max_score']}")
        logger.info(f"  Confidence: High={stats['high_conf']}, Medium={stats['med_conf']}, Low={stats['low_conf']}")


def main():
    """Main entry point."""
    init_database()
    build_all_summaries()
    logger.info("ZIP summary building complete.")


if __name__ == "__main__":
    main()
