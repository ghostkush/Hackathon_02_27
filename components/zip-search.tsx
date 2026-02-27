"use client"

import { useState, type FormEvent } from "react"
import { Search, Loader2 } from "lucide-react"

interface ZipSearchProps {
  onSearch: (zip: string) => void
  isLoading: boolean
}

export function ZipSearch({ onSearch, isLoading }: ZipSearchProps) {
  const [zip, setZip] = useState("")
  const [error, setError] = useState("")

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault()
    if (!/^\d{5}$/.test(zip)) {
      setError("Please enter a valid 5-digit US zip code")
      return
    }
    setError("")
    onSearch(zip)
  }

  return (
    <form onSubmit={handleSubmit} className="w-full max-w-md mx-auto">
      <div className="relative">
        <div className="flex items-center rounded-xl border-2 border-border bg-card shadow-sm transition-all focus-within:border-primary focus-within:shadow-md">
          <Search className="ml-4 h-5 w-5 shrink-0 text-muted-foreground" aria-hidden="true" />
          <input
            type="text"
            inputMode="numeric"
            pattern="[0-9]*"
            maxLength={5}
            value={zip}
            onChange={(e) => {
              const val = e.target.value.replace(/\D/g, "")
              setZip(val)
              if (error) setError("")
            }}
            placeholder="Enter your zip code"
            className="flex-1 bg-transparent px-3 py-3.5 text-base text-card-foreground placeholder:text-muted-foreground focus:outline-none"
            aria-label="Zip code"
          />
          <button
            type="submit"
            disabled={isLoading}
            className="mr-1.5 flex items-center gap-2 rounded-lg bg-primary px-5 py-2.5 text-sm font-semibold text-primary-foreground transition-colors hover:bg-primary/90 disabled:opacity-60"
          >
            {isLoading ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                <span className="sr-only">Searching</span>
              </>
            ) : (
              "Check"
            )}
          </button>
        </div>
      </div>
      {error && (
        <p className="mt-2 text-sm text-destructive text-center" role="alert">
          {error}
        </p>
      )}
    </form>
  )
}
