<template>
  <div class="restocking">
    <div class="page-header">
      <h2>{{ t('restocking.title') }}</h2>
      <p>{{ t('restocking.description') }}</p>
    </div>

    <div v-if="loading" class="loading">{{ t('common.loading') }}</div>
    <div v-else-if="error" class="error">{{ error }}</div>
    <div v-else>
      <div class="stats-grid">
        <div class="stat-card info">
          <div class="stat-label">{{ t('restocking.budget') }}</div>
          <div class="stat-value">{{ money(budget) }}</div>
        </div>
        <div class="stat-card success">
          <div class="stat-label">{{ t('restocking.selectedTotal') }}</div>
          <div class="stat-value">{{ money(selectedTotal) }}</div>
        </div>
        <div class="stat-card warning">
          <div class="stat-label">{{ t('restocking.remaining') }}</div>
          <div class="stat-value">{{ money(remaining) }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">{{ t('restocking.itemsSelected') }}</div>
          <div class="stat-value">{{ recommendations.length }}</div>
        </div>
      </div>

      <div class="card budget-card">
        <label class="budget-label" for="budget-slider">
          {{ t('restocking.budget') }}: <strong>{{ money(budget) }}</strong>
        </label>
        <input
          id="budget-slider"
          v-model.number="budget"
          type="range"
          min="0"
          :max="maxBudget"
          :step="STEP"
          class="budget-slider"
          :disabled="candidates.length === 0"
        />
        <div class="budget-hint">{{ t('restocking.budgetHint') }}</div>
      </div>

      <div v-if="orderResult" class="success-message">
        {{ t('restocking.success', { orderNumber: orderResult.order_number }) }}
        <router-link to="/orders">{{ t('restocking.viewInOrders') }}</router-link>
      </div>
      <div v-if="submitError" class="error submit-error">{{ submitError }}</div>

      <div class="card">
        <div class="card-header header-row">
          <h3 class="card-title">{{ t('restocking.recommendedItems') }}</h3>
          <button
            class="btn-primary"
            :disabled="recommendations.length === 0 || submitting"
            @click="placeOrder"
          >
            {{ submitting ? t('restocking.placing') : t('restocking.placeOrder') }}
          </button>
        </div>

        <div v-if="candidates.length === 0" class="empty">{{ t('restocking.noCandidates') }}</div>
        <div v-else-if="recommendations.length === 0" class="empty">{{ t('restocking.noItems') }}</div>
        <div v-else class="table-container">
          <table>
            <thead>
              <tr>
                <th>{{ t('restocking.table.sku') }}</th>
                <th>{{ t('restocking.table.itemName') }}</th>
                <th>{{ t('restocking.table.trend') }}</th>
                <th>{{ t('restocking.table.onHand') }}</th>
                <th>{{ t('restocking.table.forecast') }}</th>
                <th>{{ t('restocking.table.quantity') }}</th>
                <th>{{ t('restocking.table.unitCost') }}</th>
                <th>{{ t('restocking.table.lineTotal') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="rec in recommendations" :key="rec.sku">
                <td><strong>{{ rec.sku }}</strong></td>
                <td>{{ translateProductName(rec.name) }}</td>
                <td>
                  <span :class="['badge', rec.trend]">{{ t(`trends.${rec.trend}`) }}</span>
                </td>
                <td>{{ rec.onHand }}</td>
                <td>{{ rec.forecast }}</td>
                <td>
                  <strong>{{ rec.quantity }}</strong>
                  <div v-if="rec.partial" class="partial-note">
                    {{ t('restocking.partial', { quantity: rec.quantity, full: rec.fullQuantity }) }}
                  </div>
                </td>
                <td>{{ formatCurrencyWithDecimals(rec.unit_cost, currentCurrency, 2) }}</td>
                <td><strong>{{ money(rec.lineTotalCents / 100) }}</strong></td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { api } from '../api'
import { useI18n } from '../composables/useI18n'
import { formatCurrency, formatCurrencyWithDecimals } from '../utils/currency'

const { t, currentCurrency, translateProductName } = useI18n()

const STEP = 500
const forecasts = ref([])
const loading = ref(true)
const error = ref(null)
const budget = ref(0) // always USD; converted only for display
const submitting = ref(false)
const submitError = ref(null)
const orderResult = ref(null)

const money = (amount) => formatCurrency(amount, currentCurrency.value)

const toCents = (usd) => Math.round(usd * 100)

// Items whose forecasted demand exceeds stock, most urgent first.
const candidates = computed(() => {
  const list = forecasts.value
    .map((f) => {
      const quantity = Math.max(f.forecasted_demand - f.quantity_on_hand, 0)
      return { ...f, quantity, lineCostCents: quantity * toCents(f.unit_cost) }
    })
    .filter((c) => c.quantity > 0)

  // 'increasing' trend first, then largest shortfall first
  return list.sort((a, b) => {
    const ai = a.trend === 'increasing' ? 0 : 1
    const bi = b.trend === 'increasing' ? 0 : 1
    if (ai !== bi) return ai - bi
    return b.quantity - a.quantity
  })
})

// Slider max: cost of fully restocking everything, rounded up to the next step of 1000
const maxBudget = computed(() => {
  const totalCents = candidates.value.reduce((sum, c) => sum + c.lineCostCents, 0)
  return Math.ceil(totalCents / 100 / 1000) * 1000
})

/*
 * Greedy allocation: walk candidates in priority order. If the full quantity fits in the
 * remaining budget, take it. Otherwise take as many units as still fit (floor), if at least 1.
 * Arithmetic is done in integer cents so the total can never exceed the budget through float error.
 */
const recommendations = computed(() => {
  let remainingCents = toCents(budget.value)
  const result = []
  for (const c of candidates.value) {
    const unitCents = toCents(c.unit_cost)
    let quantity = 0
    if (c.lineCostCents <= remainingCents) {
      quantity = c.quantity
    } else if (unitCents > 0) {
      quantity = Math.floor(remainingCents / unitCents)
    }
    if (quantity < 1) continue
    const lineTotalCents = quantity * unitCents
    remainingCents -= lineTotalCents
    result.push({
      sku: c.item_sku,
      name: c.item_name,
      trend: c.trend,
      onHand: c.quantity_on_hand,
      forecast: c.forecasted_demand,
      unit_cost: c.unit_cost,
      quantity,
      fullQuantity: c.quantity,
      partial: quantity < c.quantity,
      lineTotalCents
    })
  }
  return result
})

const selectedTotalCents = computed(() =>
  recommendations.value.reduce((sum, r) => sum + r.lineTotalCents, 0)
)
const selectedTotal = computed(() => selectedTotalCents.value / 100)
const remaining = computed(() => (toCents(budget.value) - selectedTotalCents.value) / 100)

const loadData = async () => {
  try {
    loading.value = true
    error.value = null
    forecasts.value = await api.getDemandForecasts()
    // Default to 50% of max, snapped to the slider step
    budget.value = Math.round(maxBudget.value * 0.5 / STEP) * STEP
  } catch (err) {
    error.value = 'Failed to load demand forecasts: ' + err.message
  } finally {
    loading.value = false
  }
}

const placeOrder = async () => {
  if (recommendations.value.length === 0 || submitting.value) return
  submitting.value = true
  submitError.value = null
  orderResult.value = null
  try {
    orderResult.value = await api.createRestockOrder({
      items: recommendations.value.map((r) => ({
        sku: r.sku,
        name: r.name,
        quantity: r.quantity,
        unit_cost: r.unit_cost
      })),
      budget: budget.value
    })
  } catch (err) {
    submitError.value = err.response?.data?.detail || t('common.error')
  } finally {
    submitting.value = false
  }
}

onMounted(loadData)
</script>

<style scoped>
.budget-card {
  /* padding, border, radius and shadow come from the global .card */
  margin-bottom: var(--space-6);
}

.budget-label {
  display: block;
  font-size: var(--text-sm);
  color: var(--color-text-muted);
  margin-bottom: var(--space-3);
}

.budget-label strong {
  color: var(--color-text);
}

/* Themed range slider. Pseudo-elements must be styled per engine (WebKit / Firefox);
   rules can't be combined in one selector list or the browser drops the whole list. */
.budget-slider {
  width: 100%;
  height: 20px;
  background: transparent;
  cursor: pointer;
  -webkit-appearance: none;
  appearance: none;
}

.budget-slider::-webkit-slider-runnable-track {
  height: 6px;
  border-radius: 999px;
  /* tinted with the brand color; color-mix keeps it readable in both themes */
  background: color-mix(in srgb, var(--color-primary) 28%, var(--color-surface-muted));
}

.budget-slider::-moz-range-track {
  height: 6px;
  border-radius: 999px;
  /* tinted with the brand color; color-mix keeps it readable in both themes */
  background: color-mix(in srgb, var(--color-primary) 28%, var(--color-surface-muted));
}

.budget-slider::-moz-range-progress {
  height: 6px;
  border-radius: 999px;
  background: var(--color-primary);
}

.budget-slider::-webkit-slider-thumb {
  -webkit-appearance: none;
  width: 18px;
  height: 18px;
  margin-top: -6px; /* centers the 18px thumb on the 6px track */
  border-radius: 50%;
  background: var(--color-primary);
  border: 3px solid var(--color-surface);
  box-shadow: 0 0 0 1px var(--color-primary), var(--shadow-sm);
}

.budget-slider::-moz-range-thumb {
  width: 12px;
  height: 12px;
  border-radius: 50%;
  background: var(--color-primary);
  border: 3px solid var(--color-surface);
  box-shadow: 0 0 0 1px var(--color-primary), var(--shadow-sm);
}

.budget-slider:focus-visible {
  outline: none;
}
.budget-slider:focus-visible::-webkit-slider-thumb {
  box-shadow: 0 0 0 1px var(--color-primary), 0 0 0 5px var(--color-focus-ring);
}
.budget-slider:focus-visible::-moz-range-thumb {
  box-shadow: 0 0 0 1px var(--color-primary), 0 0 0 5px var(--color-focus-ring);
}

.budget-hint {
  font-size: var(--text-xs);
  color: var(--color-text-muted);
  margin-top: var(--space-2);
}

.header-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.btn-primary {
  background: var(--color-primary);
  color: var(--color-primary-contrast);
  border: 1px solid var(--color-primary);
  border-radius: var(--radius-md);
  padding: var(--space-2) var(--space-5);
  font-size: var(--text-sm);
  font-weight: 600;
  font-family: inherit;
  cursor: pointer;
  transition: background var(--duration) var(--ease);
}

.btn-primary:hover:not(:disabled) {
  background: var(--color-primary-hover);
  border-color: var(--color-primary-hover);
}

.btn-primary:disabled {
  background: var(--color-surface-muted);
  border-color: var(--color-border);
  color: var(--color-text-subtle);
  cursor: not-allowed;
}

.success-message {
  background: var(--color-success-soft);
  border: 1px solid var(--color-success);
  color: var(--color-success-text);
  border-radius: var(--radius-md);
  padding: var(--space-3) var(--space-4);
  margin-bottom: var(--space-4);
  font-size: var(--text-sm);
}

.success-message a {
  margin-left: var(--space-2);
  color: var(--color-success-text);
  font-weight: 600;
}

.submit-error {
  margin-bottom: var(--space-4);
}

.partial-note {
  font-size: var(--text-xs);
  color: var(--color-warning-text);
}

.empty {
  padding: var(--space-6);
  color: var(--color-text-muted);
  text-align: center;
}
</style>
