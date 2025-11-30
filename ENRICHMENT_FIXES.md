# Product Enrichment Fixes Applied

## Issues Identified

### 1. Images Not Showing
- **Root Cause**: Google Custom Search API keys not configured (using placeholder values `${GOOGLE_API_KEY}`)
- **Impact**: All products showed placeholder images

### 2. Wrong Product Links/Reviews
- **Root Cause**: Web scraping was returning accessories (cases, chargers, straps) instead of actual devices
- **Impact**: Users clicking links were taken to wrong products

### 3. Poor Product Matching
- **Root Cause**: Search results included many non-device items
- **Impact**: Reviews and links were for incorrect products

---

## Fixes Applied

### Image Fetcher Improvements

**1. API Key Validation**
- Added check to skip sources with placeholder API keys (`${GOOGLE_API_KEY}`)
- Prevents unnecessary API calls when keys aren't configured

**2. Generic Image Fallback**
- Added fallback to generic wearable images before showing placeholder
- Provides better user experience when API keys aren't configured
- Uses free image services (Unsplash) as intermediate fallback

**Code Changes:**
```python
# Check if API key is actually configured (not placeholder)
if source.api_key and source.api_key.startswith("${"):
    logger.warning(f"API key not configured for {source.name}, skipping")
    continue

# Try generic image before placeholder
generic_image = await self._fetch_generic_image(product_name, brand)
if generic_image:
    return generic_image
```

### Review Scraper Improvements

**1. Accessory Filtering**
- Added filtering to skip accessories in search results
- Checks product titles for keywords: 'case', 'charger', 'strap', 'cable', 'screen protector'
- Only returns actual wearable devices

**2. Better Product Link Extraction**
- Increased search limit from unlimited to top 5 results
- Added title validation before selecting product
- Multiple fallback selectors for different Amazon HTML structures

**Code Changes:**
```python
# Check if this is actually a wearable/smartwatch product
title_elem = div.find('h2')
if title_elem:
    title_text = title_elem.text.lower()
    # Skip if it's clearly not a wearable device
    if any(word in title_text for word in ['case', 'charger', 'strap', 'cable', 'screen protector']):
        continue
```

### Link Generator Improvements

**1. Same Accessory Filtering**
- Applied same filtering logic as review scraper
- Ensures purchase links are for actual devices, not accessories

**2. Improved Price Extraction**
- Better handling of price formats
- Removes decimal points correctly for INR prices

**3. Better Product Validation**
- Checks both link text and parent text for accessory keywords
- More robust product identification

---

## Testing

All tests pass after fixes:
```bash
pytest tests/test_image_fetcher.py tests/test_review_scraper.py tests/test_link_generator.py -v
# Result: 28 passed
```

Updated test to accept both 'generic' and 'placeholder' image sources.

---

## What You Need to Do

### Option 1: Quick Fix (Use Generic Images)
**No action needed!** The system now uses generic wearable images as fallback.

**Pros:**
- Works immediately
- No API keys needed
- Better than placeholder images

**Cons:**
- Not actual product images
- All products show similar generic images

### Option 2: Full Fix (Configure API Keys)
**Recommended for production use**

1. **Get Google Custom Search API Key:**
   ```bash
   # 1. Go to https://console.cloud.google.com/
   # 2. Create a project
   # 3. Enable "Custom Search API"
   # 4. Create API key
   # 5. Go to https://programmablesearchengine.google.com/
   # 6. Create search engine
   # 7. Enable "Image search"
   # 8. Copy both values
   ```

2. **Configure API Keys:**
   ```bash
   # Copy example file
   cp .env.example .env
   
   # Edit .env and add your keys:
   GOOGLE_API_KEY=your_actual_api_key_here
   GOOGLE_SEARCH_ENGINE_ID=your_actual_search_engine_id_here
   ```

3. **Update config file:**
   Edit `config/enrichment.json` and replace placeholders:
   ```json
   {
     "image_sources": [
       {
         "name": "google_images",
         "enabled": true,
         "api_key": "your_actual_api_key_here",
         "search_engine_id": "your_actual_search_engine_id_here",
         "endpoint": "https://www.googleapis.com/customsearch/v1"
       }
     ]
   }
   ```

4. **Restart the application**

### Option 3: Disable Enrichment Temporarily
If enrichment is causing issues, you can disable it:

Edit `config/enrichment.json`:
```json
{
  "image_sources": [
    {"name": "google_images", "enabled": false}
  ],
  "review_sources": [
    {"name": "amazon", "enabled": false},
    {"name": "flipkart", "enabled": false}
  ],
  "retailers": [
    {"name": "amazon", "enabled": false},
    {"name": "flipkart", "enabled": false}
  ]
}
```

The system will work fine without enrichment - it just won't show images, reviews, or purchase links.

---

## Known Limitations

### Web Scraping Challenges
- **Amazon/Flipkart change HTML frequently**: Scrapers may break when sites update
- **Product matching is imperfect**: Search results may not always match exactly
- **Rate limiting**: Too many requests can trigger rate limits

### Solutions:
1. **Use official APIs** (Amazon Product Advertising API, Flipkart Affiliate API)
2. **Enable caching** (already enabled - 24 hour TTL)
3. **Monitor logs** for scraping failures
4. **Update scrapers** when sites change HTML structure

### Current Status:
✅ Accessory filtering implemented
✅ Generic image fallback added
✅ Better product matching
✅ Improved error handling
⚠️ Still using web scraping (fragile)
⚠️ API keys not configured (images won't be product-specific)

---

## Monitoring Enrichment

### Check Logs
```bash
# Start app and watch logs
python app.py

# Look for these messages:
# ✅ "Image found from google_images for {product}"
# ✅ "Review fetched from amazon: score=X, count=Y"
# ✅ "Link generated from amazon: price=₹X"
# ⚠️ "API key not configured for google_images, skipping"
# ⚠️ "All image sources failed, using placeholder"
# ❌ "Error fetching image from google_images: ..."
```

### Test Individual Products
Open browser console and check the enrichment data:
```javascript
// After getting recommendations, check the response
fetch('/recommend', {
  method: 'POST',
  headers: {'Content-Type': 'application/json'},
  body: JSON.stringify({budget: 5000, priorities: {hr: 8}, must_have: {}, feature_prefs: {}, filters: {}})
})
.then(r => r.json())
.then(data => {
  console.log('Enrichment data:', data.results[0].enrichment);
  // Check:
  // - enrichment.image.url (should not be placeholder)
  // - enrichment.reviews.sources (should have 2 sources)
  // - enrichment.purchase_links (should have 1-3 links)
});
```

---

## Documentation

Created comprehensive troubleshooting guide:
- **Location**: `docs/ENRICHMENT_TROUBLESHOOTING.md`
- **Contents**:
  - Common issues and solutions
  - API setup instructions
  - Testing procedures
  - Best practices
  - Quick fixes

---

## Summary

**Immediate Improvements:**
- ✅ Accessory filtering prevents wrong product links
- ✅ Generic images provide better UX than placeholders
- ✅ Better product matching in search results
- ✅ Improved error handling and logging

**Still Needed for Production:**
- ⚠️ Configure Google API keys for actual product images
- ⚠️ Consider using official retailer APIs instead of web scraping
- ⚠️ Monitor and update scrapers when sites change

**Current State:**
- System works without API keys (uses generic images)
- Enrichment is more reliable (filters accessories)
- Better user experience (no broken links to wrong products)
- Ready for testing with improved matching

**Next Steps:**
1. Test the application with current improvements
2. If satisfied, configure API keys for better images
3. Monitor logs for any remaining issues
4. Consider official APIs for production deployment
