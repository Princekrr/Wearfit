"""
Enrichment Service Orchestrator.

Coordinates the enrichment process for product recommendations by orchestrating
parallel execution of image fetching, review scraping, and link generation.
Provides graceful degradation and comprehensive error handling.
"""

import asyncio
import logging
import time
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, asdict
from pathlib import Path
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

from enrichment.enrichment_config import EnrichmentConfig
from enrichment.cache.cache_adapter import CacheAdapter
from enrichment.sources.image_fetcher import ImageFetcher, ImageResult
from enrichment.sources.review_scraper import ReviewScraper, ReviewAggregation
from enrichment.sources.link_generator import LinkGenerator, PurchaseLink


# Configure structured logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class EnrichmentMetrics:
    """Tracks metrics for enrichment operations."""
    
    def __init__(self):
        """Initialize metrics tracking."""
        self.cache_hits = 0
        self.cache_misses = 0
        self.total_enrichments = 0
        self.successful_enrichments = 0
        self.failed_enrichments = 0
        self.component_timings = {
            'image_fetcher': [],
            'review_scraper': [],
            'link_generator': []
        }
        self.total_timing = []
    
    def record_cache_hit(self):
        """Record a cache hit."""
        self.cache_hits += 1
        logger.info(f"Cache hit (total: {self.cache_hits})")
    
    def record_cache_miss(self):
        """Record a cache miss."""
        self.cache_misses += 1
        logger.info(f"Cache miss (total: {self.cache_misses})")
    
    def record_enrichment_start(self):
        """Record the start of an enrichment operation."""
        self.total_enrichments += 1
    
    def record_enrichment_success(self):
        """Record a successful enrichment."""
        self.successful_enrichments += 1
    
    def record_enrichment_failure(self):
        """Record a failed enrichment."""
        self.failed_enrichments += 1
    
    def record_component_timing(self, component: str, duration: float):
        """
        Record timing for a component.
        
        Args:
            component: Component name (image_fetcher, review_scraper, link_generator)
            duration: Duration in seconds
        """
        if component in self.component_timings:
            self.component_timings[component].append(duration)
            logger.debug(f"{component} completed in {duration:.3f}s")
    
    def record_total_timing(self, duration: float):
        """
        Record total enrichment timing.
        
        Args:
            duration: Duration in seconds
        """
        self.total_timing.append(duration)
    
    def get_cache_hit_rate(self) -> float:
        """
        Calculate cache hit rate.
        
        Returns:
            Cache hit rate as a percentage (0-100)
        """
        total = self.cache_hits + self.cache_misses
        if total == 0:
            return 0.0
        return (self.cache_hits / total) * 100
    
    def get_success_rate(self) -> float:
        """
        Calculate enrichment success rate.
        
        Returns:
            Success rate as a percentage (0-100)
        """
        if self.total_enrichments == 0:
            return 0.0
        return (self.successful_enrichments / self.total_enrichments) * 100
    
    def get_average_timing(self, component: Optional[str] = None) -> float:
        """
        Get average timing for a component or overall.
        
        Args:
            component: Component name, or None for overall timing
            
        Returns:
            Average duration in seconds
        """
        if component:
            timings = self.component_timings.get(component, [])
        else:
            timings = self.total_timing
        
        if not timings:
            return 0.0
        return sum(timings) / len(timings)
    
    def log_summary(self):
        """Log a summary of all metrics."""
        logger.info("=== Enrichment Metrics Summary ===")
        logger.info(f"Total enrichments: {self.total_enrichments}")
        logger.info(f"Successful: {self.successful_enrichments}")
        logger.info(f"Failed: {self.failed_enrichments}")
        logger.info(f"Success rate: {self.get_success_rate():.1f}%")
        logger.info(f"Cache hits: {self.cache_hits}")
        logger.info(f"Cache misses: {self.cache_misses}")
        logger.info(f"Cache hit rate: {self.get_cache_hit_rate():.1f}%")
        
        for component in ['image_fetcher', 'review_scraper', 'link_generator']:
            avg_time = self.get_average_timing(component)
            if avg_time > 0:
                logger.info(f"Average {component} time: {avg_time:.3f}s")
        
        avg_total = self.get_average_timing()
        if avg_total > 0:
            logger.info(f"Average total enrichment time: {avg_total:.3f}s")
        logger.info("===================================")


@dataclass
class EnrichmentStatus:
    """Status tracking for enrichment components."""
    image_fetched: bool
    reviews_fetched: bool
    links_fetched: bool
    errors: List[Dict[str, Any]]


