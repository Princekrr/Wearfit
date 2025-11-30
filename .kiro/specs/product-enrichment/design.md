# Design Document: Product Enrichment

## Overview

The Product Enrichment feature extends the existing SmartFit recommendation system by integrating real-time product data from external sources. The system will fetch product images, aggregate reviews from multiple websites, and provide purchase links to retailers. The design emphasizes resilience, performance, and graceful degradation when external services are unavailable.

The enrichment process will be asynchronous and non-blocking, ensuring that the core recommendation functionality remains fast and reliable even when external APIs are slow or unavailable.

## Architecture

### High-Level Architecture

```
┌─────────────────┐
│   Flask App     │
│   (app.py)      │
└────────┬────────┘
         │
         ├──────────────────────────────────┐
         │                                  │
         v                                  v
┌─────────────────┐              ┌──────────────────────┐
│  Recommender    │              │ Enrichment Service   │
│  (existing)     │              │  (new)               │
└─────────────────┘              └──────────┬───────────┘
                                            │
                     ┌──────────────────────┼──────────────────────┐
                     │                      │                      │
                     v                      v                      v
            ┌─────────────────┐   ┌─────────────────┐   ┌─────────────────┐
            │ Image Fetcher   │   │ Review Scraper  │   │ Link Generator  │
            └─────────────────┘   └─────────────────┘   └─────────────────┘
                     │                      │                      │
                     v                      v                      v
            ┌─────────────────┐   ┌─────────────────┐   ┌─────────────────┐
            │  Image APIs     │   │  Review Sites   │   │  Retailer APIs  │
            │  (Google, Bing) │   │  (Amazon, etc)  │   │  (Amazon, etc)  │
            └─────────────────┘   └─────────────────┘   └─────────────────┘
                     │                      │                      │
                     └──────────────────────┴──────────────────────┘
                                            │
                                            v
                                   ┌─────────────────┐
                                   │  Cache Layer    │
                                   │  (Redis/File)   │
                                   └─────────────────┘
```

### Component Interaction Flow

1. User submits preferences → Flask app → Recommender generates base recommendations
2. Flask app passes recommendations → Enrichment Service
3. Enrichment Service spawns parallel tasks for each device:
   - Image Fetcher queries image search APIs
   - Review Scraper aggregates reviews from configured sources
   - Link Generator searches retailer APIs/sites
4. Results are cached and merged with base recommendations
5. Enriched data returned to frontend

## Components and Interfaces

### 1. Enrichment Service (`enrichment_service.py`)

**Purpose**: Orchestrates the enrichment process for recommended devices.

**Key Methods**:
```python
class EnrichmentService:
    def __init__(self, config: EnrichmentConfig, cache: CacheAdapter):
        """Initialize with configuration and cache"""
        
    async def enrich_recommendations(
        self, 
        recommendations: List[Dict]
    ) -> List[Dict]:
        """
        Enrich a list of device recommendations with images, reviews, and links.
        Returns enriched recommendations with partial data if some sources fail.
        """
        
    async def enrich_single_device(
        self, 
        device: Dict
    ) -> Dict:
        """
        Enrich a single device. Runs image, review, and link fetching in parallel.
        """
```

### 2. Image Fetcher (`image_fetcher.py`)

**Purpose**: Fetches product images from search APIs.

**Key Methods**:
```python
class ImageFetcher:
    def __init__(self, config: ImageConfig):
        """Initialize with API keys and endpoints"""
        
    async def fetch_image(
        self, 
        product_name: str, 
        brand: str
    ) -> Optional[ImageResult]:
        """
        Fetch the best product image for a device.
        Returns ImageResult with URL and metadata, or None if unavailable.
        """
        
    def _build_search_query(self, product_name: str, brand: str) -> str:
        """Build optimized search query"""
        
    def _select_best_image(self, results: List[Dict]) -> Optional[str]:
        """Select highest quality image from results"""
```

**Data Structure**:
```python
@dataclass
class ImageResult:
    url: str
    alt_text: str
    source: str
    width: int
    height: int
```

