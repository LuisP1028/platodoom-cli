(function (global) {
  "use strict";

  var TechCare = (global.TechCare = global.TechCare || {});

  function clearElement(el) {
    if (!el) {
      return;
    }
    while (el.firstChild) {
      el.removeChild(el.firstChild);
    }
  }

  function createSkeleton(widthCss, heightCss, isCircle) {
    var el = document.createElement("span");
    el.className = isCircle ? "skeleton-block skeleton-circle" : "skeleton-block";
    el.style.width = widthCss;
    el.style.height = heightCss;
    el.setAttribute("aria-hidden", "true");
    return el;
  }

  /**
   * Builds a circular avatar with isolated error fallback (EC-11).
   * Failure of the remote image replaces ONLY the <img> inside its own wrapper
   * with an accessible initials badge so clinical cards and chart remain intact.
   *
   * @param {string} url
   * @param {string} altName
   * @param {"sm"|"lg"} sizeVariant
   * @param {boolean} eager
   * @returns {HTMLElement}
   */
  function createResilientAvatar(url, altName, sizeVariant, eager) {
    var wrapper = document.createElement("div");
    wrapper.className = sizeVariant === "lg" ? "profile-portrait-inner" : "patient-avatar-wrap";
    if (sizeVariant === "lg") {
      wrapper.style.width = "100%";
      wrapper.style.height = "100%";
    }

    var fallbackClass = sizeVariant === "lg"
      ? "avatar-fallback avatar-fallback--lg"
      : "avatar-fallback avatar-fallback--sm";

    function mountFallback() {
      clearElement(wrapper);
      var badge = document.createElement("div");
      badge.className = fallbackClass;
      badge.setAttribute("role", "img");
      badge.setAttribute("aria-label", altName || "Patient portrait unavailable");
      badge.textContent = TechCare.Data.getInitials(altName);
      wrapper.appendChild(badge);
    }

    if (typeof url !== "string" || url.trim().length === 0) {
      mountFallback();
      return wrapper;
    }

    var img = document.createElement("img");
    img.src = url;
    img.alt = altName;
    img.loading = eager ? "eager" : "lazy";
    img.decoding = "async";
    img.className = sizeVariant === "lg" ? "profile-portrait-img" : "patient-avatar-img";

    img.addEventListener("error", mountFallback, { once: true });
    wrapper.appendChild(img);
    return wrapper;
  }

  function renderLevelIndicator(containerEl, levelObj) {
    clearElement(containerEl);
    if (!containerEl) {
      return;
    }

    if (levelObj && levelObj.iconPath) {
      var arrowImg = document.createElement("img");
      arrowImg.src = levelObj.iconPath;
      arrowImg.alt = "";
      arrowImg.setAttribute("aria-hidden", "true");
      arrowImg.className = "level-arrow";
      arrowImg.width = 10;
      arrowImg.height = 6;
      containerEl.appendChild(arrowImg);
    }

    var textSpan = document.createElement("span");
    textSpan.textContent = levelObj && typeof levelObj.text === "string" ? levelObj.text : "—";
    containerEl.appendChild(textSpan);
  }

  function renderPatientsList(patients) {
    var listEl = document.getElementById("patients-list");
    clearElement(listEl);
    if (!listEl) {
      return;
    }

    if (!Array.isArray(patients) || patients.length === 0) {
      var emptyLi = document.createElement("li");
      emptyLi.className = "empty-state-message";
      emptyLi.textContent = "No patients available.";
      listEl.appendChild(emptyLi);
      return;
    }

    var frag = document.createDocumentFragment();
    var moreIconPath = TechCare.Config.ICON_PATHS.moreHoriz;

    patients.forEach(function (patient, index) {
      var li = document.createElement("li");
      li.className = patient.isActive ? "patient-row is-active" : "patient-row";
      li.setAttribute("data-inert-control", "");
      if (patient.isActive) {
        li.setAttribute("aria-current", "true");
      }

      var avatarWrap = createResilientAvatar(
        patient.avatarUrl,
        patient.name,
        "sm",
        patient.isActive || index < 12
      );
      li.appendChild(avatarWrap);

      var metaDiv = document.createElement("div");
      metaDiv.className = "patient-meta";

      var nameSpan = document.createElement("span");
      nameSpan.className = "patient-name";
      nameSpan.textContent = patient.name;

      var demoSpan = document.createElement("span");
      demoSpan.className = "patient-demographics";
      demoSpan.textContent = patient.demographics;

      metaDiv.appendChild(nameSpan);
      metaDiv.appendChild(demoSpan);
      li.appendChild(metaDiv);

      var moreBtn = document.createElement("button");
      moreBtn.type = "button";
      moreBtn.className = "patient-more-btn";
      moreBtn.setAttribute("aria-label", "Patient options for " + patient.name);
      moreBtn.setAttribute("data-inert-control", "");

      var moreImg = document.createElement("img");
      moreImg.src = moreIconPath;
      moreImg.alt = "";
      moreImg.setAttribute("aria-hidden", "true");
      moreImg.width = 18;
      moreImg.height = 4;

      moreBtn.appendChild(moreImg);
      li.appendChild(moreBtn);

      frag.appendChild(li);
    });

    listEl.appendChild(frag);
  }

  function renderDiagnosticList(diagnostics) {
    var bodyEl = document.getElementById("diagnostic-list-body");
    clearElement(bodyEl);
    if (!bodyEl) {
      return;
    }

    if (!Array.isArray(diagnostics) || diagnostics.length === 0) {
      var emptyDiv = document.createElement("div");
      emptyDiv.className = "empty-state-message";
      emptyDiv.textContent = "No diagnostic records available.";
      bodyEl.appendChild(emptyDiv);
      return;
    }

    var frag = document.createDocumentFragment();

    diagnostics.forEach(function (item) {
      var row = document.createElement("div");
      row.className = "diag-row";
      row.setAttribute("role", "row");

      var nameCell = document.createElement("span");
      nameCell.className = "diag-cell diag-cell--name";
      nameCell.setAttribute("role", "cell");
      nameCell.textContent = item.name;

      var descCell = document.createElement("span");
      descCell.className = "diag-cell diag-cell--desc";
      descCell.setAttribute("role", "cell");
      descCell.textContent = item.description;

      var statusCell = document.createElement("span");
      statusCell.className = "diag-cell diag-cell--status";
      statusCell.setAttribute("role", "cell");
      statusCell.textContent = item.status;

      row.appendChild(nameCell);
      row.appendChild(descCell);
      row.appendChild(statusCell);
      frag.appendChild(row);
    });

    bodyEl.appendChild(frag);
  }

  function renderProfile(profile) {
    var portraitWrap = document.getElementById("profile-portrait-wrap");
    clearElement(portraitWrap);
    if (portraitWrap) {
      portraitWrap.appendChild(
        createResilientAvatar(profile.avatarUrl, profile.name, "lg", true)
      );
    }

    var nameEl = document.getElementById("profile-name");
    if (nameEl) {
      nameEl.textContent = profile.name;
    }

    var genderIconEl = document.getElementById("profile-gender-icon");
    if (genderIconEl && profile.genderIconPath) {
      genderIconEl.src = profile.genderIconPath;
    }

    var fields = [
      ["profile-dob", profile.dateOfBirth],
      ["profile-gender", profile.gender],
      ["profile-phone", profile.phoneNumber],
      ["profile-emergency", profile.emergencyContact],
      ["profile-insurance", profile.insuranceProvider]
    ];

    fields.forEach(function (pair) {
      var el = document.getElementById(pair[0]);
      if (el) {
        el.textContent = pair[1];
      }
    });
  }

  function renderLabResults(labResults) {
    var listEl = document.getElementById("lab-results-list");
    clearElement(listEl);
    if (!listEl) {
      return;
    }

    if (!Array.isArray(labResults) || labResults.length === 0) {
      var emptyLi = document.createElement("li");
      emptyLi.className = "empty-state-message";
      emptyLi.textContent = "No lab results available.";
      listEl.appendChild(emptyLi);
      return;
    }

    var frag = document.createDocumentFragment();
    var downloadIconPath = TechCare.Config.ICON_PATHS.download;

    labResults.forEach(function (item) {
      var li = document.createElement("li");
      li.className = item.isHighlighted ? "lab-row is-highlighted" : "lab-row";

      var nameSpan = document.createElement("span");
      nameSpan.className = "lab-name";
      nameSpan.textContent = item.label;

      var dlBtn = document.createElement("button");
      dlBtn.type = "button";
      dlBtn.className = "lab-download-btn";
      dlBtn.setAttribute("aria-label", "Download " + item.label);
      dlBtn.setAttribute("data-inert-control", "");

      var dlImg = document.createElement("img");
      dlImg.src = downloadIconPath;
      dlImg.alt = "";
      dlImg.setAttribute("aria-hidden", "true");
      dlImg.width = 20;
      dlImg.height = 20;

      dlBtn.appendChild(dlImg);
      li.appendChild(nameSpan);
      li.appendChild(dlBtn);
      frag.appendChild(li);
    });

    listEl.appendChild(frag);
  }

  function hideStatusBanner() {
    var banner = document.getElementById("status-banner");
    if (!banner) {
      return;
    }
    clearElement(banner);
    banner.hidden = true;
  }

  function renderStatusBanner(error) {
    var banner = document.getElementById("status-banner");
    if (!banner) {
      return;
    }
    clearElement(banner);

    var titleEl = document.createElement("p");
    titleEl.className = "status-banner-title";
    titleEl.textContent = (error && error.userTitle) || "Unable to Load Patient Record";

    var detailEl = document.createElement("p");
    detailEl.className = "status-banner-detail";
    detailEl.textContent =
      (error && error.userDetail) ||
      "An unexpected error occurred while retrieving live clinical data. No cached or placeholder clinical values are displayed.";

    var codeEl = document.createElement("span");
    codeEl.className = "status-banner-code";
    codeEl.textContent = (error && error.code ? error.code : "ERR_UNKNOWN") +
      (error && error.httpStatus ? " (HTTP " + error.httpStatus + ")" : "");

    banner.appendChild(titleEl);
    banner.appendChild(detailEl);
    banner.appendChild(codeEl);
    banner.hidden = false;
  }

  /**
   * Renders adaptive translucent ink skeletons across dynamic cards
   * with zero fake medical numbers (CRO-7).
   */
  function renderLoadingState() {
    hideStatusBanner();
    TechCare.Chart.showUnavailableState("");

    // Patients skeleton rows
    var patientsEl = document.getElementById("patients-list");
    clearElement(patientsEl);
    if (patientsEl) {
      var pFrag = document.createDocumentFragment();
      for (var i = 0; i < 10; i += 1) {
        var row = document.createElement("li");
        row.className = "skeleton-patient-row";
        row.appendChild(createSkeleton("48px", "48px", true));

        var meta = document.createElement("div");
        meta.className = "skeleton-patient-meta";
        meta.appendChild(createSkeleton("58%", "13px", false));
        meta.appendChild(createSkeleton("36%", "12px", false));
        row.appendChild(meta);
        pFrag.appendChild(row);
      }
      patientsEl.appendChild(pFrag);
    }

    // BP summary & vitals skeletons
    var metricSkeletons = [
      ["bp-systolic-value", "56px", "24px"],
      ["bp-systolic-level", "124px", "14px"],
      ["bp-diastolic-value", "48px", "24px"],
      ["bp-diastolic-level", "124px", "14px"],
      ["vital-resp-value", "92px", "32px"],
      ["vital-resp-level", "72px", "14px"],
      ["vital-temp-value", "96px", "32px"],
      ["vital-temp-level", "72px", "14px"],
      ["vital-heart-value", "92px", "32px"],
      ["vital-heart-level", "128px", "14px"]
    ];
    metricSkeletons.forEach(function (spec) {
      var target = document.getElementById(spec[0]);
      clearElement(target);
      if (target) {
        target.appendChild(createSkeleton(spec[1], spec[2], false));
      }
    });

    // Diagnostic list skeleton rows
    var diagEl = document.getElementById("diagnostic-list-body");
    clearElement(diagEl);
    if (diagEl) {
      var dFrag = document.createDocumentFragment();
      for (var j = 0; j < 4; j += 1) {
        var dRow = document.createElement("div");
        dRow.className = "skeleton-diag-row";
        dRow.appendChild(createSkeleton("96%", "16px", false));
        dFrag.appendChild(dRow);
      }
      diagEl.appendChild(dFrag);
    }

    // Profile portrait & metadata skeletons
    var portraitEl = document.getElementById("profile-portrait-wrap");
    clearElement(portraitEl);
    if (portraitEl) {
      portraitEl.appendChild(createSkeleton("100%", "100%", true));
    }

    var profileNameEl = document.getElementById("profile-name");
    clearElement(profileNameEl);
    if (profileNameEl) {
      profileNameEl.appendChild(createSkeleton("156px", "26px", false));
    }

    ["profile-dob", "profile-gender", "profile-phone", "profile-emergency", "profile-insurance"].forEach(function (id) {
      var el = document.getElementById(id);
      clearElement(el);
      if (el) {
        el.appendChild(createSkeleton("148px", "14px", false));
      }
    });

    // Lab results skeleton rows
    var labsEl = document.getElementById("lab-results-list");
    clearElement(labsEl);
    if (labsEl) {
      var lFrag = document.createDocumentFragment();
      for (var k = 0; k < 4; k += 1) {
        var lRow = document.createElement("li");
        lRow.className = "skeleton-lab-row";
        lRow.appendChild(createSkeleton("78%", "14px", false));
        lFrag.appendChild(lRow);
      }
      labsEl.appendChild(lFrag);
    }
  }

  /**
   * Renders the complete live-populated dashboard view model.
   *
   * @param {object} model
   */
  function renderPopulatedState(model) {
    hideStatusBanner();

    renderPatientsList(model.patients);

    var sysValEl = document.getElementById("bp-systolic-value");
    if (sysValEl) {
      sysValEl.textContent = model.bloodPressureSummary.systolic.value;
    }
    renderLevelIndicator(
      document.getElementById("bp-systolic-level"),
      model.bloodPressureSummary.systolic.level
    );

    var diaValEl = document.getElementById("bp-diastolic-value");
    if (diaValEl) {
      diaValEl.textContent = model.bloodPressureSummary.diastolic.value;
    }
    renderLevelIndicator(
      document.getElementById("bp-diastolic-level"),
      model.bloodPressureSummary.diastolic.level
    );

    TechCare.Chart.renderBloodPressureChart(model.chart.points);

    var respValEl = document.getElementById("vital-resp-value");
    if (respValEl) {
      respValEl.textContent = model.vitals.respiratory.value;
    }
    renderLevelIndicator(
      document.getElementById("vital-resp-level"),
      model.vitals.respiratory.level
    );

    var tempValEl = document.getElementById("vital-temp-value");
    if (tempValEl) {
      tempValEl.textContent = model.vitals.temperature.value;
    }
    renderLevelIndicator(
      document.getElementById("vital-temp-level"),
      model.vitals.temperature.level
    );

    var heartValEl = document.getElementById("vital-heart-value");
    if (heartValEl) {
      heartValEl.textContent = model.vitals.heartRate.value;
    }
    renderLevelIndicator(
      document.getElementById("vital-heart-level"),
      model.vitals.heartRate.level
    );

    renderDiagnosticList(model.diagnostics);
    renderProfile(model.profile);
    renderLabResults(model.labResults);
  }

  /**
   * Renders fail-fast diagnostic banner and clean unavailable placeholders
   * with zero hardcoded Jessica Taylor fallback data (CRO-7).
   *
   * @param {Error} error
   */
  function renderFailedState(error) {
    renderStatusBanner(error);
    TechCare.Chart.showUnavailableState("Blood pressure data unavailable.");

    var patientsEl = document.getElementById("patients-list");
    clearElement(patientsEl);
    if (patientsEl) {
      var pMsg = document.createElement("li");
      pMsg.className = "empty-state-message";
      pMsg.textContent = "Patient directory unavailable.";
      patientsEl.appendChild(pMsg);
    }

    ["bp-systolic-value", "bp-diastolic-value", "vital-resp-value", "vital-temp-value", "vital-heart-value"].forEach(function (id) {
      var el = document.getElementById(id);
      if (el) {
        el.textContent = "—";
      }
    });

    ["bp-systolic-level", "bp-diastolic-level", "vital-resp-level", "vital-temp-level", "vital-heart-level"].forEach(function (id) {
      var el = document.getElementById(id);
      clearElement(el);
      if (el) {
        var span = document.createElement("span");
        span.className = "unavailable-text";
        span.textContent = "Unavailable";
        el.appendChild(span);
      }
    });

    var diagEl = document.getElementById("diagnostic-list-body");
    clearElement(diagEl);
    if (diagEl) {
      var dMsg = document.createElement("div");
      dMsg.className = "empty-state-message";
      dMsg.textContent = "Diagnostic records could not be retrieved.";
      diagEl.appendChild(dMsg);
    }

    var portraitEl = document.getElementById("profile-portrait-wrap");
    clearElement(portraitEl);
    if (portraitEl) {
      var badge = document.createElement("div");
      badge.className = "avatar-fallback avatar-fallback--unavailable";
      badge.setAttribute("role", "img");
      badge.setAttribute("aria-label", "Patient portrait unavailable");
      badge.textContent = "—";
      portraitEl.appendChild(badge);
    }

    var profileNameEl = document.getElementById("profile-name");
    if (profileNameEl) {
      profileNameEl.textContent = "Patient Unavailable";
    }

    ["profile-dob", "profile-gender", "profile-phone", "profile-emergency", "profile-insurance"].forEach(function (id) {
      var el = document.getElementById(id);
      if (el) {
        el.textContent = "—";
      }
    });

    var labsEl = document.getElementById("lab-results-list");
    clearElement(labsEl);
    if (labsEl) {
      var lMsg = document.createElement("li");
      lMsg.className = "empty-state-message";
      lMsg.textContent = "Lab results unavailable.";
      labsEl.appendChild(lMsg);
    }
  }

  TechCare.Render = Object.freeze({
    createResilientAvatar: createResilientAvatar,
    renderLoadingState: renderLoadingState,
    renderPopulatedState: renderPopulatedState,
    renderFailedState: renderFailedState
  });
})(window);
