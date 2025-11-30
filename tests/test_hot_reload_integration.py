"""
Integration test for configuration hot-reload.

Demonstrates that the enrichment service can reload configuration
and apply changes to active enrichment operations.
"""

import pytest
import json
import time
from pathlib import Path
from enrichment.enrichment_service import EnrichmentService
from enrichment.enrichment_config import EnrichmentConfig
from enrichment.cache.cache_adapter import CacheAdapter


@pytest.fixture
def integration_config_file(tmp_path):
    """Create a configuration file for integration testing."""
    config_data = {
        "image_sources": [
            {
                "name": "google_images",
                "enabled": True,
                "api_key": "test_key",
                "endpoint": "https://example.com"
            }
        ],
        "review_sources": [
            {
                "name": "amazon",
                "enabled": True,
                "base_url": "https://www.amazon.in",
                "max_score": 5.0
            }
        ],
        "retailers": [
            {
                "name": "amazon",
                "enabled": True,
                "base_url": "https://www.amazon.in"
            }
        ],
        "timeout": 5,
        "cache_ttl": 86400,
        "overall_timeout": 10
    }
    
    config_file = tmp_path / "integration_config.json"
    with open(config_file, 'w') as f:
        json.dump(config_data, f)
    
    return config_file


def test_hot_reload_changes_active_sources(integration_config_file):
    """
    Test that hot-reload changes are reflected in active enrichment operations.
    
    This test simulates a real-world scenario where an administrator
    modifies the configuration file to enable/disable sources while
    the service is running.
    """
    # Initialize service
    config = EnrichmentConfig.from_file(str(integration_config_file))
    cache = CacheAdapter(backend="file", ttl=config.cache_ttl)
    service = EnrichmentService(config, cache, config_path=str(integration_config_file))
    
    # Verify initial configuration
    assert len(service.config.get_enabled_image_sources()) == 1
    assert len(service.config.get_enabled_review_sources()) == 1
    assert len(service.config.get_enabled_retailers()) == 1
    assert service.image_fetcher.image_sources[0].name == "google_images"
    
    # Simulate administrator adding a new review source
    config_data = json.loads(integration_config_file.read_text())
    config_data["review_sources"].append({
        "name": "flipkart",
        "enabled": True,
        "base_url": "https://www.flipkart.com",
        "max_score": 5.0
    })
    
    # Also add a new retailer
    config_data["retailers"].append({
        "name": "flipkart",
        "enabled": True,
        "base_url": "https://www.flipkart.com"
    })
    
    with open(integration_config_file, 'w') as f:
        json.dump(config_data, f)
    
    # Wait for automatic reload
    time.sleep(2)
    
    # Verify changes are reflected
    assert len(service.config.get_enabled_review_sources()) == 2
    assert len(service.config.get_enabled_retailers()) == 2
    assert service.review_scraper.review_sources[1].name == "flipkart"
    assert service.link_generator.retailers[1].name == "flipkart"
    
    # Now simulate disabling a source
    config_data = json.loads(integration_config_file.read_text())
    config_data["image_sources"][0]["enabled"] = False
    
    with open(integration_config_file, 'w') as f:
        json.dump(config_data, f)
    
    # Wait for automatic reload
    time.sleep(2)
    
    # Verify disabled source is filtered out
    assert len(service.config.get_enabled_image_sources()) == 0
    assert len(service.image_fetcher.image_sources) == 0
    
    # Cleanup
    service.stop_config_watcher()


def test_hot_reload_preserves_cache(integration_config_file):
    """
    Test that hot-reload preserves the cache adapter.
    
    Configuration changes should not invalidate existing cache data.
    """
    # Initialize service
    config = EnrichmentConfig.from_file(str(integration_config_file))
    cache = CacheAdapter(backend="file", ttl=config.cache_ttl)
    service = EnrichmentService(config, cache, config_path=str(integration_config_file))
    
    # Store reference to cache
    original_cache = service.cache
    
    # Modify configuration
    config_data = json.loads(integration_config_file.read_text())
    config_data["timeout"] = 10
    with open(integration_config_file, 'w') as f:
        json.dump(config_data, f)
    
    # Wait for reload
    time.sleep(2)
    
    # Verify cache is preserved
    assert service.cache is original_cache
    
    # Cleanup
    service.stop_config_watcher()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
