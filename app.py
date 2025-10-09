import os
from flask import Flask, request, jsonify, render_template
from recommender import SmartFitRecommender

app = Flask(__name__)
recommender = SmartFitRecommender(alpha=0.5)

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

  df_out = recommender.recommend(
      budget=budget,
      priorities=priorities,
      must_have=must_have,
      feature_prefs=feature_prefs,
      filters=filters,
      top_k=top_k
  )
  records = df_out.to_dict(orient="records")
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
  return jsonify({"results": records})

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
