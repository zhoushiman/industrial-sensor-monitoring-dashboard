const SENSOR_META = {
  voltage: { code: 2000, label: "电压", unit: "V" },
  current: { code: 2001, label: "电流", unit: "A" },
  instantaneous_active_rate: { code: 2002, label: "瞬时有功率", unit: "W" },
  power_factor: { code: 2003, label: "功率因数", unit: "COS" },
  frequency: { code: 2004, label: "频率", unit: "Hz" },
  total_active_energy: { code: 2005, label: "总有功电能", unit: "kW·h" },
  total_water_usage: { code: 2010, label: "总用水量", unit: "m³" },
  temperature: { code: 2020, label: "温度", unit: "°C", gaugeMin: -20, gaugeMax: 60 },
  humidity: { code: 2021, label: "湿度", unit: "%", gaugeMin: 0, gaugeMax: 100 },
  noise_level: { code: 2030, label: "噪音值", unit: "dB" },
  smoke_status: { code: 2040, label: "烟感状态", unit: "" },
  x_axis_tilt_angle: { code: 2050, label: "X轴倾斜角度", unit: "°", gaugeMin: -90, gaugeMax: 90 },
  y_axis_tilt_angle: { code: 2051, label: "Y轴倾斜角度", unit: "°", gaugeMin: -90, gaugeMax: 90 },
  z_axis_tilt_angle: { code: 2052, label: "Z轴倾斜角度", unit: "°", gaugeMin: -90, gaugeMax: 90 },
  length: { code: 2060, label: "长度值", unit: "mm" },
  atmospheric_pressure: { code: 2070, label: "大气压值", unit: "kPa" },
  instantaneous_wind_speed: { code: 2080, label: "瞬时风速", unit: "m/s" },
  ph: { code: 2090, label: "pH", unit: "" },
  dissolved_oxygen_saturation: { code: 2100, label: "溶解氧饱和度", unit: "%" },
  turbidity: { code: 2110, label: "浊度值", unit: "UNT" },
  moisture: { code: 2120, label: "含水率实时值", unit: "%RH" },
  co2: { code: 2130, label: "CO₂", unit: "ppm" },
  illuminance: { code: 2140, label: "光照度", unit: "Lux" },
  vibration: { code: "MQTT", label: "振动", unit: "" }
};

const APP_CONFIG = Object.assign(
  {
    pageTitle: "多源传感监测大屏",
    apiBasePath: "/api",
    backendLabel: "未配置",
    localOrigin: window.location.origin,
    refreshIntervalMs: 30000,
    defaultTimeUnit: "minute",
    chartLimit: 12
  },
  window.RUNTIME_CONFIG || {}
);

const domRefs = {
  pageTitle: document.getElementById("pageTitle"),
  currentTime: document.getElementById("currentTime"),
  refreshState: document.getElementById("refreshState"),
  refreshButton: document.getElementById("refreshButton"),
  backendAddress: document.getElementById("backendAddress"),
  localAddress: document.getElementById("localAddress"),
  refreshInterval: document.getElementById("refreshInterval"),
  lastSuccessTime: document.getElementById("lastSuccessTime"),
  barSensorName: document.getElementById("barSensorName"),
  peakPanelTitle: document.getElementById("peakPanelTitle"),
  totalActiveEnergyValue: document.getElementById("totalActiveEnergyValue"),
  totalWaterUsageValue: document.getElementById("totalWaterUsageValue"),
  voltageValue: document.getElementById("voltageValue"),
  currentValue: document.getElementById("currentValue"),
  frequencyValue: document.getElementById("frequencyValue"),
  powerFactorValue: document.getElementById("powerFactorValue"),
  co2Value: document.getElementById("co2Value")
};

const state = {
  charts: {},
  lastSuccessAt: null,
  barSensorKey: "vibration",
  refreshInFlight: false
};

function padNumber(value) {
  return String(value).padStart(2, "0");
}

function formatClock(value) {
  const date = value instanceof Date ? value : new Date(value);
  return `${date.getFullYear()}-${padNumber(date.getMonth() + 1)}-${padNumber(date.getDate())} ${padNumber(date.getHours())}:${padNumber(date.getMinutes())}:${padNumber(date.getSeconds())}`;
}

function formatCategoryLabel(category) {
  if (!category) {
    return "--";
  }
  return category.length > 8 ? category.slice(11) : category;
}

