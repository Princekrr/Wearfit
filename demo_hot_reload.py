"""
Demonstration of configuration hot-reload functionality.

This script demonstrates how the EnrichmentService can automatically
reload configuration changes without requiring a restart.

Usage:
    1. Run this script: python demo_hot_reload.py
    2. While it's running, modify config/enrichment.json
    3. Observe the automatic reload in the console output
    4. Press Ctrl+C to exit
"""

import time
import logging
from pathlib import Path
from enrichment.enrichment_service import EnrichmentService
from enrichment.enrichment_config import EnrichmentConfig
from enrichment.cache.cache_adapter import CacheAdapter

# Configure logging to see reload messages
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def main():
    """Run the hot-reload demonstration."""
    config_path = "config/enrichment.json"
    
    # Check if config file exists
    if not Path(config_path).exists():
        logger.error(f"Configuration file not found: {config_path}")
        logger.info("Please create the configuration file first.")
        return
    
    # Initialize enrichment service with hot-reload support
    logger.info("Initializing EnrichmentService with hot-reload support...")
    config = EnrichmentConfig.from_file(config_path)
    cache = CacheAdapter(backend="file", ttl=config.cache_ttl, cache_dir=".cache")
    service = EnrichmentService(config, cache, config_path=config_path)
    
    logger.info("=" * 70)
    logger.info("EnrichmentService is now running with hot-reload enabled!")
    logger.info("=" * 70)
    logger.info("")
    logger.info("Current configuration:")
    logger.info(f"  - Image sources: {len(service.config.get_enabled_image_sources())}")
    logger.info(f"  - Review sources: {len(service.config.get_enabled_review_sources())}")
    logger.info(f"  - Retailers: {len(service.config.get_enabled_retailers())}")
    logger.info(f"  - Timeout: {service.config.timeout}s")
    logger.info(f"  - Cache TTL: {service.config.cache_ttl}s")
    logger.info("")
    logger.info("Try modifying config/enrichment.json while this script is running.")
    logger.info("The service will automatically detect and reload the changes!")
    logger.info("")
    logger.info("Press Ctrl+C to exit.")
    logger.info("=" * 70)
    
    try:
        # Keep the script running to demonstrate hot-reload
        while True:
            time.sleep(5)
            
            # Periodically show current configuration
            logger.info(
                f"Active sources: "
                f"{len(service.config.get_enabled_image_sources())} image, "
                f"{len(service.config.get_enabled_review_sources())} review, "
                f"{len(service.config.get_enabled_retailers())} retailers"
            )
    
    except KeyboardInterrupt:
        logger.info("")
        logger.info("Shutting down...")
        service.stop_config_watcher()
        logger.info("Configuration watcher stopped. Goodbye!")


if __name__ == "__main__":
    main()
