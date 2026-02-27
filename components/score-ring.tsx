"use client"

import { useEffect, useState } from "react"

interface ScoreRingProps {
  score: number
  rating: string
  size?: number
}

function getScoreColor(score: number): string {
  if (score >= 80) return "text-success"
  if (score >= 60) return "text-chart-4"
  if (score >= 40) return "text-warning"
  return "text-destructive"
}

function getStrokeColor(score: number): string {
  if (score >= 80) return "stroke-success"
  if (score >= 60) return "stroke-chart-4"
  if (score >= 40) return "stroke-[oklch(0.75_0.15_70)]"
  return "stroke-destructive"
}

export function ScoreRing({ score, rating, size = 200 }: ScoreRingProps) {
  const [animatedScore, setAnimatedScore] = useState(0)

  useEffect(() => {
    const duration = 1200
    const steps = 60
    const increment = score / steps
    let current = 0
    const interval = setInterval(() => {
      current += increment
      if (current >= score) {
        setAnimatedScore(score)
        clearInterval(interval)
      } else {
        setAnimatedScore(Math.round(current))
      }
    }, duration / steps)
    return () => clearInterval(interval)
  }, [score])

  const strokeWidth = 12
  const radius = (size - strokeWidth) / 2
  const circumference = 2 * Math.PI * radius
  const progress = (animatedScore / 100) * circumference
  const offset = circumference - progress

  return (
    <div className="flex flex-col items-center gap-3">
      <div className="relative" style={{ width: size, height: size }}>
        <svg
          width={size}
          height={size}
          viewBox={`0 0 ${size} ${size}`}
          className="-rotate-90"
          aria-label={`Water quality score: ${score} out of 100`}
          role="img"
        >
          <circle
            cx={size / 2}
            cy={size / 2}
            r={radius}
            fill="none"
            strokeWidth={strokeWidth}
            className="stroke-muted"
          />
          <circle
            cx={size / 2}
            cy={size / 2}
            r={radius}
            fill="none"
            strokeWidth={strokeWidth}
            strokeDasharray={circumference}
            strokeDashoffset={offset}
            strokeLinecap="round"
            className={`${getStrokeColor(score)} transition-all duration-1000 ease-out`}
          />
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <span className={`text-5xl font-bold font-mono ${getScoreColor(score)}`}>
            {animatedScore}
          </span>
          <span className="text-sm text-muted-foreground">out of 100</span>
        </div>
      </div>
      <span className={`text-lg font-semibold ${getScoreColor(score)}`}>{rating}</span>
    </div>
  )
}
