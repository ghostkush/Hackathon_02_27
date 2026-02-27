"""
NYC Water Quality API - FastAPI Application

Provides water quality scoring for NYC ZIP codes based on
distribution monitoring data from NYC Open Data.
"""
import logging
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.db import init_database, get_cursor
from app.models import WaterQualityResponse, ErrorResponse
from app.mapping import is_valid_nyc_zip, get_sites_for_zip
from app.scoring import get_water_quality_for_zip, get_cached_summary
from app.config import CORS_ORIGINS, HOST, PORT

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="NYC Water Quality API",
    description="""
    API for NYC ZIP-based water quality scoring.
    
    Uses NYC Open Data distribution monitoring data to compute
    a 0-100 water quality score for any NYC ZIP code.
    """,
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS middleware for frontend access
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def startup_event():
    """Initialize database on startup."""
    init_database()
    logger.info("NYC Water Quality API started")


@app.get("/")
async def root():
    """Root endpoint with API info."""
    return {
        "name": "NYC Water Quality API",
        "version": "1.0.0",
        "endpoints": {
            "score": "/score?zip=<zip_code>",
            "health": "/health",
            "docs": "/docs"
        }
    }


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    try:
        with get_cursor() as cursor:
            cursor.execute("SELECT COUNT(*) as cnt FROM zips")
            zip_count = cursor.fetchone()['cnt']
            
            cursor.execute("SELECT COUNT(*) as cnt FROM water_samples")
            sample_count = cursor.fetchone()['cnt']
            
            cursor.execute("SELECT COUNT(*) as cnt FROM sites")
            site_count = cursor.fetchone()['cnt']
        
        return {
            "status": "healthy",
            "database": {
                "zip_codes": zip_count,
                "water_samples": sample_count,
                "sampling_sites": site_count
            }
        }
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return JSONResponse(
            status_code=503,
            content={"status": "unhealthy", "error": str(e)}
        )


@app.get(
    "/score",
    response_model=WaterQualityResponse,
    responses={
        400: {"model": ErrorResponse, "description": "Invalid ZIP code"},
        404: {"model": ErrorResponse, "description": "ZIP code not found or no data"},
        500: {"model": ErrorResponse, "description": "Server error"}
    }
)
async def get_water_quality_score(
    zip: str = Query(
        ...,
        description="NYC ZIP code (5 digits)",
        min_length=5,
        max_length=5,
        regex="^[0-9]{5}$"
    ),
    use_cache: bool = Query(
        True,
        description="Use precomputed summary if available"
    )
):
    """
    Get water quality score for an NYC ZIP code.
    
    Returns a 0-100 score based on recent distribution monitoring data,
    along with detailed metrics and recommendations.
    
    - **zip**: NYC ZIP code (5 boroughs only)
    - **use_cache**: Use precomputed summary for faster response
    """
    logger.info(f"Score request for ZIP: {zip}")
    
    # Validate ZIP format
    if not zip.isdigit() or len(zip) != 5:
        raise HTTPException(
            status_code=400,
            detail="Invalid ZIP code format. Must be 5 digits."
        )
    
    # Check if valid NYC ZIP
    if not is_valid_nyc_zip(zip):
        raise HTTPException(
            status_code=404,
            detail=f"ZIP code {zip} is not a valid NYC ZIP code (MODZCTA)."
        )
    
    try:
        # Try cached summary first
        if use_cache:
            cached = get_cached_summary(zip)
            if cached:
                # Add site mapping to cached response
                cached['sites_used'] = [
                    {
                        'sample_site': s['sample_site'],
                        'distance_km': s['distance_km'],
                        'weight': s['weight']
                    }
                    for s in get_sites_for_zip(zip)
                ]
                logger.info(f"Returning cached result for ZIP {zip}")
                return cached
        
        # Compute fresh assessment
        assessment = get_water_quality_for_zip(zip)
        
        if not assessment:
            raise HTTPException(
                status_code=404,
                detail=f"No water quality data available for ZIP {zip}."
            )
        
        logger.info(f"Computed score {assessment['score']} for ZIP {zip}")
        return assessment
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error computing score for ZIP {zip}: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error computing water quality score: {str(e)}"
        )


@app.get("/zips")
async def list_valid_zips(
    limit: int = Query(100, ge=1, le=500, description="Maximum ZIPs to return")
):
    """
    List valid NYC ZIP codes.
    
    Returns the list of ZIP codes in our MODZCTA dataset.
    """
    try:
        with get_cursor() as cursor:
            cursor.execute("""
                SELECT zip, centroid_lat, centroid_lon 
                FROM zips 
                ORDER BY zip 
                LIMIT ?
            """, (limit,))
            zips = [dict(row) for row in cursor.fetchall()]
        
        return {
            "count": len(zips),
            "zips": zips
        }
    except Exception as e:
        logger.error(f"Error listing ZIPs: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/stats")
async def get_stats():
    """
    Get overall statistics about the water quality data.
    """
    try:
        with get_cursor() as cursor:
            # Basic counts
            cursor.execute("SELECT COUNT(*) as cnt FROM zips")
            zip_count = cursor.fetchone()['cnt']
            
            cursor.execute("SELECT COUNT(*) as cnt FROM water_samples")
            sample_count = cursor.fetchone()['cnt']
            
            cursor.execute("SELECT COUNT(*) as cnt FROM sites")
            site_count = cursor.fetchone()['cnt']
            
            # Date range
            cursor.execute("""
                SELECT MIN(sample_date) as min_date, MAX(sample_date) as max_date 
                FROM water_samples
            """)
            dates = cursor.fetchone()
            
            # Score distribution
            cursor.execute("""
                SELECT 
                    AVG(score) as avg_score,
                    MIN(score) as min_score,
                    MAX(score) as max_score,
                    COUNT(*) as scored_zips
                FROM zip_summary
            """)
            scores = cursor.fetchone()
        
        return {
            "data_summary": {
                "total_zip_codes": zip_count,
                "total_samples": sample_count,
                "sampling_sites": site_count,
                "date_range": {
                    "start": dates['min_date'],
                    "end": dates['max_date']
                }
            },
            "score_distribution": {
                "zips_with_scores": scores['scored_zips'] or 0,
                "average_score": round(scores['avg_score'], 1) if scores['avg_score'] else None,
                "min_score": scores['min_score'],
                "max_score": scores['max_score']
            }
        }
    except Exception as e:
        logger.error(f"Error getting stats: {e}")
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=HOST, port=PORT)
