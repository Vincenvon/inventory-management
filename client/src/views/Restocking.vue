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
  padding: 1.25rem 1.5rem;
  margin-bottom: 1.5rem;
}

.budget-label {
  display: block;
  font-size: 0.875rem;
  color: #64748b;
  margin-bottom: 0.75rem;
}

.budget-label strong {
  color: #0f172a;
}

.budget-slider {
  width: 100%;
  accent-color: #0f172a;
}

.budget-hint {
  font-size: 0.813rem;
  color: #64748b;
  margin-top: 0.5rem;
}

.header-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.btn-primary {
  background: #0f172a;
  color: white;
  border: 1px solid #0f172a;
  border-radius: 6px;
  padding: 0.5rem 1.25rem;
  font-size: 0.875rem;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.2s;
}

.btn-primary:hover:not(:disabled) {
  background: #1e293b;
}

.btn-primary:disabled {
  background: #cbd5e1;
  border-color: #cbd5e1;
  cursor: not-allowed;
}

.success-message {
  background: #d1fae5;
  border: 1px solid #10b981;
  color: #065f46;
  border-radius: 8px;
  padding: 0.75rem 1rem;
  margin-bottom: 1rem;
  font-size: 0.875rem;
}

.success-message a {
  margin-left: 0.5rem;
  color: #065f46;
  font-weight: 600;
}

.submit-error {
  margin-bottom: 1rem;
}

.partial-note {
  font-size: 0.75rem;
  color: #b45309;
}

.empty {
  padding: 1.5rem;
  color: #64748b;
  text-align: center;
}
</style>
