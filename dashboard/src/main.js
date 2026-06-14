// ==============================================================================
// OPTISALES MAIN LOGIC - INTERACTIVE DASHBOARD & SIMULATION ENGINE
// ==============================================================================

import data from './data.json';

// Global variables for Chart instances (so we can destroy/re-create them)
let charts = {};

// Formatting Utilities
const formatCurrency = (val) => {
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
    maximumFractionDigits: 0
  }).format(val);
};

const formatPercent = (val) => {
  return `${val.toFixed(1)}%`;
};

// Initial Page Load Setup
document.addEventListener('DOMContentLoaded', () => {
  initApp();
});

function initApp() {
  // 1. Populate Header & KPIs
  populateKPIs();
  
  // 2. Populate Tables (Overview, Leakage, Regional, Customer)
  populateTables();

  // 3. Tab Navigation Binding
  setupNavigation();

  // 4. Draw Initial Overview Tab Charts
  drawOverviewCharts();

  // 5. Setup Simulator Sliders & Logic
  setupSimulator();
}

// Populate standard KPI cards
function populateKPIs() {
  document.getElementById('kpi-gross-revenue').innerText = formatCurrency(data.kpis.gross_revenue);
  document.getElementById('kpi-discounts').innerText = formatCurrency(data.kpis.discounts);
  
  const discountPctOfGross = (data.kpis.discounts / data.kpis.gross_revenue) * 100;
  document.getElementById('kpi-discount-pct').innerText = `${formatPercent(discountPctOfGross)} of gross revenue`;
  
  document.getElementById('kpi-net-sales').innerText = formatCurrency(data.kpis.net_sales);
  document.getElementById('kpi-net-profit').innerText = formatCurrency(data.kpis.net_profit);
  document.getElementById('kpi-profit-margin').innerText = `Net Margin: ${formatPercent(data.kpis.net_margin_pct)}`;
  
  // Update statistical callouts in Leakage tab
  document.getElementById('correlation-coef').innerText = data.statistical_insight.discount_margin_correlation.toFixed(2);
  document.getElementById('tipping-point-callout').innerText = `${data.statistical_insight.discount_tipping_point_pct}%`;
  
  // Update Customer concentration share text
  const topDecile = data.customer_concentration.find(d => d.spend_decile === 1);
  if (topDecile) {
    document.getElementById('top-decile-sales-share').innerText = formatPercent(topDecile.spend_pct_of_total);
  }
}

