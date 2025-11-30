# Product Enrichment Error Handling Reference

This document describes how the product enrichment system handles errors and failures.

## Design Philosophy

The enrichment system follows these principles:

1. **Never break recommendations**: Enrichment failures never prevent base recommendations
2. **Graceful degradation**: Return partial data when some sources fail
3. **Transparent errors**: Log all errors with context for debugging
4. **Smart fallbacks**: Use cached data when fresh data unavailable
5. **User-friendly**: Hide technical details from end users

## Error Categories

### 1. Network Errors

Network-related failures when communicating with external services.

#### Types

| Error Type | Description | Common Causes |
|------------|-------------|---------------|
| `ConnectionTimeout` | Connection attempt exceeded timeout | Slow network, service down |
| `ReadTimeout` | Data transfer exceeded timeout | Large response, slow service |
| `ConnectionError` | Failed to establish connection | DNS failure, network down |
| `SSLError` | SSL/TLS handshake failed | Certificate issues, MITM |

#### Handling Strategy

```python
try:
    response = await fetch_data(url, timeout=5)
except asyncio.TimeoutError:
    # Log timeout
    logger.warning(f"Request timed out after 5s: {url}")
    # Return None, use cache if available
    return await get_from_cache(cache_key)
except aiohttp.ClientError as e:
    # Log connection error
    logger.error(f"Connection failed: {url} - {e}")
    # Return None, continue with other sources
    return None
```

#### User Impact

- Component shows as unavailable
- Other components continue normally
- Cached data used if available
- Error logged for monitoring

#### Example Response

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

### 2. API Errors

Errors returned by external APIs.

#### Types

| Error Type | Description | Recovery Strategy |
|------------|-------------|-------------------|
| `RateLimitExceeded` | API quota exceeded | Use cache, wait for reset |
| `AuthenticationError` | Invalid API key | Disable source, alert admin |
| `InvalidRequest` | Malformed request | Log details, fix code |
| `ServiceUnavailable` | API temporarily down | Retry with backoff, use cache |
| `QuotaExceeded` | Daily/monthly limit reached | Use cache until reset |

#### Handling Strategy

```python
try:
    response = await api_client.search(query)
    if response.status == 429:  # Rate limit
        logger.warning(f"Rate limit exceeded for {source}")
        # Use cached data
        return await get_from_cache(cache_key)
    elif response.status == 401:  # Auth error
        logger.error(f"Authentication failed for {source}")
        # Disable source
        disable_source(source)
        return None
    elif response.status >= 500:  # Server error
        logger.error(f"Server error from {source}: {response.status}")
        # Try cache, then fail gracefully
        return await get_from_cache(cache_key)
except Exception as e:
    logger.error(f"API error: {e}", exc_info=True)
    return None
```

#### User Impact

- Component may be temporarily unavailable
- Cached data served when possible
- Admin alerted for authentication issues
- Automatic recovery when service restored

#### Rate Limit Handling

**Detection:**
- HTTP 429 status code
- "Rate limit exceeded" in response
- X-RateLimit headers

**Response:**
1. Log rate limit event
2. Serve cached data if available
3. Mark cache with rate limit timestamp
4. Resume after cooldown period

**Example:**
```python
if response.status == 429:
    retry_after = response.headers.get('Retry-After', 3600)
    logger.warning(f"Rate limited, retry after {retry_after}s")
    
    # Serve cache
    cached = await cache.get(key)
    if cached:
        logger.info("Serving cached data due to rate limit")
        return cached
    
    # No cache available
    return None
```

### 3. Parsing Errors

Errors when processing responses from external sources.

#### Types

| Error Type | Description | Common Causes |
|------------|-------------|---------------|
| `JSONDecodeError` | Invalid JSON response | API change, truncated response |
| `KeyError` | Missing expected field | API schema change |
| `ValueError` | Invalid data format | Unexpected data type |
| `HTMLParseError` | Failed to parse HTML | Website structure change |

#### Handling Strategy

```python
try:
    data = response.json()
    score = float(data['rating'])
    count = int(data['review_count'])
    return ReviewData(score=score, count=count)
except json.JSONDecodeError:
    logger.error(f"Invalid JSON from {source}: {response.text[:100]}")
    return None
except KeyError as e:
    logger.error(f"Missing field in response: {e}")
    logger.debug(f"Response structure: {data.keys()}")
    return None
except ValueError as e:
    logger.error(f"Invalid data format: {e}")
    return None
```

