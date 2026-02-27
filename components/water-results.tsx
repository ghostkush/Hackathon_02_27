"use client"

import { Droplets, MapPin, CalendarDays, Building2 } from "lucide-react"
import { ScoreRing } from "./score-ring"
import { ContaminantCard } from "./contaminant-card"
import { FilterRecommendationCard } from "./filter-recommendation-card"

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
  // NYC-specific data
  confidence?: string
  dataWindow?: {
    usedDays: number
    sampleCount: number
  }
  sitesUsed?: number
  backendNotes?: string[]
}

interface WaterResultsProps {
  data: WaterQualityReport
}

export function WaterResults({ data }: WaterResultsProps) {
  const criticalCount = data.contaminants.filter(
    (c) => c.riskLevel === "critical" || c.riskLevel === "high"
  ).length

  return (
    <div className="animate-in fade-in slide-in-from-bottom-4 duration-500">
      {/* Summary header */}
      <div className="rounded-2xl border bg-card p-6 md:p-8 shadow-sm">
        <div className="flex flex-col md:flex-row items-center gap-8">
          <ScoreRing score={data.overallScore} rating={data.overallRating} />
          <div className="flex-1 text-center md:text-left">
            <h2 className="text-2xl font-bold text-card-foreground text-balance">
              Water Quality Report
            </h2>
            <div className="mt-4 flex flex-wrap justify-center md:justify-start gap-4 text-sm text-muted-foreground">
              <span className="flex items-center gap-1.5">
                <MapPin className="h-4 w-4" />
                {data.zipCode}
              </span>
              <span className="flex items-center gap-1.5">
                <Building2 className="h-4 w-4" />
                {data.utility}
              </span>
              <span className="flex items-center gap-1.5">
                <CalendarDays className="h-4 w-4" />
                {data.lastTested}
              </span>
            </div>
            {criticalCount > 0 && (
              <div className="mt-4 inline-flex items-center gap-2 rounded-lg bg-destructive/10 px-3 py-2 text-sm font-medium text-destructive">
                <Droplets className="h-4 w-4" />
                {criticalCount} contaminant{criticalCount > 1 ? "s" : ""} exceed{criticalCount === 1 ? "s" : ""} EPA limits
              </div>
            )}
            {data.confidence && (
              <div className="mt-3 flex flex-wrap justify-center md:justify-start gap-2">
                <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${
                  data.confidence === 'high' 
                    ? 'bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-400' 
                    : data.confidence === 'medium'
                    ? 'bg-yellow-100 text-yellow-800 dark:bg-yellow-900/30 dark:text-yellow-400'
                    : 'bg-orange-100 text-orange-800 dark:bg-orange-900/30 dark:text-orange-400'
                }`}>
                  {data.confidence.charAt(0).toUpperCase() + data.confidence.slice(1)} confidence
                </span>
                {data.dataWindow && (
                  <span className="inline-flex items-center rounded-full bg-muted px-2.5 py-0.5 text-xs text-muted-foreground">
                    {data.dataWindow.sampleCount} samples · {data.dataWindow.usedDays} day window
                  </span>
                )}
                {data.sitesUsed && (
                  <span className="inline-flex items-center rounded-full bg-muted px-2.5 py-0.5 text-xs text-muted-foreground">
                    {data.sitesUsed} monitoring sites
                  </span>
                )}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Contaminants Section */}
      <div className="mt-8">
        <h2 className="text-xl font-bold text-foreground mb-1">Water Quality Metrics</h2>
        <p className="text-sm text-muted-foreground mb-4">
          Detected levels from NYC DEP distribution monitoring sites
        </p>
        <div className="grid gap-3">
          {data.contaminants
            .sort((a, b) => {
              const order = { critical: 0, high: 1, moderate: 2, low: 3 }
              return order[a.riskLevel] - order[b.riskLevel]
            })
            .map((contaminant) => (
              <ContaminantCard key={contaminant.name} {...contaminant} />
            ))}
        </div>
      </div>

      {/* Filter Recommendations */}
      <div className="mt-8">
        <h2 className="text-xl font-bold text-foreground mb-1">Recommended Filters</h2>
        <p className="text-sm text-muted-foreground mb-4">
          Based on your water quality results, we recommend these filtration solutions
        </p>
        <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
          {data.recommendedFilters.map((filter) => (
            <FilterRecommendationCard key={filter.name} {...filter} />
          ))}
        </div>
      </div>

      {/* Backend Notes */}
      {data.backendNotes && data.backendNotes.length > 0 && (
        <div className="mt-8 rounded-xl border border-border bg-card p-4">
          <h3 className="text-sm font-semibold text-foreground mb-2">Additional Notes</h3>
          <ul className="space-y-1">
            {data.backendNotes.map((note, idx) => (
              <li key={idx} className="text-sm text-muted-foreground flex items-start gap-2">
                <span className="text-primary">•</span>
                {note}
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Disclaimer */}
      <div className="mt-8 rounded-xl border border-border bg-muted/50 p-4 text-xs text-muted-foreground leading-relaxed">
        <strong className="text-foreground">Disclaimer:</strong> This report uses NYC Open Data from 
        distribution monitoring sites and is for informational purposes only. It reflects water quality 
        in the distribution system, not your building&apos;s plumbing. Actual water quality at your tap may vary.
        For certified results, contact NYC DEP or use an EPA-certified testing kit.
      </div>
    </div>
  )
}