function formatValue(value, digits = 2) {
  if (value === null || value === undefined || value === "" || Number.isNaN(Number(value))) {
    return "--";
  }
  const numeric = Number(value);
  return Math.abs(numeric) >= 1000 ? numeric.toLocaleString("zh-CN", { maximumFractionDigits: digits }) : numeric.toFixed(digits).replace(/\.?0+$/, "");
}

function updateHeaderClock() {
  domRefs.currentTime.textContent = formatClock(new Date());
}

function setRefreshState(text, type) {
  domRefs.refreshState.textContent = text;
  domRefs.refreshState.classList.remove("status-ok", "status-loading", "status-error");
  if (type) {
    domRefs.refreshState.classList.add(type);
  }
}

function buildQueryString(sensor, limit, timeUnit) {
  const searchParams = new URLSearchParams({
    sensor,
    time_unit: timeUnit || APP_CONFIG.defaultTimeUnit,
    limit: String(limit)
  });
  return searchParams.toString();
}

async function fetchSensorData(sensor, limit = 1, timeUnit = APP_CONFIG.defaultTimeUnit) {
  const response = await fetch(`${APP_CONFIG.apiBasePath}/query?${buildQueryString(sensor, limit, timeUnit)}`, {
    headers: { Accept: "application/json" }
  });
  if (!response.ok) {
    throw new Error(`${sensor} 请求失败：HTTP ${response.status}`);
  }
  const payload = await response.json();
  if (payload.code !== 200 || !payload.data) {
    throw new Error(payload.msg || `${sensor} 返回数据异常`);
  }
  return payload;
}

function extractSeries(payload) {
  const categories = Array.isArray(payload.data.categories) ? payload.data.categories : [];
  const series = Array.isArray(payload.data.series) ? payload.data.series : [];
  return { categories, series };
}

function getLatestSeriesValue(payload, sensorKey) {
  const { categories, series } = extractSeries(payload);
  const primarySeries = series[0] || { data: [] };
  const data = Array.isArray(primarySeries.data) ? primarySeries.data : [];
  const latestIndex = data.length - 1;
  return {
    value: latestIndex >= 0 ? data[latestIndex] : null,
    category: latestIndex >= 0 ? categories[latestIndex] : null,
    unit: primarySeries.unit || SENSOR_META[sensorKey]?.unit || ""
  };
}

function setTextValue(element, value, unit = "") {
  if (!element) {
    return;
  }
  element.textContent = value === "--" ? value : `${value}${unit ? ` ${unit}` : ""}`;
}

function createGaugeOption(sensorKey, value) {
  const meta = SENSOR_META[sensorKey];
  const numericValue = Number.isFinite(Number(value)) ? Number(value) : 0;
  const gaugeMin = meta.gaugeMin ?? 0;
  const gaugeMax = meta.gaugeMax ?? Math.max(100, Math.ceil(numericValue * 1.5));
  return {
    animationDuration: 500,
    title: {
      text: `${meta.label}（${meta.unit || "--"}）`,
      left: "center",
      bottom: 8,
      textStyle: {
        color: "#26e9ff",
        fontSize: 14,
        fontWeight: "normal"
      }
    },
    series: [
      {
        type: "gauge",
        min: gaugeMin,
        max: gaugeMax,
        radius: "86%",
        startAngle: 220,
        endAngle: -40,
        splitNumber: 10,
        itemStyle: {
          color: "#7b6cff"
        },
        progress: {
          show: true,
          width: 16
        },
        axisLine: {
          lineStyle: {
            width: 16,
            color: [
              [0.7, "#2dbfff"],
              [1, "#6a5be0"]
            ]
          }
        },
        axisTick: {
          distance: -22,
          splitNumber: 5,
          lineStyle: {
            color: "rgba(255,255,255,0.7)",
            width: 1
          }
        },
        splitLine: {
          distance: -28,
          length: 12,
          lineStyle: {
            color: "rgba(255,255,255,0.9)",
            width: 2
          }
        },
        axisLabel: {
          distance: -48,
          color: "rgba(220,247,255,0.78)",
          fontSize: 10
        },
        pointer: {
          icon: "path://M12 0 L16 34 L12 30 L8 34 Z",
          length: "62%",
          width: 10,
          offsetCenter: [0, "8%"]
        },
        anchor: {
          show: false
        },
        detail: {
          valueAnimation: true,
          color: "#7b6cff",
          fontSize: 18,
          offsetCenter: [0, "40%"],
          formatter(currentValue) {
            return Number.isFinite(Number(currentValue)) ? `${formatValue(currentValue, 2)}` : "--";
          }
        },
        data: [
          {
            value: numericValue
          }
        ]
      }
    ]
  };
}

