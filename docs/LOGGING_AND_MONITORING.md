# Logging and Monitoring

This document describes the logging and monitoring capabilities of the SmartFit product enrichment system.

## Overview

The enrichment system includes comprehensive structured logging and metrics tracking to help monitor performance, debug issues, and understand system behavior.

## Logging Levels

The system uses Python's standard logging module with the following levels:

- **DEBUG**: Detailed information for diagnosing problems (cache operations, component timings, API calls)
- **INFO**: General informational messages (successful operations, cache hits/misses, component initialization)
- **WARNING**: Warning messages for recoverable issues (timeouts, missing data, stale cache)
- **ERROR**: Error messages for failures (API errors, parsing failures, component failures)

## Configuration

### Basic Configuration

```python
import logging

# Configure logging level
logging.basicConfig(
    level=logging.INFO,  # Change to DEBUG for more detailed logs
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
```

### Component-Specific Logging

Each component has its own logger:

```python
# Enrichment Service
logger = logging.getLogger('enrichment.enrichment_service')

# Cache Adapter
logger = logging.getLogger('enrichment.cache.cache_adapter')

# Image Fetcher
logger = logging.getLogger('enrichment.sources.image_fetcher')

# Review Scraper
logger = logging.getLogger('enrichment.sources.review_scraper')

# Link Generator
logger = logging.getLogger('enrichment.sources.link_generator')
```

## Metrics Tracking

### EnrichmentMetrics Class

The `EnrichmentMetrics` class tracks key performance indicators:

```python
class EnrichmentMetrics:
    # Cache metrics
    cache_hits: int
    cache_misses: int
    
    # Enrichment metrics
    total_enrichments: int
    successful_enrichments: int
    failed_enrichments: int
    
    # Timing metrics
    component_timings: Dict[str, List[float]]
    total_timing: List[float]
```

### Available Metrics

#### Cache Metrics

- **Cache Hits**: Number of times data was served from cache
- **Cache Misses**: Number of times data had to be fetched from external sources
- **Cache Hit Rate**: Percentage of requests served from cache

```python
# Access metrics
hit_rate = service.metrics.get_cache_hit_rate()
print(f"Cache hit rate: {hit_rate:.1f}%")
```

#### Enrichment Metrics

- **Total Enrichments**: Total number of enrichment operations
- **Successful Enrichments**: Number of enrichments with at least one component success
- **Failed Enrichments**: Number of enrichments where all components failed
- **Success Rate**: Percentage of successful enrichments

```python
# Access metrics
success_rate = service.metrics.get_success_rate()
print(f"Success rate: {success_rate:.1f}%")
```

#### Timing Metrics

- **Component Timings**: Individual timing for each component (image_fetcher, review_scraper, link_generator)
- **Total Timing**: End-to-end enrichment timing

```python
# Get average timing for a component
avg_image_time = service.metrics.get_average_timing('image_fetcher')
print(f"Average image fetch time: {avg_image_time:.3f}s")

# Get overall average timing
avg_total_time = service.metrics.get_average_timing()
print(f"Average total enrichment time: {avg_total_time:.3f}s")
```

### Metrics Summary

The system automatically logs a metrics summary periodically (every 10 enrichments):

```python
# Manually trigger metrics summary
service.metrics.log_summary()
```

Example output:
```
=== Enrichment Metrics Summary ===
Total enrichments: 25
Successful: 23
Failed: 2
Success rate: 92.0%
Cache hits: 15
Cache misses: 10
Cache hit rate: 60.0%
Average image_fetcher time: 0.234s
Average review_scraper time: 1.456s
Average link_generator time: 0.892s
Average total enrichment time: 2.145s
===================================
```

## Log Messages

### Enrichment Service

#### INFO Level
```
EnrichmentService initialized with 2 image sources, 2 review sources, 2 retailers
Starting batch enrichment for 5 recommendations
Enriching device: Apple Watch Series 8
Cache hit for Apple Watch Series 8
Enrichment successful for Apple Watch Series 8 in 0.234s (image: True, reviews: True, links: True)
Batch enrichment completed: 5 devices in 1.234s (success: 5, failures: 0)
```

#### WARNING Level
```
Image fetch timeout for Fitbit Charge 5 after 5.001s
No reviews found for Mi Band 7 after 2.345s
Enrichment failed for Unknown Device - all components failed
```

#### ERROR Level
```
Image fetch error for Apple Watch: Connection refused
Review fetch error for Fitbit: Invalid response format
```

### Cache Adapter

#### DEBUG Level
```
Cache miss: key=a1b2c3d4e5f6g7h8... (file not found)
Cache hit: key=a1b2c3d4e5f6g7h8...
Cache write: key=a1b2c3d4e5f6g7h8... (ttl=86400s)
Cache expired: key=a1b2c3d4e5f6g7h8... (removed)
```

