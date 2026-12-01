import { TOKENS, statusFor } from "./tokens"
import { formatIDR } from "./format"

// Headline + colors for an account given its period framing (see accountFrame).
// Shared by AccountCard and CategoryDetail so both always tell the same story.
// budgetProp: the period's budget; null = no budget framing (all time);
// undefined = fall back to the account's monthly_budget.
export function accountStatus(account, spent, budgetProp) {
  const noBudget = budgetProp === null
  const budget = budgetProp === undefined ? account.monthly_budget || 0 : budgetProp || 0
  const isIncome = account.type === "income"
  const isSavings = account.type === "savings"
  const remaining = budget - spent
  // Savings flip the framing: reaching the target is good, falling short is bad.
  const over = !isSavings && remaining < 0
  const savingsColor = spent >= budget ? TOKENS.green : TOKENS.red
  const color = isSavings ? savingsColor : statusFor(remaining, Math.max(1, budget))

  let bigNumber, bigColor, bigLabel
  if (isIncome) {
    bigNumber = formatIDR(spent)
    bigColor = TOKENS.income
    bigLabel = "received"
  } else if (noBudget) {
    bigNumber = formatIDR(spent)
    bigColor = isSavings ? "var(--accent)" : TOKENS.fg
    bigLabel = isSavings ? "saved" : "spent"
  } else if (isSavings) {
    bigNumber = `${formatIDR(spent)} saved`
    bigColor = savingsColor
    bigLabel = spent > budget
      ? `+${formatIDR(spent - budget)} above ${formatIDR(budget)} target`
      : `of ${formatIDR(budget)} target`
  } else if (over) {
    bigNumber = `Over by ${formatIDR(Math.abs(remaining))}`
    bigColor = TOKENS.red
    bigLabel = `Spent ${formatIDR(spent)} of ${formatIDR(budget)}`
  } else {
    bigNumber = `${formatIDR(remaining)} left`
    bigColor = TOKENS.fg
    bigLabel = `Spent ${formatIDR(spent)} of ${formatIDR(budget)}`
  }

  return {
    budget,
    noBudget,
    isIncome,
    isSavings,
    over,
    color,
    savingsColor,
    bigNumber,
    bigColor,
    bigLabel,
  }
}