class ConfigFileHandler(FileSystemEventHandler):
    """File system event handler for configuration file changes."""
    
    def __init__(self, enrichment_service: 'EnrichmentService', config_path: str):
        """
        Initialize the config file handler.
        
        Args:
            enrichment_service: The enrichment service to reload
            config_path: Path to the configuration file
        """
        self.enrichment_service = enrichment_service
        self.config_path = Path(config_path).resolve()
        super().__init__()
    
    def on_modified(self, event):
        """Handle file modification events."""
        if not event.is_directory:
            modified_path = Path(event.src_path).resolve()
            if modified_path == self.config_path:
                logger.info(f"Configuration file modified: {self.config_path}")
                try:
                    self.enrichment_service.reload_configuration()
                except Exception as e:
                    logger.error(f"Failed to reload configuration: {e}")


class EnrichmentService:
    """
    Orchestrates the product enrichment process.
    
    Coordinates parallel execution of image fetching, review scraping,
    and purchase link generation with caching, timeout enforcement,
    and graceful degradation on failures.
    """
    
    def __init__(self, config: EnrichmentConfig, cache: CacheAdapter, config_path: Optional[str] = None):
        """
        Initialize enrichment service with configuration and cache.
        
        Args:
            config: Enrichment configuration with source settings
            cache: Cache adapter for storing enrichment data
            config_path: Optional path to config file for hot-reload support
        """
        self.config = config
        self.cache = cache
        self.config_path = config_path
        self._observer = None
        self.metrics = EnrichmentMetrics()
        
        # Initialize component services
        self._initialize_components()
        
        # Start file watcher if config path provided
        if config_path:
            self._start_config_watcher()
        
        logger.info(
            f"EnrichmentService initialized with "
            f"{len(config.get_enabled_image_sources())} image sources, "
            f"{len(config.get_enabled_review_sources())} review sources, "
            f"{len(config.get_enabled_retailers())} retailers"
        )
    
    def _initialize_components(self):
        """Initialize or reinitialize enrichment components."""
        self.image_fetcher = ImageFetcher(
            image_sources=self.config.get_enabled_image_sources(),
            timeout=self.config.timeout
        )
        
        self.review_scraper = ReviewScraper(
            review_sources=self.config.get_enabled_review_sources(),
            timeout=self.config.timeout
        )
        
        self.link_generator = LinkGenerator(
            retailers=self.config.get_enabled_retailers(),
            timeout=self.config.timeout
        )
    
    def _start_config_watcher(self):
        """Start watching the configuration file for changes."""
        if not self.config_path:
            return
        
        config_file = Path(self.config_path)
        if not config_file.exists():
            logger.warning(f"Config file does not exist: {self.config_path}")
            return
        
        # Create observer and event handler
        self._observer = Observer()
        event_handler = ConfigFileHandler(self, self.config_path)
        
        # Watch the directory containing the config file
        watch_dir = config_file.parent
        self._observer.schedule(event_handler, str(watch_dir), recursive=False)
        self._observer.start()
        
        logger.info(f"Started watching configuration file: {self.config_path}")
    
    def reload_configuration(self):
        """
        Reload configuration from file and reinitialize components.
        
        This method is called automatically when the config file changes,
        or can be called manually to force a reload.
        
        Raises:
            FileNotFoundError: If config file doesn't exist
            ValueError: If config file is invalid
        """
        if not self.config_path:
            logger.warning("Cannot reload configuration: no config path set")
            return
        
        logger.info(f"Reloading configuration from {self.config_path}")
        
        try:
            # Load new configuration
            new_config = EnrichmentConfig.from_file(self.config_path)
            
            # Update configuration
            self.config = new_config
            
            # Reinitialize components with new configuration
            self._initialize_components()
            
            logger.info(
                f"Configuration reloaded successfully: "
                f"{len(self.config.get_enabled_image_sources())} image sources, "
                f"{len(self.config.get_enabled_review_sources())} review sources, "
                f"{len(self.config.get_enabled_retailers())} retailers"
            )
        except Exception as e:
            logger.error(f"Failed to reload configuration: {e}")
            raise
    
    def stop_config_watcher(self):
        """Stop watching the configuration file."""
        if self._observer:
            self._observer.stop()
            self._observer.join()
            logger.info("Stopped configuration file watcher")
    
    def __del__(self):
        """Cleanup when service is destroyed."""
        self.stop_config_watcher()
    
    async def enrich_recommendations(
        self, 
        recommendations: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Enrich a list of device recommendations with images, reviews, and links.
        
        Processes all recommendations in parallel with overall timeout enforcement.
        Returns enriched recommendations with partial data if some sources fail.
        
        Args:
            recommendations: List of base recommendation dictionaries
            
        Returns:
            List of enriched recommendation dictionaries
        """
        if not recommendations:
            return []
        
        logger.info(f"Starting batch enrichment for {len(recommendations)} recommendations")
        start_time = time.time()
        
        # Create enrichment tasks for all recommendations
        tasks = [
            self.enrich_single_device(device)
            for device in recommendations
        ]
        
        # Execute all enrichment tasks in parallel with overall timeout
        try:
            async with asyncio.timeout(self.config.overall_timeout):
                enriched = await asyncio.gather(*tasks, return_exceptions=True)
        except asyncio.TimeoutError:
            logger.warning(
                f"Overall enrichment timeout ({self.config.overall_timeout}s) reached, "
                f"returning partial results"
            )
            # Get whatever results are available
            enriched = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Process results, handling exceptions
        results = []
        success_count = 0
        failure_count = 0
        
        for i, result in enumerate(enriched):
            if isinstance(result, Exception):
                logger.error(f"Enrichment failed for device {i}: {result}", exc_info=True)
                failure_count += 1
                # Return original recommendation without enrichment
                original = recommendations[i].copy()
                original['enrichment'] = self._create_empty_enrichment(
                    error_message=str(result)
                )
                results.append(original)
            else:
                success_count += 1
                results.append(result)
        
        elapsed = time.time() - start_time
        logger.info(
            f"Batch enrichment completed: {len(recommendations)} devices in {elapsed:.2f}s "
            f"(success: {success_count}, failures: {failure_count})"
        )
        
        # Log metrics summary periodically
        if self.metrics.total_enrichments % 10 == 0:
            self.metrics.log_summary()
        
        return results
    
    async def enrich_single_device(
        self, 
        device: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Enrich a single device with images, reviews, and purchase links.
        
        Runs image, review, and link fetching in parallel. Uses cache when
        available and fresh. Implements graceful degradation for partial failures.
        
        Args:
            device: Base device recommendation dictionary
            
        Returns:
            Enriched device dictionary with enrichment data
        """
        product_name = device.get('name', '')
        brand = device.get('brand', '')
        
        if not product_name or not brand:
            logger.warning("Device missing name or brand, skipping enrichment")
            enriched = device.copy()
            enriched['enrichment'] = self._create_empty_enrichment(
                error_message="Missing product name or brand"
            )
            return enriched
        
        logger.info(f"Enriching device: {brand} {product_name}")
        self.metrics.record_enrichment_start()
        
        # Check cache first
        cache_key = self.cache.generate_key(product_name, brand, "full")
        cached_data = await self.cache.get(cache_key)
        
        # Check if cached data is fresh (< 24 hours for reviews)
        if cached_data:
            cache_timestamp = self.cache.get_cache_timestamp(cache_key)
            if cache_timestamp and not self._is_review_cache_stale(cache_timestamp):
                logger.info(f"Cache hit for {brand} {product_name}")
                self.metrics.record_cache_hit()
                self.metrics.record_enrichment_success()
                enriched = device.copy()
                enriched['enrichment'] = cached_data
                return enriched
            else:
                logger.info(f"Cached data stale for {brand} {product_name}, refreshing")
                self.metrics.record_cache_miss()
        else:
            logger.debug(f"Cache miss for {brand} {product_name}")
            self.metrics.record_cache_miss()
        
        # Fetch enrichment data in parallel
        start_time = time.time()
        errors = []
        
        # Create parallel tasks for each enrichment component
        image_task = self._fetch_image_with_error_handling(
            product_name, brand, errors
        )
        review_task = self._fetch_reviews_with_error_handling(
            product_name, brand, errors
        )
        links_task = self._fetch_links_with_error_handling(
            product_name, brand, errors
        )
        
        # Execute all tasks in parallel with timing
        component_start = time.time()
        image_result, review_result, links_result = await asyncio.gather(
            image_task,
            review_task,
            links_task,
            return_exceptions=False  # Errors are handled within each task
        )
        
        # Build enrichment data structure
        enrichment_data = self._build_enrichment_data(
            image_result=image_result,
            review_result=review_result,
            links_result=links_result,
            errors=errors
        )
        
        # Cache the enrichment data
        await self.cache.set(cache_key, enrichment_data, ttl=self.config.cache_ttl)
        
        elapsed = time.time() - start_time
        self.metrics.record_total_timing(elapsed)
        
        # Determine if enrichment was successful (at least one component succeeded)
        status = enrichment_data['enrichment_status']
        if status['image_fetched'] or status['reviews_fetched'] or status['links_fetched']:
            self.metrics.record_enrichment_success()
            logger.info(
                f"Enrichment successful for {brand} {product_name} in {elapsed:.3f}s "
                f"(image: {status['image_fetched']}, "
                f"reviews: {status['reviews_fetched']}, "
                f"links: {status['links_fetched']})"
            )
        else:
            self.metrics.record_enrichment_failure()
            logger.warning(
                f"Enrichment failed for {brand} {product_name} - all components failed"
            )
        
        # Merge enrichment data with device
        enriched = device.copy()
        enriched['enrichment'] = enrichment_data
        
        return enriched
    
    async def _fetch_image_with_error_handling(
        self,
        product_name: str,
        brand: str,
        errors: List[Dict[str, Any]]
    ) -> Optional[ImageResult]:
        """
        Fetch image with comprehensive error handling.
        
        Args:
            product_name: Product name
            brand: Brand name
            errors: List to append errors to
            
        Returns:
            ImageResult if successful, None otherwise
        """
        component_start = time.time()
        try:
            result = await self.image_fetcher.fetch_image(product_name, brand)
            elapsed = time.time() - component_start
            self.metrics.record_component_timing('image_fetcher', elapsed)
            logger.debug(f"Image fetch completed in {elapsed:.3f}s for {brand} {product_name}")
            return result
        except asyncio.TimeoutError:
            elapsed = time.time() - component_start
            self.metrics.record_component_timing('image_fetcher', elapsed)
            error = {
                'component': 'image_fetcher',
                'error_type': 'timeout',
                'message': f'Image API timed out after {self.config.timeout}s',
                'timestamp': time.time()
            }
            errors.append(error)
            logger.warning(f"Image fetch timeout for {brand} {product_name} after {elapsed:.3f}s")
            return None
        except Exception as e:
            elapsed = time.time() - component_start
            self.metrics.record_component_timing('image_fetcher', elapsed)
            error = {
                'component': 'image_fetcher',
                'error_type': type(e).__name__,
                'message': str(e),
                'timestamp': time.time()
            }
            errors.append(error)
            logger.error(f"Image fetch error for {brand} {product_name}: {e}", exc_info=True)
            return None
    
    async def _fetch_reviews_with_error_handling(
        self,
        product_name: str,
        brand: str,
        errors: List[Dict[str, Any]]
    ) -> Optional[ReviewAggregation]:
        """
        Fetch reviews with comprehensive error handling.
        
        Args:
            product_name: Product name
            brand: Brand name
            errors: List to append errors to
            
        Returns:
            ReviewAggregation if successful, None otherwise
        """
        component_start = time.time()
        try:
            result = await self.review_scraper.fetch_reviews(product_name, brand)
            elapsed = time.time() - component_start
            self.metrics.record_component_timing('review_scraper', elapsed)
            
            # Consider it a failure if no reviews were fetched
            if not result.reviews:
                error = {
                    'component': 'review_scraper',
                    'error_type': 'no_reviews',
                    'message': 'No reviews found from any source',
                    'timestamp': time.time()
                }
                errors.append(error)
                logger.warning(f"No reviews found for {brand} {product_name} after {elapsed:.3f}s")
                return None
            
            logger.debug(
                f"Review fetch completed in {elapsed:.3f}s for {brand} {product_name} "
                f"({len(result.reviews)} sources, avg score: {result.average_score:.1f})"
            )
            return result
        except asyncio.TimeoutError:
            elapsed = time.time() - component_start
            self.metrics.record_component_timing('review_scraper', elapsed)
            error = {
                'component': 'review_scraper',
                'error_type': 'timeout',
                'message': f'Review scraping timed out after {self.config.timeout}s',
                'timestamp': time.time()
            }
            errors.append(error)
            logger.warning(f"Review fetch timeout for {brand} {product_name} after {elapsed:.3f}s")
            return None
        except Exception as e:
            elapsed = time.time() - component_start
            self.metrics.record_component_timing('review_scraper', elapsed)
            error = {
                'component': 'review_scraper',
                'error_type': type(e).__name__,
                'message': str(e),
                'timestamp': time.time()
            }
            errors.append(error)
            logger.error(f"Review fetch error for {brand} {product_name}: {e}", exc_info=True)
            return None
    
    async def _fetch_links_with_error_handling(
        self,
        product_name: str,
        brand: str,
        errors: List[Dict[str, Any]]
    ) -> Optional[List[PurchaseLink]]:
        """
        Fetch purchase links with comprehensive error handling.
        
        Args:
            product_name: Product name
            brand: Brand name
            errors: List to append errors to
            
        Returns:
            List of PurchaseLink if successful, None otherwise
        """
        component_start = time.time()
        try:
            result = await self.link_generator.generate_links(product_name, brand)
            elapsed = time.time() - component_start
            self.metrics.record_component_timing('link_generator', elapsed)
            
            # Consider it a failure if no links were generated
            if not result:
                error = {
                    'component': 'link_generator',
                    'error_type': 'no_links',
                    'message': 'No purchase links found from any retailer',
                    'timestamp': time.time()
                }
                errors.append(error)
                logger.warning(f"No purchase links found for {brand} {product_name} after {elapsed:.3f}s")
                return None
            
            logger.debug(
                f"Link generation completed in {elapsed:.3f}s for {brand} {product_name} "
                f"({len(result)} links)"
            )
            return result
        except asyncio.TimeoutError:
            elapsed = time.time() - component_start
            self.metrics.record_component_timing('link_generator', elapsed)
            error = {
                'component': 'link_generator',
                'error_type': 'timeout',
                'message': f'Link generation timed out after {self.config.timeout}s',
                'timestamp': time.time()
            }
            errors.append(error)
            logger.warning(f"Link generation timeout for {brand} {product_name} after {elapsed:.3f}s")
            return None
        except Exception as e:
            elapsed = time.time() - component_start
            self.metrics.record_component_timing('link_generator', elapsed)
            error = {
                'component': 'link_generator',
                'error_type': type(e).__name__,
                'message': str(e),
                'timestamp': time.time()
            }
            errors.append(error)
            logger.error(f"Link generation error for {brand} {product_name}: {e}", exc_info=True)
            return None
    
    def _build_enrichment_data(
        self,
        image_result: Optional[ImageResult],
        review_result: Optional[ReviewAggregation],
        links_result: Optional[List[PurchaseLink]],
        errors: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Build enrichment data structure from component results.
        
        Args:
            image_result: Image fetch result
            review_result: Review aggregation result
            links_result: Purchase links result
            errors: List of errors encountered
            
        Returns:
            Enrichment data dictionary
        """
        # Build image data
        image_data = None
        if image_result:
            image_data = {
                'url': image_result.url,
                'alt_text': image_result.alt_text,
                'source': image_result.source
            }
        
        # Build review data
        reviews_data = None
        if review_result and review_result.reviews:
            reviews_data = {
                'average_score': review_result.average_score,
                'total_count': review_result.total_count,
                'sources': [
                    {
                        'source': review.source,
                        'score': review.score,
                        'count': review.count,
                        'summary': review.summary,
                        'url': review.url
                    }
                    for review in review_result.reviews
                ]
            }
        
        # Build purchase links data
        links_data = None
        if links_result:
            links_data = [
                {
                    'retailer': link.retailer,
                    'url': link.url,
                    'price': link.price,
                    'currency': link.currency,
                    'availability': link.availability
                }
                for link in links_result
            ]
        
        # Build enrichment status
        status = EnrichmentStatus(
            image_fetched=image_result is not None,
            reviews_fetched=review_result is not None and len(review_result.reviews) > 0,
            links_fetched=links_result is not None and len(links_result) > 0,
            errors=errors
        )
        
        return {
            'image': image_data,
            'reviews': reviews_data,
            'purchase_links': links_data,
            'enrichment_status': asdict(status)
        }
    
    def _create_empty_enrichment(
        self,
        error_message: str = "Enrichment failed"
    ) -> Dict[str, Any]:
        """
        Create empty enrichment data structure for failed enrichment.
        
        Args:
            error_message: Error message to include
            
        Returns:
            Empty enrichment data dictionary
        """
        status = EnrichmentStatus(
            image_fetched=False,
            reviews_fetched=False,
            links_fetched=False,
            errors=[{
                'component': 'enrichment_service',
                'error_type': 'enrichment_failed',
                'message': error_message,
                'timestamp': time.time()
            }]
        )
        
        return {
            'image': None,
            'reviews': None,
            'purchase_links': None,
            'enrichment_status': asdict(status)
        }
    
    def _is_review_cache_stale(self, cache_timestamp: float) -> bool:
        """
        Check if review cache is stale (older than 24 hours).
        
        Args:
            cache_timestamp: Unix timestamp when cache was created
            
        Returns:
            True if cache is stale, False otherwise
        """
        age_seconds = time.time() - cache_timestamp
        max_age_seconds = 24 * 60 * 60  # 24 hours
        return age_seconds > max_age_seconds
