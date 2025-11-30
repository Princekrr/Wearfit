# SmartFit Recommender - Quick Start

## Steps to run locally
1. Create virtual env: `python -m venv venv`
2. Activate it: `source venv/bin/activate`  (Windows: `venv\\Scripts\\activate`)
3. Install: `pip install -r requirements.txt`
4. (Optional) Set up API keys: Copy `.env.example` to `.env` and add your API keys
5. (Optional) Train model: `python train_model.py`  # creates models/model.pkl and scaler
6. Run app: `python app.py`
7. Open http://127.0.0.1:5000 in browser

## Features

### Core Recommendation Engine
- ML-based device recommendations based on user preferences and budget
- Rule-based fallback scoring when ML model is not trained
- Support for multiple device categories and features

### Product Enrichment (New!)
The recommendation system now includes real-time product enrichment that adds:
- **Product Images**: High-quality images from search APIs
- **Review Aggregation**: Reviews from multiple sources (Amazon, Flipkart, etc.)
- **Purchase Links**: Direct links to retailers with pricing information
- **Smart Caching**: 24-hour cache for fast responses
- **Graceful Degradation**: Works even when external services fail

See [enrichment/README.md](enrichment/README.md) for detailed documentation on the enrichment feature.

## Configuration

### Basic Setup
The app works out of the box with basic recommendations. For enhanced features:

1. **API Keys** (Optional): Copy `.env.example` to `.env` and configure:
   - `GOOGLE_API_KEY` and `GOOGLE_SEARCH_ENGINE_ID` for product images
   - `BING_API_KEY` for alternative image source
   - Retailer API keys for purchase links

2. **Enrichment Configuration**: Edit `config/enrichment.json` to:
   - Enable/disable specific data sources
   - Configure timeouts and cache settings
   - Add or remove retailers

See [Enrichment Configuration Guide](#enrichment-configuration) below for details.

## Enrichment Configuration

### Quick Start

The enrichment feature works with default settings, but you can customize it:

1. **Enable/Disable Sources**: Edit `config/enrichment.json`
   ```json
   {
     "image_sources": [
       {
         "name": "google_images",
         "enabled": true,  // Set to false to disable
         ...
       }
     ]
   }
   ```

2. **Configure API Keys**: Set environment variables in `.env`
   ```bash
   GOOGLE_API_KEY=your_key_here
   GOOGLE_SEARCH_ENGINE_ID=your_search_engine_id
   ```

3. **Hot-Reload**: Changes to `config/enrichment.json` are applied automatically without restart

### Configuration Options

| Option | Description | Default |
|--------|-------------|---------|
| `timeout` | Timeout for each API call (seconds) | 5 |
| `overall_timeout` | Maximum time for all enrichment (seconds) | 10 |
| `cache_ttl` | Cache expiration time (seconds) | 86400 (24 hours) |
| `max_parallel` | Maximum parallel enrichment tasks | 10 |

### Error Handling

The enrichment system is designed to never break recommendations:

- **Timeouts**: If an API doesn't respond in 5 seconds, it's skipped
- **API Failures**: Errors are logged and cached data is used when available
- **Partial Failures**: If some sources fail, others still work
- **Complete Failures**: Base recommendations are returned without enrichment

All errors are logged with details for troubleshooting. See [docs/LOGGING_AND_MONITORING.md](docs/LOGGING_AND_MONITORING.md) for monitoring guidance.

## API Key Setup

### Google Custom Search (for product images)

1. Get API Key:
   - Go to [Google Cloud Console](https://console.cloud.google.com/)
   - Create a project or select existing one
   - Enable "Custom Search API"
   - Create credentials (API Key)

2. Create Search Engine:
   - Go to [Programmable Search Engine](https://programmablesearchengine.google.com/)
   - Click "Add" to create new search engine
   - Set "Search the entire web" option
   - Enable "Image search"
   - Copy the Search Engine ID

3. Add to `.env`:
   ```bash
   GOOGLE_API_KEY=your_api_key_here
   GOOGLE_SEARCH_ENGINE_ID=your_search_engine_id_here
   ```

### Bing Image Search (alternative)

1. Get API Key:
   - Go to [Azure Portal](https://portal.azure.com/)
   - Create "Bing Search v7" resource
   - Copy API key from "Keys and Endpoint"

2. Add to `.env`:
   ```bash
   BING_API_KEY=your_bing_api_key_here
   ```

3. Enable in `config/enrichment.json`:
   ```json
   {
     "name": "bing_images",
     "enabled": true,
     ...
   }
   ```

### Retailer APIs (optional)

For purchase links with pricing:
- **Amazon Product Advertising API**: [Sign up here](https://affiliate-program.amazon.in/)
- **Flipkart Affiliate API**: [Sign up here](https://affiliate.flipkart.com/)

Without API keys, the system will generate search URLs instead.

## Notes
- If you don't train the ML model, the app will use a simple rule-based scoring to return recommendations.
- Update `data/bands_sample.csv` to add more bands and improve suggestions.
- Enrichment works best with API keys configured, but functions without them using fallbacks.
- Configuration changes are applied automatically without restarting the app.
