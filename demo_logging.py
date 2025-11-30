"""
Demo script to showcase logging and monitoring features.

This script demonstrates the structured logging and metrics tracking
capabilities of the enrichment system.
"""

import asyncio
import logging
from enrichment.enrichment_config import EnrichmentConfig
from enrichment.cache.cache_adapter import CacheAdapter
from enrichment.enrichment_service import EnrichmentService

# Configure logging to show all levels
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


async def demo_logging():
    """Demonstrate logging and monitoring features."""
    
    logger.info("=== Starting Enrichment Logging Demo ===")
    
    # Load configuration
    config = EnrichmentConfig.from_file('config/enrichment.json')
    
    # Initialize cache
    cache = CacheAdapter(backend='file', ttl=86400, cache_dir='.cache')
    
    # Initialize enrichment service
    service = EnrichmentService(config, cache)
    
    # Sample devices to enrich
    devices = [
        {
            'name': 'Fitbit Charge 5',
            'brand': 'Fitbit',
            'category': 'Fitness Tracker',
            'price_inr': 12999
        },
        {
            'name': 'Apple Watch Series 8',
            'brand': 'Apple',
            'category': 'Smartwatch',
            'price_inr': 45900
        },
        {
            'name': 'Mi Band 7',
            'brand': 'Xiaomi',
            'category': 'Fitness Tracker',
            'price_inr': 2799
        }
    ]
    
    logger.info(f"Enriching {len(devices)} devices...")
    
    # Enrich devices (this will demonstrate parallel execution and timing)
    enriched_devices = await service.enrich_recommendations(devices)
    
    logger.info(f"Enrichment complete. Enriched {len(enriched_devices)} devices.")
    
    # Display enrichment status for each device
    for i, device in enumerate(enriched_devices, 1):
        status = device.get('enrichment', {}).get('enrichment_status', {})
        logger.info(
            f"Device {i}: {device['brand']} {device['name']} - "
            f"Image: {status.get('image_fetched', False)}, "
            f"Reviews: {status.get('reviews_fetched', False)}, "
            f"Links: {status.get('links_fetched', False)}"
        )
    
    # Display metrics summary
    logger.info("\n=== Metrics Summary ===")
    service.metrics.log_summary()
    
    # Display cache statistics
    logger.info("\n=== Cache Statistics ===")
    cache_stats = cache.get_cache_stats()
    logger.info(f"Total cache entries: {cache_stats['total_entries']}")
    logger.info(f"Valid entries: {cache_stats['valid_entries']}")
    logger.info(f"Expired entries: {cache_stats['expired_entries']}")
    logger.info(f"Total cache size: {cache_stats['total_size_bytes']} bytes")
    
    # Test cache hit by enriching the same devices again
    logger.info("\n=== Testing Cache Hit ===")
    logger.info("Enriching same devices again to demonstrate cache hits...")
    enriched_again = await service.enrich_recommendations(devices)
    
    logger.info("\n=== Final Metrics Summary ===")
    service.metrics.log_summary()
    
    logger.info("\n=== Demo Complete ===")


if __name__ == '__main__':
    asyncio.run(demo_logging())