### 3. Review Scraper (`review_scraper.py`)

**Purpose**: Aggregates reviews from multiple sources.

**Key Methods**:
```python
class ReviewScraper:
    def __init__(self, config: ReviewConfig):
        """Initialize with configured review sources"""
        
    async def fetch_reviews(
        self, 
        product_name: str, 
        brand: str
    ) -> ReviewAggregation:
        """
        Fetch and aggregate reviews from all configured sources.
        Returns aggregated review data with normalized scores.
        """
        
    async def _fetch_from_source(
        self, 
        source: ReviewSource, 
        query: str
    ) -> Optional[ReviewData]:
        """Fetch reviews from a single source"""
        
    def _normalize_score(self, score: float, max_score: float) -> float:
        """Normalize review score to 0-10 scale"""
```

**Data Structures**:
```python
@dataclass
class ReviewData:
    source: str
    score: float  # normalized to 0-10
    count: int
    summary: str
    url: str

@dataclass
class ReviewAggregation:
    reviews: List[ReviewData]
    average_score: float
    total_count: int
```

### 4. Link Generator (`link_generator.py`)

**Purpose**: Generates purchase links to retailers.

**Key Methods**:
```python
class LinkGenerator:
    def __init__(self, config: RetailerConfig):
        """Initialize with configured retailers"""
        
    async def generate_links(
        self, 
        product_name: str, 
        brand: str
    ) -> List[PurchaseLink]:
        """
        Generate purchase links from configured retailers.
        Returns up to 3 links with pricing information.
        """
        
    async def _search_retailer(
        self, 
        retailer: Retailer, 
        query: str
    ) -> Optional[PurchaseLink]:
        """Search a single retailer for the product"""
```

**Data Structure**:
```python
@dataclass
class PurchaseLink:
    retailer: str
    url: str
    price: Optional[float]
    currency: str
    availability: bool
```

### 5. Cache Adapter (`cache_adapter.py`)

**Purpose**: Provides caching layer for enrichment data.

**Key Methods**:
```python
class CacheAdapter:
    def __init__(self, backend: str = "file", ttl: int = 86400):
        """Initialize cache with backend (file/redis) and TTL"""
        
    async def get(self, key: str) -> Optional[Dict]:
        """Retrieve cached enrichment data"""
        
    async def set(self, key: str, value: Dict, ttl: Optional[int] = None):
        """Store enrichment data with TTL"""
        
    def _generate_key(self, product_name: str, brand: str) -> str:
        """Generate cache key from product identifiers"""
```

### 6. Configuration (`enrichment_config.py`)

**Purpose**: Manages enrichment source configuration.

**Structure**:
```python
@dataclass
class EnrichmentConfig:
    image_sources: List[ImageSource]
    review_sources: List[ReviewSource]
    retailers: List[Retailer]
    timeout: int = 5
    max_parallel: int = 10
    cache_ttl: int = 86400  # 24 hours
    
    @classmethod
    def from_file(cls, path: str) -> 'EnrichmentConfig':
        """Load configuration from JSON/YAML file"""
```

**Configuration File Format** (`config/enrichment.json`):
```json
{
  "image_sources": [
    {
      "name": "google_images",
      "enabled": true,
      "api_key": "${GOOGLE_API_KEY}",
      "endpoint": "https://www.googleapis.com/customsearch/v1"
    }
  ],
  "review_sources": [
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
  "cache_ttl": 86400
}
```

## Data Models

### Enriched Recommendation

The enriched recommendation extends the base recommendation with additional fields:

