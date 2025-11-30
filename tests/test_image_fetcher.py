"""
Tests for ImageFetcher component.

Basic tests to verify image fetching functionality, query building,
and fallback handling.
"""

import pytest
import asyncio
from unittest.mock import Mock, patch, AsyncMock
from enrichment.sources.image_fetcher import ImageFetcher, ImageResult
from enrichment.enrichment_config import ImageSource


@pytest.fixture
def google_source():
    """Create a mock Google image source configuration."""
    return ImageSource(
        name="google_images",
        enabled=True,
        api_key="test_api_key",
        search_engine_id="test_search_engine_id",
        endpoint="https://www.googleapis.com/customsearch/v1"
    )


@pytest.fixture
def bing_source():
    """Create a mock Bing image source configuration."""
    return ImageSource(
        name="bing_images",
        enabled=True,
        api_key="test_api_key",
        endpoint="https://api.bing.microsoft.com/v7.0/images/search"
    )


@pytest.fixture
def image_fetcher(google_source):
    """Create an ImageFetcher instance with test configuration."""
    return ImageFetcher([google_source], timeout=5)


def test_build_search_query(image_fetcher):
    """Test search query building."""
    query = image_fetcher._build_search_query("Fitbit Charge 5", "Fitbit")
    assert "Fitbit" in query
    assert "Fitbit Charge 5" in query


def test_build_search_query_adds_context(image_fetcher):
    """Test that search query adds context keywords when appropriate."""
    # Product without "watch" or "band" should get "wearable" added
    query = image_fetcher._build_search_query("Tracker Pro", "Samsung")
    assert "wearable" in query.lower()
    
    # Product with "watch" should not get "wearable" added
    query = image_fetcher._build_search_query("Galaxy Watch", "Samsung")
    assert query.count("wearable") == 0


def test_select_best_image_google_format(image_fetcher):
    """Test image selection from Google API format."""
    results = [
        {
            'link': 'https://example.com/image1.jpg',
            'title': 'Product Image 1',
            'image': {'width': 800, 'height': 600}
        },
        {
            'link': 'https://example.com/image2.jpg',
            'title': 'Product Image 2',
            'image': {'width': 1200, 'height': 900}  # Higher resolution
        },
        {
            'link': 'https://example.com/image3.jpg',
            'title': 'Product Image 3',
            'image': {'width': 400, 'height': 300}
        }
    ]
    
    best = image_fetcher._select_best_image(results, 'google')
    
    assert best is not None
    assert best['url'] == 'https://example.com/image2.jpg'
    assert best['width'] == 1200
    assert best['height'] == 900


def test_select_best_image_bing_format(image_fetcher):
    """Test image selection from Bing API format."""
    results = [
        {
            'contentUrl': 'https://example.com/image1.jpg',
            'name': 'Product Image 1',
            'width': 800,
            'height': 600
        },
        {
            'contentUrl': 'https://example.com/image2.jpg',
            'name': 'Product Image 2',
            'width': 1600,
            'height': 1200  # Higher resolution
        }
    ]
    
    best = image_fetcher._select_best_image(results, 'bing')
    
    assert best is not None
    assert best['url'] == 'https://example.com/image2.jpg'
    assert best['width'] == 1600
    assert best['height'] == 1200


def test_select_best_image_empty_results(image_fetcher):
    """Test image selection with empty results."""
    best = image_fetcher._select_best_image([], 'google')
    assert best is None


def test_select_best_image_invalid_results(image_fetcher):
    """Test image selection with invalid/malformed results."""
    results = [
        {'link': 'https://example.com/image1.jpg'},  # Missing dimensions
        {'image': {'width': 800, 'height': 600}},  # Missing URL
    ]
    
    best = image_fetcher._select_best_image(results, 'google')
    assert best is None


def test_create_placeholder_result(image_fetcher):
    """Test placeholder image creation."""
    result = image_fetcher._create_placeholder_result("Fitbit Charge 5", "Fitbit")
    
    assert isinstance(result, ImageResult)
    assert result.source == 'placeholder'
    assert "Fitbit" in result.alt_text
    assert "Fitbit Charge 5" in result.alt_text
    assert result.width == 400
    assert result.height == 400
    assert "placeholder" in result.url.lower()


@pytest.mark.asyncio
async def test_fetch_image_returns_placeholder_on_failure(google_source):
    """Test that fetch_image returns fallback image when all sources fail."""
    # Create fetcher with source that has no API key
    source_no_key = ImageSource(
        name="google_images",
        enabled=True,
        api_key=None,
        search_engine_id=None,
        endpoint="https://www.googleapis.com/customsearch/v1"
    )
    
    fetcher = ImageFetcher([source_no_key], timeout=5)
    result = await fetcher.fetch_image("Test Product", "Test Brand")
    
    assert result is not None
    # Should return either generic or placeholder image
    assert result.source in ['generic', 'placeholder']


@pytest.mark.asyncio
async def test_fetch_image_timeout_handling(google_source):
    """Test that fetch_image handles timeouts gracefully."""
    fetcher = ImageFetcher([google_source], timeout=0.001)  # Very short timeout
    
    with patch('aiohttp.ClientSession.get') as mock_get:
        # Simulate a slow response
        async def slow_response(*args, **kwargs):
            await asyncio.sleep(1)
            return AsyncMock()
        
        mock_get.return_value.__aenter__.return_value.json = slow_response
        
        result = await fetcher.fetch_image("Test Product", "Test Brand")
        
        # Should return placeholder after timeout
        assert result is not None
        assert result.source == 'placeholder'


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
