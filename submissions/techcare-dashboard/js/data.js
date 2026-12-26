(function (global) {
  "use strict";

  var TechCare = (global.TechCare = global.TechCare || {});

  var MONTH_NAMES = Object.freeze([
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December"
  ]);

  var MONTH_INDEX_MAP = Object.freeze({
    january: 0,
    february: 1,
    march: 2,
    april: 3,
    may: 4,
    june: 5,
    july: 6,
    august: 7,
    september: 8,
    october: 9,
    november: 10,
    december: 11
  });

  function isLeapYear(year) {
    return (year % 4 === 0 && year % 100 !== 0) || year % 400 === 0;
  }

  function daysInCalendarMonth(year, monthOneBased) {
    if (monthOneBased === 2) {
      return isLeapYear(year) ? 29 : 28;
    }
    if (monthOneBased === 4 || monthOneBased === 6 || monthOneBased === 9 || monthOneBased === 11) {
      return 30;
    }
    return 31;
  }

  /**
   * Parses MM/DD/YYYY (e.g. "08/23/1996") or YYYY-MM-DD (e.g. "1996-08-23")
   * purely as calendar components without Date.parse() UTC timezone drift.
   *
   * @param {string} rawDate
   * @returns {string}
   */
  function parseCalendarDate(rawDate) {
    if (typeof rawDate !== "string") {
      return "—";
    }
    var trimmed = rawDate.trim();
    if (!trimmed) {
      return "—";
    }

    var year = null;
    var month = null;
    var day = null;

    var usMatch = /^(\d{1,2})\/(\d{1,2})\/(\d{4})$/.exec(trimmed);
    var isoMatch = /^(\d{4})-(\d{1,2})-(\d{1,2})$/.exec(trimmed);

    if (usMatch) {
      month = parseInt(usMatch[1], 10);
      day = parseInt(usMatch[2], 10);
      year = parseInt(usMatch[3], 10);
    } else if (isoMatch) {
      year = parseInt(isoMatch[1], 10);
      month = parseInt(isoMatch[2], 10);
      day = parseInt(isoMatch[3], 10);
    } else {
      return trimmed;
    }

    if (
      month < 1 ||
      month > 12 ||
      day < 1 ||
      day > daysInCalendarMonth(year, month)
    ) {
      return trimmed;
    }

    return MONTH_NAMES[month - 1] + " " + day + ", " + year;
  }

  function getMonthIndex(monthName) {
    if (typeof monthName !== "string") {
      return -1;
    }
    var key = monthName.trim().toLowerCase();
    return Object.prototype.hasOwnProperty.call(MONTH_INDEX_MAP, key)
      ? MONTH_INDEX_MAP[key]
      : -1;
  }

  /**
   * Formats a month/year pair into chart X-axis labels.
   * Full: "Oct, 2023" | Compact (<460px): "Oct '23"
   *
   * @param {string} month
   * @param {number} year
   * @param {boolean} [compact]
   * @returns {string}
   */
  function formatAxisLabel(month, year, compact) {
    var shortMonth = typeof month === "string" ? month.trim().slice(0, 3) : "";
    if (compact) {
      var shortYear = String(year).slice(-2);
      return shortMonth + " '" + shortYear;
    }
    return shortMonth + ", " + year;
  }

  /**
   * Sorts diagnosis_history ascending by (year, monthIndex) without mutating input
   * and returns the latest up to maxMonths entries plus the newest entry.
   * Preserves all numeric values verbatim (including synthetic diastolic > systolic).
   *
   * @param {Array<object>} history
   * @param {number} [maxMonths]
   * @returns {{entries: Array<object>, latestEntry: object|null}}
   */
  function getLatestHistoryWindow(history, maxMonths) {
    var limit = typeof maxMonths === "number" && maxMonths > 0
      ? maxMonths
      : TechCare.Config.CHART_MONTH_WINDOW;

    if (!Array.isArray(history) || history.length === 0) {
      return { entries: [], latestEntry: null };
    }

    var validEntries = history.filter(function (entry) {
      if (!entry || typeof entry !== "object") {
        return false;
      }
      var mIdx = getMonthIndex(entry.month);
      var yVal = Number(entry.year);
      return mIdx !== -1 && Number.isFinite(yVal);
    });

    var sortedAscending = validEntries.slice().sort(function (a, b) {
      var yearDiff = Number(a.year) - Number(b.year);
      if (yearDiff !== 0) {
        return yearDiff;
      }
      return getMonthIndex(a.month) - getMonthIndex(b.month);
    });

    var windowEntries = sortedAscending.slice(-limit);
    var latestEntry = windowEntries.length > 0
      ? windowEntries[windowEntries.length - 1]
      : null;

    return {
      entries: windowEntries,
      latestEntry: latestEntry
    };
  }

  /**
   * Maps upstream levels strings to directional arrow metadata.
   * Unknown strings render cleanly as plain text with no arrow icon.
   *
   * @param {string} levels
   * @returns {{direction: string, iconPath: string|null, text: string}}
   */
  function resolveLevelIndicator(levels) {
    var icons = TechCare.Config.ICON_PATHS;
    if (typeof levels !== "string" || levels.trim().length === 0) {
      return { direction: "none", iconPath: null, text: "—" };
    }
    var trimmed = levels.trim();
    if (trimmed === "Higher than Average") {
      return { direction: "up", iconPath: icons.arrowUp, text: trimmed };
    }
    if (trimmed === "Lower than Average") {
      return { direction: "down", iconPath: icons.arrowDown, text: trimmed };
    }
    return { direction: "none", iconPath: null, text: trimmed };
  }

  /**
   * Formats a numeric vital reading with its exact unit while preserving decimal precision.
   *
   * @param {number|string} value
   * @param {string} unit
   * @returns {string}
   */
  function formatVitalValue(value, unit) {
    if (typeof value === "number" && Number.isFinite(value)) {
      return String(value) + unit;
    }
    if (typeof value === "string" && value.trim().length > 0) {
      return value.trim() + unit;
    }
    return "—";
  }

  function formatRawMetric(value) {
    if (typeof value === "number" && Number.isFinite(value)) {
      return String(value);
    }
    if (typeof value === "string" && value.trim().length > 0) {
      return value.trim();
    }
    return "—";
  }

  /**
   * Extracts up to 2 uppercase initials for isolated avatar fallback.
   *
   * @param {string} name
   * @returns {string}
   */
  function getInitials(name) {
    if (typeof name !== "string" || name.trim().length === 0) {
      return "?";
    }
    var parts = name.trim().split(/\s+/);
    if (parts.length === 1) {
      return parts[0].slice(0, 2).toUpperCase();
    }
    return (parts[0].charAt(0) + parts[parts.length - 1].charAt(0)).toUpperCase();
  }

  /**
   * Linear O(P + H + D + L) transformation producing the complete dashboard view model.
   *
   * @param {Array<object>} patients
   * @param {object} targetPatient
   * @returns {object}
   */
  function transformDashboardModel(patients, targetPatient) {
    var config = TechCare.Config;
    var icons = config.ICON_PATHS;

    var sidebarPatients = (Array.isArray(patients) ? patients : []).map(function (patient) {
      var pName = patient && typeof patient.name === "string" ? patient.name : "Unknown Patient";
      var pGender = patient && typeof patient.gender === "string" ? patient.gender : "Unknown";
      var pAge = patient && typeof patient.age === "number" && Number.isFinite(patient.age)
        ? String(patient.age)
        : "—";
      var pAvatar = patient && typeof patient.profile_picture === "string"
        ? patient.profile_picture
        : "";

      return {
        name: pName,
        demographics: pGender + ", " + pAge,
        avatarUrl: pAvatar,
        isActive: pName === targetPatient.name
      };
    });

    var historyWindow = getLatestHistoryWindow(
      targetPatient.diagnosis_history,
      config.CHART_MONTH_WINDOW
    );

    var chartPoints = historyWindow.entries.map(function (entry) {
      var bp = entry.blood_pressure || {};
      var sysVal = bp.systolic && typeof bp.systolic.value === "number"
        ? bp.systolic.value
        : null;
      var diaVal = bp.diastolic && typeof bp.diastolic.value === "number"
        ? bp.diastolic.value
        : null;

      return {
        fullLabel: formatAxisLabel(entry.month, entry.year, false),
        compactLabel: formatAxisLabel(entry.month, entry.year, true),
        systolic: sysVal,
        diastolic: diaVal
      };
    });

    var latest = historyWindow.latestEntry;
    var latestBp = latest && latest.blood_pressure ? latest.blood_pressure : null;
    var latestSys = latestBp && latestBp.systolic ? latestBp.systolic : null;
    var latestDia = latestBp && latestBp.diastolic ? latestBp.diastolic : null;
    var latestResp = latest && latest.respiratory_rate ? latest.respiratory_rate : null;
    var latestTemp = latest && latest.temperature ? latest.temperature : null;
    var latestHeart = latest && latest.heart_rate ? latest.heart_rate : null;

    var genderText = typeof targetPatient.gender === "string" && targetPatient.gender.trim()
      ? targetPatient.gender.trim()
      : "—";
    var genderIconPath = genderText.toLowerCase() === "male" ? icons.male : icons.female;

    var diagnostics = (Array.isArray(targetPatient.diagnostic_list) ? targetPatient.diagnostic_list : [])
      .filter(function (item) {
        return Boolean(item && typeof item === "object");
      })
      .map(function (item) {
        return {
          name: typeof item.name === "string" && item.name.trim() ? item.name.trim() : "—",
          description: typeof item.description === "string" && item.description.trim()
            ? item.description.trim()
            : "—",
          status: typeof item.status === "string" && item.status.trim() ? item.status.trim() : "—"
        };
      });

    var rawLabs = Array.isArray(targetPatient.lab_results) ? targetPatient.lab_results : [];
    var labStrings = rawLabs.filter(function (entry) {
      return typeof entry === "string" && entry.trim().length > 0;
    });
    var hasCtScans = labStrings.indexOf("CT Scans") !== -1;

    var labResults = labStrings.map(function (label, index) {
      var isHighlighted = hasCtScans ? label === "CT Scans" : index === 1;
      return {
        label: label,
        isHighlighted: isHighlighted
      };
    });

    return {
      patients: sidebarPatients,
      chart: {
        points: chartPoints,
        hasData: chartPoints.length > 0
      },
      bloodPressureSummary: {
        systolic: {
          value: formatRawMetric(latestSys ? latestSys.value : null),
          level: resolveLevelIndicator(latestSys ? latestSys.levels : null)
        },
        diastolic: {
          value: formatRawMetric(latestDia ? latestDia.value : null),
          level: resolveLevelIndicator(latestDia ? latestDia.levels : null)
        }
      },
      vitals: {
        respiratory: {
          value: formatVitalValue(latestResp ? latestResp.value : null, " bpm"),
          level: resolveLevelIndicator(latestResp ? latestResp.levels : null)
        },
        temperature: {
          value: formatVitalValue(latestTemp ? latestTemp.value : null, "°F"),
          level: resolveLevelIndicator(latestTemp ? latestTemp.levels : null)
        },
        heartRate: {
          value: formatVitalValue(latestHeart ? latestHeart.value : null, " bpm"),
          level: resolveLevelIndicator(latestHeart ? latestHeart.levels : null)
        }
      },
      profile: {
        name: typeof targetPatient.name === "string" ? targetPatient.name : "—",
        avatarUrl: typeof targetPatient.profile_picture === "string"
          ? targetPatient.profile_picture
          : "",
        dateOfBirth: parseCalendarDate(targetPatient.date_of_birth),
        gender: genderText,
        genderIconPath: genderIconPath,
        phoneNumber: typeof targetPatient.phone_number === "string" && targetPatient.phone_number.trim()
          ? targetPatient.phone_number.trim()
          : "—",
        emergencyContact: typeof targetPatient.emergency_contact === "string" && targetPatient.emergency_contact.trim()
          ? targetPatient.emergency_contact.trim()
          : "—",
        insuranceProvider: typeof targetPatient.insurance_type === "string" && targetPatient.insurance_type.trim()
          ? targetPatient.insurance_type.trim()
          : "—"
      },
      diagnostics: diagnostics,
      labResults: labResults
    };
  }

  TechCare.Data = Object.freeze({
    MONTH_NAMES: MONTH_NAMES,
    parseCalendarDate: parseCalendarDate,
    formatAxisLabel: formatAxisLabel,
    getLatestHistoryWindow: getLatestHistoryWindow,
    resolveLevelIndicator: resolveLevelIndicator,
    formatVitalValue: formatVitalValue,
    getInitials: getInitials,
    transformDashboardModel: transformDashboardModel
  });
})(window);
