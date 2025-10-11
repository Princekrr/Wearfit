const FX = 83.0; // USD -> INR

const toInt = (v) => parseInt(v, 10);
const byId = (id) => document.getElementById(id);

function bindRange(id, viewId) {
  const el = byId(id);
  const view = byId(viewId);
  const sync = () => (view.textContent = el.value);
  el.addEventListener("input", sync);
  sync();
}

// Bind all sliders
["p_hr", "p_steps", "p_batt", "p_sleep", "p_gps", "p_ecosys", "p_sensors", "p_conn"].forEach(id => {
  bindRange(id, id + "_v");
});

byId("prefForm").addEventListener("submit", async (e) => {
  e.preventDefault();

  // Add loading state for better mobile UX
  const submitBtn = e.target.querySelector('.btn-primary');
  const originalText = submitBtn.textContent;
  submitBtn.textContent = 'Finding recommendations...';
  submitBtn.disabled = true;

  const currency = document.querySelector('input[name="currency"]:checked').value;
  const rawBudget = Number(byId("budget").value || 0);
  const budgetInr = currency === "USD" ? Math.round(rawBudget * FX) : rawBudget;

  const payload = {
    budget: budgetInr,
    priorities: {
      hr: toInt(byId("p_hr").value),
      steps: toInt(byId("p_steps").value),
      battery: toInt(byId("p_batt").value),
      sleep: toInt(byId("p_sleep").value),
      gps: toInt(byId("p_gps").value),
      ecosystem: toInt(byId("p_ecosys").value),
      sensors: toInt(byId("p_sensors").value),
      connectivity: toInt(byId("p_conn").value),
    },
    must_have: {
      waterproof: byId("m_wp").checked,
      sleep: byId("m_sleep").checked,
      gps: byId("m_gps").checked,
      // spo2 is not in dataset
    },
    feature_prefs: {
      waterproof: byId("m_wp").checked, // treat as preference bonus too
    },
    filters: {
      category: byId("filter_category").value,
      brand: byId("filter_brand").value.trim(),
    },
    top_k: 4,
  };

  try {
    const res = await fetch("/recommend", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    renderResults(data.results || [], currency);
  } catch (error) {
    console.error('Error fetching recommendations:', error);
    byId("results").innerHTML = "<p>Sorry, there was an error getting recommendations. Please try again.</p>";
  } finally {
    // Reset button state
    submitBtn.textContent = originalText;
    submitBtn.disabled = false;
  }
});

function formatPriceINR(p, currency) {
  if (currency === "USD") {
    // show both when USD chosen
    const usd = p / FX;
    return `₹${Math.round(p).toLocaleString()} (≈ $${usd.toFixed(0)})`;
  }
  return `₹${Math.round(p).toLocaleString()}`;
}

function renderResults(items, currency) {
  const root = byId("results");
  if (!items.length) {
    root.innerHTML = "<p>No matches found. Try relaxing filters or increasing budget.</p>";
    return;
  }
  root.innerHTML = items.map(r => {
    const chips = [
      r.category ? r.category : null,
      r.waterproof ? "Waterproof" : null,
      r.sleep_tracking ? "Sleep" : null,
      r.gps ? "GPS" : null,
    ].filter(Boolean).map(c => `<span class="chip">${c}</span>`).join("");

    return `
      <div class="card">
        <div class="card-title">${r.name} <span class="brand">(${r.brand || "—"})</span></div>
        <div class="price">${formatPriceINR(r.price_inr, currency)}</div>
        <div class="meta">
          HR: ${Number(r.hr_accuracy).toFixed(1)} | Steps: ${Number(r.step_accuracy).toFixed(1)} | Battery: ${Number(r.battery_days).toFixed(1)}d
        </div>
        <div class="chips">${chips}</div>
        <div class="scores">
          <span>Score: ${(r.final_score * 100).toFixed(1)}%</span>
          <span class="sep">|</span>
          <span>ML Base: ${r.ml_pred ?? ""}</span>
        </div>
      </div>
    `;
  }).join("");
}