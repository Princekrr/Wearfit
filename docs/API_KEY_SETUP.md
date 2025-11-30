# API Key Setup Guide

This guide walks you through setting up API keys for the product enrichment feature.

## Overview

The enrichment system can work without API keys (using web scraping), but API keys provide:
- Better reliability
- Higher rate limits
- Pricing information
- Better image quality

## Quick Start

1. Copy the example environment file:
   ```bash
   cp .env.example .env
   ```

2. Add your API keys to `.env`

3. Restart the application (if running)

That's it! The system will automatically use your API keys.

## Google Custom Search API (Recommended)

Used for fetching product images.

### Why Google?

- High-quality images
- Reliable service
- Free tier: 100 queries/day
- Easy setup

### Setup Steps

#### 1. Create Google Cloud Project

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Click "Select a project" → "New Project"
3. Enter project name (e.g., "SmartFit Enrichment")
4. Click "Create"

#### 2. Enable Custom Search API

1. In Cloud Console, go to "APIs & Services" → "Library"
2. Search for "Custom Search API"
3. Click on it and click "Enable"

#### 3. Create API Key

1. Go to "APIs & Services" → "Credentials"
2. Click "Create Credentials" → "API Key"
3. Copy the API key (starts with `AIza...`)
4. (Optional) Click "Restrict Key" to limit usage:
   - Under "API restrictions", select "Restrict key"
   - Select "Custom Search API"
   - Click "Save"

#### 4. Create Programmable Search Engine

