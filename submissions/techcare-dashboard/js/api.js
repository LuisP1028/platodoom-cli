(function (global) {
  "use strict";

  var TechCare = (global.TechCare = global.TechCare || {});

  function createDashboardError(name, code, userTitle, userDetail, httpStatus) {
    var error = new Error(userDetail);
    error.name = name;
    error.code = code;
    error.userTitle = userTitle;
    error.userDetail = userDetail;
    error.httpStatus = typeof httpStatus === "number" ? httpStatus : null;
    return error;
  }

  function AuthError(detail, httpStatus) {
    return createDashboardError(
      "AuthError",
      "ERR_AUTH_" + (httpStatus || 401),
      "Unable to Load Patient Record (Authentication Required — HTTP " + (httpStatus || 401) + ")",
      detail || "The Coalition Technologies Patient Data API rejected the request credentials. No cached or placeholder clinical values are displayed.",
      httpStatus || 401
    );
  }

  function TimeoutError(timeoutMs) {
    return createDashboardError(
      "TimeoutError",
      "ERR_TIMEOUT",
      "Unable to Load Patient Record (Request Timed Out)",
      "The Patient Data API did not respond within " + timeoutMs + " ms. No cached or placeholder clinical values are displayed.",
      null
    );
  }

  function NetworkError(detail) {
    return createDashboardError(
      "NetworkError",
      "ERR_NETWORK",
      "Unable to Load Patient Record (Network Error)",
      detail || "A network or connectivity error prevented reaching the Patient Data API. No cached or placeholder clinical values are displayed.",
      null
    );
  }

  function HttpError(httpStatus, detail) {
    return createDashboardError(
      "HttpError",
      "ERR_HTTP_" + httpStatus,
      "Unable to Load Patient Record (HTTP " + httpStatus + ")",
      detail || "The Patient Data API returned an unexpected HTTP " + httpStatus + " response. No cached or placeholder clinical values are displayed.",
      httpStatus
    );
  }

  function SchemaError(detail) {
    return createDashboardError(
      "SchemaError",
      "ERR_SCHEMA",
      "Unable to Load Patient Record (Invalid API Response)",
      detail || "The Patient Data API returned a malformed or unexpected payload structure. No cached or placeholder clinical values are displayed.",
      null
    );
  }

  function PatientNotFoundError(targetName) {
    return createDashboardError(
      "PatientNotFoundError",
      "ERR_PATIENT_NOT_FOUND",
      "Unable to Load Patient Record (Patient Not Found)",
      'No record matching "' + targetName + '" was found in the API response. No fallback patient data is displayed.',
      null
    );
  }

  /**
   * Executes a single authenticated GET request to the Coalition Technologies
   * Patient Data API with a bounded AbortController timeout and fail-fast validation.
   *
   * @param {object} [options]
   * @returns {Promise<{patients: Array<object>, targetPatient: object}>}
   */
  async function fetchDashboardData(options) {
    var config = TechCare.Config;
    var opts = options || {};
    var endpoint = opts.endpoint || config.API_ENDPOINT;
    var username = opts.username || config.AUTH_USERNAME;
    var password = opts.password || config.AUTH_PASSWORD;
    var targetName = opts.targetName || config.TARGET_PATIENT_NAME;
    var timeoutMs = typeof opts.timeoutMs === "number" ? opts.timeoutMs : config.REQUEST_TIMEOUT_MS;

    var authHeader;
    try {
      authHeader = config.buildBasicAuthHeader(username, password);
    } catch (authBuildErr) {
      throw AuthError(authBuildErr.message, 401);
    }

    var controller = typeof global.AbortController === "function" ? new global.AbortController() : null;
    var timedOut = false;
    var timeoutId = null;

    if (controller) {
      timeoutId = global.setTimeout(function () {
        timedOut = true;
        controller.abort();
      }, timeoutMs);
    }

    var response;
    try {
      // Do NOT set credentials: "include" because upstream sends
      // Access-Control-Allow-Origin: * without Access-Control-Allow-Credentials.
      var fetchOptions = {
        method: "GET",
        headers: {
          Authorization: authHeader,
          Accept: "application/json"
        }
      };
      if (controller) {
        fetchOptions.signal = controller.signal;
      }

      response = await global.fetch(endpoint, fetchOptions);
    } catch (fetchErr) {
      if (timedOut || (fetchErr && fetchErr.name === "AbortError")) {
        throw TimeoutError(timeoutMs);
      }
      throw NetworkError(
        "Could not connect to the Coalition Technologies Patient Data API (" +
          (fetchErr && fetchErr.message ? fetchErr.message : "offline or blocked") +
          "). No cached or placeholder clinical values are displayed."
      );
    } finally {
      if (timeoutId !== null) {
        global.clearTimeout(timeoutId);
      }
    }

    if (response.status === 401 || response.status === 403) {
      var upstreamMessage = "";
      try {
        var errJson = await response.json();
        if (errJson && typeof errJson.error_message === "string") {
          upstreamMessage = errJson.error_message;
        }
      } catch (_) {
        // Response body was not JSON; surface clean auth failure anyway.
      }
      var authDetail =
        "The Coalition Technologies Patient Data API rejected the request." +
        (upstreamMessage ? " Upstream message: " + upstreamMessage : "") +
        " No cached or placeholder clinical values are displayed.";
      throw AuthError(authDetail, response.status);
    }

    if (!response.ok) {
      throw HttpError(response.status);
    }

    var payload;
    try {
      payload = await response.json();
    } catch (_) {
      throw SchemaError(
        "The Patient Data API response could not be parsed as valid JSON. No cached or placeholder clinical values are displayed."
      );
    }

    if (!Array.isArray(payload)) {
      throw SchemaError(
        "Expected a top-level JSON array of patient records from the API. No cached or placeholder clinical values are displayed."
      );
    }

    var targetPatient = payload.find(function (record) {
      return Boolean(record && typeof record.name === "string" && record.name === targetName);
    });

    if (!targetPatient) {
      throw PatientNotFoundError(targetName);
    }

    return {
      patients: payload,
      targetPatient: targetPatient
    };
  }

  TechCare.Api = Object.freeze({
    AuthError: AuthError,
    TimeoutError: TimeoutError,
    NetworkError: NetworkError,
    HttpError: HttpError,
    SchemaError: SchemaError,
    PatientNotFoundError: PatientNotFoundError,
    fetchDashboardData: fetchDashboardData
  });
})(window);