function createEnvironmentOption(categories, temperatureSeries, humiditySeries) {
  return {
    color: ["#26e9ff", "#7b6cff"],
    tooltip: {
      trigger: "axis"
    },
    grid: {
      top: 44,
      left: 48,
      right: 52,
      bottom: 36
    },
    legend: {
      top: 8,
      textStyle: {
        color: "#dffeff"
      }
    },
    xAxis: {
      type: "category",
      boundaryGap: false,
      data: categories.map(formatCategoryLabel),
      axisLine: {
        lineStyle: { color: "rgba(214,247,255,0.24)" }
      },
      axisLabel: {
        color: "rgba(223,254,255,0.72)"
      }
    },
    yAxis: [
      {
        type: "value",
        name: "温度(°C)",
        axisLine: { show: true, lineStyle: { color: "#26e9ff" } },
        splitLine: { lineStyle: { color: "rgba(73,214,255,0.08)" } },
        axisLabel: { color: "rgba(223,254,255,0.72)" }
      },
      {
        type: "value",
        name: "湿度(%)",
        axisLine: { show: true, lineStyle: { color: "#7b6cff" } },
        splitLine: { show: false },
        axisLabel: { color: "rgba(223,254,255,0.72)" }
      }
    ],
    series: [
      {
        name: "温度",
        type: "line",
        smooth: true,
        symbol: "circle",
        symbolSize: 8,
        areaStyle: {
          color: "rgba(38, 233, 255, 0.14)"
        },
        data: temperatureSeries
      },
      {
        name: "湿度",
        type: "line",
        smooth: true,
        yAxisIndex: 1,
        symbol: "circle",
        symbolSize: 8,
        areaStyle: {
          color: "rgba(123, 108, 255, 0.14)"
        },
        data: humiditySeries
      }
    ]
  };
}

function createTiltHistoryOption(categories, seriesData) {
  return {
    color: ["#26e9ff", "#35a4ff", "#7b6cff"],
    tooltip: {
      trigger: "axis"
    },
    legend: {
      top: 8,
      textStyle: {
        color: "#dffeff"
      }
    },
    grid: {
      top: 48,
      left: 48,
      right: 32,
      bottom: 36
    },
    xAxis: {
      type: "category",
      boundaryGap: false,
      data: categories.map(formatCategoryLabel),
      axisLine: {
        lineStyle: { color: "rgba(214,247,255,0.24)" }
      },
      axisLabel: {
        color: "rgba(223,254,255,0.72)"
      }
    },
    yAxis: {
      type: "value",
      name: "角度(°)",
      axisLine: {
        show: true,
        lineStyle: { color: "#26e9ff" }
      },
      splitLine: {
        lineStyle: { color: "rgba(73,214,255,0.08)" }
      },
      axisLabel: {
        color: "rgba(223,254,255,0.72)"
      }
    },
    series: [
      { name: "X轴", type: "line", smooth: true, data: seriesData.x_axis_tilt_angle || [] },
      { name: "Y轴", type: "line", smooth: true, data: seriesData.y_axis_tilt_angle || [] },
      { name: "Z轴", type: "line", smooth: true, data: seriesData.z_axis_tilt_angle || [] }
    ]
  };
}

function createPeakBarOption(categories, values, sensorKey) {
  return {
    color: ["#4da8ff"],
    tooltip: {
      trigger: "axis"
    },
    grid: {
      top: 44,
      left: 48,
      right: 20,
      bottom: 46
    },
    xAxis: {
      type: "category",
      data: categories.map(formatCategoryLabel),
      axisLine: {
        lineStyle: { color: "rgba(214,247,255,0.24)" }
      },
      axisLabel: {
        color: "rgba(223,254,255,0.72)",
        rotate: 25
      }
    },
    yAxis: {
      type: "value",
      name: SENSOR_META[sensorKey]?.unit || "",
      axisLine: {
        show: true,
        lineStyle: { color: "#26e9ff" }
      },
      splitLine: {
        lineStyle: { color: "rgba(73,214,255,0.08)" }
      },
      axisLabel: {
        color: "rgba(223,254,255,0.72)"
      }
    },
    series: [
      {
        name: SENSOR_META[sensorKey]?.label || sensorKey,
        type: "bar",
        barWidth: "42%",
        itemStyle: {
          borderRadius: [8, 8, 0, 0],
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: "#8dd1ff" },
            { offset: 1, color: "#2d8fff" }
          ])
        },
        data: values
      }
    ]
  };
}

