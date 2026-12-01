import { useEffect, useRef, useState, useCallback } from "react"
import {
  getAccounts,
  getBuckets,
  getToday,
  getSummary,
  getTransactions,
} from "../api"
import { ymdToday } from "./format"
import { proratedBudget } from "./period"

// All time has no bounds; use wide sentinels so the range-aware endpoints
// aggregate every transaction (buckets/summary/transactions share one path).
const ALL_START = "1970-01-01"
const ALL_END = "9999-12-31"

// Aggregate everything the mobile dashboard needs in a single hook.
// Triggers a refresh when the period range changes or refresh() is called.
// `stale` is true while the shown data belongs to a different range than the
// selected one (first load, or switching period) — render skeletons then. A
// plain refresh() of the same range keeps the current data on screen.
export function useDashboardData(period) {
  const [accounts, setAccounts] = useState(null)
  const [buckets, setBuckets] = useState(null)
  const [today, setToday] = useState(null)
  const [summary, setSummary] = useState(null)
  const [transactions, setTransactions] = useState(null)
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(true)
  const [loadedKey, setLoadedKey] = useState(null)
  const latestRequest = useRef(0)

  const start = period.start || ALL_START
  const end = period.end || ALL_END
  const key = `${start}|${end}`

  const refresh = useCallback(() => {
    const request = ++latestRequest.current
    setLoading(true)
    setError(null)
    Promise.all([
      getAccounts(),
      getBuckets({ start, end }),
      getToday(),
      getSummary({ start, end }),
      getTransactions({ start, end }),
    ])
      .then(([a, b, t, s, tx]) => {
        // Drop responses for a period the user has already switched away from.
        if (request !== latestRequest.current) return
        setAccounts(a)
        setBuckets(b)
        setToday(t)
        setSummary(s)
        setTransactions(tx)
        setLoadedKey(`${start}|${end}`)
        setLoading(false)
      })
      .catch((e) => {
        if (request !== latestRequest.current) return
        setError(e)
        setLoading(false)
      })
  }, [start, end])

  useEffect(refresh, [refresh])

  return {
    accounts,
    buckets,
    today,
    summary,
    transactions,
    error,
    loading,
    // An error ends the wait: keep the last data rather than skeletons forever.
    stale: loadedKey !== key && !error,
    refresh,
  }
}

// Quick helper: total of today's expense transactions (for HeroRing's spentToday).
// When accounts is provided, only sums transactions whose category belongs to an
// account with daily_budget_enabled.
export function sumSpentToday(transactions, accounts) {
  if (!transactions) return 0
  const today = ymdToday()
  const dailySlugs = accounts
    ? new Set(
        accounts
          .filter((a) => a.daily_budget_enabled)
          .map((a) => a.slug)
      )
    : null
  return transactions
    .filter(
      (t) =>
        t.date === today &&
        t.type === "expense" &&
        t.note !== "auto-distribution" &&
        (!dailySlugs || dailySlugs.has(t.category))
    )
    .reduce((s, t) => s + t.amount, 0)
}

// Build a slug → bucket map from /api/buckets response.
export function bucketsBySlug(bucketsResponse) {
  const out = {}
  for (const b of bucketsResponse?.buckets || []) {
    out[b.slug] = b
  }
  return out
}

// Derive "spent this month" for an account.
// - expense: bucket.expense
// - income:  bucket.income
// - savings: bucket.balance (deposits minus settlement withdrawals)
export function spentForAccount(account, bucket) {
  if (!bucket) return 0
  if (account.type === "expense") return bucket.expense || 0
  if (account.type === "income") return bucket.income || 0
  return bucket.balance || 0
}

// Money actually put into an account this month (income + auto-distribution in).
// Used as an expense card's target in month view, so remaining = bucket.balance.
export function fundedForAccount(bucket) {
  if (!bucket) return 0
  return (bucket.income || 0) + (bucket.auto_dist_in || 0)
}

// Spent + budget for an account in the selected period — the one framing used
// by both the dashboard cards and the account detail screen.
// - expense account, month view: budget = what was actually funded that month
//   (salary auto-distribution + income), so remaining = the month's balance
// - otherwise: monthly_budget prorated to the range (null = all time, no budget)
export function accountFrame(account, bucket, period) {
  const budget =
    account.type === "expense" && period.mode === "month"
      ? fundedForAccount(bucket)
      : proratedBudget(account.monthly_budget || 0, period)
  return { spent: spentForAccount(account, bucket), budget }
}

// Cumulative daily expense for the last `days` days, for sparklines.
// Filters transactions to a single category, sorts by date, accumulates.
export function buildSparkline(transactions, categorySlug, days = 12) {
  if (!transactions) return []
  const end = new Date()
  const start = new Date(end)
  start.setDate(end.getDate() - (days - 1))

  const byDay = new Array(days).fill(0)
  for (const t of transactions) {
    if (t.category !== categorySlug) continue
    if (t.type !== "expense") continue
    if (t.note === "auto-distribution") continue
    const d = new Date(t.date)
    const idx = Math.floor((d - start) / 86_400_000)
    if (idx >= 0 && idx < days) byDay[idx] += t.amount
  }
  let acc = 0
  return byDay.map((v) => (acc += v))
}
