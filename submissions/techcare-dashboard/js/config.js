(function (global) {
  "use strict";

  var TechCare = (global.TechCare = global.TechCare || {});

  var API_ENDPOINT = "https://fedskillstest.coalitiontechnologies.workers.dev";
  var AUTH_USERNAME = "coalition";
  var AUTH_PASSWORD = "skills-test";
  var TARGET_PATIENT_NAME = "Jessica Taylor";
  var REQUEST_TIMEOUT_MS = 10000;
  var CHART_MONTH_WINDOW = 6;

  var COLORS = Object.freeze({
    inkPrimary: "#072635",
    inkSecondary: "#707070",
    gridLine: "#CBC8D4",
    surface: "#FFFFFF",
    systolicStroke: "#C26EB4",
    systolicDot: "#E66FD2",
    diastolicStroke: "#7E6CAB",
    diastolicDot: "#8C6FE6"
  });

  var ICON_PATHS = Object.freeze({
    arrowUp: "./assets/icons/icon-arrow-up.svg",
    arrowDown: "./assets/icons/icon-arrow-down.svg",
    female: "./assets/icons/icon-female.svg",
    male: "./assets/icons/icon-male.svg",
    moreHoriz: "./assets/icons/icon-more-horiz.svg",
    download: "./assets/icons/icon-download.svg"
  });

  /**
   * Composes and Base64-encodes HTTP Basic Auth credentials dynamically at runtime.
   * Never stores a pre-encoded credential token in source files.
   *
   * @param {string} username
   * @param {string} password
   * @returns {string}
   */
  function buildBasicAuthHeader(username, password) {
    if (typeof username !== "string" || username.length === 0) {
      throw new Error("Basic Auth username must be a non-empty string.");
    }
    if (typeof password !== "string" || password.length === 0) {
      throw new Error("Basic Auth password must be a non-empty string.");
    }
    if (typeof global.btoa !== "function") {
      throw new Error("Runtime Base64 encoder (window.btoa) is unavailable.");
    }

    var rawPair = username + ":" + password;
    return "Basic " + global.btoa(rawPair);
  }

  TechCare.Config = Object.freeze({
    API_ENDPOINT: API_ENDPOINT,
    AUTH_USERNAME: AUTH_USERNAME,
    AUTH_PASSWORD: AUTH_PASSWORD,
    TARGET_PATIENT_NAME: TARGET_PATIENT_NAME,
    REQUEST_TIMEOUT_MS: REQUEST_TIMEOUT_MS,
    CHART_MONTH_WINDOW: CHART_MONTH_WINDOW,
    COLORS: COLORS,
    ICON_PATHS: ICON_PATHS,
    buildBasicAuthHeader: buildBasicAuthHeader
  });
})(window);
