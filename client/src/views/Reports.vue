<template>
  <div class="reports">
    <div class="page-header">
      <h2>{{ t("reports.title") }}</h2>
      <p>{{ t("reports.description") }}</p>
    </div>

    <div v-if="loading" class="loading">{{ t("common.loading") }}</div>
    <div v-else-if="error" class="error">{{ error }}</div>
    <div v-else-if="isEmpty" class="card">
      <div class="empty-state">{{ t("reports.noData") }}</div>
    </div>
    <div v-else>
      <!-- Quarterly Performance -->
      <div class="card">
        <div class="card-header">
          <h3 class="card-title">{{ t("reports.quarterlyPerformance") }}</h3>
        </div>
        <div class="table-container">
          <table class="reports-table">
            <thead>
              <tr>
                <th>{{ t("reports.table.quarter") }}</th>
                <th>{{ t("reports.table.totalOrders") }}</th>
                <th>{{ t("reports.table.totalRevenue") }}</th>
                <th>{{ t("reports.table.avgOrderValue") }}</th>
                <th>{{ t("reports.table.fulfillmentRate") }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="q in quarterlyData" :key="q.quarter">
                <td>
                  <strong>{{ q.quarter }}</strong>
                </td>
                <td>{{ q.total_orders }}</td>
                <td>{{ formatCurrency(q.total_revenue, currentCurrency) }}</td>
                <td>
                  {{
                    formatCurrencyWithDecimals(
                      q.avg_order_value,
                      currentCurrency,
                      2,
                    )
                  }}
                </td>
                <td>
                  <span :class="getFulfillmentClass(q.fulfillment_rate)">
                    {{ q.fulfillment_rate }}%
                  </span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <!-- Monthly Trends Chart -->
      <div class="card">
        <div class="card-header">
          <h3 class="card-title">{{ t("reports.monthlyRevenueTrend") }}</h3>
        </div>
        <div class="chart-container">
          <div class="bar-chart">
            <div
              v-for="row in monthlyRows"
              :key="row.month"
              class="bar-wrapper"
            >
              <div class="bar-container">
                <div
                  class="bar"
                  :style="{ height: getBarHeight(row.revenue) + 'px' }"
                  :title="formatCurrency(row.revenue, currentCurrency)"
                ></div>
              </div>
              <div class="bar-label">{{ formatMonth(row.month) }}</div>
            </div>
          </div>
        </div>
      </div>

      <!-- Month-over-Month Comparison -->
      <div class="card">
        <div class="card-header">
          <h3 class="card-title">{{ t("reports.monthOverMonth") }}</h3>
        </div>
        <div class="table-container">
          <table class="reports-table">
            <thead>
              <tr>
                <th>{{ t("reports.table.month") }}</th>
                <th>{{ t("reports.table.orders") }}</th>
                <th>{{ t("reports.table.revenue") }}</th>
                <th>{{ t("reports.table.change") }}</th>
                <th>{{ t("reports.table.growthRate") }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in monthlyRows" :key="row.month">
                <td>
                  <strong>{{ formatMonth(row.month) }}</strong>
                </td>
                <td>{{ row.order_count }}</td>
                <td>{{ formatCurrency(row.revenue, currentCurrency) }}</td>
                <td>
                  <span v-if="row.change !== null" :class="row.changeClass">
                    {{ formatChange(row.change) }}
                  </span>
                  <span v-else>-</span>
                </td>
                <td>
                  <span v-if="row.change !== null" :class="row.changeClass">
                    {{ formatGrowth(row.growth) }}
                  </span>
                  <span v-else>-</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <!-- Summary Stats -->
      <div class="stats-grid">
        <div class="stat-card">
          <div class="stat-label">{{ t("reports.stats.totalRevenue") }}</div>
          <div class="stat-value">
            {{ formatCurrency(totalRevenue, currentCurrency) }}
          </div>
        </div>
        <div class="stat-card">
          <div class="stat-label">
            {{ t("reports.stats.avgMonthlyRevenue") }}
          </div>
          <div class="stat-value">
            {{ formatCurrency(avgMonthlyRevenue, currentCurrency) }}
          </div>
        </div>
        <div class="stat-card">
          <div class="stat-label">{{ t("reports.stats.totalOrders") }}</div>
          <div class="stat-value">{{ totalOrders }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">{{ t("reports.stats.bestQuarter") }}</div>
          <div class="stat-value">{{ bestQuarter }}</div>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, computed, onMounted, watch } from "vue";
import { api } from "../api";
import { useFilters } from "../composables/useFilters";
import { useI18n } from "../composables/useI18n";
import { formatCurrency, formatCurrencyWithDecimals } from "../utils/currency";

// Order matches the months.* locale keys
const MONTH_KEYS = [
  "jan",
  "feb",
  "mar",
  "apr",
  "may",
  "jun",
  "jul",
  "aug",
  "sep",
  "oct",
  "nov",
  "dec",
];
const MAX_BAR_HEIGHT = 200;

export default {
  name: "Reports",
  setup() {
    const { t, currentCurrency, currentLocale } = useI18n();

    const loading = ref(true);
    const error = ref(null);
    const quarterlyData = ref([]);
    const monthlyData = ref([]);

    // Use shared filters
    const {
      selectedPeriod,
      selectedLocation,
      selectedCategory,
      selectedStatus,
      getCurrentFilters,
    } = useFilters();

    const loadReports = async () => {
      try {
        loading.value = true;
        error.value = null; // clear a previous failure so a reload can recover
        const filters = getCurrentFilters();
        const [quarterly, monthly] = await Promise.all([
          api.getQuarterlyReports(filters),
          api.getMonthlyTrends(filters),
        ]);
        quarterlyData.value = quarterly;
        monthlyData.value = monthly;
      } catch (err) {
        error.value = `${t("reports.loadError")}: ${err.message}`;
        console.error("Failed to load reports:", err);
      } finally {
        loading.value = false;
      }
    };

    // Reload when any global filter changes
    watch(
      [selectedPeriod, selectedLocation, selectedCategory, selectedStatus],
      () => {
        loadReports();
      },
    );

    const isEmpty = computed(
      () => quarterlyData.value.length === 0 && monthlyData.value.length === 0,
    );

    // Monthly rows with change/growth against the previous row precomputed.
    // change === null marks the first row (no previous month to compare with).
    const monthlyRows = computed(() => {
      return monthlyData.value.map((row, index) => {
        if (index === 0)
          return { ...row, change: null, growth: null, changeClass: "" };
        const previous = monthlyData.value[index - 1].revenue;
        const change = row.revenue - previous;
        // Growth is undefined when the previous month had no revenue
        const growth = previous === 0 ? null : (change / previous) * 100;
        const changeClass =
          change > 0 ? "positive-change" : change < 0 ? "negative-change" : "";
        return { ...row, change, growth, changeClass };
      });
    });

    const totalRevenue = computed(() =>
      monthlyData.value.reduce((sum, m) => sum + m.revenue, 0),
    );
    const totalOrders = computed(() =>
      monthlyData.value.reduce((sum, m) => sum + m.order_count, 0),
    );
    const avgMonthlyRevenue = computed(() => {
      return monthlyData.value.length > 0
        ? totalRevenue.value / monthlyData.value.length
        : 0;
    });

    const bestQuarter = computed(() => {
      let best = null;
      for (const q of quarterlyData.value) {
        if (best === null || q.total_revenue > best.total_revenue) best = q;
      }
      // Show '-' when there is no data or no revenue at all
      return best && best.total_revenue > 0 ? best.quarter : "-";
    });

    // Computed once, not per bar
    const maxRevenue = computed(() =>
      Math.max(0, ...monthlyData.value.map((m) => m.revenue)),
    );

    const getBarHeight = (revenue) => {
      if (maxRevenue.value === 0) return 0;
      return (revenue / maxRevenue.value) * MAX_BAR_HEIGHT;
    };

    // Convert YYYY-MM to a localized label; '-' for malformed input.
    // Japanese puts the year first ("2025年3月"); English uses "Mar 2025".
    const formatMonth = (monthStr) => {
      const match = /^(\d{4})-(\d{2})$/.exec(monthStr || "");
      if (!match) return "-";
      const key = MONTH_KEYS[parseInt(match[2], 10) - 1];
      if (!key) return "-";
      const monthLabel = t(`months.${key}`);
      return currentLocale.value === "ja"
        ? `${match[1]}年${monthLabel}`
        : `${monthLabel} ${match[1]}`;
    };

    const getFulfillmentClass = (rate) => {
      if (rate >= 90) return "badge success";
      if (rate >= 75) return "badge warning";
      return "badge danger";
    };

    // Signed absolute value; the currency formatter is only given a non-negative amount
    const formatChange = (change) => {
      const formatted = formatCurrency(Math.abs(change), currentCurrency.value);
      if (change > 0) return `+${formatted}`;
      if (change < 0) return `-${formatted}`;
      return formatted;
    };

    const formatGrowth = (growth) => {
      if (growth === null) return t("reports.notApplicable");
      return `${growth > 0 ? "+" : ""}${growth.toFixed(1)}%`;
    };

    onMounted(loadReports);

    return {
      t,
      loading,
      error,
      isEmpty,
      quarterlyData,
      monthlyRows,
      totalRevenue,
      avgMonthlyRevenue,
      totalOrders,
      bestQuarter,
      currentCurrency,
      formatCurrency,
      formatCurrencyWithDecimals,
      getBarHeight,
      formatMonth,
      getFulfillmentClass,
      formatChange,
      formatGrowth,
    };
  },
};
</script>

<style scoped>
.reports {
  padding: 0;
}

.card {
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  padding: var(--space-6);
  margin-bottom: var(--space-6);
  box-shadow: var(--shadow-sm);
}

.card-header {
  margin-bottom: 1.5rem;
}

.card-title {
  font-size: 1.25rem;
  font-weight: 600;
  color: var(--color-text);
  margin: 0;
}

.reports-table {
  width: 100%;
  border-collapse: collapse;
}

.reports-table th {
  background: var(--color-surface-sunken);
  padding: 0.75rem;
  text-align: left;
  font-weight: 600;
  color: var(--color-text-muted);
  border-bottom: 2px solid var(--color-border);
}

.reports-table td {
  padding: 0.75rem;
  border-bottom: 1px solid var(--color-border);
}

.reports-table tr:hover {
  background: var(--color-surface-sunken);
}

.chart-container {
  padding: 2rem 1rem;
  min-height: 300px;
}

.bar-chart {
  display: flex;
  align-items: flex-end;
  justify-content: space-around;
  height: 250px;
  gap: 0.5rem;
}

.bar-wrapper {
  display: flex;
  flex-direction: column;
  align-items: center;
  flex: 1;
  max-width: 80px;
}

.bar-container {
  height: 200px;
  display: flex;
  align-items: flex-end;
  width: 100%;
}

.bar {
  width: 100%;
  background: linear-gradient(to top, #3b82f6, #60a5fa);
  border-radius: 4px 4px 0 0;
  transition: all 0.3s;
  cursor: pointer;
}

.bar:hover {
  background: linear-gradient(to top, #2563eb, #3b82f6);
}

.bar-label {
  margin-top: 1.5rem; /* room for the rotated label */
  font-size: 0.75rem;
  color: var(--color-text-muted);
  text-align: center;
  transform: rotate(-45deg);
  white-space: nowrap;
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
  gap: 1rem;
  margin-top: 1.5rem;
}

.stat-card {
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  padding: var(--space-5);
  box-shadow: var(--shadow-sm);
  border-left: 4px solid #3b82f6; /* brand accent, intentionally not themed */
}

.stat-label {
  font-size: 0.875rem;
  color: var(--color-text-muted);
  margin-bottom: 0.5rem;
}

.stat-value {
  font-size: 1.875rem;
  font-weight: 700;
  color: var(--color-text);
}

.badge {
  padding: 0.25rem 0.75rem;
  border-radius: 9999px;
  font-size: 0.875rem;
  font-weight: 500;
}

.badge.success {
  background: var(--color-success-soft);
  color: var(--color-success-text);
}

.badge.warning {
  background: var(--color-warning-soft);
  color: var(--color-warning-text);
}

.badge.danger {
  background: var(--color-danger-soft);
  color: var(--color-danger-text);
}

.positive-change {
  color: var(--color-success-text);
  font-weight: 600;
}

.negative-change {
  color: var(--color-danger);
  font-weight: 600;
}

.empty-state {
  padding: var(--space-6);
  color: var(--color-text-muted);
  text-align: center;
}

.loading {
  text-align: center;
  padding: 3rem;
  color: var(--color-text-muted);
}

.error {
  background: var(--color-danger-soft);
  color: var(--color-danger-text);
  padding: 1rem;
  border-radius: 8px;
  margin: 1rem 0;
}
</style>