1. Go to [Programmable Search Engine](https://programmablesearchengine.google.com/)
2. Click "Add" or "Get Started"
3. Configure search engine:
   - **Sites to search**: Select "Search the entire web"
   - **Name**: "Product Image Search" (or any name)
   - **Language**: English
4. Click "Create"
5. Click "Customize" on your new search engine
6. Under "Image search", turn it ON
7. Under "Search engine ID", copy the ID (looks like `abc123def456...`)

#### 5. Add to .env File

```bash
GOOGLE_API_KEY=AIzaSyChTLng39WCcUXozZ8orkCHSK0Xvdl4NVI
GOOGLE_SEARCH_ENGINE_ID=abc123def456789
```

#### 6. Enable in Configuration

Edit `config/enrichment.json`:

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
  ]
}
```

### Testing

Test your setup:

```bash
curl "https://www.googleapis.com/customsearch/v1?key=YOUR_API_KEY&cx=YOUR_SEARCH_ENGINE_ID&q=fitbit+charge+5&searchType=image&num=1"
```

You should see JSON response with image results.

### Troubleshooting

**Error: "API key not valid"**
- Check API key is correct in `.env`
- Verify Custom Search API is enabled
- Check API key restrictions

**Error: "Invalid search engine ID"**
- Verify search engine ID is correct
- Check search engine is active
- Ensure image search is enabled

**Error: "Quota exceeded"**
- Free tier: 100 queries/day
- Wait for quota reset (midnight Pacific Time)
- Consider upgrading to paid tier

### Quota Management

**Free Tier:**
- 100 queries/day
- Resets at midnight Pacific Time
- Shared across all API keys in project

**Paid Tier:**
- $5 per 1000 queries
- Up to 10,000 queries/day
- Enable billing in Cloud Console

**Tips to reduce usage:**
- Increase cache TTL
- Disable during development
- Use Bing as backup

## Bing Image Search API (Alternative)

Alternative to Google for image search.

### Why Bing?

- Higher free tier: 1000 queries/month
- Good image quality
- Microsoft Azure integration

### Setup Steps

#### 1. Create Azure Account

1. Go to [Azure Portal](https://portal.azure.com/)
2. Sign in or create account
3. (May require credit card, but free tier available)

#### 2. Create Bing Search Resource

1. Click "Create a resource"
2. Search for "Bing Search v7"
3. Click "Create"
4. Configure:
   - **Subscription**: Your subscription
   - **Resource group**: Create new or use existing
   - **Region**: Choose closest region
   - **Name**: "smartfit-image-search"
   - **Pricing tier**: F1 (Free) or S1 (Paid)
5. Click "Review + create" → "Create"

#### 3. Get API Key

1. Go to your Bing Search resource
2. Click "Keys and Endpoint" in left menu
3. Copy "KEY 1" or "KEY 2"

#### 4. Add to .env File

```bash
BING_API_KEY=your_bing_api_key_here
```

#### 5. Enable in Configuration

Edit `config/enrichment.json`:

```json
{
  "image_sources": [
    {
      "name": "bing_images",
      "enabled": true,
      "api_key": "${BING_API_KEY}",
      "endpoint": "https://api.bing.microsoft.com/v7.0/images/search"
    }
  ]
}
```

### Testing

Test your setup:

```bash
curl -H "Ocp-Apim-Subscription-Key: YOUR_API_KEY" "https://api.bing.microsoft.com/v7.0/images/search?q=fitbit+charge+5&count=1"
```

### Quota Management

**Free Tier (F1):**
- 1000 queries/month
- 3 queries/second

**Paid Tier (S1):**
- $7 per 1000 queries
- Unlimited queries

## Amazon Product Advertising API (Optional)

Used for purchase links with pricing information.

### Why Amazon API?

- Real-time pricing
- Product availability
- Affiliate commissions
- Official API (more reliable)

### Setup Steps

#### 1. Join Amazon Associates

1. Go to [Amazon Associates](https://affiliate-program.amazon.in/)
2. Sign up for affiliate program
3. Complete application (may take 1-3 days)
4. Get approved

#### 2. Sign up for Product Advertising API

1. Go to [Amazon Product Advertising API](https://webservices.amazon.in/paapi5/documentation/)
2. Sign in with Associates account
3. Request API access
4. Wait for approval (usually instant if Associates approved)

#### 3. Get API Credentials

1. Go to Associates dashboard
2. Navigate to "Tools" → "Product Advertising API"
3. Copy:
   - Access Key ID
   - Secret Access Key
   - Associate Tag (from Associates dashboard)

#### 4. Add to .env File

```bash
AMAZON_API_KEY=your_access_key_id_here
AMAZON_SECRET_KEY=your_secret_access_key_here
AMAZON_ASSOCIATE_TAG=your_associate_tag_here
```

#### 5. Enable in Configuration

Edit `config/enrichment.json`:

```json
{
  "retailers": [
    {
      "name": "amazon",
      "enabled": true,
      "base_url": "https://www.amazon.in",
      "api_key": "${AMAZON_API_KEY}",
      "secret_key": "${AMAZON_SECRET_KEY}",
      "affiliate_tag": "${AMAZON_ASSOCIATE_TAG}"
    }
  ]
}
```

### Without API

If you don't have API access:
- System generates search URLs
- No pricing information
- Still functional for basic links

```json
{
  "retailers": [
    {
      "name": "amazon",
      "enabled": true,
      "base_url": "https://www.amazon.in"
    }
  ]
}
```

### Quota Management

**Free Tier:**
- 8640 requests/day
- 1 request/second
- Requires 3 sales per month to maintain access

**Tips:**
- Cache aggressively (24 hour TTL)
- Only fetch for displayed products
- Monitor usage in Associates dashboard

## Flipkart Affiliate API (Optional)

Used for purchase links with pricing information.

### Why Flipkart API?

- Indian market focus
- Competitive pricing
- Affiliate commissions
- Good product coverage

### Setup Steps

#### 1. Join Flipkart Affiliate

1. Go to [Flipkart Affiliate](https://affiliate.flipkart.com/)
2. Sign up for affiliate program
3. Complete application
4. Wait for approval (1-3 days)

#### 2. Get API Access

1. Log in to affiliate dashboard
2. Go to "API" section
3. Request API access
4. Wait for approval

#### 3. Get API Credentials

1. In affiliate dashboard, go to "API Credentials"
2. Copy:
   - Affiliate ID
   - Affiliate Token
   - Tracking ID

#### 4. Add to .env File

```bash
FLIPKART_API_KEY=your_affiliate_token_here
FLIPKART_AFFILIATE_ID=your_affiliate_id_here
FLIPKART_TRACKING_ID=your_tracking_id_here
```

#### 5. Enable in Configuration

Edit `config/enrichment.json`:

```json
{
  "retailers": [
    {
      "name": "flipkart",
      "enabled": true,
      "base_url": "https://www.flipkart.com",
      "api_key": "${FLIPKART_API_KEY}",
      "affiliate_id": "${FLIPKART_AFFILIATE_ID}",
      "tracking_id": "${FLIPKART_TRACKING_ID}"
    }
  ]
}
```

### Without API

If you don't have API access:
- System generates search URLs
- No pricing information
- Still functional for basic links

```json
{
  "retailers": [
    {
      "name": "flipkart",
      "enabled": true,
      "base_url": "https://www.flipkart.com"
    }
  ]
}
```

## Security Best Practices

### 1. Never Commit API Keys

Add `.env` to `.gitignore`:

```bash
echo ".env" >> .gitignore
```

### 2. Use Environment Variables

Always use `${VAR_NAME}` in config files:

```json
{
  "api_key": "${GOOGLE_API_KEY}"  // Good
}
```

Never hardcode:

```json
{
  "api_key": "AIzaSyChTLng39..."  // Bad!
}
```

### 3. Restrict API Keys

In Google Cloud Console:
- Restrict by API (Custom Search only)
- Restrict by IP (if static IP)
- Restrict by referrer (for web apps)

In Azure:
- Use separate keys for dev/prod
- Rotate keys regularly
- Monitor usage

### 4. Rotate Keys Regularly

Change API keys every 3-6 months:
1. Generate new key
2. Update `.env` file
3. Test application
4. Delete old key

### 5. Monitor Usage

Check usage regularly:
- Google: Cloud Console → APIs & Services → Dashboard
- Bing: Azure Portal → Resource → Metrics
- Amazon: Associates Dashboard → Reports
- Flipkart: Affiliate Dashboard → Analytics

Set up alerts for:
- Quota approaching limit
- Unusual usage patterns
- Authentication failures

## Configuration Examples

### Development Setup

Minimal configuration for development:

```bash
# .env
GOOGLE_API_KEY=your_dev_key_here
GOOGLE_SEARCH_ENGINE_ID=your_search_engine_id
```

```json
// config/enrichment.json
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
  "cache_ttl": 300,  // 5 minutes for dev
  "overall_timeout": 10
}
```

### Production Setup

Full configuration with all APIs:

```bash
# .env
GOOGLE_API_KEY=your_prod_key_here
GOOGLE_SEARCH_ENGINE_ID=your_search_engine_id
BING_API_KEY=your_bing_key_here
AMAZON_API_KEY=your_amazon_key_here
AMAZON_SECRET_KEY=your_amazon_secret_here
AMAZON_ASSOCIATE_TAG=your_tag_here
FLIPKART_API_KEY=your_flipkart_key_here
FLIPKART_AFFILIATE_ID=your_affiliate_id_here
```

```json
// config/enrichment.json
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
      "enabled": true,
      "api_key": "${BING_API_KEY}",
      "endpoint": "https://api.bing.microsoft.com/v7.0/images/search"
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
      "base_url": "https://www.amazon.in",
      "api_key": "${AMAZON_API_KEY}",
      "secret_key": "${AMAZON_SECRET_KEY}",
      "affiliate_tag": "${AMAZON_ASSOCIATE_TAG}"
    },
    {
      "name": "flipkart",
      "enabled": true,
      "base_url": "https://www.flipkart.com",
      "api_key": "${FLIPKART_API_KEY}",
      "affiliate_id": "${FLIPKART_AFFILIATE_ID}"
    }
  ],
  "timeout": 5,
  "cache_ttl": 86400,  // 24 hours
  "overall_timeout": 10,
  "max_parallel": 10
}
```

### Budget-Conscious Setup

Free tier only:

```bash
# .env
GOOGLE_API_KEY=your_key_here
GOOGLE_SEARCH_ENGINE_ID=your_search_engine_id
```

```json
// config/enrichment.json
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
  "cache_ttl": 86400,  // Maximize cache usage
  "overall_timeout": 10
}
```

## Troubleshooting

### API Key Not Working

1. Check `.env` file exists and has correct values
2. Verify no extra spaces or quotes around keys
3. Restart application after changing `.env`
4. Check logs for specific error messages

### Quota Exceeded

1. Check usage in provider dashboard
2. Wait for quota reset
3. Increase cache TTL to reduce API calls
4. Consider upgrading to paid tier

### Authentication Errors

1. Verify API key is correct
2. Check API is enabled in provider console
3. Verify API key restrictions (IP, referrer, etc.)
4. Try regenerating API key

### No Results Returned

1. Check API is enabled in config
2. Verify source is enabled (`"enabled": true`)
3. Check logs for errors
4. Test API directly with curl

## Cost Estimation

### Free Tier (Recommended for Start)

- Google: 100 images/day = FREE
- Bing: 1000 images/month = FREE
- Reviews: Web scraping = FREE
- Links: Search URLs = FREE

**Total: $0/month**

### Low Traffic (< 1000 users/month)

- Google: 100 images/day = FREE
- Reviews: Web scraping = FREE
- Links: Search URLs = FREE

**Total: $0/month**

### Medium Traffic (1000-10000 users/month)

- Google: 500 images/day = $75/month
- Bing: 5000 images/month = $35/month
- Amazon API: FREE (with sales requirement)
- Reviews: Web scraping = FREE

**Total: ~$110/month**

### High Traffic (> 10000 users/month)

- Google: 2000 images/day = $300/month
- Bing: 20000 images/month = $140/month
- Amazon API: FREE (with sales requirement)
- Flipkart API: FREE (with sales requirement)
- Reviews: Web scraping = FREE

**Total: ~$440/month**

**Cost reduction strategies:**
- Aggressive caching (24+ hour TTL)
- Lazy loading (only fetch when needed)
- Batch processing
- Use free tiers strategically

## Additional Resources

- [Configuration Guide](ENRICHMENT_CONFIGURATION.md)
- [Error Handling](ERROR_HANDLING.md)
- [Main README](../README.md)
- [Google Custom Search Docs](https://developers.google.com/custom-search/v1/overview)
- [Bing Image Search Docs](https://docs.microsoft.com/en-us/bing/search-apis/bing-image-search/overview)
- [Amazon Product Advertising API](https://webservices.amazon.in/paapi5/documentation/)