```python
{
    # Base recommendation fields (existing)
    "name": str,
    "brand": str,
    "category": str,
    "price_inr": float,
    "hr_accuracy": float,
    "step_accuracy": float,
    "battery_days": float,
    "waterproof": bool,
    "sleep_tracking": bool,
    "gps": bool,
    "expert_rating": float,
    "final_score": float,
    "content_score": float,
    "ml_pred": float,
    
    # New enrichment fields
    "enrichment": {
        "image": {
            "url": str,
            "alt_text": str,
            "source": str
        } | None,
        "reviews": {
            "average_score": float,
            "total_count": int,
            "sources": [
                {
                    "source": str,
                    "score": float,
                    "count": int,
                    "summary": str,
                    "url": str
                }
            ]
        } | None,
        "purchase_links": [
            {
                "retailer": str,
                "url": str,
                "price": float | None,
                "currency": str,
                "availability": bool
            }
        ] | None,
        "enrichment_status": {
            "image_fetched": bool,
            "reviews_fetched": bool,
            "links_fetched": bool,
            "errors": List[str]
        }
    }
}
```

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system-essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Image data structure completeness
*For any* device recommendation that undergoes enrichment, the enriched result should contain an image object with a URL (or placeholder indicator), alt text containing the device name, and source information
**Validates: Requirements 1.1, 1.4**

### Property 2: Image selection quality
*For any* device where multiple images are available from the API, the selected image should be the one with the highest resolution or quality score
**Validates: Requirements 1.3**

### Property 3: Review source minimum
*For any* device where reviews are successfully fetched, the aggregated review data should include reviews from at least two different sources
**Validates: Requirements 2.1**

### Property 4: Enrichment data structure completeness
*For any* successfully fetched enrichment data (reviews or purchase links), each data object should contain all required fields: reviews must have source, score, count, and summary; purchase links must have retailer name, URL, and availability status
**Validates: Requirements 2.2, 3.3**

### Property 5: Review score normalization
*For any* review data fetched from external sources with any scoring scale, all review scores in the aggregated result should be normalized to a value between 0 and 10 inclusive
**Validates: Requirements 2.4**

### Property 6: Review cache freshness
*For any* cached review data with a timestamp older than 24 hours, when enrichment is requested, the system should fetch fresh review data and update the cache with the new timestamp
**Validates: Requirements 2.5**

### Property 7: Purchase link count constraint
*For any* device where multiple retailers are found, the enriched result should contain at least one but no more than three purchase links
**Validates: Requirements 3.1, 3.2**

### Property 8: API timeout enforcement
*For any* external API call, if the call does not complete within 5 seconds, the system should timeout the request and continue processing with available data
**Validates: Requirements 4.1**

### Property 9: Graceful degradation with partial or complete failure
*For any* enrichment request where one or more external sources fail (including the case where all sources fail), the system should return results with whatever data was successfully fetched, and the enrichment_status should accurately indicate which components succeeded and which failed
**Validates: Requirements 4.2, 4.3**

### Property 10: Rate limit cache fallback
*For any* external service that returns a rate limit error, subsequent requests for the same device should serve cached data if available, and the cache should be marked with the rate limit timestamp
**Validates: Requirements 4.4**

### Property 11: Overall enrichment time limit
*For any* enrichment request, the total processing time should not exceed 10 seconds, and if the time limit is reached, the system should return whatever enrichment data has been collected up to that point
**Validates: Requirements 5.1, 5.4**

### Property 12: Cache response performance
*For any* enrichment request where all required data exists in cache and is not expired, the system should return the cached results within 1 second
**Validates: Requirements 5.2**

### Property 13: Parallel enrichment execution
*For any* list of N devices requiring enrichment, the system should initiate enrichment tasks in parallel (not sequentially), such that the total time is approximately equal to the slowest single enrichment rather than the sum of all enrichments
**Validates: Requirements 5.3**

### Property 14: Configuration source filtering
*For any* configuration file with both enabled and disabled sources (review sources or retailers), when the enrichment service initializes, it should only use enabled sources and completely exclude disabled sources from all operations
**Validates: Requirements 6.1, 6.2, 6.3**

### Property 15: Configuration hot-reload
*For any* configuration file modification while the service is running, the enrichment service should detect the change and apply the new configuration within a reasonable time window without requiring a full application restart
**Validates: Requirements 6.4**

## Error Handling

### Error Categories

1. **Network Errors**: Timeouts, connection failures, DNS errors
   - Strategy: Catch, log, return None for that component
   - User Impact: Partial enrichment displayed

