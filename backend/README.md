# NYC Water Quality API

A Python FastAPI backend that provides water quality scoring for NYC ZIP codes based on distribution monitoring data from NYC Open Data.

## Overview

This API allows users to enter an NYC ZIP code and receive:
- A 0-100 water quality score
- Detailed metrics (turbidity, chlorine, fluoride, coliform, E. coli)
- Confidence level based on data recency
- Recommendations based on the assessment

## Data Sources

1. **Water Quality Data**: [NYC Drinking Water Quality Distribution Monitoring Data](https://data.cityofnewyork.us/Environment/Drinking-Water-Quality-Distribution-Monitoring-Dat/bkwf-xfky) (Socrata ID: `bkwf-xfky`)

2. **ZIP Boundaries**: [NYC MODZCTA](https://data.cityofnewyork.us/Health/Modified-Zip-Code-Tabulation-Areas-MODZCTA-/pri4-ifjk) (Socrata ID: `pri4-ifjk`)

## Architecture

```
backend/
├── app/
│   ├── main.py           # FastAPI application
│   ├── config.py         # Configuration constants
│   ├── db.py             # SQLite connection helpers
│   ├── models.py         # Pydantic response models
│   ├── parsing.py        # Censored value parsing
│   ├── mapping.py        # ZIP to site mapping
│   └── scoring.py        # Score computation
├── data_pipeline/
│   ├── ingest_sites.py   # Load sampling sites
│   ├── ingest_zips.py    # Load NYC ZIP codes
│   ├── ingest_water.py   # Load water quality data
│   ├── build_zip_site_map.py  # Map ZIPs to nearest sites
│   └── build_zip_summary.py   # Precompute scores
├── water.db              # SQLite database (generated)
├── requirements.txt
└── README.md
```

## Setup

### 1. Create Virtual Environment

```bash
cd backend
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Run Data Pipeline

This fetches data from NYC Open Data and builds the local database:

```bash
# Run each step in order
python -m data_pipeline.ingest_sites
python -m data_pipeline.ingest_zips
python -m data_pipeline.ingest_water
python -m data_pipeline.build_zip_site_map
python -m data_pipeline.build_zip_summary
```

Or run all at once:

```bash
python -m data_pipeline.ingest_sites && \
python -m data_pipeline.ingest_zips && \
python -m data_pipeline.ingest_water && \
python -m data_pipeline.build_zip_site_map && \
python -m data_pipeline.build_zip_summary
```

### 4. Start the API Server

```bash
uvicorn app.main:app --reload --port 8000
```

The API will be available at `http://localhost:8000`

## API Endpoints

### GET /score

Get water quality score for an NYC ZIP code.

**Parameters:**
- `zip` (required): 5-digit NYC ZIP code
- `use_cache` (optional): Use precomputed summary (default: true)

**Example:**

```bash
curl "http://localhost:8000/score?zip=10001"
```

**Response:**

```json
{
  "zip": "10001",
  "score": 92,
  "confidence": "high",
  "window": {
    "preferred_days": 30,
    "used_days": 30,
    "min_samples_30d": 10
  },
  "as_of": {
    "start": "2026-01-28",
    "end": "2026-02-27"
  },
  "sites_used": [
    {"sample_site": "M-42", "distance_km": 0.5234, "weight": 1.6057},
    {"sample_site": "M-38", "distance_km": 0.8912, "weight": 1.0089},
    {"sample_site": "M-45", "distance_km": 1.2341, "weight": 0.7494}
  ],
  "metrics": {
    "turbidity": {"mean": 0.32, "min": 0.1, "max": 0.7, "n": 45},
    "residual_free_chlorine": {"mean": 0.85, "min": 0.4, "max": 1.2, "n": 45},
    "fluoride": {"mean": 0.72, "min": 0.6, "max": 0.9, "n": 45},
    "coliform_mpn": {"mean": 0.0, "max": 0.0, "n": 45},
    "e_coli_mpn": {"mean": 0.0, "max": 0.0, "n": 45},
    "sample_count_total": 45
  },
  "recommendations": [
    "Generally good based on recent monitoring data.",
    "This score uses NYC distribution monitoring sites, not building plumbing."
  ],
  "notes": []
}
```

### GET /health

Health check endpoint.

```bash
curl "http://localhost:8000/health"
```

### GET /zips

List valid NYC ZIP codes.

```bash
curl "http://localhost:8000/zips?limit=10"
```

### GET /stats

Get overall data statistics.

```bash
curl "http://localhost:8000/stats"
```

### GET /docs

Interactive Swagger UI documentation.

## Scoring Algorithm

### Base Score: 100

Penalties are applied based on water quality metrics:

| Condition | Penalty |
|-----------|---------|
| E. coli max ≥ 1 | -50 |
| E. coli mean ≥ 0.5 | -25 |
| Coliform max ≥ 10 | -20 |
| Coliform mean ≥ 1 | -10 |
| Turbidity max ≥ 1.0 NTU | -15 |
| Turbidity mean ≥ 0.5 NTU | -8 |
| Residual chlorine mean < 0.2 mg/L | -8 |
| Medium confidence (stale data) | -5 |
| Low confidence (very stale data) | -12 |

Final score is clamped to 0-100.

### Confidence Levels

- **High**: Data from last 30 days with ≥30 samples
- **Medium**: Data from last 180 days with ≥10 samples
- **Low**: Older data or fewer samples

### Data Window Logic

1. Prefer last 30 days if total samples ≥ 10
2. Fallback to last 180 days if insufficient
3. Final fallback: latest 500 samples for mapped sites

## Environment Variables

| Variable | Description |
|----------|-------------|
| `SOCRATA_APP_TOKEN` | NYC Open Data API token (optional, increases rate limits) |

## Database Schema

The SQLite database (`water.db`) contains:

- `sites`: Sampling site locations
- `zips`: NYC ZIP code centroids
- `zip_site_map`: K=3 nearest sites per ZIP with IDW weights
- `water_samples`: Normalized water quality measurements
- `zip_summary`: Precomputed scores for fast API response

## Development

### Running Tests

```bash
pytest tests/
```

### Refreshing Data

Re-run the data pipeline to update with latest monitoring data:

```bash
python -m data_pipeline.ingest_water
python -m data_pipeline.build_zip_summary
```

## License

MIT License
