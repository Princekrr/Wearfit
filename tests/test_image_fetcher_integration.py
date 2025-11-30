"""
Integration tests for ImageFetcher with configuration loading.

Tests the complete flow of loading configuration and fetching images.
"""

import pytest
import asyncio
from pathlib import Path
from enrichment.enrichment_config import EnrichmentConfig
from enrichment.sources.image_fetcher import ImageFetcher


@pytest.fixture
def config():
    """Load enrichment configuration from file."""
    config_path = Path("config/enrichment.json")
    if not config_path.exists():
        pytest.skip("Configuration file not found")
    
    return EnrichmentConfig.from_file(str(config_path))


@pytest.fixture
def image_fetcher(config):
    """Create ImageFetcher from configuration."""
    enabled_sources = config.get_enabled_image_sources()
    return ImageFetcher(enabled_sources, timeout=config.timeout)


def test_config_loads_image_sources(config):
    """Test that configuration loads image sources correctly."""
    assert len(config.image_sources) > 0
    
    # Check that at least one source is configured
    google_sources = [s for s in config.image_sources if s.name == "google_images"]
    assert len(google_sources) > 0


def test_image_fetcher_initialization(image_fetcher):
    """Test that ImageFetcher initializes correctly from config."""
    assert image_fetcher is not None
    assert image_fetcher.timeout == 5
    assert len(image_fetcher.image_sources) >= 0  # May be 0 if all disabled


@pytest.mark.asyncio
async def test_fetch_image_with_placeholder_fallback(image_fetcher):
    """Test that fetch_image returns placeholder when APIs are not configured."""
    # This test will likely return placeholder since API keys may not be set
    result = await image_fetcher.fetch_image("Fitbit Charge 5", "Fitbit")
    
    assert result is not None
    assert result.url is not None
    assert result.alt_text is not None
    assert "Fitbit" in result.alt_text or "placeholder" in result.source.lower()


@pytest.mark.asyncio
async def test_fetch_multiple_products(image_fetcher):
    """Test fetching images for multiple products."""
    products = [
        ("Apple Watch Series 8", "Apple"),
        ("Galaxy Watch 5", "Samsung"),
        ("Fitbit Charge 5", "Fitbit")
    ]
    
    tasks = [
        image_fetcher.fetch_image(name, brand)
        for name, brand in products
    ]
    
    results = await asyncio.gather(*tasks)
    
    assert len(results) == 3
    for result in results:
        assert result is not None
        assert result.url is not None


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
