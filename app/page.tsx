"use client"

import { useState } from "react"
import { Droplets, ShieldCheck, Beaker, Filter } from "lucide-react"
import { ZipSearch } from "@/components/zip-search"
import { WaterResults } from "@/components/water-results"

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

const sampleZips = [
  { zip: "10001", label: "Chelsea, Manhattan" },
  { zip: "10016", label: "Murray Hill, Manhattan" },
  { zip: "10036", label: "Times Square, Manhattan" },
  { zip: "11201", label: "Brooklyn Heights" },
  { zip: "11215", label: "Park Slope, Brooklyn" },
  { zip: "10451", label: "South Bronx" },
  { zip: "11101", label: "Long Island City, Queens" },
]

const features = [
  {
    icon: Beaker,
    title: "5 Key Metrics Analyzed",
    description: "We analyze turbidity, chlorine, fluoride, coliform, and E. coli from NYC DEP monitoring data",
  },
  {
    icon: ShieldCheck,
    title: "Real NYC Data",
    description: "Using official NYC Open Data from distribution monitoring sites across all 5 boroughs",
  },
  {
    icon: Filter,
    title: "Filter Recommendations",
    description: "Personalized filtration solutions based on your specific water quality results",
  },
]

export default function Home() {
  const [report, setReport] = useState<WaterQualityReport | null>(null)
  const [isLoading, setIsLoading] = useState(false)
  const [fetchError, setFetchError] = useState("")

  const handleSearch = async (zip: string) => {
    setIsLoading(true)
    setFetchError("")
    setReport(null)

    try {
      const res = await fetch(`/api/water-quality?zip=${zip}`)
      if (!res.ok) {
        const errorData = await res.json()
        throw new Error(errorData.error || "Failed to fetch water quality data")
      }
      const data: WaterQualityReport = await res.json()
      setReport(data)
    } catch (err) {
      setFetchError(err instanceof Error ? err.message : "Something went wrong")
    } finally {
      setIsLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-background">
      {/* Header */}
      <header className="border-b bg-card/80 backdrop-blur-sm sticky top-0 z-10">
        <div className="mx-auto max-w-6xl px-4 py-4 flex items-center gap-2">
          <Droplets className="h-6 w-6 text-primary" />
          <span className="text-lg font-bold text-foreground tracking-tight">AquaCheck</span>
        </div>
      </header>

      {/* Main Content - Two Column Layout */}
      <main className="mx-auto max-w-6xl px-4 pt-10 pb-20">
        <div className="flex flex-col lg:flex-row gap-8">
          {/* Left Column - Sample Zip Codes */}
          <aside className="lg:w-64 shrink-0">
            <div className="lg:sticky lg:top-20">
              <h2 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground mb-4">
                Popular Locations
              </h2>
              <nav className="flex flex-row flex-wrap lg:flex-col gap-2" aria-label="Sample zip codes">
                {sampleZips.map((item) => (
                  <button
                    key={item.zip}
                    onClick={() => handleSearch(item.zip)}
                    disabled={isLoading}
                    className="flex items-center gap-3 rounded-xl border bg-card px-4 py-3 text-left transition-all hover:shadow-md hover:border-primary/30 disabled:opacity-60 group"
                  >
                    <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-primary/10 font-mono text-xs font-bold text-primary transition-colors group-hover:bg-primary group-hover:text-primary-foreground">
                      {item.zip}
                    </span>
                    <span className="text-sm text-muted-foreground hidden lg:block">{item.label}</span>
                  </button>
                ))}
              </nav>
            </div>
          </aside>

          {/* Right Column - Search & Results */}
          <div className="flex-1 min-w-0">
            {/* Hero Section */}
            <section className="mb-10">
              <div className="inline-flex items-center gap-2 rounded-full bg-primary/10 px-3 py-1 text-sm font-medium text-primary mb-4">
                <Droplets className="h-3.5 w-3.5" />
                Free Water Quality Report
              </div>
              <h1 className="text-3xl md:text-4xl font-bold text-foreground leading-tight text-balance">
                {"What's really in your tap water?"}
              </h1>
              <p className="mt-3 text-base text-muted-foreground max-w-lg leading-relaxed text-pretty">
                Enter your zip code to get an instant water quality assessment with contaminant levels,
                risk scores, and personalized filter recommendations.
              </p>

              <div className="mt-6">
                <ZipSearch onSearch={handleSearch} isLoading={isLoading} />
              </div>

              {fetchError && (
                <p className="mt-4 text-sm text-destructive" role="alert">
                  {fetchError}
                </p>
              )}
            </section>

            {/* Results or Features */}
            {report ? (
              <WaterResults data={report} />
            ) : (
              !isLoading && (
                <section>
                  <div className="grid gap-6 sm:grid-cols-3">
                    {features.map((feature) => (
                      <div
                        key={feature.title}
                        className="rounded-xl border bg-card p-6 text-center transition-all hover:shadow-md"
                      >
                        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl bg-primary/10">
                          <feature.icon className="h-6 w-6 text-primary" />
                        </div>
                        <h3 className="mt-4 font-semibold text-card-foreground">{feature.title}</h3>
                        <p className="mt-2 text-sm text-muted-foreground leading-relaxed">
                          {feature.description}
                        </p>
                      </div>
                    ))}
                  </div>
                </section>
              )
            )}
          </div>
        </div>
      </main>

      {/* Footer */}
      <footer className="border-t py-6">
        <div className="mx-auto max-w-6xl px-4 text-center text-xs text-muted-foreground">
          <p>AquaCheck uses publicly available EPA and utility data for educational purposes.</p>
          <p className="mt-1">Not a substitute for professional water testing.</p>
        </div>
      </footer>
    </div>
  )
}