// Populate HTML Tables dynamically
function populateTables() {
  // Top Winners Table
  const winnersBody = document.querySelector('#top-winners-table tbody');
  winnersBody.innerHTML = '';
  data.top_winners.forEach(w => {
    winnersBody.innerHTML += `
      <tr>
        <td>${w.category}</td>
        <td style="font-weight: 500;">${w.subcategory}</td>
        <td>${formatCurrency(w.sales)}</td>
        <td class="text-positive">${formatCurrency(w.profit)}</td>
        <td><span class="text-positive">${formatPercent(w.margin_pct)}</span></td>
      </tr>
    `;
  });

  // Top Drainers Table
  const drainersBody = document.querySelector('#top-drainers-table tbody');
  drainersBody.innerHTML = '';
  data.top_drainers.forEach(d => {
    const isNegative = d.profit < 0;
    drainersBody.innerHTML += `
      <tr>
        <td>${d.category}</td>
        <td style="font-weight: 500;">${d.subcategory}</td>
        <td>${formatCurrency(d.sales)}</td>
        <td class="${isNegative ? 'text-negative' : ''}">${formatCurrency(d.profit)}</td>
        <td><span class="${isNegative ? 'text-negative' : ''}">${formatPercent(d.margin_pct)}</span></td>
      </tr>
    `;
  });

  // Leakage Breakdown Table
  const leakageBody = document.querySelector('#leakage-table tbody');
  leakageBody.innerHTML = '';
  data.profit_leakage.forEach(l => {
    leakageBody.innerHTML += `
      <tr>
        <td style="font-weight: 500;">${l.category}</td>
        <td>${formatCurrency(l.gross_revenue)}</td>
        <td class="text-negative">-${formatCurrency(l.revenue_lost_to_discounts)}</td>
        <td class="text-negative">-${formatCurrency(l.revenue_lost_to_returns)}</td>
        <td>${formatCurrency(l.total_shipping_costs)}</td>
        <td class="text-positive">${formatCurrency(l.actual_net_profit)}</td>
      </tr>
    `;
  });

  // Regional Performance Table
  const regBody = document.querySelector('#regional-rank-table tbody');
  regBody.innerHTML = '';
  // Show only top 10 ranked items for display density
  data.regional_performance.filter(r => r.margin_rank_in_region <= 3).forEach(r => {
    const isNegative = r.net_profit < 0;
    regBody.innerHTML += `
      <tr>
        <td style="font-weight: 600; color: var(--accent-cyan);">${r.region}</td>
        <td>${r.subcategory}</td>
        <td>${formatCurrency(r.sales)}</td>
        <td class="${isNegative ? 'text-negative' : ''}">${formatCurrency(r.net_profit)}</td>
        <td class="${isNegative ? 'text-negative' : 'text-positive'}">${formatPercent(r.margin_pct)}</td>
        <td style="text-align: center; font-weight: bold;">Rank ${r.margin_rank_in_region}</td>
      </tr>
    `;
  });

  // Customer Concentration Table
  const custBody = document.querySelector('#customer-decile-table tbody');
  custBody.innerHTML = '';
  data.customer_concentration.forEach(c => {
    custBody.innerHTML += `
      <tr>
        <td style="font-weight: 600;">Decile ${c.spend_decile}</td>
        <td>${c.customer_count}</td>
        <td>${formatCurrency(c.decile_total_spend)}</td>
        <td class="${c.decile_total_profit < 0 ? 'text-negative' : 'text-positive'}">${formatCurrency(c.decile_total_profit)}</td>
        <td>${formatPercent(c.spend_pct_of_total)}</td>
      </tr>
    `;
  });
}

// Navigation Handling
function setupNavigation() {
  const navItems = document.querySelectorAll('.nav-item');
  const tabPanes = document.querySelectorAll('.tab-pane');

  navItems.forEach(item => {
    item.addEventListener('click', () => {
      // Set active nav
      navItems.forEach(n => n.classList.remove('active'));
      item.classList.add('active');

      // Set active tab content
      const tabId = item.getAttribute('data-tab');
      tabPanes.forEach(pane => pane.classList.remove('active'));
      document.getElementById(`tab-${tabId}`).classList.add('active');

      // Update Header Title
      document.getElementById('page-title').innerText = item.querySelector('span').innerText;

      // Draw tab-specific charts on activation
      triggerTabCharts(tabId);
    });
  });
}

// Draw charts dynamically when tab is selected to save load time and handle canvas resizing
function triggerTabCharts(tabId) {
  // Clear charts that are not in current view
  if (tabId === 'overview') {
    drawOverviewCharts();
  } else if (tabId === 'leakage') {
    drawLeakageCharts();
  } else if (tabId === 'regional') {
    drawRegionalCharts();
  } else if (tabId === 'customers') {
    drawCustomerCharts();
  } else if (tabId === 'simulator') {
    updateSimulation();
  }
}

// Helper to destroy chart if it exists
function clearChart(chartKey) {
  if (charts[chartKey]) {
    charts[chartKey].destroy();
  }
}

// ==============================================================================
// CHART RENDERINGS
// ==============================================================================

