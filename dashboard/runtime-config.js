// Runtime settings for the standalone offline demo.
// The real deployment is configured by the deployment proxy / environment.
window.RUNTIME_CONFIG = Object.assign(
  {
    pageTitle: "多源传感监测大屏",
    apiBasePath: "/api",
    backendLabel: "本地演示接口 /api",
    refreshIntervalMs: 30000,
    defaultTimeUnit: "minute",
    chartLimit: 12
  },
  window.RUNTIME_CONFIG || {}
);
