# Product Enrichment Sources

This directory contains components for fetching enrichment data from external sources.

## ImageFetcher

The `ImageFetcher` class fetches product images from external search APIs with quality-based selection and fallback handling.

### Features

- **Multi-source support**: Google Custom Search API and Bing Image Search API
- **Quality-based selection**: Automatically selects the highest resolution image
- **Timeout handling**: 5-second timeout per API request with graceful fallback
- **Placeholder fallback**: Returns placeholder image when APIs fail or are unavailable
- **Async/await**: Non-blocking I/O for efficient parallel requests

### Usage

```python
from enrichment.enrichment_config import EnrichmentConfig
from enrichment.sources import ImageFetcher

# Load configuration
config = EnrichmentConfig.from_file('config/enrichment.json')
enabled_sources = config.get_enabled_image_sources()

# Create fetcher
fetcher = ImageFetcher(enabled_sources, timeout=5)

# Fetch image
result = await fetcher.fetch_image("Fitbit Charge 5", "Fitbit")

print(f"Image URL: {result.url}")
print(f"Alt text: {result.alt_text}")
print(f"Source: {result.source}")
print(f"Dimensions: {result.width}x{result.height}")
```

### Configuration

Image sources are configured in `config/enrichment.json`:

```json
{
  "image_sources": [
    {
      "name": "google_images",
      "enabled": true,
      "api_key": "${GOOGLE_API_KEY}",
      "search_engine_id": "${GOOGLE_SEARCH_ENGINE_ID}",
      "endpoint": "https://www.googleapis.com/customsearch/v1"
    },
    {
      "name": "bing_images",
      "enabled": false,
      "api_key": "${BING_API_KEY}",
      "endpoint": "https://api.bing.microsoft.com/v7.0/images/search"
    }
  ]
}
```

API keys should be set in environment variables (see `.env.example`).

### Requirements Validated

- ✓ 1.1 - Fetch and display product images
- ✓ 1.2 - Display placeholder when unavailable
- ✓ 1.3 - Select highest quality image
- ✓ 1.4 - Include alt text with device name
- ✓ 4.1 - Timeout handling (5 seconds)

### Testing

Run tests with:

```bash
pytest tests/test_image_fetcher.py -v
pytest tests/test_image_fetcher_integration.py -v
```

## Coming Soon

- **ReviewScraper**: Aggregate reviews from multiple sources
- **LinkGenerator**: Generate purchase links to retailers
