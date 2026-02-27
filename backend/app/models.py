"""
Pydantic models for API responses.
"""
from typing import List, Optional
from pydantic import BaseModel, Field


class SiteUsed(BaseModel):
    sample_site: str
    distance_km: float
    weight: float


class WindowInfo(BaseModel):
    preferred_days: int = 30
    used_days: int
    min_samples_30d: int = 10


class DateRange(BaseModel):
    start: str  # YYYY-MM-DD
    end: str    # YYYY-MM-DD


class MetricDetail(BaseModel):
    mean: Optional[float] = None
    min: Optional[float] = None
    max: Optional[float] = None
    n: int = 0


class Metrics(BaseModel):
    turbidity: MetricDetail
    residual_free_chlorine: MetricDetail
    fluoride: MetricDetail
    coliform_mpn: MetricDetail
    e_coli_mpn: MetricDetail
    sample_count_total: int


class WaterQualityResponse(BaseModel):
    zip: str
    score: int = Field(ge=0, le=100)
    confidence: str  # "high" | "medium" | "low"
    window: WindowInfo
    as_of: DateRange
    sites_used: List[SiteUsed]
    metrics: Metrics
    recommendations: List[str]
    notes: List[str]


class ErrorResponse(BaseModel):
    error: str
    detail: str
