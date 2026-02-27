"""
Parsing utilities for censored and irregular water quality values.
"""
import re
import logging
from typing import Optional

logger = logging.getLogger(__name__)

# Pattern for censored values like "<1", "<0.5", ">200.5"
CENSORED_PATTERN = re.compile(r'^([<>])\s*([\d.]+)$')

# Negative sentinel values to treat as None
SENTINEL_VALUES = {-9, -9.99, -99, -999, -9999}


def parse_water_value(raw_value) -> Optional[float]:
    """
    Parse a water quality measurement value.
    
    Rules:
    - "<X" (below detection limit) => X/2 (half detection limit)
    - ">X" (above range) => X
    - Numeric string => float
    - Blank/null/non-numeric => None
    - Negative sentinels (-9, -9.99, etc.) => None
    
    Args:
        raw_value: The raw value from the dataset (str, float, int, or None)
        
    Returns:
        Parsed float value or None if unparseable/missing
    """
    if raw_value is None:
        return None
    
    # Convert to string and strip whitespace
    if isinstance(raw_value, (int, float)):
        # Check for sentinel values
        if raw_value in SENTINEL_VALUES or raw_value < -5:
            return None
        return float(raw_value)
    
    value_str = str(raw_value).strip()
    
    # Empty string
    if not value_str:
        return None
    
    # Check for censored pattern
    match = CENSORED_PATTERN.match(value_str)
    if match:
        operator, number = match.groups()
        num_value = float(number)
        if operator == '<':
            # Below detection limit - use half
            return num_value / 2.0
        else:  # operator == '>'
            # Above range - use the value
            return num_value
    
    # Try direct numeric conversion
    try:
        num_value = float(value_str)
        # Check for sentinel values
        if num_value in SENTINEL_VALUES or num_value < -5:
            return None
        return num_value
    except ValueError:
        # Non-numeric value
        logger.debug(f"Could not parse value: {raw_value}")
        return None


def clean_site_id(site_id) -> Optional[str]:
    """
    Clean and normalize a sample site ID.
    
    Args:
        site_id: Raw site identifier
        
    Returns:
        Cleaned site ID string or None
    """
    if site_id is None:
        return None
    
    cleaned = str(site_id).strip().upper()
    if not cleaned:
        return None
    
    return cleaned


def parse_date(date_value) -> Optional[str]:
    """
    Parse a date value to YYYY-MM-DD format.
    
    Args:
        date_value: Raw date value (various formats)
        
    Returns:
        Date string in YYYY-MM-DD format or None
    """
    if date_value is None:
        return None
    
    date_str = str(date_value).strip()
    if not date_str:
        return None
    
    # Handle ISO format with time component
    if 'T' in date_str:
        date_str = date_str.split('T')[0]
    
    # Handle datetime objects
    if hasattr(date_value, 'strftime'):
        return date_value.strftime('%Y-%m-%d')
    
    # Return as-is if already YYYY-MM-DD format
    if re.match(r'^\d{4}-\d{2}-\d{2}$', date_str):
        return date_str
    
    # Try MM/DD/YYYY format
    match = re.match(r'^(\d{1,2})/(\d{1,2})/(\d{4})$', date_str)
    if match:
        month, day, year = match.groups()
        return f"{year}-{month.zfill(2)}-{day.zfill(2)}"
    
    # Try MM/DD/YY format
    match = re.match(r'^(\d{1,2})/(\d{1,2})/(\d{2})$', date_str)
    if match:
        month, day, year = match.groups()
        year_full = f"20{year}" if int(year) < 50 else f"19{year}"
        return f"{year_full}-{month.zfill(2)}-{day.zfill(2)}"
    
    logger.debug(f"Could not parse date: {date_value}")
    return None
