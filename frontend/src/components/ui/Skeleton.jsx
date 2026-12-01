import Card from "./Card"

// Pulsing placeholder block. Size it with className (w-*/h-*) or style.
export function Skeleton({ className = "", style }) {
  return (
    <div
      className={`bg-card-hi rounded-md animate-pulse ${className}`}
      style={style}
    />
  )
}

// Same footprint as AccountCard, so the layout doesn't jump when data lands.
export function AccountCardSkeleton() {
  return (
    <Card padding={14}>
      <div className="flex items-start gap-3 mb-3">
        <Skeleton className="w-9 h-9 rounded-[10px]" />
        <div className="flex-1">
          <Skeleton className="h-3.5 w-28" />
          <Skeleton className="h-2.5 w-20 mt-1.5" />
        </div>
      </div>
      <Skeleton className="h-5 w-36 mb-1.5" />
      <Skeleton className="h-3 w-44 mb-3" />
      <Skeleton className="h-1.5 w-full rounded-full" />
    </Card>
  )
}

// Same footprint as TxRow.
export function TxRowSkeleton() {
  return (
    <div className="flex items-center gap-3 py-3 px-1 border-b border-border">
      <Skeleton className="w-8 h-8 rounded-[9px]" />
      <div className="flex-1">
        <Skeleton className="h-3.5 w-24" />
        <Skeleton className="h-2.5 w-36 mt-1.5" />
      </div>
      <Skeleton className="h-3.5 w-20" />
    </div>
  )
}

export function TxListSkeleton({ rows = 6 }) {
  return Array.from({ length: rows }, (_, i) => <TxRowSkeleton key={i} />)
}

// Label + value pair, for summary strips / stat rows.
export function StatSkeleton({ valueClassName = "h-5 w-20" }) {
  return (
    <div className="py-1">
      <Skeleton className="h-2.5 w-12" />
      <Skeleton className={`mt-2 ${valueClassName}`} />
    </div>
  )
}

export function HeroSkeleton() {
  return (
    <Card padding={20} style={{ height: 172 }}>
      <div className="flex items-center gap-5 h-full">
        <Skeleton className="w-[120px] h-[120px] rounded-full shrink-0" />
        <div className="flex-1">
          <Skeleton className="h-3 w-24" />
          <Skeleton className="h-7 w-40 mt-2" />
          <div className="flex gap-6 mt-4">
            <StatSkeleton valueClassName="h-3.5 w-16" />
            <StatSkeleton valueClassName="h-3.5 w-16" />
          </div>
        </div>
      </div>
    </Card>
  )
}
