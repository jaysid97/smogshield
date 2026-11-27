/* SmogShield client logic using safe DOM construction (no innerHTML with untrusted data). */

(function () {
  "use strict";

  const form = document.getElementById("profile-form");
  const cityInput = document.getElementById("city-input");
  const aqiInput = document.getElementById("aqi-input");
  const aqiStatus = document.getElementById("aqi-status");
  const fetchAqiBtn = document.getElementById("fetch-aqi-btn");
  const generateBtn = document.getElementById("generate-btn");

  const aiModeBadge = document.getElementById("ai-mode-badge");
  const riskBadge = document.getElementById("risk-badge");
  const aiSummary = document.getElementById("ai-summary");
  const metricAqi = document.getElementById("metric-aqi");
  const metricSource = document.getElementById("metric-source");
  const metricIndoor = document.getElementById("metric-indoor");
  const metricReduction = document.getElementById("metric-reduction");
  const metricCo2 = document.getElementById("metric-co2");
  const metricPmAvoided = document.getElementById("metric-pm-avoided");
  const metricHours = document.getElementById("metric-hours");
  const maskGuidance = document.getElementById("mask-guidance");
  const ventWindow = document.getElementById("vent-window");

  const panelRoutine = document.getElementById("panel-routine");
  const panelIaq = document.getElementById("panel-iaq");
  const panelSwaps = document.getElementById("panel-swaps");
  const panelCommunity = document.getElementById("panel-community");

  const chatForm = document.getElementById("chat-form");
  const chatInput = document.getElementById("chat-input");
  const chatSubmit = document.getElementById("chat-submit");
  const chatResponse = document.getElementById("chat-response");
  const chatAnswer = document.getElementById("chat-answer");
  const chatTakeaways = document.getElementById("chat-takeaways");

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function clearNode(node) {
    while (node.firstChild) {
      node.removeChild(node.firstChild);
    }
  }

  function readProfile() {
    const vulnerabilities = Array.from(
      form.querySelectorAll('input[name="vulnerabilities"]:checked')
    ).map((cb) => cb.value);

    const rawAqi = aqiInput.value.trim();
    return {
      city: cityInput.value.trim() || "Delhi",
      aqi: rawAqi === "" ? null : Number(rawAqi),
      household_size: Number(document.getElementById("household-size").value) || 4,
      vulnerabilities,
      home_type: document.getElementById("home-type").value,
      cooking_fuel: document.getElementById("cooking-fuel").value,
      commute_mode: document.getElementById("commute-mode").value,
      budget_tier: document.getElementById("budget-tier").value,
      has_air_purifier: document.getElementById("has-purifier").checked,
    };
  }

  function renderRoutine(steps) {
    clearNode(panelRoutine);
    const list = el("div", "item-list");
    steps.forEach((step) => {
      const card = el("article", "item-card");
      const top = el("div", "item-top");
      top.appendChild(el("h3", "item-title", `${step.time_window} — ${step.title}`));
      top.appendChild(el("span", "pill", `-${step.exposure_reduction_pct}% exposure`));
      card.appendChild(top);
      card.appendChild(el("p", "item-body", step.action));
      card.appendChild(el("p", "item-impact", `Why it works: ${step.why_it_helps}`));
      list.appendChild(card);
    });
    panelRoutine.appendChild(list);
  }

  function renderIaqHacks(hacks) {
    clearNode(panelIaq);
    const list = el("div", "item-list");
    hacks.forEach((hack) => {
      const card = el("article", "item-card");
      const top = el("div", "item-top");
      top.appendChild(el("h3", "item-title", hack.title));
      top.appendChild(el("span", "pill", `${hack.estimated_cost} • -${hack.pm25_reduction_pct}% PM2.5`));
      card.appendChild(top);
      card.appendChild(el("p", "item-body", hack.steps));
      card.appendChild(el("p", "item-impact", `Direct impact: ${hack.direct_impact}`));
      list.appendChild(card);
    });
    panelIaq.appendChild(list);
  }

  function renderSwaps(swaps) {
    clearNode(panelSwaps);
    const list = el("div", "item-list");
    swaps.forEach((swap) => {
      const card = el("article", "item-card");
      const top = el("div", "item-top");
      top.appendChild(el("h3", "item-title", `${swap.current_habit} → ${swap.alternative}`));
      top.appendChild(
        el("span", "pill", `-${swap.co2e_saved_kg_per_day} kg CO2e/day • -${swap.pm25_avoided_g_per_day} g PM2.5`)
      );
      card.appendChild(top);
      card.appendChild(el("p", "item-body", `Personal benefit: ${swap.personal_exposure_note}`));
      card.appendChild(el("p", "item-impact", `Community ripple: ${swap.community_ripple}`));
      list.appendChild(card);
    });
    panelSwaps.appendChild(list);
  }

  function renderCommunity(actions) {
    clearNode(panelCommunity);
    const list = el("div", "item-list");
    actions.forEach((act) => {
      const card = el("article", "item-card");
      card.appendChild(el("h3", "item-title", act.title));
      card.appendChild(el("p", "item-body", act.description));
      card.appendChild(el("p", "item-impact", `Impact: ${act.impact_summary}`));
      list.appendChild(card);
    });
    panelCommunity.appendChild(list);
  }

  function renderPlan(data) {
    const imp = data.impact;
    aiModeBadge.textContent = data.ai_mode;
    riskBadge.textContent = `${imp.risk_level} (AQI ${imp.aqi_used})`;
    riskBadge.className = `risk-badge risk-${imp.risk_color}`;
    aiSummary.textContent = data.ai_summary;

    metricAqi.textContent = `${imp.aqi_used} / ${imp.pm25_used} ug/m3`;
    metricSource.textContent = `${data.city} (${data.aqi_source})`;
    metricIndoor.textContent = `${imp.estimated_indoor_pm25_before} → ${imp.estimated_indoor_pm25_after} ug/m3`;
    metricReduction.textContent = `${imp.exposure_reduction_pct}% indoor PM2.5 cut`;
    metricCo2.textContent = `${imp.daily_co2e_saved_kg} kg CO2e/day`;
    metricPmAvoided.textContent = `${imp.daily_pm25_avoided_g} g PM2.5 avoided/day`;
    metricHours.textContent = `${imp.clean_air_hours_gained} hrs`;
    maskGuidance.textContent = imp.mask_recommendation;
    ventWindow.textContent = imp.best_ventilation_window;

    renderRoutine(data.daily_routine);
    renderIaqHacks(data.iaq_hacks);
    renderSwaps(data.sustainable_alternatives);
    renderCommunity(data.community_actions);
  }

  async function loadPlan() {
    generateBtn.disabled = true;
    generateBtn.textContent = "Generating Plan...";
    try {
      const resp = await fetch("/api/plan", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(readProfile()),
      });
      if (!resp.ok) {
        throw new Error(`Request failed (${resp.status})`);
      }
      const data = await resp.json();
      renderPlan(data);
    } catch (err) {
      aiSummary.textContent = "Could not generate plan. Please check your inputs and try again.";
    } finally {
      generateBtn.disabled = false;
      generateBtn.textContent = "Generate Personalized Smog Plan";
    }
  }

  fetchAqiBtn.addEventListener("click", async () => {
    const city = cityInput.value.trim();
    if (city.length < 2) {
      aqiStatus.textContent = "Enter at least 2 characters for a city.";
      return;
    }
    fetchAqiBtn.disabled = true;
    aqiStatus.textContent = "Fetching AQI...";
    try {
      const resp = await fetch(`/api/aqi?city=${encodeURIComponent(city)}`);
      if (!resp.ok) throw new Error("Lookup failed");
      const data = await resp.json();
      aqiInput.value = data.aqi;
      aqiStatus.textContent = `${data.city}: AQI ${data.aqi} (${data.pm25} ug/m3) — ${data.source}`;
      await loadPlan();
    } catch (err) {
      aqiStatus.textContent = "Unable to fetch live AQI; using smart regional baseline.";
    } finally {
      fetchAqiBtn.disabled = false;
    }
  });

  document.querySelectorAll(".chip-btn[data-city]").forEach((btn) => {
    btn.addEventListener("click", () => {
      cityInput.value = btn.getAttribute("data-city") || "Delhi";
      aqiInput.value = "";
      aqiStatus.textContent = "Auto-fetching AQI for selected city...";
      loadPlan();
    });
  });

  form.addEventListener("submit", (e) => {
    e.preventDefault();
    loadPlan();
  });

  // Accessible tab switching
  const tabs = Array.from(document.querySelectorAll('[role="tab"]'));
  const panels = Array.from(document.querySelectorAll('[role="tabpanel"]'));

  tabs.forEach((tab) => {
    tab.addEventListener("click", () => {
      tabs.forEach((t) => {
        const selected = t === tab;
        t.setAttribute("aria-selected", String(selected));
        t.classList.toggle("active", selected);
      });
      panels.forEach((panel) => {
        const match = panel.id === tab.getAttribute("aria-controls");
        panel.hidden = !match;
        panel.classList.toggle("active", match);
      });
    });
  });

  // Chat Q&A
  async function submitQuestion(qText) {
    chatSubmit.disabled = true;
    chatSubmit.textContent = "Thinking...";
    try {
      const resp = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question: qText,
          profile: readProfile(),
        }),
      });
      if (!resp.ok) throw new Error("Chat failed");
      const data = await resp.json();
      chatResponse.hidden = false;
      chatAnswer.textContent = data.answer;
      clearNode(chatTakeaways);
      data.key_takeaways.forEach((item) => {
        chatTakeaways.appendChild(el("li", "", item));
      });
    } catch (err) {
      chatResponse.hidden = false;
      chatAnswer.textContent = "Unable to answer right now. Please try again.";
      clearNode(chatTakeaways);
    } finally {
      chatSubmit.disabled = false;
      chatSubmit.textContent = "Ask";
    }
  }

  chatForm.addEventListener("submit", (e) => {
    e.preventDefault();
    const q = chatInput.value.trim();
    if (q.length < 2) return;
    submitQuestion(q);
  });

  document.querySelectorAll(".chat-chip").forEach((btn) => {
    btn.addEventListener("click", () => {
      const q = btn.getAttribute("data-q") || "";
      chatInput.value = q;
      submitQuestion(q);
    });
  });

  // Initial load
  loadPlan();
})();
