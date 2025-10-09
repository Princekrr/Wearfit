# SmartFit Recommender - Quick Start

## Steps to run locally
1. Create virtual env: `python -m venv venv`
2. Activate it: `source venv/bin/activate`  (Windows: `venv\\Scripts\\activate`)
3. Install: `pip install -r requirements.txt`
4. (Optional) Train model: `python train_model.py`  # creates models/model.pkl and scaler
5. Run app: `python app.py`
6. Open http://127.0.0.1:5000 in browser

## Notes
- If you don't train the ML model, the app will use a simple rule-based scoring to return recommendations.
- Update `data/bands_sample.csv` to add more bands and improve suggestions.