#### User Impact

- Source skipped for this request
- Other sources continue normally
- Admin alerted to investigate
- May indicate API changes

#### Recovery

1. **Immediate**: Skip source, continue with others
2. **Short-term**: Serve cached data
3. **Long-term**: Update parsing logic for API changes

### 4. Configuration Errors

Errors in configuration files or environment setup.

#### Types

| Error Type | Description | Resolution |
|------------|-------------|------------|
| `MissingAPIKey` | Required API key not found | Add to .env file |
| `InvalidConfig` | Malformed JSON | Fix syntax errors |
| `InvalidValue` | Config value out of range | Correct value |
| `MissingSource` | Referenced source not defined | Add source definition |

#### Handling Strategy

```python
def load_config(path: str) -> EnrichmentConfig:
    try:
        with open(path) as f:
            data = json.load(f)
    except FileNotFoundError:
        logger.error(f"Config file not found: {path}")
        # Use default configuration
        return EnrichmentConfig.default()
    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON in config: {e}")
        raise ValueError(f"Configuration file is invalid: {e}")
    
    # Validate configuration
    try:
        config = EnrichmentConfig.from_dict(data)
        config.validate()
        return config
    except ValueError as e:
        logger.error(f"Invalid configuration: {e}")
        raise
```

#### User Impact

- Service may not start
- Sources may be disabled
- Admin must fix configuration
- Clear error messages provided

#### Validation

Configuration is validated at startup:

```python
def validate(self):
    """Validate configuration values."""
    if self.timeout < 1 or self.timeout > 30:
        raise ValueError(f"timeout must be 1-30, got {self.timeout}")
    
    if self.overall_timeout < self.timeout:
        raise ValueError(
            f"overall_timeout ({self.overall_timeout}) must be >= "
            f"timeout ({self.timeout})"
        )
    
    if self.cache_ttl < 300:
        raise ValueError(f"cache_ttl must be >= 300, got {self.cache_ttl}")
    
    # Validate API keys
    for source in self.image_sources:
        if source.enabled and not source.api_key:
            logger.warning(f"API key missing for {source.name}, disabling")
            source.enabled = False
```

## Error Response Structure

All errors are tracked in the `enrichment_status` field:

```json
{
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
      },
      {
        "component": "review_scraper",
        "error_type": "KeyError",
        "message": "Missing 'rating' field in response",
        "timestamp": 1732780201.0
      }
    ]
  }
}
```

### Error Object Fields

| Field | Type | Description |
|-------|------|-------------|
| `component` | string | Component that failed (image_fetcher, review_scraper, link_generator) |
| `error_type` | string | Type of error (timeout, KeyError, etc.) |
| `message` | string | Human-readable error description |
| `timestamp` | float | Unix timestamp when error occurred |

## Graceful Degradation Levels

The system degrades gracefully through these levels:

### Level 1: Full Enrichment (Best)

All components successful:
```json
{
  "image": {...},
  "reviews": {...},
  "purchase_links": [...],
  "enrichment_status": {
    "image_fetched": true,
    "reviews_fetched": true,
    "links_fetched": true,
    "errors": []
  }
}
```

### Level 2: Partial Enrichment (Good)

Some components successful:
```json
{
  "image": {...},
  "reviews": null,
  "purchase_links": [...],
  "enrichment_status": {
    "image_fetched": true,
    "reviews_fetched": false,
    "links_fetched": true,
    "errors": [...]
  }
}
```

### Level 3: Minimal Enrichment (Acceptable)

One component successful:
```json
{
  "image": null,
  "reviews": null,
  "purchase_links": [...],
  "enrichment_status": {
    "image_fetched": false,
    "reviews_fetched": false,
    "links_fetched": true,
    "errors": [...]
  }
}
```

### Level 4: No Enrichment (Fallback)

All components failed:
```json
{
  "image": null,
  "reviews": null,
  "purchase_links": null,
  "enrichment_status": {
    "image_fetched": false,
    "reviews_fetched": false,
    "links_fetched": false,
    "errors": [...]
  }
}
```

Base recommendation still returned to user.

## Timeout Handling

### Component-Level Timeouts

Each component has individual timeout:

```python
async def fetch_image(self, product_name: str, brand: str) -> Optional[ImageResult]:
    try:
        async with asyncio.timeout(self.timeout):
            return await self._fetch_image_internal(product_name, brand)
    except asyncio.TimeoutError:
        logger.warning(f"Image fetch timed out after {self.timeout}s")
        return None
```

