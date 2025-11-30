# Product Enrichment Troubleshooting Guide

## Common Issues and Solutions

### Issue 1: Images Not Showing

**Symptoms:**
- Placeholder images appear instead of actual product images
- All products show the same generic image

**Causes:**
1. Google Custom Search API key not configured
2. API key is still using placeholder value `${GOOGLE_API_KEY}`
3. API quota exceeded (free tier: 100 queries/day)

**Solutions:**

**Option A: Configure Google Custom Search API (Recommended)**
1. Create a Google Cloud project at https://console.cloud.google.com/
2. Enable "Custom Search API"
3. Create an API key
4. Create a search engine at https://programmablesearchengine.google.com/
5. Enable "Image search" in search engine settings
6. Copy `.env.example` to `.env`
7. Add your actual API keys:
   ```
   GOOGLE_API_KEY=your_actual_api_key_here
   GOOGLE_SEARCH_ENGINE_ID=your_actual_search_engine_id_here
   ```
8. Restart the application

**Option B: Use Generic Images (Quick Fix)**
The system now falls back to generic wearable images when API keys are not configured. This provides a better user experience than placeholders.

**Option C: Disable Image Enrichment**
Edit `config/enrichment.json`:
```json
{
  "image_sources": [
    {
      "name": "google_images",
      "enabled": false,
      ...
    }
  ]
}
```

---

### Issue 2: Wrong Product Links/Reviews

**Symptoms:**
- Links lead to different products (e.g., accessories instead of the device)
- Reviews are for wrong products
- Links lead to search results instead of specific products

**Causes:**
1. Web scraping is fragile - Amazon/Flipkart change their HTML structure frequently
2. Search results include accessories (cases, chargers, straps)
3. Product names don't match exactly between your dataset and retailer sites

**Solutions:**

**Immediate Improvements (Already Applied):**
- ✅ Added filtering to skip accessories (cases, chargers, straps)
- ✅ Improved product link extraction with multiple fallback selectors
- ✅ Better title matching to find actual wearable devices

**Option A: Improve Search Queries**
The system builds search queries as `"{brand} {product_name}"`. You can improve matching by:
1. Ensuring product names in your dataset are accurate
2. Using official product names (e.g., "Mi Band 7" instead of "Xiaomi Band 7")
3. Including model numbers when available

**Option B: Use Retailer APIs (Best Solution)**
Instead of web scraping, use official APIs:

1. **Amazon Product Advertising API**
   - More reliable than web scraping
   - Provides accurate product data
   - Requires Amazon Associates account
   - Setup: https://affiliate-program.amazon.in/

2. **Flipkart Affiliate API**
   - Official API for product data
   - Requires Flipkart Affiliate account
   - Setup: https://affiliate.flipkart.com/

**Option C: Manual Product Mapping**
For critical products, create a manual mapping file:
```json
{
  "Xiaomi Mi Band 7": {
    "amazon_url": "https://www.amazon.in/dp/B0XXXXXX",
    "flipkart_url": "https://www.flipkart.com/p/XXXXXX"
  }
}
```

**Option D: Disable Enrichment for Testing**
Edit `config/enrichment.json`:
```json
{
  "review_sources": [
    {
      "name": "amazon",
      "enabled": false
    },
    {
      "name": "flipkart",
      "enabled": false
    }
  ],
  "retailers": [
    {
      "name": "amazon",
      "enabled": false
    },
    {
      "name": "flipkart",
      "enabled": false
    }
  ]
}
```

---

### Issue 3: Slow Enrichment

**Symptoms:**
- Recommendations take 10+ seconds to load
- Timeout errors in logs

**Solutions:**

1. **Enable Caching** (Already Enabled)
   - First request: ~10 seconds
   - Cached requests: <1 second
   - Cache TTL: 24 hours

2. **Reduce Timeout**
   Edit `config/enrichment.json`:
   ```json
   {
     "timeout": 3,
     "overall_timeout": 8
   }
   ```

3. **Disable Slow Sources**
   Disable sources that frequently timeout

