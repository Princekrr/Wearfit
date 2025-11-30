import os
import asyncio
import logging
from pathlib import Path
from flask import Flask, request, jsonify, render_template
from recommender import SmartFitRecommender
from enrichment.enrichment_service import EnrichmentService
from enrichment.enrichment_config import EnrichmentConfig
from enrichment.cache.cache_adapter import CacheAdapter

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = Flask(__name__)
recommender = SmartFitRecommender(alpha=0.5)

# Initialize enrichment service
enrichment_service = None
try:
    config_path = Path("config/enrichment.json")
    if config_path.exists():
        config = EnrichmentConfig.from_file(str(config_path))
        cache = CacheAdapter(backend="file", ttl=config.cache_ttl, cache_dir=".cache")
        enrichment_service = EnrichmentService(config, cache, config_path=str(config_path))
        logger.info("Enrichment service initialized successfully with hot-reload support")
    else:
        logger.warning(f"Enrichment config not found at {config_path}, enrichment disabled")
except Exception as e:
    logger.error(f"Failed to initialize enrichment service: {e}", exc_info=True)
    enrichment_service = None

@app.route("/", methods=["GET"])
def index():
  return render_template("index.html")

@app.route("/recommend", methods=["POST"])
def recommend():
  payload = request.get_json(force=True) or {}
  budget = int(payload.get("budget", 3000))
  priorities = payload.get("priorities", {})
  must_have = payload.get("must_have", {})
  feature_prefs = payload.get("feature_prefs", {})
  filters = payload.get("filters", {})
  top_k = int(payload.get("top_k", 4))

  try:
    # Get base recommendations from recommender
    df_out = recommender.recommend(
        budget=budget,
        priorities=priorities,
        must_have=must_have,
        feature_prefs=feature_prefs,
        filters=filters,
        top_k=top_k
    )
    records = df_out.to_dict(orient="records")
    
    # Format base recommendation data
    for r in records:
      r["final_score"] = round(float(r.get("final_score", 0.0)), 4)
      r["content_score"] = round(float(r.get("content_score", 0.0)), 4)
      if "_ml_pred" in r:
        r["ml_pred"] = round(float(r["_ml_pred"]), 2)
        r.pop("_ml_pred", None)
      for k in ("waterproof", "sleep_tracking", "gps", "spo2"):
        if k in r:
          try: r[k] = bool(int(float(r[k])))
          except Exception: r[k] = bool(r[k])
    
    # Enrich recommendations if enrichment service is available
    if enrichment_service is not None:
      try:
        logger.info(f"Enriching {len(records)} recommendations")
        enriched_records = asyncio.run(
            enrichment_service.enrich_recommendations(records)
        )
        logger.info("Enrichment completed successfully")
        return jsonify({"results": enriched_records})
      except Exception as e:
        # Log error but don't fail the request - return base recommendations
        logger.error(f"Enrichment failed: {e}", exc_info=True)
        logger.warning("Returning base recommendations without enrichment")
        return jsonify({"results": records})
    else:
      # Enrichment service not available, return base recommendations
      logger.debug("Enrichment service not available, returning base recommendations")
      return jsonify({"results": records})
  
  except Exception as e:
    # Catch any errors in recommendation generation
    logger.error(f"Recommendation failed: {e}", exc_info=True)
    return jsonify({"error": "Failed to generate recommendations", "details": str(e)}), 500

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
