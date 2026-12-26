(function (global) {
  "use strict";

  var TechCare = (global.TechCare = global.TechCare || {});

  var STATES = Object.freeze({
    INITIALIZING: "initializing",
    LOADING: "loading",
    POPULATED: "populated",
    FAILED: "failed"
  });

  var currentState = STATES.INITIALIZING;
  var lastErrorCode = null;
  var hasBooted = false;

  function setAppState(nextState, errorCode) {
    currentState = nextState;
    lastErrorCode = errorCode || null;
    if (document.body) {
      document.body.dataset.appState = nextState;
    }
  }

  function bindInertControls() {
    document.addEventListener("click", function (event) {
      var target = event.target;
      if (!target || typeof target.closest !== "function") {
        return;
      }
      var inertEl = target.closest("[data-inert-control]");
      if (inertEl) {
        // Out-of-scope UI chrome remains safely inert with zero side effects (EC-14).
        event.preventDefault();
      }
    });
  }

  async function bootDashboard() {
    if (hasBooted) {
      return;
    }
    hasBooted = true;

    bindInertControls();
    setAppState(STATES.LOADING, null);
    TechCare.Render.renderLoadingState();

    try {
      var apiResult = await TechCare.Api.fetchDashboardData();
      var viewModel = TechCare.Data.transformDashboardModel(
        apiResult.patients,
        apiResult.targetPatient
      );
      TechCare.Render.renderPopulatedState(viewModel);
      setAppState(STATES.POPULATED, null);
    } catch (err) {
      TechCare.Render.renderFailedState(err);
      setAppState(STATES.FAILED, err && err.code ? err.code : "ERR_UNKNOWN");
    }
  }

  function getState() {
    return Object.freeze({
      state: currentState,
      errorCode: lastErrorCode
    });
  }

  TechCare.STATES = STATES;
  TechCare.getState = getState;
  TechCare.App = Object.freeze({
    bootDashboard: bootDashboard,
    getState: getState
  });

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bootDashboard, { once: true });
  } else {
    bootDashboard();
  }
})(window);
