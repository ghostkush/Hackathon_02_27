"use client"

import { Filter, ShieldCheck } from "lucide-react"

interface FilterRecommendationCardProps {
  name: string
  type: string
  removes: string[]
  effectiveness: number
}

export function FilterRecommendationCard({
  name,
  type,
  removes,
  effectiveness,
}: FilterRecommendationCardProps) {
  return (
    <div className="rounded-xl border bg-card p-5 transition-all duration-200 hover:shadow-md">
      <div className="flex items-start gap-3">
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-primary/10">
          <Filter className="h-5 w-5 text-primary" />
        </div>
        <div className="min-w-0 flex-1">
          <h3 className="font-semibold text-card-foreground">{name}</h3>
          <p className="text-sm text-muted-foreground">{type}</p>
        </div>
        <div className="flex items-center gap-1.5 rounded-full bg-success/10 px-2.5 py-1">
          <ShieldCheck className="h-3.5 w-3.5 text-success" />
          <span className="text-xs font-semibold text-success">{effectiveness}%</span>
        </div>
      </div>
      <div className="mt-4">
        <p className="text-xs font-medium text-muted-foreground mb-2">Removes:</p>
        <div className="flex flex-wrap gap-1.5">
          {removes.map((item) => (
            <span
              key={item}
              className="rounded-md bg-secondary px-2 py-0.5 text-xs font-medium text-secondary-foreground"
            >
              {item}
            </span>
          ))}
        </div>
      </div>
    </div>
  )
}