#### INFO Level
```
CacheAdapter initialized with backend=file, ttl=86400s, dir=.cache
Cache cleared: 42 files removed
```

#### WARNING Level
```
Cache read error for key=a1b2c3d4e5f6g7h8...: Invalid JSON
```

### Component Loggers

#### Image Fetcher
```
ImageFetcher initialized with 2 sources, timeout=5s
Fetching image for query: Apple Watch Series 8
Trying image source: google_images
Image found from google_images for Watch Series 8
All image sources failed for Unknown Device, using placeholder
```

#### Review Scraper
```
ReviewScraper initialized with 2 sources, timeout=5s
Fetching reviews for query: Fitbit Charge 5
Review fetched from amazon: score=8.5, count=1234
Reviews aggregated: 2 sources, avg=8.3, total=2456
No reviews found for Unknown Device
```

#### Link Generator
```
LinkGenerator initialized with 2 retailers, timeout=5s
Generating purchase links for query: Mi Band 7
Link generated from amazon: price=₹2799.00, available=True
Generated 2 purchase links for Mi Band 7
```

## Cache Statistics

Get detailed cache statistics:

```python
cache_stats = cache.get_cache_stats()
print(f"Total entries: {cache_stats['total_entries']}")
print(f"Valid entries: {cache_stats['valid_entries']}")
print(f"Expired entries: {cache_stats['expired_entries']}")
print(f"Total size: {cache_stats['total_size_bytes']} bytes")
```

## Demo Script

Run the demo script to see logging and monitoring in action:

```bash
python demo_logging.py
```

This will:
1. Initialize the enrichment system
2. Enrich sample devices
3. Display enrichment status
4. Show metrics summary
5. Demonstrate cache hits
6. Display final metrics

## Best Practices

### 1. Set Appropriate Log Levels

- **Production**: Use `INFO` level to reduce log volume
- **Development**: Use `DEBUG` level for detailed diagnostics
- **Troubleshooting**: Temporarily increase to `DEBUG` for specific components

### 2. Monitor Key Metrics

- **Cache Hit Rate**: Should be > 50% for good performance
- **Success Rate**: Should be > 80% for reliable enrichment
- **Component Timings**: Identify slow components for optimization

### 3. Log Rotation

For production deployments, configure log rotation:

```python
from logging.handlers import RotatingFileHandler

handler = RotatingFileHandler(
    'enrichment.log',
    maxBytes=10*1024*1024,  # 10MB
    backupCount=5
)
handler.setFormatter(logging.Formatter(
    '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
))
logging.getLogger().addHandler(handler)
```

### 4. Structured Logging

For production systems, consider using structured logging (JSON format):

```python
import json
import logging

class JSONFormatter(logging.Formatter):
    def format(self, record):
        log_data = {
            'timestamp': self.formatTime(record),
            'level': record.levelname,
            'logger': record.name,
            'message': record.getMessage(),
        }
        if record.exc_info:
            log_data['exception'] = self.formatException(record.exc_info)
        return json.dumps(log_data)

handler = logging.StreamHandler()
handler.setFormatter(JSONFormatter())
logging.getLogger().addHandler(handler)
```

## Troubleshooting

### High Cache Miss Rate

If cache hit rate is low:
1. Check cache TTL settings
2. Verify cache directory is writable
3. Check for cache clearing operations

### Slow Component Performance

If component timings are high:
1. Check network connectivity
2. Verify API rate limits
3. Consider increasing timeout values
4. Review external service status

### High Failure Rate

If enrichment success rate is low:
1. Check error logs for specific failures
2. Verify API keys and credentials
3. Check external service availability
4. Review timeout settings

## Integration with Monitoring Tools

### Prometheus Integration

Export metrics to Prometheus:

```python
from prometheus_client import Counter, Histogram, Gauge

# Define metrics
cache_hits = Counter('enrichment_cache_hits_total', 'Total cache hits')
cache_misses = Counter('enrichment_cache_misses_total', 'Total cache misses')
enrichment_duration = Histogram('enrichment_duration_seconds', 'Enrichment duration')

# Update metrics
cache_hits.inc()
enrichment_duration.observe(elapsed_time)
```

### Application Performance Monitoring (APM)

Integrate with APM tools like New Relic, DataDog, or Elastic APM for advanced monitoring and alerting.

## Summary

The enrichment system provides comprehensive logging and monitoring capabilities to help you:

- **Debug issues** with detailed log messages
- **Monitor performance** with timing metrics
- **Track cache efficiency** with hit/miss rates
- **Measure reliability** with success rates
- **Optimize components** with component-specific metrics

Use these tools to ensure your enrichment system runs smoothly and efficiently in production.
