"use client"

import { useState } from "react"
import { ChevronDown, AlertTriangle, CheckCircle2, AlertCircle, XCircle } from "lucide-react"
import { cn } from "@/lib/utils"

interface ContaminantCardProps {
  name: string
  detected: number
  limit: number
  unit: string
  riskLevel: "low" | "moderate" | "high" | "critical"
  description: string
  healthEffects: string
  source: string
}

const riskConfig = {
  low: {
    icon: CheckCircle2,
    label: "Low Risk",
    badgeClass: "bg-success/10 text-success",
    barClass: "bg-success",
  },
  moderate: {
    icon: AlertCircle,
    label: "Moderate",
    badgeClass: "bg-chart-4/15 text-chart-4",
    barClass: "bg-chart-4",
  },
  high: {
    icon: AlertTriangle,
    label: "High Risk",
    badgeClass: "bg-warning/15 text-warning-foreground",
    barClass: "bg-warning",
  },
  critical: {
    icon: XCircle,
    label: "Exceeds Limit",
    badgeClass: "bg-destructive/10 text-destructive",
    barClass: "bg-destructive",
  },
}

export function ContaminantCard({
  name,
  detected,
  limit,
  unit,
  riskLevel,
  description,
  healthEffects,
  source,
}: ContaminantCardProps) {
  const [expanded, setExpanded] = useState(false)
  const config = riskConfig[riskLevel]
  const Icon = config.icon
  const ratio = Math.min((detected / limit) * 100, 120)

  return (
    <div
      className={cn(
        "rounded-xl border bg-card p-4 transition-all duration-200 hover:shadow-md",
        riskLevel === "critical" && "border-destructive/30",
        riskLevel === "high" && "border-warning/30"
      )}
    >
      <button
        onClick={() => setExpanded(!expanded)}
        className="flex w-full items-center justify-between gap-3 text-left"
        aria-expanded={expanded}
      >
        <div className="flex items-center gap-3 min-w-0">
          <Icon
            className={cn(
              "h-5 w-5 shrink-0",
              riskLevel === "low" && "text-success",
              riskLevel === "moderate" && "text-chart-4",
              riskLevel === "high" && "text-warning",
              riskLevel === "critical" && "text-destructive"
            )}
          />
          <div className="min-w-0">
            <h3 className="font-semibold text-card-foreground truncate">{name}</h3>
            <p className="text-sm text-muted-foreground">
              {detected} {unit}
              <span className="text-muted-foreground/60"> / {limit} {unit} limit</span>
            </p>
          </div>
        </div>
        <div className="flex items-center gap-3 shrink-0">
          <span className={cn("rounded-full px-2.5 py-0.5 text-xs font-medium", config.badgeClass)}>
            {config.label}
          </span>
          <ChevronDown
            className={cn(
              "h-4 w-4 text-muted-foreground transition-transform duration-200",
              expanded && "rotate-180"
            )}
          />
        </div>
      </button>

      {/* Progress bar */}
      <div className="mt-3">
        <div className="h-2 w-full rounded-full bg-muted overflow-hidden">
          <div
            className={cn("h-full rounded-full transition-all duration-700 ease-out", config.barClass)}
            style={{ width: `${Math.min(ratio, 100)}%` }}
          />
        </div>
        <div className="mt-1 flex justify-between text-xs text-muted-foreground">
          <span>0 {unit}</span>
          <span className="font-medium">EPA Limit: {limit} {unit}</span>
        </div>
      </div>

      {/* Expanded details */}
      {expanded && (
        <div className="mt-4 space-y-3 border-t pt-4 text-sm animate-in fade-in slide-in-from-top-2 duration-200">
          <div>
            <p className="font-medium text-card-foreground">What is it?</p>
            <p className="text-muted-foreground leading-relaxed">{description}</p>
          </div>
          <div>
            <p className="font-medium text-card-foreground">Health Effects</p>
            <p className="text-muted-foreground leading-relaxed">{healthEffects}</p>
          </div>
          <div>
            <p className="font-medium text-card-foreground">Common Sources</p>
            <p className="text-muted-foreground leading-relaxed">{source}</p>
          </div>
        </div>
      )}
    </div>
  )
}
