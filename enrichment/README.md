# Product Enrichment Module

This module enriches wearable device recommendations with real-time product data from external sources.

## Features

- **Product Images**: Fetch high-quality product images from search APIs
- **Review Aggregation**: Collect and normalize reviews from multiple sources
- **Purchase Links**: Generate links to retailers with pricing information
- **Caching**: Cache enrichment data with TTL support for performance
- **Graceful Degradation**: Continue operation even when external services fail
- **Logging & Monitoring**: Comprehensive structured logging and metrics tracking

## Directory Structure

```
enrichment/
├── __init__.py              # Module initialization
├── enrichment_config.py     # Configuration management
├── sources/                 # External source integrations
│   └── __init__.py
└── cache/                   # Caching layer
    └── __init__.py
```

## Configuration

Configuration is loaded from `config/enrichment.json`. The configuration file supports:

- **Image Sources**: Configure image search APIs (Google, Bing, etc.)
- **Review Sources**: Configure review websites (Amazon, Flipkart, etc.)
- **Retailers**: Configure e-commerce platforms for purchase links
- **Timeouts**: Set timeout values for API calls
- **Cache TTL**: Configure cache expiration time
- **Hot-Reload**: Changes apply automatically without restart

### Quick Start Configuration

**Minimal setup** (works without API keys):
```json
{
  "image_sources": [],
  "review_sources": [
    {
      "name": "amazon",
      "enabled": true,
      "base_url": "https://www.amazon.in",
      "max_score": 5.0
    }
  ],
  "retailers": [
    {
      "name": "amazon",
      "enabled": true,
      "base_url": "https://www.amazon.in"
    }
  ],
  "timeout": 5,
  "cache_ttl": 86400,
  "overall_timeout": 10
}
```

**Recommended setup** (with Google Images):
```json
{
  "image_sources": [
    {
      "name": "google_images",
      "enabled": true,
      "api_key": "${GOOGLE_API_KEY}",
      "search_engine_id": "${GOOGLE_SEARCH_ENGINE_ID}",
      "endpoint": "https://www.googleapis.com/customsearch/v1"
    }
  ],
  "review_sources": [
    {
      "name": "amazon",
      "enabled": true,
      "base_url": "https://www.amazon.in",
      "max_score": 5.0
    },
    {
      "name": "flipkart",
      "enabled": true,
      "base_url": "https://www.flipkart.com",
      "max_score": 5.0
    }
  ],
  "retailers": [
    {
      "name": "amazon",
      "enabled": true,
      "base_url": "https://www.amazon.in"
    },
    {
      "name": "flipkart",
      "enabled": true,
      "base_url": "https://www.flipkart.com"
    }
  ],
  "timeout": 5,
  "cache_ttl": 86400,
  "overall_timeout": 10
}
```

### Environment Variables

API keys should be stored in environment variables and referenced in the config file using `${VAR_NAME}` syntax:

**Required for images:**
```bash
GOOGLE_API_KEY=your_google_api_key_here
GOOGLE_SEARCH_ENGINE_ID=your_search_engine_id_here
```

**Optional:**
```bash
BING_API_KEY=your_bing_api_key_here
AMAZON_API_KEY=your_amazon_api_key_here
FLIPKART_API_KEY=your_flipkart_api_key_here
```

See `.env.example` for complete list and setup instructions.

### Configuration Options

| Option | Type | Description | Default |
|--------|------|-------------|---------|
| `timeout` | int | Timeout per API call (seconds) | 5 |
| `overall_timeout` | int | Total enrichment timeout (seconds) | 10 |
| `cache_ttl` | int | Cache expiration (seconds) | 86400 |
| `max_parallel` | int | Max concurrent tasks | 10 |

### Enabling/Disabling Sources

Toggle sources without removing configuration:

```json
{
  "image_sources": [
    {
      "name": "google_images",
      "enabled": false,  // Temporarily disabled
      ...
    }
  ]
}
```

Changes apply automatically via hot-reload.

For detailed configuration guide, see [docs/ENRICHMENT_CONFIGURATION.md](../docs/ENRICHMENT_CONFIGURATION.md).

## Usage

```python
from enrichment.enrichment_config import EnrichmentConfig

# Load configuration
config = EnrichmentConfig.from_file('config/enrichment.json')

# Get enabled sources
enabled_images = config.get_enabled_image_sources()
enabled_reviews = config.get_enabled_review_sources()
enabled_retailers = config.get_enabled_retailers()
```

## Logging and Monitoring

The enrichment system includes comprehensive logging and metrics tracking:

### Metrics Tracked

- **Cache Metrics**: Hit rate, miss rate, cache statistics
- **Enrichment Metrics**: Success rate, failure rate, total operations
- **Timing Metrics**: Component-level and overall timing statistics

### Log Levels

- **DEBUG**: Detailed diagnostics (cache operations, API calls, component timings)
- **INFO**: General operations (initialization, successful enrichments, cache hits)
- **WARNING**: Recoverable issues (timeouts, missing data, stale cache)
- **ERROR**: Failures (API errors, parsing failures, component failures)

### Usage

```python
import logging
from enrichment.enrichment_service import EnrichmentService

# Configure logging level
logging.basicConfig(level=logging.INFO)

# Initialize service
service = EnrichmentService(config, cache)

# Enrich devices
enriched = await service.enrich_recommendations(devices)

# View metrics summary
service.metrics.log_summary()

# Get specific metrics
cache_hit_rate = service.metrics.get_cache_hit_rate()
success_rate = service.metrics.get_success_rate()
avg_time = service.metrics.get_average_timing('image_fetcher')
```

### Demo

Run the logging demo to see metrics in action:

```bash
python demo_logging.py
```

For detailed documentation, see [docs/LOGGING_AND_MONITORING.md](../docs/LOGGING_AND_MONITORING.md).

## Error Handling

The enrichment system is designed to never break the recommendation engine:

### Graceful Degradation

- **Timeouts**: If an API doesn't respond in 5 seconds, it's skipped
- **API Failures**: Errors are logged and cached data is used when available
- **Partial Failures**: If some sources fail, others still work
- **Complete Failures**: Base recommendations are returned without enrichment

### Error Response Structure

All errors are tracked in the response:

```json
{
  "enrichment": {
    "image": null,
    "reviews": {...},
    "purchase_links": [...],
    "enrichment_status": {
      "image_fetched": false,
      "reviews_fetched": true,
      "links_fetched": true,
      "errors": [
        {
          "component": "image_fetcher",
          "error_type": "timeout",
          "message": "Image API timed out after 5s",
          "timestamp": 1732780200.0
        }
      ]
    }
  }
}
```

### Common Error Types

| Error Type | Cause | Recovery |
|------------|-------|----------|
| `timeout` | API too slow | Skip source, use cache |
| `rate_limit` | Quota exceeded | Use cache, wait for reset |
| `authentication` | Invalid API key | Disable source, alert admin |
| `parsing` | Unexpected response | Skip source, log details |
| `network` | Connection failed | Skip source, retry later |

### Monitoring Errors

Check logs for error patterns:

```bash
# View all errors
tail -f app.log | grep ERROR

# View specific component errors
tail -f app.log | grep "image_fetcher" | grep ERROR

# Count error rate
tail -f app.log | grep ERROR | wc -l
```

For detailed error handling documentation, see [docs/ERROR_HANDLING.md](../docs/ERROR_HANDLING.md).

## Requirements

See main `requirements.txt` for dependencies.
