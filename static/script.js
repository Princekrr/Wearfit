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

  // Show loading state in results area
  const resultsRoot = byId("results");
  resultsRoot.innerHTML = renderLoadingState();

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

function renderLoadingState() {
  return `
    <div class="loading-state">
      <div class="loading-spinner"></div>
      <p>Finding your perfect devices and enriching with reviews, images, and purchase links...</p>
    </div>
  `;
}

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

    // Build enrichment sections
    const enrichment = r.enrichment || {};

    // Image section
    const imageHtml = renderImage(enrichment.image, r.name);

    // Reviews section
    const reviewsHtml = renderReviews(enrichment.reviews);

    // Purchase links section
    const linksHtml = renderPurchaseLinks(enrichment.purchase_links);

    return `
      <div class="card">
        ${imageHtml}
        <div class="card-title">${r.name} <span class="brand">(${r.brand || "—"})</span></div>
        <div class="price">${formatPriceINR(r.price_inr, currency)}</div>
        <div class="meta">
          HR: ${Number(r.hr_accuracy).toFixed(1)} | Steps: ${Number(r.step_accuracy).toFixed(1)} | Battery: ${Number(r.battery_days).toFixed(1)}d
        </div>
        <div class="chips">${chips}</div>
        ${reviewsHtml}
        ${linksHtml}
        <div class="scores">
          <span>Score: ${(r.final_score * 100).toFixed(1)}%</span>
          <span class="sep">|</span>
          <span>ML Base: ${r.ml_pred ?? ""}</span>
        </div>
      </div>
    `;
  }).join("");
}

function renderImage(imageData, productName) {
  if (!imageData || !imageData.url) {
    // Fallback placeholder
    return `
      <div class="product-image-placeholder">
        <svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <rect x="3" y="3" width="18" height="18" rx="2" ry="2"></rect>
          <circle cx="8.5" cy="8.5" r="1.5"></circle>
          <polyline points="21 15 16 10 5 21"></polyline>
        </svg>
      </div>
    `;
  }

  return `
    <div class="product-image">
      <img src="${imageData.url}" alt="${imageData.alt_text || productName}" loading="lazy" />
    </div>
  `;
}

function renderReviews(reviewsData) {
  if (!reviewsData || !reviewsData.sources || reviewsData.sources.length === 0) {
    return '';
  }

  const avgScore = reviewsData.average_score.toFixed(1);
  const totalCount = reviewsData.total_count;

  const sourcesHtml = reviewsData.sources.map(source => {
    const score = source.score.toFixed(1);
    const scorePercent = (source.score / 10) * 100;
    return `
      <div class="review-source">
        <div class="review-source-header">
          <span class="review-source-name">${source.source}</span>
          <span class="review-score">${score}/10</span>
        </div>
        <div class="review-bar">
          <div class="review-bar-fill" style="width: ${scorePercent}%"></div>
        </div>
        <div class="review-summary">${source.summary}</div>
        <a href="${source.url}" target="_blank" rel="noopener noreferrer" class="review-link">View reviews (${source.count})</a>
      </div>
    `;
  }).join("");

  return `
    <div class="reviews-section">
      <div class="reviews-header">
        <span class="reviews-title">Reviews</span>
        <span class="reviews-avg">${avgScore}/10 <span class="reviews-count">(${totalCount} reviews)</span></span>
      </div>
      ${sourcesHtml}
    </div>
  `;
}

function renderPurchaseLinks(linksData) {
  if (!linksData || linksData.length === 0) {
    return '';
  }

  const linksHtml = linksData.map(link => {
    const priceText = link.price ? `₹${Math.round(link.price).toLocaleString()}` : 'View price';
    const availabilityClass = link.availability ? 'available' : 'unavailable';

    return `
      <a href="${link.url}" target="_blank" rel="noopener noreferrer" class="purchase-link ${availabilityClass}">
        <span class="purchase-retailer">${link.retailer}</span>
        <span class="purchase-price">${priceText}</span>
      </a>
    `;
  }).join("");

  return `
    <div class="purchase-links-section">
      <div class="purchase-links-title">Buy from</div>
      <div class="purchase-links">
        ${linksHtml}
      </div>
    </div>
  `;
}