"""
Water quality scoring and recommendation engine.
"""
import json
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any

from app.db import get_cursor
from app.config import (
    PREFERRED_WINDOW_DAYS, MIN_SAMPLES_30D, FALLBACK_WINDOW_DAYS,
    MAX_FALLBACK_ROWS, SCORE_PENALTIES, CONFIDENCE_HIGH_MAX_DAYS,
    CONFIDENCE_HIGH_MIN_SAMPLES, CONFIDENCE_MEDIUM_MAX_DAYS,
    CONFIDENCE_MEDIUM_MIN_SAMPLES, STALE_DATA_PENALTY_MEDIUM,
    STALE_DATA_PENALTY_LOW
)
from app.mapping import get_sites_for_zip

logger = logging.getLogger(__name__)


def get_samples_for_sites(
    site_ids: List[str],
    start_date: str,
    end_date: str
) -> List[Dict]:
    """
    Fetch water samples for given sites within date range.
    
    Args:
        site_ids: List of sample site IDs
        start_date: Start date YYYY-MM-DD
        end_date: End date YYYY-MM-DD
        
    Returns:
        List of sample records
    """
    if not site_ids:
        return []
    
    placeholders = ','.join('?' * len(site_ids))
    with get_cursor() as cursor:
        cursor.execute(f"""
            SELECT sample_number, sample_date, sample_site,
                   residual_free_chlorine, turbidity, fluoride,
                   coliform_mpn, e_coli_mpn
            FROM water_samples
            WHERE sample_site IN ({placeholders})
              AND sample_date >= ? AND sample_date <= ?
            ORDER BY sample_date DESC
        """, (*site_ids, start_date, end_date))
        return [dict(row) for row in cursor.fetchall()]


def get_latest_samples_for_sites(site_ids: List[str], limit: int) -> List[Dict]:
    """
    Get the latest N samples for given sites (fallback query).
    
    Args:
        site_ids: List of sample site IDs
        limit: Maximum number of samples
        
    Returns:
        List of sample records
    """
    if not site_ids:
        return []
    
    placeholders = ','.join('?' * len(site_ids))
    with get_cursor() as cursor:
        cursor.execute(f"""
            SELECT sample_number, sample_date, sample_site,
                   residual_free_chlorine, turbidity, fluoride,
                   coliform_mpn, e_coli_mpn
            FROM water_samples
            WHERE sample_site IN ({placeholders})
            ORDER BY sample_date DESC
            LIMIT ?
        """, (*site_ids, limit))
        return [dict(row) for row in cursor.fetchall()]


def compute_metrics(samples: List[Dict]) -> Dict[str, Dict]:
    """
    Compute aggregated metrics from water samples.
    
    Args:
        samples: List of sample records
        
    Returns:
        Dict of metric names to their stats (mean, min, max, n)
    """
    metrics = {
        'turbidity': [],
        'residual_free_chlorine': [],
        'fluoride': [],
        'coliform_mpn': [],
        'e_coli_mpn': []
    }
    
    # Collect non-null values
    for sample in samples:
        for metric in metrics:
            value = sample.get(metric)
            if value is not None:
                metrics[metric].append(value)
    
    # Compute stats
    result = {}
    for metric, values in metrics.items():
        if values:
            result[metric] = {
                'mean': round(sum(values) / len(values), 4),
                'min': round(min(values), 4),
                'max': round(max(values), 4),
                'n': len(values)
            }
        else:
            result[metric] = {
                'mean': None,
                'min': None,
                'max': None,
                'n': 0
            }
    
    result['sample_count_total'] = len(samples)
    return result


def determine_confidence(used_days: int, sample_count: int) -> str:
    """
    Determine confidence level based on data recency and volume.
    
    Args:
        used_days: Number of days in the window used
        sample_count: Total number of samples
        
    Returns:
        "high", "medium", or "low"
    """
    if used_days <= CONFIDENCE_HIGH_MAX_DAYS and sample_count >= CONFIDENCE_HIGH_MIN_SAMPLES:
        return "high"
    elif used_days <= CONFIDENCE_MEDIUM_MAX_DAYS and sample_count >= CONFIDENCE_MEDIUM_MIN_SAMPLES:
        return "medium"
    else:
        return "low"


