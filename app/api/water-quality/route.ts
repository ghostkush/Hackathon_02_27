import { NextRequest, NextResponse } from "next/server"

// Backend API URL - defaults to local development
const BACKEND_URL = process.env.BACKEND_URL || "http://localhost:8000"

interface BackendMetric {
  mean: number | null
  min?: number | null
  max: number | null
  n: number
}

interface BackendResponse {
  zip: string
  score: number
  confidence: string
  window: {
    preferred_days: number
    used_days: number
    min_samples_30d: number
  }
  as_of: {
    start: string
    end: string
  }
  sites_used: {
    sample_site: string
    distance_km: number
    weight: number
  }[]
  metrics: {
    turbidity: BackendMetric
    residual_free_chlorine: BackendMetric
    fluoride: BackendMetric
    coliform_mpn: BackendMetric
    e_coli_mpn: BackendMetric
    sample_count_total: number
  }
  recommendations: string[]
  notes: string[]
}

interface ContaminantData {
  name: string
  detected: number
  limit: number
  unit: string
  riskLevel: "low" | "moderate" | "high" | "critical"
  description: string
  healthEffects: string
  source: string
}

interface WaterQualityReport {
  zipCode: string
  overallScore: number
  overallRating: string
  utility: string
  lastTested: string
  contaminants: ContaminantData[]
  recommendedFilters: {
    name: string
    type: string
    removes: string[]
    effectiveness: number
  }[]
  // Additional NYC-specific data from backend
  confidence: string
  dataWindow: {
    usedDays: number
    sampleCount: number
  }
  sitesUsed: number
  backendNotes: string[]
}

// Helper to determine risk level from metric values
function getRiskLevel(detected: number | null, limit: number): "low" | "moderate" | "high" | "critical" {
  if (detected === null) return "low"
  const ratio = detected / limit
  if (ratio < 0.25) return "low"
  if (ratio < 0.75) return "moderate"
  if (ratio < 1.0) return "high"
  return "critical"
}

// Helper to get overall rating from score
function getOverallRating(score: number): string {
  if (score >= 85) return "Excellent"
  if (score >= 70) return "Good"
  if (score >= 55) return "Fair"
  if (score >= 40) return "Poor"
  return "Critical"
}