// 1. Overview Tab Charts
function drawOverviewCharts() {
  clearChart('trend');
  clearChart('category');

  const months = data.mom_trends.map(t => t.month);
  const sales = data.mom_trends.map(t => t.sales);
  const profits = data.mom_trends.map(t => t.profit);

  const ctxTrend = document.getElementById('trendChart').getContext('2d');
  charts.trend = new Chart(ctxTrend, {
    type: 'line',
    data: {
      labels: months,
      datasets: [
        {
          label: 'Sales Revenue',
          data: sales,
          borderColor: '#06b6d4',
          backgroundColor: 'rgba(6, 182, 212, 0.1)',
          fill: true,
          tension: 0.3,
          yAxisID: 'y'
        },
        {
          label: 'Net Profit',
          data: profits,
          borderColor: '#10b981',
          backgroundColor: 'rgba(16, 185, 129, 0.1)',
          fill: true,
          tension: 0.3,
          yAxisID: 'y'
        }
      ]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { labels: { color: '#f8fafc', font: { family: 'Outfit' } } }
      },
      scales: {
        x: { grid: { color: 'rgba(255,255,255,0.05)' }, ticks: { color: '#94a3b8' } },
        y: { grid: { color: 'rgba(255,255,255,0.05)' }, ticks: { color: '#94a3b8' } }
      }
    }
  });

  // Category sales and margins
  const categories = data.profit_leakage.map(l => l.category);
  const catSales = data.profit_leakage.map(l => l.gross_revenue);
  const catProfit = data.profit_leakage.map(l => l.actual_net_profit);

  const ctxCat = document.getElementById('categoryChart').getContext('2d');
  charts.category = new Chart(ctxCat, {
    type: 'bar',
    data: {
      labels: categories,
      datasets: [
        { label: 'Gross Sales', data: catSales, backgroundColor: '#06b6d4' },
        { label: 'Net Profit', data: catProfit, backgroundColor: '#10b981' }
      ]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { labels: { color: '#f8fafc', font: { family: 'Outfit' } } }
      },
      scales: {
        x: { grid: { color: 'rgba(255,255,255,0.05)' }, ticks: { color: '#94a3b8' } },
        y: { grid: { color: 'rgba(255,255,255,0.05)' }, ticks: { color: '#94a3b8' } }
      }
    }
  });
}