function initCharts() {
  state.charts.temperatureGauge = echarts.init(document.getElementById("temperatureGauge"));
  state.charts.humidityGauge = echarts.init(document.getElementById("humidityGauge"));
  state.charts.xTiltGauge = echarts.init(document.getElementById("xTiltGauge"));
  state.charts.yTiltGauge = echarts.init(document.getElementById("yTiltGauge"));
  state.charts.zTiltGauge = echarts.init(document.getElementById("zTiltGauge"));
  state.charts.environmentTrendChart = echarts.init(document.getElementById("environmentTrendChart"));
  state.charts.tiltHistoryChart = echarts.init(document.getElementById("tiltHistoryChart"));
  state.charts.peakBarChart = echarts.init(document.getElementById("peakBarChart"));
}

function applyGaugeValue(sensorKey, chartKey, payload) {
  const latest = getLatestSeriesValue(payload, sensorKey);
  state.charts[chartKey].setOption(createGaugeOption(sensorKey, latest.value), true);
}

function applyMetricValue(sensorKey, element, payload) {
  const latest = getLatestSeriesValue(payload, sensorKey);
  setTextValue(element, formatValue(latest.value, 2));
}

function applyInfoValue(sensorKey, element, payload, digits = 2) {
  const latest = getLatestSeriesValue(payload, sensorKey);
  const unit = SENSOR_META[sensorKey]?.unit || latest.unit;
  setTextValue(element, formatValue(latest.value, digits), unit);
}

async function loadOverviewCards() {
  const requests = await Promise.allSettled([
    fetchSensorData("total_active_energy", 1),
    fetchSensorData("total_water_usage", 1)
  ]);
  if (requests[0].status === "fulfilled") {
    applyMetricValue("total_active_energy", domRefs.totalActiveEnergyValue, requests[0].value);
  }
  if (requests[1].status === "fulfilled") {
    applyMetricValue("total_water_usage", domRefs.totalWaterUsageValue, requests[1].value);
  }
  if (requests.every((request) => request.status === "rejected")) {
    throw new Error("概览指标请求失败");
  }
}

async function loadGaugeCharts() {
  const sensorPairs = [
    ["temperature", "temperatureGauge"],
    ["humidity", "humidityGauge"],
    ["x_axis_tilt_angle", "xTiltGauge"],
    ["y_axis_tilt_angle", "yTiltGauge"],
    ["z_axis_tilt_angle", "zTiltGauge"]
  ];
  const payloads = await Promise.allSettled(sensorPairs.map(([sensor]) => fetchSensorData(sensor, 1)));
  payloads.forEach((payload, index) => {
    if (payload.status === "fulfilled") {
      const [sensorKey, chartKey] = sensorPairs[index];
      applyGaugeValue(sensorKey, chartKey, payload.value);
    }
  });
  if (payloads.every((payload) => payload.status === "rejected")) {
    throw new Error("仪表盘请求失败");
  }
}

async function loadEnvironmentChart() {
  const [temperaturePayload, humidityPayload] = await Promise.all([
    fetchSensorData("temperature", APP_CONFIG.chartLimit),
    fetchSensorData("humidity", APP_CONFIG.chartLimit)
  ]);
  const temperature = extractSeries(temperaturePayload);
  const humidity = extractSeries(humidityPayload);
  const categories = temperature.categories.length >= humidity.categories.length ? temperature.categories : humidity.categories;
  state.charts.environmentTrendChart.setOption(
    createEnvironmentOption(
      categories,
      (temperature.series[0] && temperature.series[0].data) || [],
      (humidity.series[0] && humidity.series[0].data) || []
    ),
    true
  );
}

async function loadTiltHistoryChart() {
  const sensors = ["x_axis_tilt_angle", "y_axis_tilt_angle", "z_axis_tilt_angle"];
  const payloads = await Promise.all(sensors.map((sensor) => fetchSensorData(sensor, APP_CONFIG.chartLimit)));
  const seriesMap = {};
  let categories = [];
  payloads.forEach((payload, index) => {
    const extracted = extractSeries(payload);
    if (extracted.categories.length > categories.length) {
      categories = extracted.categories;
    }
    seriesMap[sensors[index]] = (extracted.series[0] && extracted.series[0].data) || [];
  });
  state.charts.tiltHistoryChart.setOption(createTiltHistoryOption(categories, seriesMap), true);
}