**Default:** 5 seconds per component

### Overall Timeout

Total enrichment has overall timeout:

```python
async def enrich_recommendations(self, recommendations: List[Dict]) -> List[Dict]:
    try:
        async with asyncio.timeout(self.config.overall_timeout):
            return await self._enrich_all(recommendations)
    except asyncio.TimeoutError:
        logger.warning(f"Overall timeout reached ({self.config.overall_timeout}s)")
        # Return whatever we have so far
        return partial_results
```

**Default:** 10 seconds total

### Timeout Configuration

Adjust in `config/enrichment.json`:

```json
{
  "timeout": 5,           // Per-component timeout
  "overall_timeout": 10   // Total enrichment timeout
}
```

**Recommendations:**
- Fast responses: `timeout=3, overall_timeout=8`
- Balanced: `timeout=5, overall_timeout=10` (default)
- Quality: `timeout=8, overall_timeout=15`

## Cache Fallback Strategy

When fresh data unavailable, use cache:

### Cache Priority

1. **Fresh cache** (< 24 hours): Serve immediately
2. **Stale cache** (> 24 hours): Refresh in background, serve stale
3. **No cache**: Return None, log miss

### Implementation

```python
async def enrich_single_device(self, device: Dict) -> Dict:
    cache_key = self.cache.generate_key(product_name, brand, "full")
    
    # Check cache
    cached = await self.cache.get(cache_key)
    if cached:
        timestamp = self.cache.get_cache_timestamp(cache_key)
        if not self._is_stale(timestamp):
            logger.info("Serving fresh cache")
            return cached
        else:
            logger.info("Cache stale, refreshing")
    
    # Fetch fresh data
    try:
        fresh_data = await self._fetch_enrichment(device)
        await self.cache.set(cache_key, fresh_data)
        return fresh_data
    except Exception as e:
        logger.error(f"Enrichment failed: {e}")
        # Fall back to stale cache if available
        if cached:
            logger.warning("Using stale cache due to error")
            return cached
        # No cache available
        return self._create_empty_enrichment(str(e))
```

### Cache Freshness Rules

| Data Type | TTL | Refresh Policy |
|-----------|-----|----------------|
| Images | 7 days | Rarely change |
| Reviews | 24 hours | Daily refresh (requirement) |
| Links | 24 hours | Pricing may change |

## Logging Strategy

### Log Levels

#### DEBUG
Detailed diagnostics for development:
```python
logger.debug(f"Cache key generated: {cache_key}")
logger.debug(f"API request: {url} with params {params}")
logger.debug(f"Response received: {len(response)} bytes")
```

#### INFO
Normal operations:
```python
logger.info(f"Enrichment successful for {product_name}")
logger.info(f"Cache hit for {product_name}")
logger.info(f"Configuration reloaded successfully")
```

#### WARNING
Recoverable issues:
```python
logger.warning(f"Image fetch timeout for {product_name}")
logger.warning(f"Rate limit exceeded, using cache")
logger.warning(f"Stale cache served due to API error")
```

#### ERROR
Failures requiring attention:
```python
logger.error(f"Failed to parse response: {e}", exc_info=True)
logger.error(f"Authentication failed for {source}")
logger.error(f"Configuration invalid: {e}")
```

### Structured Logging

Include context in log messages:

```python
logger.info(
    f"Enrichment completed: {product_name} "
    f"(image: {image_ok}, reviews: {reviews_ok}, links: {links_ok}) "
    f"in {elapsed:.3f}s"
)
```

### Error Context

Log full context for errors:

```python
try:
    result = await fetch_data()
except Exception as e:
    logger.error(
        f"Failed to fetch data for {product_name} from {source}",
        exc_info=True,
        extra={
            'product': product_name,
            'brand': brand,
            'source': source,
            'url': url,
            'timeout': timeout
        }
    )
```

## Monitoring and Alerts

### Key Metrics

Track these metrics for health monitoring:

| Metric | Target | Alert Threshold |
|--------|--------|-----------------|
| Success Rate | >90% | <80% |
| Cache Hit Rate | >70% | <50% |
| Average Response Time | <5s | >8s |
| Error Rate | <10% | >20% |
| Timeout Rate | <5% | >15% |

### Metric Collection

```python
# In EnrichmentService
self.metrics.record_enrichment_success()
self.metrics.record_enrichment_failure()
self.metrics.record_cache_hit()
self.metrics.record_component_timing('image_fetcher', elapsed)
```