// 2. Leakage Tab Charts
function drawLeakageCharts() {
  clearChart('leakageWaterfall');
  clearChart('discountImpact');

  // Leakage Waterfall simulation (Gross Rev -> Discounts -> Returns -> Shipping -> Net Profit)
  const ctxLeak = document.getElementById('leakageWaterfallChart').getContext('2d');
  
  // Aggregate leakage vectors
  const gross = data.kpis.gross_revenue;
  const discounts = -data.kpis.discounts;
  // Calculate total return sales refunded
  const returns = -data.profit_leakage.reduce((sum, item) => sum + item.revenue_lost_to_returns, 0);
  const shipping = -data.kpis.shipping;
  const netProfit = data.kpis.net_profit;

  charts.leakageWaterfall = new Chart(ctxLeak, {
    type: 'bar',
    data: {
      labels: ['Gross Revenue', 'Promo Discounts', 'Refunded Returns', 'Shipping Fees', 'Net Profit'],
      datasets: [{
        label: 'Financial Flow ($)',
        data: [gross, discounts, returns, shipping, netProfit],
        backgroundColor: [
          '#06b6d4', // Cyan
          '#f59e0b', // Amber
          '#f43f5e', // Rose
          '#64748b', // Muted Slate
          '#10b981'  // Emerald
        ]
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false }
      },
      scales: {
        x: { grid: { display: false }, ticks: { color: '#94a3b8', font: { family: 'Outfit' } } },
        y: { grid: { color: 'rgba(255,255,255,0.05)' }, ticks: { color: '#94a3b8' } }
      }
    }
  });

  // Discount impact scatter/line
  const discountTiers = data.discount_impact.map(d => `${d.discount_percent * 100}%`);
  const tierMargins = data.discount_impact.map(d => d.net_margin_pct);

  const ctxDisc = document.getElementById('discountImpactChart').getContext('2d');
  charts.discountImpact = new Chart(ctxDisc, {
    type: 'line',
    data: {
      labels: discountTiers,
      datasets: [{
        label: 'Net Margin % by Discount Level',
        data: tierMargins,
        borderColor: '#f43f5e',
        backgroundColor: 'rgba(244, 63, 94, 0.05)',
        fill: true,
        pointBackgroundColor: '#f43f5e',
        pointRadius: 6,
        tension: 0.1
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { labels: { color: '#f8fafc', font: { family: 'Outfit' } } }
      },
      scales: {
        x: { grid: { color: 'rgba(255,255,255,0.05)' }, ticks: { color: '#94a3b8' } },
        y: { 
          grid: { color: 'rgba(255,255,255,0.05)' }, 
          ticks: { color: '#94a3b8' },
          title: { display: true, text: 'Margin (%)', color: '#94a3b8' }
        }
      }
    }
  });
}

// 3. Regional Tab Charts
function drawRegionalCharts() {
  clearChart('regionalSales');

  // Aggregate regional sales and profit
  const regions = ['East', 'West', 'Central', 'South'];
  const regionalSales = [];
  const regionalProfit = [];

  // Group performance df to region level
  regions.forEach(r => {
    const regionData = data.regional_performance.filter(x => x.region === r);
    const salesSum = regionData.reduce((sum, item) => sum + item.sales, 0);
    const profitSum = regionData.reduce((sum, item) => sum + item.net_profit, 0);
    regionalSales.push(salesSum);
    regionalProfit.push(profitSum);
  });

  const ctxReg = document.getElementById('regionalSalesChart').getContext('2d');
  charts.regionalSales = new Chart(ctxReg, {
    type: 'bar',
    data: {
      labels: regions,
      datasets: [
        { label: 'Sales', data: regionalSales, backgroundColor: '#06b6d4' },
        { label: 'Net Profit', data: regionalProfit, backgroundColor: '#10b981' }
      ]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { labels: { color: '#f8fafc', font: { family: 'Outfit' } } }
      },
      scales: {
        x: { grid: { display: false }, ticks: { color: '#94a3b8', font: { family: 'Outfit' } } },
        y: { grid: { color: 'rgba(255,255,255,0.05)' }, ticks: { color: '#94a3b8' } }
      }
    }
  });
}

// 4. Customer Tab Charts
function drawCustomerCharts() {
  clearChart('customerDecile');

  const deciles = data.customer_concentration.map(d => `Decile ${d.spend_decile}`);
  const spendShare = data.customer_concentration.map(d => d.spend_pct_of_total);

  const ctxCust = document.getElementById('customerDecileChart').getContext('2d');
  charts.customerDecile = new Chart(ctxCust, {
    type: 'bar',
    data: {
      labels: deciles,
      datasets: [{
        label: '% Share of Overall Sales',
        data: spendShare,
        backgroundColor: 'rgba(6, 182, 212, 0.75)',
        hoverBackgroundColor: '#10b981',
        borderWidth: 1,
        borderColor: 'rgba(6, 182, 212, 1)'
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false }
      },
      scales: {
        x: { grid: { display: false }, ticks: { color: '#94a3b8', font: { family: 'Outfit' } } },
        y: { 
          grid: { color: 'rgba(255,255,255,0.05)' }, 
          ticks: { color: '#94a3b8' },
          title: { display: true, text: 'Sales Share (%)', color: '#94a3b8' }
        }
      }
    }
  });
}

// ==============================================================================
// SIMULATION ENGINE (CFO DECISION SUPPORT)
// ==============================================================================