---

### Issue 4: Rate Limiting

**Symptoms:**
- "Rate limit exceeded" errors
- Enrichment stops working after many requests

**Solutions:**

1. **Increase Cache TTL**
   Edit `config/enrichment.json`:
   ```json
   {
     "cache_ttl": 604800
   }
   ```
   (7 days instead of 24 hours)

2. **Use API Keys**
   APIs have higher rate limits than web scraping

3. **Implement Request Throttling**
   The system already caches results and serves cached data when rate limited

---

## Testing Enrichment

### Test with Logs
```bash
# Start app with debug logging
python app.py

# Watch logs for enrichment details
# Look for:
# - "Image found from..."
# - "Review fetched from..."
# - "Link generated from..."
```

### Test Individual Components

**Test Image Fetcher:**
```python
import asyncio
from enrichment.enrichment_config import EnrichmentConfig
from enrichment.sources.image_fetcher import ImageFetcher

config = EnrichmentConfig.from_file("config/enrichment.json")
fetcher = ImageFetcher(config.image_sources, timeout=5)

async def test():
    result = await fetcher.fetch_image("Mi Band 7", "Xiaomi")
    print(f"Image URL: {result.url}")
    print(f"Source: {result.source}")

asyncio.run(test())
```

**Test Review Scraper:**
```python
import asyncio
from enrichment.enrichment_config import EnrichmentConfig
from enrichment.sources.review_scraper import ReviewScraper

config = EnrichmentConfig.from_file("config/enrichment.json")
scraper = ReviewScraper(config.review_sources, timeout=5)

async def test():
    result = await scraper.fetch_reviews("Mi Band 7", "Xiaomi")
    print(f"Average Score: {result.average_score}")
    print(f"Total Reviews: {result.total_count}")
    for review in result.reviews:
        print(f"  {review.source}: {review.score}/10 ({review.count} reviews)")

asyncio.run(test())
```

---

## Best Practices

### For Development
1. Start with enrichment disabled
2. Enable one source at a time
3. Test with a small set of products
4. Monitor logs for errors
5. Use cache to avoid repeated API calls

### For Production
1. Use official APIs instead of web scraping
2. Set up proper API keys
3. Monitor rate limits
4. Implement fallback strategies
5. Cache aggressively (7+ days)
6. Set up monitoring/alerts for enrichment failures

---

## Current Status

✅ **Working:**
- Cache system (24-hour TTL)
- Graceful degradation (partial failures don't break recommendations)
- Timeout handling (5s per source, 10s overall)
- Hot-reload configuration
- Parallel enrichment

⚠️ **Needs Configuration:**
- Google Custom Search API (for images)
- Amazon/Flipkart APIs (for reliable links/reviews)

🔧 **Known Limitations:**
- Web scraping is fragile (HTML changes break scrapers)
- Search results may include accessories
- Product name matching is not perfect
- Free API tiers have low quotas

---

## Quick Fixes Summary

**To fix images immediately:**
```bash
# Option 1: Get Google API key (best)
# Follow: https://developers.google.com/custom-search/v1/overview

# Option 2: Accept generic images (already implemented)
# No action needed - system uses fallback images

# Option 3: Disable image enrichment
# Edit config/enrichment.json, set enabled: false
```

**To fix wrong product links:**
```bash
# Option 1: Use official APIs (best)
# Sign up for Amazon Associates + Flipkart Affiliate

# Option 2: Improve product names in dataset
# Ensure names match official product names

# Option 3: Disable link enrichment temporarily
# Edit config/enrichment.json, set enabled: false
```

**To test without enrichment:**
```bash
# Disable all enrichment sources in config/enrichment.json
# System will return base recommendations only
```

---

## Getting Help

If issues persist:
1. Check logs for specific error messages
2. Test individual components (see "Testing Enrichment" above)
3. Verify API keys are configured correctly
4. Check network connectivity to external services
5. Review `docs/API_KEY_SETUP.md` for detailed setup instructions