### Viewing Metrics

```python
# Get summary
service.metrics.log_summary()

# Get specific metrics
cache_hit_rate = service.metrics.get_cache_hit_rate()
success_rate = service.metrics.get_success_rate()
avg_time = service.metrics.get_average_timing('image_fetcher')
```

### Alert Conditions

Set up alerts for:

1. **High error rate** (>20% for 5 minutes)
2. **Low cache hit rate** (<50% for 10 minutes)
3. **Slow responses** (>8s average for 5 minutes)
4. **Authentication failures** (any occurrence)
5. **Configuration errors** (any occurrence)

## Best Practices

### 1. Always Log Errors

```python
# Good
try:
    result = await fetch_data()
except Exception as e:
    logger.error(f"Fetch failed: {e}", exc_info=True)
    return None

# Bad
try:
    result = await fetch_data()
except:
    return None  # Silent failure
```

### 2. Provide Context

```python
# Good
logger.error(
    f"Failed to fetch reviews for {brand} {product_name} "
    f"from {source}: {e}"
)

# Bad
logger.error(f"Error: {e}")
```

### 3. Use Appropriate Log Levels

```python
# Timeout is expected, use WARNING
logger.warning(f"Request timed out after {timeout}s")

# Unexpected error, use ERROR
logger.error(f"Unexpected error: {e}", exc_info=True)
```

### 4. Handle Specific Exceptions

```python
# Good
try:
    data = response.json()
except json.JSONDecodeError:
    logger.error("Invalid JSON response")
except KeyError as e:
    logger.error(f"Missing field: {e}")

# Bad
try:
    data = response.json()
except Exception as e:
    logger.error(f"Error: {e}")
```

### 5. Return Partial Results

```python
# Good
if image_failed:
    logger.warning("Image fetch failed, continuing with reviews")
    return {
        'image': None,
        'reviews': reviews,
        'links': links
    }

# Bad
if image_failed:
    raise Exception("Image fetch failed")  # Breaks everything
```

### 6. Use Cache Aggressively

```python
# Good
try:
    fresh_data = await fetch_fresh()
except Exception:
    cached = await get_cache()
    if cached:
        return cached
    return None

# Bad
try:
    fresh_data = await fetch_fresh()
except Exception:
    return None  # Ignores cache
```

### 7. Validate Configuration Early

```python
# Good
def __init__(self, config: EnrichmentConfig):
    config.validate()  # Fail fast
    self.config = config

# Bad
def __init__(self, config: EnrichmentConfig):
    self.config = config  # Fail later during operation
```

### 8. Test Error Paths

```python
# Test timeout handling
async def test_timeout():
    service = EnrichmentService(config, cache)
    with mock.patch('aiohttp.ClientSession.get', side_effect=asyncio.TimeoutError):
        result = await service.enrich_single_device(device)
        assert result['enrichment']['image'] is None
        assert len(result['enrichment']['enrichment_status']['errors']) > 0
```

## Troubleshooting Guide

### Problem: High error rate

**Symptoms:**
- Many errors in logs
- Low success rate
- Users seeing empty enrichment

**Diagnosis:**
```bash
# Check error rate
tail -f app.log | grep ERROR | wc -l

# Check specific errors
tail -f app.log | grep ERROR | grep image_fetcher
```

**Solutions:**
1. Check API quotas
2. Verify network connectivity
3. Increase timeouts
4. Check external service status

### Problem: Slow responses

**Symptoms:**
- High average response time
- Timeout errors
- Users experiencing delays

**Diagnosis:**
```bash
# Check timing logs
tail -f app.log | grep "completed in"

# Check timeout rate
tail -f app.log | grep "timed out" | wc -l
```

**Solutions:**
1. Increase timeouts
2. Reduce parallel tasks
3. Enable more caching
4. Optimize API calls

### Problem: Cache not working

**Symptoms:**
- Low cache hit rate
- Repeated API calls
- High API usage

**Diagnosis:**
```bash
# Check cache metrics
tail -f app.log | grep "Cache hit"
tail -f app.log | grep "Cache miss"
```

**Solutions:**
1. Verify cache directory writable
2. Check cache TTL settings
3. Ensure cache keys consistent
4. Monitor cache size

## Additional Resources

- [Configuration Guide](ENRICHMENT_CONFIGURATION.md)
- [Logging and Monitoring](LOGGING_AND_MONITORING.md)
- [Main README](../README.md)