async function loadPeakBarChart() {
  const candidates = ["vibration", "noise_level"];
  let lastError = null;
  for (const sensorKey of candidates) {
    try {
      const payload = await fetchSensorData(sensorKey, APP_CONFIG.chartLimit);
      const extracted = extractSeries(payload);
      const series = (extracted.series[0] && extracted.series[0].data) || [];
      state.barSensorKey = sensorKey;
      domRefs.barSensorName.textContent = SENSOR_META[sensorKey].label;
      domRefs.peakPanelTitle.textContent = sensorKey === "vibration" ? "设备震动峰值" : "噪音峰值";
      state.charts.peakBarChart.setOption(createPeakBarOption(extracted.categories, series, sensorKey), true);
      return;
    } catch (error) {
      lastError = error;
    }
  }
  throw lastError || new Error("峰值图请求失败");
}

async function loadInfoPanel() {
  const sensorKeys = ["voltage", "current", "frequency", "power_factor", "co2"];
  const payloads = await Promise.allSettled(sensorKeys.map((sensor) => fetchSensorData(sensor, 1)));
  const targetMap = {
    voltage: domRefs.voltageValue,
    current: domRefs.currentValue,
    frequency: domRefs.frequencyValue,
    power_factor: domRefs.powerFactorValue,
    co2: domRefs.co2Value
  };
  sensorKeys.forEach((sensorKey, index) => {
    if (payloads[index].status === "fulfilled") {
      applyInfoValue(sensorKey, targetMap[sensorKey], payloads[index].value, sensorKey === "co2" ? 0 : 2);
    }
  });
  if (payloads.every((payload) => payload.status === "rejected")) {
    throw new Error("信息面板请求失败");
  }
}

async function refreshDashboard() {
  if (state.refreshInFlight) {
    return;
  }
  state.refreshInFlight = true;
  setRefreshState("刷新中", "status-loading");

  const tasks = await Promise.allSettled([
    loadOverviewCards(),
    loadGaugeCharts(),
    loadEnvironmentChart(),
    loadTiltHistoryChart(),
    loadPeakBarChart(),
    loadInfoPanel()
  ]);

  const hasFailure = tasks.some((task) => task.status === "rejected");
  const hasSuccess = tasks.some((task) => task.status === "fulfilled");
  if (hasSuccess) {
    state.lastSuccessAt = new Date();
    domRefs.lastSuccessTime.textContent = formatClock(state.lastSuccessAt);
  }
  if (hasFailure) {
    const firstFailure = tasks.find((task) => task.status === "rejected");
    const reasonText = firstFailure && firstFailure.reason && firstFailure.reason.message ? firstFailure.reason.message : "请检查接口返回";
    setRefreshState(`部分刷新失败：${reasonText}`, "status-error");
  } else {
    setRefreshState("数据正常", "status-ok");
  }

  state.refreshInFlight = false;
}

function mountStaticInfo() {
  document.title = APP_CONFIG.pageTitle;
  domRefs.pageTitle.textContent = APP_CONFIG.pageTitle;
  domRefs.backendAddress.textContent = APP_CONFIG.backendLabel || "--";
  domRefs.localAddress.textContent = APP_CONFIG.localOrigin || window.location.origin;
  domRefs.refreshInterval.textContent = `${Math.round(APP_CONFIG.refreshIntervalMs / 1000)} 秒`;
  domRefs.barSensorName.textContent = SENSOR_META[state.barSensorKey].label;
  domRefs.lastSuccessTime.textContent = "--";
}

function bindEvents() {
  domRefs.refreshButton.addEventListener("click", () => {
    refreshDashboard();
  });
  window.addEventListener("resize", () => {
    Object.values(state.charts).forEach((chart) => chart.resize());
  });
}

function startTimers() {
  updateHeaderClock();
  window.setInterval(updateHeaderClock, 1000);
  window.setInterval(refreshDashboard, APP_CONFIG.refreshIntervalMs);
}

function boot() {
  mountStaticInfo();
  initCharts();
  bindEvents();
  startTimers();
  refreshDashboard();
}

boot();