2. **API Errors**: Rate limits, authentication failures, invalid responses
   - Strategy: Catch, log with details, use cached data if available
   - User Impact: Cached or no enrichment for that source

3. **Parsing Errors**: Malformed HTML, unexpected JSON structure
   - Strategy: Catch, log, skip that source
   - User Impact: Other sources still processed

4. **Configuration Errors**: Missing API keys, invalid config file
   - Strategy: Log warning, disable affected source
   - User Impact: System continues with available sources

### Error Response Structure

```python
{
    "enrichment_status": {
        "image_fetched": bool,
        "reviews_fetched": bool,
        "links_fetched": bool,
        "errors": [
            {
                "component": "image_fetcher",
                "error_type": "timeout",
                "message": "Image API timed out after 5s",
                "timestamp": "2025-11-27T10:30:00Z"
            }
        ]
    }
}
```

### Logging Strategy

- **INFO**: Successful enrichment operations, cache hits
- **WARNING**: Partial failures, fallback to cached data
- **ERROR**: Complete failures for a component, configuration issues
- **DEBUG**: API request/response details, timing information

## Testing Strategy

### Unit Testing

Unit tests will verify specific examples and edge cases:

- **Image Fetcher**: Test with known product names, test placeholder fallback
- **Review Scraper**: Test score normalization with various input ranges (0-5, 0-100, 1-10)
- **Link Generator**: Test URL generation, test unavailable products
- **Cache Adapter**: Test cache hit/miss, test TTL expiration
- **Configuration**: Test loading valid/invalid config files

### Property-Based Testing

Property-based tests will verify universal properties using **Hypothesis** (Python PBT library). Each test will run a minimum of 100 iterations.

- **Property 1**: Generate random device names/brands, verify image result structure
- **Property 2**: Generate random review scores with various scales, verify normalization to 0-10
- **Property 3**: Generate timestamps, verify cache freshness logic
- **Property 4**: Generate random product data, verify purchase link structure when available
- **Property 5**: Test timeout behavior with simulated slow APIs
- **Property 6**: Simulate all sources failing, verify base data returned
- **Property 7**: Generate lists of N devices, verify parallel processing time
- **Property 8**: Test cache performance with various data sizes
- **Property 9**: Generate various config structures, verify source filtering
- **Property 10**: Simulate partial failures, verify data consistency

Each property-based test will be tagged with: **Feature: product-enrichment, Property {number}: {property_text}**

### Integration Testing

- Test full enrichment pipeline with mock external APIs
- Test Flask endpoint with enrichment enabled
- Test frontend rendering of enriched data

### Performance Testing

- Measure enrichment latency under various network conditions
- Test cache performance with high request volumes
- Verify parallel processing scales correctly

## Implementation Notes

### External API Considerations

1. **Image Search**: Use Google Custom Search API or Bing Image Search API
   - Requires API key (free tier available)
   - Fallback to placeholder if quota exceeded

2. **Review Scraping**: Use web scraping with BeautifulSoup/Scrapy
   - Respect robots.txt
   - Implement rate limiting
   - Consider using review APIs where available (Amazon Product API, etc.)

3. **Retailer Links**: Use affiliate APIs where available, otherwise scrape search results
   - Amazon Product Advertising API
   - Flipkart Affiliate API
   - Fallback to search URL construction

### Async Implementation

Use `asyncio` and `aiohttp` for non-blocking I/O:
- All external API calls are async
- Use `asyncio.gather()` for parallel requests
- Use `asyncio.wait_for()` for timeout enforcement

### Caching Strategy

- **Cache Key**: Hash of (product_name, brand, enrichment_type)
- **TTL**: 24 hours for reviews, 7 days for images/links
- **Backend**: Start with file-based cache, support Redis for production
- **Invalidation**: TTL-based, no manual invalidation needed

### Security Considerations

- Store API keys in environment variables, not in config files
- Validate and sanitize all external API responses
- Implement rate limiting to prevent abuse
- Use HTTPS for all external API calls