def compute_score(metrics: Dict, used_days: int, sample_count: int) -> int:
    """
    Compute water quality score from metrics.
    
    Starting at 100, applies penalties for concerning values.
    
    Args:
        metrics: Computed metrics dict
        used_days: Days in the window used
        sample_count: Total samples
        
    Returns:
        Integer score 0-100
    """
    score = 100
    
    # E. coli penalties
    e_coli = metrics.get('e_coli_mpn', {})
    e_coli_max = e_coli.get('max')
    e_coli_mean = e_coli.get('mean')
    
    if e_coli_max is not None and e_coli_max >= SCORE_PENALTIES['e_coli_max_critical']['threshold']:
        score -= SCORE_PENALTIES['e_coli_max_critical']['penalty']
    elif e_coli_mean is not None and e_coli_mean >= SCORE_PENALTIES['e_coli_mean_warning']['threshold']:
        score -= SCORE_PENALTIES['e_coli_mean_warning']['penalty']
    
    # Coliform penalties
    coliform = metrics.get('coliform_mpn', {})
    coliform_max = coliform.get('max')
    coliform_mean = coliform.get('mean')
    
    if coliform_max is not None and coliform_max >= SCORE_PENALTIES['coliform_max_critical']['threshold']:
        score -= SCORE_PENALTIES['coliform_max_critical']['penalty']
    elif coliform_mean is not None and coliform_mean >= SCORE_PENALTIES['coliform_mean_warning']['threshold']:
        score -= SCORE_PENALTIES['coliform_mean_warning']['penalty']
    
    # Turbidity penalties
    turbidity = metrics.get('turbidity', {})
    turbidity_max = turbidity.get('max')
    turbidity_mean = turbidity.get('mean')
    
    if turbidity_max is not None and turbidity_max >= SCORE_PENALTIES['turbidity_max_critical']['threshold']:
        score -= SCORE_PENALTIES['turbidity_max_critical']['penalty']
    elif turbidity_mean is not None and turbidity_mean >= SCORE_PENALTIES['turbidity_mean_warning']['threshold']:
        score -= SCORE_PENALTIES['turbidity_mean_warning']['penalty']
    
    # Chlorine penalties
    chlorine = metrics.get('residual_free_chlorine', {})
    chlorine_mean = chlorine.get('mean')
    
    if chlorine_mean is not None and chlorine_mean < SCORE_PENALTIES['chlorine_low']['threshold']:
        score -= SCORE_PENALTIES['chlorine_low']['penalty']
    
    # Stale data penalty
    confidence = determine_confidence(used_days, sample_count)
    if confidence == "medium":
        score -= STALE_DATA_PENALTY_MEDIUM
    elif confidence == "low":
        score -= STALE_DATA_PENALTY_LOW
    
    # Clamp score
    return max(0, min(100, score))


def generate_recommendations(score: int, metrics: Dict) -> List[str]:
    """
    Generate recommendations based on score and metrics.
    
    Args:
        score: Computed quality score
        metrics: Computed metrics dict
        
    Returns:
        List of recommendation strings
    """
    recommendations = []
    
    # Good score message
    if score >= 85:
        recommendations.append("Generally good based on recent monitoring data.")
    
    # E. coli warning
    e_coli = metrics.get('e_coli_mpn', {})
    if e_coli.get('max') is not None and e_coli['max'] >= 1:
        recommendations.append(
            "Consider using boiled/filtered water until you can verify conditions; "
            "consult official NYC DEP advisories."
        )
    
    # Chlorine warning
    chlorine = metrics.get('residual_free_chlorine', {})
    if chlorine.get('mean') is not None and chlorine['mean'] < 0.2:
        recommendations.append(
            "If water tastes off, consider a carbon filter; "
            "low residual can affect taste/odor."
        )
    
    # Turbidity warning
    turbidity = metrics.get('turbidity', {})
    if turbidity.get('max') is not None and turbidity['max'] >= 1.0:
        recommendations.append(
            "Run tap for 30 seconds; consider a basic sediment/carbon filter if persistent."
        )
    
    # Always add disclaimer
    recommendations.append(
        "This score uses NYC distribution monitoring sites, not building plumbing."
    )
    
    return recommendations


