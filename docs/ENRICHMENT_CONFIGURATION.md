# Product Enrichment Configuration Guide

This guide provides detailed information on configuring the product enrichment feature for the SmartFit recommendation system.

## Table of Contents

- [Overview](#overview)
- [Configuration File Structure](#configuration-file-structure)
- [Image Sources](#image-sources)
- [Review Sources](#review-sources)
- [Retailers](#retailers)
- [Performance Settings](#performance-settings)
- [Environment Variables](#environment-variables)
- [Hot-Reload](#hot-reload)
- [Error Handling](#error-handling)
- [Best Practices](#best-practices)

## Overview

The enrichment system is configured through two main files:

1. **`config/enrichment.json`**: Main configuration file for sources and settings
2. **`.env`**: Environment variables for API keys and secrets

The configuration supports:
- Multiple image search providers
- Multiple review sources
- Multiple retailers for purchase links
- Hot-reload (changes apply without restart)
- Enable/disable individual sources

## Configuration File Structure

The `config/enrichment.json` file has the following structure:

```json
{
  "image_sources": [...],
  "review_sources": [...],
  "retailers": [...],
  "timeout": 5,
  "max_parallel": 10,
  "cache_ttl": 86400,
  "overall_timeout": 10
}
```

### Global Settings

| Setting | Type | Description | Default | Valid Range |
|---------|------|-------------|---------|-------------|
| `timeout` | integer | Timeout for individual API calls (seconds) | 5 | 1-30 |
| `overall_timeout` | integer | Maximum time for complete enrichment (seconds) | 10 | 5-60 |
| `cache_ttl` | integer | Cache expiration time (seconds) | 86400 | 300-604800 |
| `max_parallel` | integer | Maximum concurrent enrichment tasks | 10 | 1-50 |

**Notes:**
- `timeout`: If an API doesn't respond within this time, it's skipped
- `overall_timeout`: Total time limit for all enrichment operations
- `cache_ttl`: 86400 seconds = 24 hours (recommended for reviews)
- `max_parallel`: Higher values increase throughput but use more resources

## Image Sources

Image sources fetch product images from search APIs.

### Configuration Format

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

### Supported Providers

#### Google Custom Search

**Setup:**
1. Create project in [Google Cloud Console](https://console.cloud.google.com/)
2. Enable "Custom Search API"
3. Create API key
4. Create search engine at [Programmable Search Engine](https://programmablesearchengine.google.com/)
5. Enable "Search the entire web" and "Image search"

**Configuration:**
```json
{
  "name": "google_images",
  "enabled": true,
  "api_key": "${GOOGLE_API_KEY}",
  "search_engine_id": "${GOOGLE_SEARCH_ENGINE_ID}",
  "endpoint": "https://www.googleapis.com/customsearch/v1"
}
```

**Free Tier:** 100 queries/day

#### Bing Image Search

**Setup:**
1. Create "Bing Search v7" resource in [Azure Portal](https://portal.azure.com/)
2. Copy API key from "Keys and Endpoint"

**Configuration:**
```json
{
  "name": "bing_images",
  "enabled": true,
  "api_key": "${BING_API_KEY}",
  "endpoint": "https://api.bing.microsoft.com/v7.0/images/search"
}
```

**Free Tier:** 1000 queries/month

### Image Selection Logic

When multiple images are available, the system selects based on:
1. Image resolution (higher is better)
2. Aspect ratio (closer to square preferred)
3. Source reliability

### Fallback Behavior

If image fetching fails:
- Placeholder image is used
- Other enrichment continues normally
- Error is logged for monitoring

## Review Sources

Review sources aggregate product reviews from e-commerce sites.

### Configuration Format

```json
{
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
  ]
}
```

### Supported Sources

#### Amazon

**Configuration:**
```json
{
  "name": "amazon",
  "enabled": true,
  "base_url": "https://www.amazon.in",
  "max_score": 5.0
}
```

**Notes:**
- Uses web scraping (no API key required)
- Respects robots.txt
- Rate limited to prevent blocking

#### Flipkart

**Configuration:**
```json
{
  "name": "flipkart",
  "enabled": true,
  "base_url": "https://www.flipkart.com",
  "max_score": 5.0
}
```

**Notes:**
- Uses web scraping (no API key required)
- Respects robots.txt
- Rate limited to prevent blocking

### Score Normalization

All review scores are normalized to a 0-10 scale:
- Amazon (0-5) → multiplied by 2
- Flipkart (0-5) → multiplied by 2
- Custom sources → scaled proportionally

The `max_score` field tells the system the maximum score for that source.

### Review Aggregation

When multiple sources are available:
- Average score is calculated across all sources
- Total review count is summed
- Individual source data is preserved
- Minimum 2 sources required (configurable)

### Cache Freshness

Review data is cached for 24 hours. After that:
- Fresh data is fetched automatically
- Cache is updated with new timestamp
- Stale data is never served

## Retailers

Retailers provide purchase links and pricing information.

### Configuration Format

```json
{
  "retailers": [
    {
      "name": "amazon",
      "enabled": true,
      "base_url": "https://www.amazon.in",
      "api_key": "${AMAZON_API_KEY}",
      "affiliate_tag": "your-affiliate-tag"
    },
    {
      "name": "flipkart",
      "enabled": true,
      "base_url": "https://www.flipkart.com",
      "api_key": "${FLIPKART_API_KEY}",
      "affiliate_tag": "your-affiliate-tag"
    }
  ]
}
```

### Supported Retailers

#### Amazon

**With API (recommended):**
1. Sign up for [Amazon Product Advertising API](https://affiliate-program.amazon.in/)
2. Get API credentials
3. Configure affiliate tag

**Without API:**
- System generates search URLs
- No pricing information available
- Still functional for basic links

**Configuration:**
```json
{
  "name": "amazon",
  "enabled": true,
  "base_url": "https://www.amazon.in",
  "api_key": "${AMAZON_API_KEY}",
  "affiliate_tag": "your-affiliate-tag"
}
```

#### Flipkart

**With API (recommended):**
1. Sign up for [Flipkart Affiliate Program](https://affiliate.flipkart.com/)
2. Get API credentials
3. Configure affiliate tag

**Without API:**
- System generates search URLs
- No pricing information available
- Still functional for basic links

**Configuration:**
```json
{
  "name": "flipkart",
  "enabled": true,
  "base_url": "https://www.flipkart.com",
  "api_key": "${FLIPKART_API_KEY}",
  "affiliate_tag": "your-affiliate-tag"
}
```

### Link Count Limit

The system returns up to 3 purchase links per product:
- Prioritizes retailers with pricing information
- Includes availability status
- Sorted by reliability and price (when available)

## Performance Settings

### Timeout Configuration

**Individual Timeout (`timeout`):**
- Applied to each API call separately
- Default: 5 seconds
- Recommended: 3-10 seconds

**Overall Timeout (`overall_timeout`):**
- Applied to entire enrichment process
- Default: 10 seconds
- Recommended: 8-15 seconds

**Example:**
```json
{
  "timeout": 5,
  "overall_timeout": 10
}
```

With these settings:
- Each API call has 5 seconds to complete
- Total enrichment must complete within 10 seconds
- If overall timeout is reached, partial results are returned

### Parallel Execution

**Max Parallel (`max_parallel`):**
- Controls concurrent enrichment tasks
- Default: 10
- Recommended: 5-20 depending on server resources

**Example:**
```json
{
  "max_parallel": 10
}
```

With 10 parallel tasks:
- 10 devices can be enriched simultaneously
- Each device's components (image, reviews, links) run in parallel
- Total throughput: ~10 devices per `overall_timeout` period

### Cache Configuration

**Cache TTL (`cache_ttl`):**
- Time before cached data expires
- Default: 86400 seconds (24 hours)
- Recommended: 21600-86400 seconds (6-24 hours)

**Example:**
```json
{
  "cache_ttl": 86400
}
```

**Cache Behavior:**
- Images: Cached for full TTL (rarely change)
- Reviews: Refreshed after 24 hours (requirement)
- Links: Cached for full TTL (pricing may be stale)

## Environment Variables

API keys and secrets are stored in `.env` file (never commit this file!).

### Required Variables

```bash
# Google Custom Search (for images)
GOOGLE_API_KEY=your_google_api_key_here
GOOGLE_SEARCH_ENGINE_ID=your_search_engine_id_here
```

### Optional Variables

```bash
# Bing Image Search (alternative to Google)
BING_API_KEY=your_bing_api_key_here

# Amazon Product Advertising API (for purchase links with pricing)
AMAZON_API_KEY=your_amazon_api_key_here

# Flipkart Affiliate API (for purchase links with pricing)
FLIPKART_API_KEY=your_flipkart_api_key_here
```

### Variable Substitution

In `config/enrichment.json`, reference environment variables using `${VAR_NAME}`:

```json
{
  "api_key": "${GOOGLE_API_KEY}"
}
```

The system automatically:
- Reads from `.env` file
- Substitutes `${VAR_NAME}` with actual values
- Logs warning if variable is missing
- Disables source if API key is required but missing

## Hot-Reload

Configuration changes are applied automatically without restarting the application.

### How It Works

1. System watches `config/enrichment.json` for changes
2. When file is modified, configuration is reloaded
3. Components are reinitialized with new settings
4. Changes take effect within seconds

### What Can Be Changed

**Without Restart:**
- Enable/disable sources
- Change timeout values
- Modify cache TTL
- Add/remove retailers
- Update API endpoints

**Requires Restart:**
- Environment variables (`.env` changes)
- Python code changes

### Example Workflow

1. Edit `config/enrichment.json`:
   ```json
   {
     "image_sources": [
       {
         "name": "google_images",
         "enabled": false  // Disable Google Images
       }
     ]
   }
   ```

2. Save file

3. Check logs:
   ```
   2025-11-28 10:30:00 - enrichment.enrichment_service - INFO - Configuration file modified: config/enrichment.json
   2025-11-28 10:30:00 - enrichment.enrichment_service - INFO - Reloading configuration from config/enrichment.json
   2025-11-28 10:30:00 - enrichment.enrichment_service - INFO - Configuration reloaded successfully: 0 image sources, 2 review sources, 2 retailers
   ```

4. Changes are now active

### Monitoring Reloads

Watch logs for reload events:
```bash
tail -f app.log | grep "Configuration"
```

## Error Handling

The enrichment system is designed to never break the recommendation engine.

### Error Categories

#### 1. Network Errors

**Types:**
- Connection timeout
- DNS resolution failure
- Network unreachable

**Handling:**
- Error is logged with details
- Component returns None
- Other components continue
- Cached data used if available

**Example Log:**
```
2025-11-28 10:30:00 - enrichment.enrichment_service - WARNING - Image fetch timeout for Fitbit Charge 5 after 5.123s
```

#### 2. API Errors

**Types:**
- Rate limit exceeded
- Authentication failure
- Invalid API response
- Quota exceeded

**Handling:**
- Error is logged with error type
- Cached data served if available
- Source may be temporarily disabled
- User sees partial enrichment

**Example Log:**
```
2025-11-28 10:30:00 - enrichment.sources.image_fetcher - ERROR - API rate limit exceeded for google_images
2025-11-28 10:30:01 - enrichment.enrichment_service - INFO - Cache hit for Fitbit Charge 5 (fallback)
```

#### 3. Parsing Errors

**Types:**
- Malformed HTML
- Unexpected JSON structure
- Missing required fields

**Handling:**
- Error is logged with details
- Source is skipped
- Other sources continue
- Partial data returned

**Example Log:**
```
2025-11-28 10:30:00 - enrichment.sources.review_scraper - ERROR - Failed to parse reviews from amazon: KeyError 'rating'
```

#### 4. Configuration Errors

**Types:**
- Missing API key
- Invalid configuration file
- Missing required fields

**Handling:**
- Warning logged at startup
- Affected source disabled
- System continues with available sources
- Admin notified via logs

**Example Log:**
```
2025-11-28 10:30:00 - enrichment.enrichment_config - WARNING - API key not found for google_images, source disabled
```

### Graceful Degradation

The system follows this degradation path:

1. **All sources working**: Full enrichment with images, reviews, and links
2. **Some sources failing**: Partial enrichment with available data
3. **All sources failing**: Base recommendations without enrichment
4. **Cache available**: Serve cached data (may be stale)
5. **Complete failure**: Return recommendations with empty enrichment

**Example Response (Partial Failure):**
```json
{
  "name": "Fitbit Charge 5",
  "enrichment": {
    "image": {
      "url": "https://example.com/image.jpg",
      "alt_text": "Fitbit Charge 5",
      "source": "google_images"
    },
    "reviews": null,
    "purchase_links": [
      {
        "retailer": "amazon",
        "url": "https://amazon.in/...",
        "price": 14999.0,
        "currency": "INR",
        "availability": true
      }
    ],
    "enrichment_status": {
      "image_fetched": true,
      "reviews_fetched": false,
      "links_fetched": true,
      "errors": [
        {
          "component": "review_scraper",
          "error_type": "timeout",
          "message": "Review scraping timed out after 5s",
          "timestamp": 1732780200.0
        }
      ]
    }
  }
}
```

### Error Monitoring

**Log Levels:**
- `DEBUG`: Detailed operation info (cache hits, API calls, timings)
- `INFO`: Normal operations (successful enrichments, cache hits)
- `WARNING`: Recoverable issues (timeouts, missing data, stale cache)
- `ERROR`: Failures requiring attention (API errors, parsing failures)

**Monitoring Recommendations:**
1. Monitor ERROR logs for persistent issues
2. Track WARNING logs for degraded performance
3. Set up alerts for high error rates
4. Review metrics regularly (see [LOGGING_AND_MONITORING.md](LOGGING_AND_MONITORING.md))

## Best Practices

### 1. Start Simple

Begin with minimal configuration:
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

Add more sources as needed.

### 2. Monitor Performance

Track these metrics:
- Cache hit rate (target: >70%)
- Success rate (target: >90%)
- Average enrichment time (target: <5s)
- Error rate by component

Use the metrics API:
```python
service.metrics.log_summary()
```

### 3. Tune Timeouts

Adjust based on your needs:

**Fast responses (lower quality):**
```json
{
  "timeout": 3,
  "overall_timeout": 8
}
```

**Better quality (slower):**
```json
{
  "timeout": 8,
  "overall_timeout": 15
}
```

### 4. Use Multiple Sources

For reliability:
- Configure 2+ image sources
- Configure 2+ review sources
- Configure 2+ retailers

If one fails, others provide backup.

### 5. Respect Rate Limits

**Free tier limits:**
- Google: 100 queries/day
- Bing: 1000 queries/month

**Strategies:**
- Increase cache TTL
- Disable sources during high traffic
- Upgrade to paid tiers

### 6. Secure API Keys

**Do:**
- Store keys in `.env` file
- Add `.env` to `.gitignore`
- Use environment variables in production
- Rotate keys regularly

**Don't:**
- Commit keys to version control
- Share keys in documentation
- Hardcode keys in configuration
- Use production keys in development

### 7. Test Configuration Changes

Before deploying:
1. Test in development environment
2. Verify hot-reload works
3. Check logs for errors
4. Monitor metrics for anomalies
5. Have rollback plan ready

### 8. Handle Failures Gracefully

The system is designed for resilience:
- Never disable all sources
- Always have cache enabled
- Monitor error rates
- Set up alerts for critical failures

### 9. Optimize Cache Usage

**For high traffic:**
```json
{
  "cache_ttl": 86400  // 24 hours
}
```

**For fresh data:**
```json
{
  "cache_ttl": 21600  // 6 hours
}
```

**For development:**
```json
{
  "cache_ttl": 300  // 5 minutes
}
```

### 10. Document Custom Sources

If adding custom sources:
1. Document API requirements
2. Provide setup instructions
3. Include example configuration
4. Note any limitations

## Troubleshooting

### Issue: No images appearing

**Check:**
1. API key configured in `.env`
2. Source enabled in `config/enrichment.json`
3. Logs for error messages
4. API quota not exceeded

**Solution:**
```bash
# Check logs
tail -f app.log | grep image_fetcher

# Verify configuration
cat config/enrichment.json | grep -A 5 image_sources

# Test API key
curl "https://www.googleapis.com/customsearch/v1?key=YOUR_KEY&cx=YOUR_CX&q=test"
```

### Issue: Reviews not loading

**Check:**
1. Review sources enabled
2. Network connectivity
3. Website structure hasn't changed
4. Rate limiting

**Solution:**
```bash
# Check logs
tail -f app.log | grep review_scraper

# Test manually
python -c "from enrichment.sources.review_scraper import ReviewScraper; import asyncio; rs = ReviewScraper([{'name': 'amazon', 'enabled': True, 'base_url': 'https://www.amazon.in', 'max_score': 5.0}], 5); print(asyncio.run(rs.fetch_reviews('Fitbit', 'Charge 5')))"
```

### Issue: Configuration not reloading

**Check:**
1. File watcher running
2. File permissions
3. Syntax errors in JSON

**Solution:**
```bash
# Validate JSON
python -c "import json; print(json.load(open('config/enrichment.json')))"

# Check file watcher
tail -f app.log | grep "Configuration"

# Manual reload (if needed)
# Restart application
```

### Issue: High error rate

**Check:**
1. API quotas
2. Network issues
3. Timeout too low
4. External service outages

**Solution:**
```bash
# Check metrics
python -c "from enrichment.enrichment_service import EnrichmentService; service.metrics.log_summary()"

# Increase timeouts temporarily
# Edit config/enrichment.json:
{
  "timeout": 10,
  "overall_timeout": 20
}
```

## Additional Resources

- [Main README](../README.md)
- [Enrichment Module README](../enrichment/README.md)
- [Logging and Monitoring Guide](LOGGING_AND_MONITORING.md)
- [Hot-Reload Documentation](HOT_RELOAD.md)