// Transform backend response to frontend format
function transformBackendResponse(backend: BackendResponse): WaterQualityReport {
  const metrics = backend.metrics
  
  // Build contaminants array from backend metrics
  const contaminants: ContaminantData[] = []
  
  // Turbidity
  if (metrics.turbidity.n > 0) {
    const detected = metrics.turbidity.max ?? metrics.turbidity.mean ?? 0
    contaminants.push({
      name: "Turbidity",
      detected: parseFloat(detected.toFixed(2)),
      limit: 1.0,
      unit: "NTU",
      riskLevel: getRiskLevel(detected, 1.0),
      description: "Measure of water cloudiness from suspended particles",
      healthEffects: "Can indicate presence of pathogens; affects disinfection effectiveness",
      source: "Sediment, organic matter, pipe corrosion",
    })
  }
  
  // Residual Free Chlorine
  if (metrics.residual_free_chlorine.n > 0) {
    const detected = metrics.residual_free_chlorine.mean ?? 0
    // Chlorine is GOOD in distribution - we show it differently
    // Low chlorine is concerning, high is fine (up to 4 mg/L EPA limit)
    const lowChlorine = detected < 0.2
    contaminants.push({
      name: "Residual Chlorine",
      detected: parseFloat(detected.toFixed(2)),
      limit: 4.0, // EPA MCL
      unit: "mg/L",
      riskLevel: lowChlorine ? "moderate" : "low",
      description: "Disinfectant maintaining water safety through distribution",
      healthEffects: lowChlorine 
        ? "Low residual may allow bacterial growth; taste/odor issues"
        : "Normal levels maintain water safety",
      source: "Water treatment disinfection process",
    })
  }
  
  // Fluoride
  if (metrics.fluoride.n > 0) {
    const detected = metrics.fluoride.mean ?? 0
    contaminants.push({
      name: "Fluoride",
      detected: parseFloat(detected.toFixed(2)),
      limit: 4.0,
      unit: "mg/L",
      riskLevel: getRiskLevel(detected, 4.0),
      description: "Added to water supply for dental health benefits",
      healthEffects: "Dental fluorosis at excessive levels; bone issues at very high levels",
      source: "Water treatment additive, natural deposits",
    })
  }
  
  // Total Coliform
  if (metrics.coliform_mpn.n > 0) {
    const detected = metrics.coliform_mpn.max ?? metrics.coliform_mpn.mean ?? 0
    contaminants.push({
      name: "Total Coliform",
      detected: parseFloat(detected.toFixed(1)),
      limit: 1.0, // Should be absent
      unit: "MPN/100mL",
      riskLevel: getRiskLevel(detected, 1.0),
      description: "Bacteria indicating potential fecal contamination",
      healthEffects: "Presence may indicate harmful pathogens; gastrointestinal illness",
      source: "Fecal matter, soil, vegetation entering water system",
    })
  }
  
  // E. coli
  if (metrics.e_coli_mpn.n > 0) {
    const detected = metrics.e_coli_mpn.max ?? metrics.e_coli_mpn.mean ?? 0
    contaminants.push({
      name: "E. coli",
      detected: parseFloat(detected.toFixed(1)),
      limit: 0.0, // Should be absent - any detection is critical
      unit: "MPN/100mL",
      riskLevel: detected > 0 ? "critical" : "low",
      description: "Bacteria indicating recent fecal contamination",
      healthEffects: "Gastrointestinal illness, potentially serious infection",
      source: "Fecal contamination from human or animal waste",
    })
  }
  
  // Build filter recommendations based on score and metrics
  const recommendedFilters: WaterQualityReport["recommendedFilters"] = []
  
  const hasColiformIssue = (metrics.coliform_mpn.max ?? 0) >= 1
  const hasEcoliIssue = (metrics.e_coli_mpn.max ?? 0) >= 1
  const hasTurbidityIssue = (metrics.turbidity.max ?? 0) >= 0.5
  const hasLowChlorine = (metrics.residual_free_chlorine.mean ?? 1) < 0.3
  
  if (hasEcoliIssue || hasColiformIssue) {
    recommendedFilters.push({
      name: "UV Water Purifier",
      type: "Under-sink / Whole-house",
      removes: ["E. coli", "Coliform", "Bacteria", "Viruses"],
      effectiveness: 99,
    })
  }
  
  if (hasTurbidityIssue) {
    recommendedFilters.push({
      name: "Sediment + Carbon Block Filter",
      type: "Under-sink",
      removes: ["Turbidity", "Sediment", "Chlorine taste", "Particles"],
      effectiveness: 95,
    })
  }
  
  if (hasLowChlorine) {
    recommendedFilters.push({
      name: "Activated Carbon Filter",
      type: "Faucet-mount / Pitcher",
      removes: ["Chlorine taste & odor", "Organic compounds"],
      effectiveness: 85,
    })
  }
  
  // Default recommendation if no issues
  if (recommendedFilters.length === 0) {
    recommendedFilters.push({
      name: "Basic Carbon Pitcher Filter",
      type: "Pitcher",
      removes: ["Chlorine taste", "Minor impurities"],
      effectiveness: 70,
    })
  }
  
  // Format last tested date
  const endDate = new Date(backend.as_of.end)
  const lastTested = endDate.toLocaleDateString("en-US", { month: "long", year: "numeric" })
  
  return {
    zipCode: backend.zip,
    overallScore: backend.score,
    overallRating: getOverallRating(backend.score),
    utility: "NYC DEP Distribution System",
    lastTested,
    contaminants,
    recommendedFilters,
    confidence: backend.confidence,
    dataWindow: {
      usedDays: backend.window.used_days,
      sampleCount: backend.metrics.sample_count_total,
    },
    sitesUsed: backend.sites_used.length,
    backendNotes: [
      ...backend.recommendations,
      ...backend.notes,
    ],
  }
}

export async function GET(request: NextRequest) {
  const searchParams = request.nextUrl.searchParams
  const zipCode = searchParams.get("zip")

  if (!zipCode || !/^\d{5}$/.test(zipCode)) {
    return NextResponse.json(
      { error: "Please provide a valid 5-digit NYC zip code" },
      { status: 400 }
    )
  }

  try {
    // Call the Python backend
    const backendResponse = await fetch(
      `${BACKEND_URL}/score?zip=${zipCode}&use_cache=true`,
      {
        headers: {
          "Accept": "application/json",
        },
        // Cache for 5 minutes on the edge
        next: { revalidate: 300 },
      }
    )

    if (!backendResponse.ok) {
      const errorData = await backendResponse.json().catch(() => ({}))
      
      if (backendResponse.status === 404) {
        return NextResponse.json(
          { 
            error: "ZIP code not found",
            detail: errorData.detail || `ZIP code ${zipCode} is not a valid NYC ZIP code. This app only supports NYC (5 boroughs).`
          },
          { status: 404 }
        )
      }
      
      throw new Error(errorData.detail || `Backend returned ${backendResponse.status}`)
    }

    const backendData: BackendResponse = await backendResponse.json()
    
    // Transform to frontend format
    const data = transformBackendResponse(backendData)
    
    return NextResponse.json(data)
    
  } catch (error) {
    console.error("Backend error:", error)
    
    // Return a helpful error message
    return NextResponse.json(
      { 
        error: "Unable to fetch water quality data",
        detail: error instanceof Error ? error.message : "Backend service unavailable. Please try again later."
      },
      { status: 503 }
    )
  }
}
