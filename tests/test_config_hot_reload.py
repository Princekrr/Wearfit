"""
Tests for configuration hot-reload functionality.

Tests that the EnrichmentService can detect and reload configuration
changes without requiring a full application restart.
"""

import pytest
import asyncio
import json
import time
from pathlib import Path
from enrichment.enrichment_service import EnrichmentService
from enrichment.enrichment_config import EnrichmentConfig
from enrichment.cache.cache_adapter import CacheAdapter


@pytest.fixture
def temp_config_file(tmp_path):
    """Create a temporary configuration file for testing."""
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
                "base_url": "https://www.amazon.in"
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
    
    config_file = tmp_path / "test_enrichment.json"
    with open(config_file, 'w') as f:
        json.dump(config_data, f)
    
    return config_file


def test_manual_config_reload(temp_config_file):
    """Test manual configuration reload."""
    # Initialize service with config
    config = EnrichmentConfig.from_file(str(temp_config_file))
    cache = CacheAdapter(backend="file", ttl=config.cache_ttl)
    service = EnrichmentService(config, cache, config_path=str(temp_config_file))
    
    # Verify initial state
    assert len(service.config.get_enabled_image_sources()) == 1
    assert len(service.config.get_enabled_review_sources()) == 1
    assert len(service.config.get_enabled_retailers()) == 1
    
    # Modify config file - add a new review source
    config_data = json.loads(temp_config_file.read_text())
    config_data["review_sources"].append({
        "name": "flipkart",
        "enabled": True,
        "base_url": "https://www.flipkart.com"
    })
    with open(temp_config_file, 'w') as f:
        json.dump(config_data, f)
    
    # Manually reload configuration
    service.reload_configuration()
    
    # Verify configuration was reloaded
    assert len(service.config.get_enabled_review_sources()) == 2
    assert service.config.get_enabled_review_sources()[1].name == "flipkart"
    
    # Cleanup
    service.stop_config_watcher()


def test_config_reload_with_disabled_sources(temp_config_file):
    """Test that disabled sources are properly filtered after reload."""
    # Initialize service
    config = EnrichmentConfig.from_file(str(temp_config_file))
    cache = CacheAdapter(backend="file", ttl=config.cache_ttl)
    service = EnrichmentService(config, cache, config_path=str(temp_config_file))
    
    # Verify initial state
    assert len(service.config.get_enabled_image_sources()) == 1
    
    # Modify config file - disable the image source
    config_data = json.loads(temp_config_file.read_text())
    config_data["image_sources"][0]["enabled"] = False
    with open(temp_config_file, 'w') as f:
        json.dump(config_data, f)
    
    # Reload configuration
    service.reload_configuration()
    
    # Verify disabled source is filtered out
    assert len(service.config.get_enabled_image_sources()) == 0
    
    # Cleanup
    service.stop_config_watcher()


def test_config_reload_updates_components(temp_config_file):
    """Test that component services are reinitialized after config reload."""
    # Initialize service
    config = EnrichmentConfig.from_file(str(temp_config_file))
    cache = CacheAdapter(backend="file", ttl=config.cache_ttl)
    service = EnrichmentService(config, cache, config_path=str(temp_config_file))
    
    # Store reference to original components
    original_image_fetcher = service.image_fetcher
    original_review_scraper = service.review_scraper
    original_link_generator = service.link_generator
    
    # Modify config file
    config_data = json.loads(temp_config_file.read_text())
    config_data["timeout"] = 10  # Change timeout
    with open(temp_config_file, 'w') as f:
        json.dump(config_data, f)
    
    # Reload configuration
    service.reload_configuration()
    
    # Verify components were reinitialized (new instances)
    assert service.image_fetcher is not original_image_fetcher
    assert service.review_scraper is not original_review_scraper
    assert service.link_generator is not original_link_generator
    
    # Verify new timeout is applied
    assert service.config.timeout == 10
    
    # Cleanup
    service.stop_config_watcher()


def test_automatic_config_reload_on_file_change(temp_config_file):
    """Test that configuration is automatically reloaded when file changes."""
    # Initialize service with file watcher
    config = EnrichmentConfig.from_file(str(temp_config_file))
    cache = CacheAdapter(backend="file", ttl=config.cache_ttl)
    service = EnrichmentService(config, cache, config_path=str(temp_config_file))
    
    # Verify initial state
    assert len(service.config.get_enabled_retailers()) == 1
    
    # Modify config file
    config_data = json.loads(temp_config_file.read_text())
    config_data["retailers"].append({
        "name": "flipkart",
        "enabled": True,
        "base_url": "https://www.flipkart.com"
    })
    with open(temp_config_file, 'w') as f:
        json.dump(config_data, f)
    
    # Wait for file watcher to detect change and reload
    # File system events can take a moment to propagate
    time.sleep(2)
    
    # Verify configuration was automatically reloaded
    assert len(service.config.get_enabled_retailers()) == 2
    
    # Cleanup
    service.stop_config_watcher()


def test_config_reload_without_config_path():
    """Test that reload gracefully handles missing config path."""
    # Initialize service without config path
    config_data = {
        "image_sources": [],
        "review_sources": [],
        "retailers": [],
        "timeout": 5,
        "cache_ttl": 86400,
        "overall_timeout": 10
    }
    config = EnrichmentConfig.from_dict(config_data)
    cache = CacheAdapter(backend="file", ttl=config.cache_ttl)
    service = EnrichmentService(config, cache, config_path=None)
    
    # Attempt to reload - should not raise an error
    service.reload_configuration()
    
    # Service should still be functional
    assert service.config is not None


def test_config_reload_with_invalid_config(temp_config_file):
    """Test that reload handles invalid configuration gracefully."""
    # Initialize service
    config = EnrichmentConfig.from_file(str(temp_config_file))
    cache = CacheAdapter(backend="file", ttl=config.cache_ttl)
    service = EnrichmentService(config, cache, config_path=str(temp_config_file))
    
    # Store original config
    original_config = service.config
    
    # Write invalid JSON to config file
    with open(temp_config_file, 'w') as f:
        f.write("{ invalid json }")
    
    # Attempt to reload - should raise an error
    with pytest.raises(ValueError):
        service.reload_configuration()
    
    # Original config should still be in place
    assert service.config is original_config
    
    # Cleanup
    service.stop_config_watcher()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