def get_water_quality_for_zip(zip_code: str) -> Optional[Dict[str, Any]]:
    """
    Get complete water quality assessment for a ZIP code.
    
    Uses 30-day window if sufficient samples, otherwise falls back
    to larger windows.
    
    Args:
        zip_code: NYC ZIP code
        
    Returns:
        Complete assessment dict or None if no data
    """
    # Get mapped sites for this ZIP
    site_mappings = get_sites_for_zip(zip_code)
    if not site_mappings:
        return None
    
    site_ids = [s['sample_site'] for s in site_mappings]
    today = datetime.now().date()
    notes = []
    
    # Try 30-day window first
    start_30d = (today - timedelta(days=PREFERRED_WINDOW_DAYS)).isoformat()
    end_date = today.isoformat()
    
    samples = get_samples_for_sites(site_ids, start_30d, end_date)
    used_days = PREFERRED_WINDOW_DAYS
    
    if len(samples) < MIN_SAMPLES_30D:
        notes.append(f"Insufficient samples in 30-day window ({len(samples)} found, need {MIN_SAMPLES_30D}).")
        
        # Try 180-day fallback
        start_180d = (today - timedelta(days=FALLBACK_WINDOW_DAYS)).isoformat()
        samples = get_samples_for_sites(site_ids, start_180d, end_date)
        used_days = FALLBACK_WINDOW_DAYS
        
        if len(samples) < MIN_SAMPLES_30D:
            notes.append(f"Using latest available data (up to {MAX_FALLBACK_ROWS} samples).")
            samples = get_latest_samples_for_sites(site_ids, MAX_FALLBACK_ROWS)
            
            if samples:
                # Calculate actual days covered
                dates = [s['sample_date'] for s in samples if s['sample_date']]
                if dates:
                    oldest = min(dates)
                    newest = max(dates)
                    oldest_date = datetime.strptime(oldest, '%Y-%m-%d').date()
                    newest_date = datetime.strptime(newest, '%Y-%m-%d').date()
                    used_days = (newest_date - oldest_date).days + 1
    
    if not samples:
        return None
    
    # Compute date range
    dates = [s['sample_date'] for s in samples if s['sample_date']]
    if dates:
        as_of_start = min(dates)
        as_of_end = max(dates)
    else:
        as_of_start = as_of_end = today.isoformat()
    
    # Compute metrics
    metrics = compute_metrics(samples)
    sample_count = metrics['sample_count_total']
    
    # Compute score and confidence
    score = compute_score(metrics, used_days, sample_count)
    confidence = determine_confidence(used_days, sample_count)
    
    # Generate recommendations
    recommendations = generate_recommendations(score, metrics)
    
    # Format sites used
    sites_used = [
        {
            'sample_site': s['sample_site'],
            'distance_km': s['distance_km'],
            'weight': s['weight']
        }
        for s in site_mappings
    ]
    
    return {
        'zip': zip_code,
        'score': score,
        'confidence': confidence,
        'window': {
            'preferred_days': PREFERRED_WINDOW_DAYS,
            'used_days': used_days,
            'min_samples_30d': MIN_SAMPLES_30D
        },
        'as_of': {
            'start': as_of_start,
            'end': as_of_end
        },
        'sites_used': sites_used,
        'metrics': {
            'turbidity': metrics['turbidity'],
            'residual_free_chlorine': metrics['residual_free_chlorine'],
            'fluoride': metrics['fluoride'],
            'coliform_mpn': metrics['coliform_mpn'],
            'e_coli_mpn': metrics['e_coli_mpn'],
            'sample_count_total': sample_count
        },
        'recommendations': recommendations,
        'notes': notes
    }


def get_cached_summary(zip_code: str) -> Optional[Dict]:
    """
    Get precomputed summary from zip_summary table.
    
    Args:
        zip_code: NYC ZIP code
        
    Returns:
        Cached summary dict or None
    """
    with get_cursor() as cursor:
        cursor.execute("""
            SELECT * FROM zip_summary WHERE zip = ?
        """, (zip_code,))
        row = cursor.fetchone()
        
        if row:
            return {
                'zip': row['zip'],
                'score': row['score'],
                'confidence': row['confidence'],
                'window': {
                    'preferred_days': PREFERRED_WINDOW_DAYS,
                    'used_days': row['used_days'],
                    'min_samples_30d': MIN_SAMPLES_30D
                },
                'as_of': {
                    'start': row['as_of_start'],
                    'end': row['as_of_end']
                },
                'sites_used': [],  # Not cached, would need separate query
                'metrics': json.loads(row['metrics_json']) if row['metrics_json'] else {},
                'recommendations': json.loads(row['recommendations_json']) if row['recommendations_json'] else [],
                'notes': [f"Cached data from {row['updated_at']}"]
            }
        return None