function setupSimulator() {
  const discSlider = document.getElementById('slider-discount-cap');
  const retSlider = document.getElementById('slider-return-reduction');
  const shipSlider = document.getElementById('slider-shipping-efficiency');

  discSlider.addEventListener('input', (e) => {
    document.getElementById('val-discount-cap').innerText = `${e.target.value}%`;
    updateSimulation();
  });

  retSlider.addEventListener('input', (e) => {
    document.getElementById('val-return-reduction').innerText = `${e.target.value}%`;
    updateSimulation();
  });

  shipSlider.addEventListener('input', (e) => {
    document.getElementById('val-shipping-efficiency').innerText = `${e.target.value}%`;
    updateSimulation();
  });

  // Trigger first draw
  updateSimulation();
}

function updateSimulation() {
  const discountCap = parseFloat(document.getElementById('slider-discount-cap').value) / 100;
  const returnRedPct = parseFloat(document.getElementById('slider-return-reduction').value) / 100;
  const shipOptPct = parseFloat(document.getElementById('slider-shipping-efficiency').value) / 100;

  // 1. Calculate discount savings
  // For each discount impact item: if discount_percent > discountCap, cap it.
  // Gross sales at that tier * (current discount - capped discount)
  let discountSavings = 0;
  data.discount_impact.forEach(tier => {
    if (tier.discount_percent > discountCap) {
      const gross = tier.gross_sales;
      const currentPromoLoss = gross * tier.discount_percent;
      const cappedPromoLoss = gross * discountCap;
      discountSavings += (currentPromoLoss - cappedPromoLoss);
    }
  });

  // 2. Calculate return savings
  // Total return loss * return reduction percentage
  const totalReturnLoss = data.profit_leakage.reduce((sum, item) => sum + item.revenue_lost_to_returns, 0);
  const returnSavings = totalReturnLoss * returnRedPct;

  // 3. Calculate shipping savings
  // Total shipping costs * shipping optimization percentage
  const totalShipping = data.kpis.shipping;
  const shippingSavings = totalShipping * shipOptPct;

  // 4. Calculate simulated totals
  const baselineProfit = data.kpis.net_profit;
  const simulatedProfit = baselineProfit + discountSavings + returnSavings + shippingSavings;
  const profitDelta = simulatedProfit - baselineProfit;
  
  const simulatedMargin = (simulatedProfit / data.kpis.net_sales) * 100;
  const marginDelta = simulatedMargin - data.kpis.net_margin_pct;

  // Update UI Text values
  document.getElementById('sim-profit-delta').innerText = `+${formatCurrency(profitDelta)}`;
  document.getElementById('sim-new-margin').innerText = formatPercent(simulatedMargin);
  document.getElementById('sim-margin-delta').innerText = `Baseline: ${formatPercent(data.kpis.net_margin_pct)} (Shift: +${marginDelta.toFixed(1)}%)`;

  // Update Alert Recommendation box
  document.getElementById('sim-recommendation-profit').innerText = formatCurrency(profitDelta);
  document.getElementById('sim-recommendation-margin-pct').innerText = `${marginDelta.toFixed(1)}%`;

  // Update/Draw Comparison Chart
  clearChart('simulatorComparison');
  const ctxSim = document.getElementById('simulatorComparisonChart').getContext('2d');
  
  charts.simulatorComparison = new Chart(ctxSim, {
    type: 'bar',
    data: {
      labels: ['Baseline Net Profit', 'Simulated Net Profit'],
      datasets: [{
        label: 'Profit ($)',
        data: [baselineProfit, simulatedProfit],
        backgroundColor: ['#64748b', '#10b981'],
        borderWidth: 1,
        borderColor: ['#475569', '#059669']
      }]
    },
    options: {
      indexAxis: 'y',
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false }
      },
      scales: {
        x: { grid: { color: 'rgba(255,255,255,0.05)' }, ticks: { color: '#94a3b8' } },
        y: { grid: { display: false }, ticks: { color: '#94a3b8', font: { family: 'Outfit', weight: 'bold' } } }
      }
    }
  });
}
