(function (global) {
  "use strict";

  var TechCare = (global.TechCare = global.TechCare || {});

  var chartInstance = null;
  var currentPoints = [];
  var lastCompactMode = null;
  var lastCompactFont = null;
  var resizeTimer = null;
  var resizeBound = false;

  function getViewportWidth() {
    return global.innerWidth || document.documentElement.clientWidth || 1600;
  }

  function isCompactAxisViewport() {
    return getViewportWidth() < 460;
  }

  function getAxisFontSize() {
    return getViewportWidth() < 1360 ? 11 : 12;
  }

  function destroyChart() {
    if (chartInstance) {
      chartInstance.destroy();
      chartInstance = null;
    }
    currentPoints = [];
    lastCompactMode = null;
    lastCompactFont = null;
  }

  function showCanvasMessage(canvasEl, stateEl, messageText) {
    if (canvasEl) {
      canvasEl.hidden = true;
    }
    if (stateEl) {
      stateEl.textContent = messageText;
      stateEl.hidden = false;
    }
  }

  function hideCanvasMessage(canvasEl, stateEl) {
    if (canvasEl) {
      canvasEl.hidden = false;
    }
    if (stateEl) {
      stateEl.textContent = "";
      stateEl.hidden = true;
    }
  }

  function handleResize() {
    if (!chartInstance || currentPoints.length === 0) {
      return;
    }

    var compactNow = isCompactAxisViewport();
    var fontNow = getAxisFontSize();

    if (compactNow === lastCompactMode && fontNow === lastCompactFont) {
      return;
    }

    lastCompactMode = compactNow;
    lastCompactFont = fontNow;

    chartInstance.data.labels = currentPoints.map(function (pt) {
      return compactNow ? pt.compactLabel : pt.fullLabel;
    });
    chartInstance.options.scales.x.ticks.font.size = fontNow;
    chartInstance.options.scales.y.ticks.font.size = fontNow;
    chartInstance.update("none");
  }

  function ensureResizeListener() {
    if (resizeBound) {
      return;
    }
    resizeBound = true;
    global.addEventListener("resize", function () {
      if (resizeTimer !== null) {
        global.clearTimeout(resizeTimer);
      }
      resizeTimer = global.setTimeout(handleResize, 120);
    });
  }

  /**
   * Renders the Blood Pressure dual-series smooth monotone line chart via Chart.js 4.
   *
   * @param {Array<{fullLabel: string, compactLabel: string, systolic: number|null, diastolic: number|null}>} points
   */
  function renderBloodPressureChart(points) {
    var canvasEl = document.getElementById("bp-chart");
    var stateEl = document.getElementById("bp-canvas-state");
    var colors = TechCare.Config.COLORS;

    destroyChart();

    if (!canvasEl) {
      return;
    }

    if (!Array.isArray(points) || points.length === 0) {
      showCanvasMessage(canvasEl, stateEl, "No blood pressure history available.");
      return;
    }

    // Fail-fast guard if Chart.js CDN failed to load.
    if (typeof global.Chart !== "function") {
      showCanvasMessage(
        canvasEl,
        stateEl,
        "Chart visualization library unavailable. Latest blood pressure summary values remain visible."
      );
      return;
    }

    hideCanvasMessage(canvasEl, stateEl);

    currentPoints = points.slice();
    var compactLabels = isCompactAxisViewport();
    var axisFontSize = getAxisFontSize();
    lastCompactMode = compactLabels;
    lastCompactFont = axisFontSize;

    var labels = currentPoints.map(function (pt) {
      return compactLabels ? pt.compactLabel : pt.fullLabel;
    });
    var systolicValues = currentPoints.map(function (pt) {
      return pt.systolic;
    });
    var diastolicValues = currentPoints.map(function (pt) {
      return pt.diastolic;
    });

    // Safe EC-8 Y-axis range: pin 60..180 matching XD when values fit inside bounds,
    // and expand cleanly if upstream data ever falls below 60 or exceeds 180.
    var allNumeric = systolicValues.concat(diastolicValues).filter(function (v) {
      return typeof v === "number" && Number.isFinite(v);
    });
    var minVal = allNumeric.length > 0 ? Math.min.apply(null, allNumeric) : 60;
    var maxVal = allNumeric.length > 0 ? Math.max.apply(null, allNumeric) : 180;

    global.Chart.defaults.font.family = "'Manrope', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif";

    var ctx = canvasEl.getContext("2d");
    chartInstance = new global.Chart(ctx, {
      type: "line",
      data: {
        labels: labels,
        datasets: [
          {
            label: "Systolic",
            data: systolicValues,
            borderColor: colors.systolicStroke,
            backgroundColor: colors.systolicDot,
            borderWidth: 2,
            tension: 0.4,
            cubicInterpolationMode: "monotone",
            pointRadius: 7,
            pointHoverRadius: 9,
            pointBackgroundColor: colors.systolicDot,
            pointBorderColor: colors.surface,
            pointBorderWidth: 1,
            pointHoverBackgroundColor: colors.systolicDot,
            pointHoverBorderColor: colors.surface,
            pointHoverBorderWidth: 2,
            fill: false
          },
          {
            label: "Diastolic",
            data: diastolicValues,
            borderColor: colors.diastolicStroke,
            backgroundColor: colors.diastolicDot,
            borderWidth: 2,
            tension: 0.4,
            cubicInterpolationMode: "monotone",
            pointRadius: 7,
            pointHoverRadius: 9,
            pointBackgroundColor: colors.diastolicDot,
            pointBorderColor: colors.surface,
            pointBorderWidth: 1,
            pointHoverBackgroundColor: colors.diastolicDot,
            pointHoverBorderColor: colors.surface,
            pointHoverBorderWidth: 2,
            fill: false
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: false,
        layout: {
          padding: {
            top: 8,
            right: 12,
            bottom: 0,
            left: 0
          }
        },
        interaction: {
          mode: "index",
          intersect: false
        },
        plugins: {
          legend: {
            display: false
          },
          tooltip: {
            backgroundColor: colors.inkPrimary,
            titleColor: colors.surface,
            bodyColor: colors.surface,
            padding: 10,
            cornerRadius: 8,
            displayColors: true,
            boxPadding: 4,
            titleFont: {
              size: 12,
              weight: "700"
            },
            bodyFont: {
              size: 12,
              weight: "500"
            },
            callbacks: {
              title: function (items) {
                if (!items || items.length === 0) {
                  return "";
                }
                var idx = items[0].dataIndex;
                return currentPoints[idx] ? currentPoints[idx].fullLabel : items[0].label;
              },
              label: function (context) {
                var val = context.parsed && typeof context.parsed.y === "number"
                  ? context.parsed.y
                  : "—";
                return " " + context.dataset.label + ": " + val + " mmHg";
              }
            }
          }
        },
        scales: {
          x: {
            grid: {
              display: false
            },
            border: {
              display: false
            },
            ticks: {
              autoSkip: false,
              maxRotation: 0,
              minRotation: 0,
              color: colors.inkPrimary,
              padding: 10,
              font: {
                size: axisFontSize,
                weight: "400"
              }
            }
          },
          y: {
            min: minVal < 60 ? undefined : 60,
            max: maxVal > 180 ? undefined : 180,
            suggestedMin: 60,
            suggestedMax: 180,
            border: {
              display: true,
              color: colors.gridLine,
              width: 1
            },
            grid: {
              color: colors.gridLine,
              lineWidth: 1,
              drawTicks: true,
              tickLength: 8,
              tickColor: colors.gridLine
            },
            ticks: {
              stepSize: 20,
              color: colors.inkPrimary,
              padding: 8,
              font: {
                size: axisFontSize,
                weight: "400"
              }
            }
          }
        }
      }
    });

    ensureResizeListener();

    // Repaint canvas ticks cleanly once Manrope webfont finishes loading.
    if (document.fonts && document.fonts.ready) {
      document.fonts.ready.then(function () {
        if (chartInstance) {
          chartInstance.update("none");
        }
      });
    }
  }

  function showUnavailableState(message) {
    var canvasEl = document.getElementById("bp-chart");
    var stateEl = document.getElementById("bp-canvas-state");
    destroyChart();
    showCanvasMessage(canvasEl, stateEl, message || "");
  }

  function getChartInstance() {
    return chartInstance;
  }

  TechCare.Chart = Object.freeze({
    renderBloodPressureChart: renderBloodPressureChart,
    destroyChart: destroyChart,
    showUnavailableState: showUnavailableState,
    getChartInstance: getChartInstance
  });
})(window);
