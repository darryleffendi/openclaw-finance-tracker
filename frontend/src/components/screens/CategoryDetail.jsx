import { useMemo } from "react"
import { formatIDR, ymdToday } from "../../lib/format"
import { Icon } from "../../lib/icons"
import { accountFrame } from "../../lib/dashboardData"
import { accountStatus } from "../../lib/accountStatus"
import { rangePace } from "../../lib/period"

import Card from "../ui/Card"
import AccountTile from "../ui/AccountTile"
import ProgressBar from "../ui/ProgressBar"
import TxRow from "../mobile/TxRow"
import { Skeleton, TxListSkeleton } from "../ui/Skeleton"
import { ICON_BTN_BASE } from "../mobile/MobileHeader"

function SectionLabel({ children }) {
  return (
    <div className="text-[11px] text-fg-dim uppercase tracking-[0.08em] font-semibold">
      {children}
    </div>
  )
}

// Account drill-down for the dashboard's selected period. Reads the same
// period-scoped transactions and bucket as the dashboard, so the list, the
// totals and the card the user tapped always agree (and refresh together).
export default function CategoryDetail({
  account,
  bucket,
  period,
  transactions,
  loading,
  todayYmd,
  onBack,
  onTxTap,
}) {
  const visibleTxs = useMemo(
    () =>
      (transactions || []).filter(
        (t) => t.category === account.slug && t.note !== "auto-distribution"
      ),
    [transactions, account.slug]
  )

  const breakdown = useMemo(() => {
    const sums = new Map()
    for (const t of visibleTxs) {
      if (t.type !== "expense") continue
      const key = t.subcategory || "Other"
      sums.set(key, (sums.get(key) || 0) + t.amount)
    }
    return [...sums.entries()]
      .map(([name, amount]) => ({ name, amount }))
      .sort((a, b) => b.amount - a.amount)
  }, [visibleTxs])

  const { spent, budget: periodBudget } = accountFrame(account, bucket, period)
  const { budget, noBudget, isIncome, isSavings, color, savingsColor, bigNumber, bigColor, bigLabel } =
    accountStatus(account, spent, periodBudget)
  const pace = rangePace(period, todayYmd || ymdToday())
  const settleIn = bucket?.settle_in || 0
  const settleOut = bucket?.settle_out || 0
  const maxBreakdown = Math.max(1, ...breakdown.map((b) => b.amount))

  return (
    <div className="bg-bg text-fg min-h-full">
      <div className="h-[52px] px-4 flex items-center justify-between border-b border-border sticky top-0 bg-bg z-[5]">
        <button onClick={onBack} className={`${ICON_BTN_BASE} bg-transparent`}>
          <Icon.ChevL size={20} color="#e7eaf0" />
        </button>
        <div className="text-center">
          <div className="text-[14px] font-medium">{account.display_name}</div>
          <div className="text-[11px] text-fg-dim">{period.label}</div>
        </div>
        <div className="w-8" />
      </div>

      <div className="px-4 pt-5 pb-[90px] flex flex-col gap-5">
        {loading ? (
          <Card padding={20}>
            <div className="flex items-center gap-3 mb-4">
              <Skeleton className="w-11 h-11 rounded-xl" />
              <div>
                <Skeleton className="h-6 w-44" />
                <Skeleton className="h-3 w-36 mt-2" />
              </div>
            </div>
            <Skeleton className="h-2 w-full rounded-full" />
          </Card>
        ) : (
          <Card padding={20}>
            <div className="flex items-center gap-3 mb-4">
              <AccountTile id={account.slug} size={44} />
              <div>
                <div
                  className="text-[26px] font-medium tracking-[-0.02em] tabular-nums"
                  style={{ color: bigColor }}
                >
                  {bigNumber}
                </div>
                <div className="text-[12px] text-fg-muted mt-0.5">{bigLabel}</div>
              </div>
            </div>
            {(settleIn > 0 || settleOut > 0) && (
              <div className="text-[11px] text-fg-dim mb-2">
                {settleIn > 0
                  ? `Covered at month-end · ${formatIDR(settleIn)}`
                  : `Moved to savings · ${formatIDR(settleOut)}`}
              </div>
            )}
            {!isIncome && !noBudget && (
              isSavings ? (
                <ProgressBar
                  spent={Math.max(0, Math.min(spent, budget))}
                  budget={budget}
                  height={8}
                  color={savingsColor}
                />
              ) : (
                <ProgressBar
                  spent={spent}
                  budget={budget}
                  height={8}
                  dayOfMonth={pace.elapsed}
                  daysInMonth={pace.total}
                />
              )
            )}
          </Card>
        )}

        {!loading && breakdown.length > 0 && (
          <div>
            <SectionLabel>Subcategories</SectionLabel>
            <div className="flex flex-col gap-2.5 mt-3">
              {breakdown.map((b) => (
                <div key={b.name}>
                  <div className="flex justify-between mb-1">
                    <span className="text-[12.5px] text-fg capitalize">{b.name}</span>
                    <span className="text-[12.5px] text-fg-muted tabular-nums">
                      {formatIDR(b.amount)}
                    </span>
                  </div>
                  <div className="h-1 bg-border rounded-[2px] overflow-hidden">
                    <div
                      className="h-full rounded-[2px]"
                      style={{
                        width: `${(b.amount / maxBreakdown) * 100}%`,
                        background: color,
                      }}
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        <div>
          <SectionLabel>Transactions</SectionLabel>
          <div className="mt-2">
            {loading || transactions == null ? (
              <TxListSkeleton />
            ) : visibleTxs.length === 0 ? (
              <div className="text-[12px] text-fg-dim p-4 text-center">No transactions in this period</div>
            ) : (
              visibleTxs.map((t) => (
                <TxRow
                  key={t.id}
                  tx={t}
                  onTap={onTxTap ? () => onTxTap(t) : undefined}
                />
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
