"""
Tests for EnrichmentService orchestrator.

Tests the main enrichment service that coordinates image fetching,
review scraping, and link generation with caching and error handling.
"""

import pytest
import asyncio
import time
from unittest.mock import AsyncMock, MagicMock, patch
from pathlib import Path
import tempfile
import shutil

from enrichment.enrichment_service import EnrichmentService, EnrichmentStatus
from enrichment.enrichment_config import EnrichmentConfig, ImageSource, ReviewSource, Retailer
from enrichment.cache.cache_adapter import CacheAdapter
from enrichment.sources.image_fetcher import ImageResult
from enrichment.sources.review_scraper import ReviewData, ReviewAggregation
from enrichment.sources.link_generator import PurchaseLink


@pytest.fixture
def temp_cache_dir():
    """Create a temporary cache directory for testing."""
    temp_dir = tempfile.mkdtemp()
    yield temp_dir
    shutil.rmtree(temp_dir)


@pytest.fixture
def mock_config():
    """Create a mock enrichment configuration."""
    config = EnrichmentConfig(
        image_sources=[
            ImageSource(name="test_images", enabled=True, api_key="test_key")
        ],
        review_sources=[
            ReviewSource(name="test_reviews", enabled=True, base_url="http://test.com")
        ],
        retailers=[
            Retailer(name="test_retailer", enabled=True, base_url="http://test.com")
        ],
        timeout=5,
        max_parallel=10,
        cache_ttl=86400,
        overall_timeout=10
    )
    return config


@pytest.fixture
def cache_adapter(temp_cache_dir):
    """Create a cache adapter with temporary directory."""
    return CacheAdapter(backend="file", ttl=86400, cache_dir=temp_cache_dir)


@pytest.fixture
def enrichment_service(mock_config, cache_adapter):
    """Create an enrichment service instance."""
    return EnrichmentService(config=mock_config, cache=cache_adapter)


@pytest.mark.asyncio
async def test_enrichment_service_initialization(enrichment_service):
    """Test that enrichment service initializes correctly."""
    assert enrichment_service.config is not None
    assert enrichment_service.cache is not None
    assert enrichment_service.image_fetcher is not None
    assert enrichment_service.review_scraper is not None
    assert enrichment_service.link_generator is not None


@pytest.mark.asyncio
async def test_enrich_single_device_success(enrichment_service):
    """Test successful enrichment of a single device."""
    # Mock the component methods
    mock_image = ImageResult(
        url="http://example.com/image.jpg",
        alt_text="Test Device",
        source="test_images",
        width=800,
        height=600
    )
    
    mock_reviews = ReviewAggregation(
        reviews=[
            ReviewData(
                source="test_reviews",
                score=8.5,
                count=100,
                summary="Great device",
                url="http://test.com/reviews"
            )
        ],
        average_score=8.5,
        total_count=100
    )
    
    mock_links = [
        PurchaseLink(
            retailer="test_retailer",
            url="http://test.com/buy",
            price=5000.0,
            currency="INR",
            availability=True
        )
    ]
    
    # Patch the fetcher methods
    with patch.object(enrichment_service.image_fetcher, 'fetch_image', return_value=mock_image), \
         patch.object(enrichment_service.review_scraper, 'fetch_reviews', return_value=mock_reviews), \
         patch.object(enrichment_service.link_generator, 'generate_links', return_value=mock_links):
        
        device = {
            'name': 'Test Watch',
            'brand': 'TestBrand',
            'price_inr': 5000
        }
        
        enriched = await enrichment_service.enrich_single_device(device)
        
        # Verify enrichment structure
        assert 'enrichment' in enriched
        assert enriched['enrichment']['image'] is not None
        assert enriched['enrichment']['reviews'] is not None
        assert enriched['enrichment']['purchase_links'] is not None
        
        # Verify enrichment status
        status = enriched['enrichment']['enrichment_status']
        assert status['image_fetched'] is True
        assert status['reviews_fetched'] is True
        assert status['links_fetched'] is True
        assert len(status['errors']) == 0


@pytest.mark.asyncio
async def test_enrich_single_device_partial_failure(enrichment_service):
    """Test enrichment with partial component failures."""
    # Mock successful image fetch but failed reviews and links
    mock_image = ImageResult(
        url="http://example.com/image.jpg",
        alt_text="Test Device",
        source="test_images",
        width=800,
        height=600
    )
    
    # Patch methods - image succeeds, others fail
    with patch.object(enrichment_service.image_fetcher, 'fetch_image', return_value=mock_image), \
         patch.object(enrichment_service.review_scraper, 'fetch_reviews', 
                     return_value=ReviewAggregation(reviews=[], average_score=0, total_count=0)), \
         patch.object(enrichment_service.link_generator, 'generate_links', return_value=[]):
        
        device = {
            'name': 'Test Watch',
            'brand': 'TestBrand',
            'price_inr': 5000
        }
        
        enriched = await enrichment_service.enrich_single_device(device)
        
        # Verify partial enrichment
        assert enriched['enrichment']['image'] is not None
        assert enriched['enrichment']['reviews'] is None
        assert enriched['enrichment']['purchase_links'] is None
        
        # Verify status reflects partial failure
        status = enriched['enrichment']['enrichment_status']
        assert status['image_fetched'] is True
        assert status['reviews_fetched'] is False
        assert status['links_fetched'] is False
        assert len(status['errors']) > 0


@pytest.mark.asyncio
async def test_enrich_single_device_complete_failure(enrichment_service):
    """Test enrichment when all components fail."""
    # Patch all methods to return None/empty
    with patch.object(enrichment_service.image_fetcher, 'fetch_image', return_value=None), \
         patch.object(enrichment_service.review_scraper, 'fetch_reviews', 
                     return_value=ReviewAggregation(reviews=[], average_score=0, total_count=0)), \
         patch.object(enrichment_service.link_generator, 'generate_links', return_value=[]):
        
        device = {
            'name': 'Test Watch',
            'brand': 'TestBrand',
            'price_inr': 5000
        }
        
        enriched = await enrichment_service.enrich_single_device(device)
        
        # Verify all enrichment is None
        assert enriched['enrichment']['image'] is None
        assert enriched['enrichment']['reviews'] is None
        assert enriched['enrichment']['purchase_links'] is None
        
        # Verify status reflects complete failure
        status = enriched['enrichment']['enrichment_status']
        assert status['image_fetched'] is False
        assert status['reviews_fetched'] is False
        assert status['links_fetched'] is False
        assert len(status['errors']) > 0


@pytest.mark.asyncio
async def test_enrich_recommendations_batch(enrichment_service):
    """Test batch enrichment of multiple recommendations."""
    mock_image = ImageResult(
        url="http://example.com/image.jpg",
        alt_text="Test Device",
        source="test_images",
        width=800,
        height=600
    )
    
    mock_reviews = ReviewAggregation(
        reviews=[
            ReviewData(
                source="test_reviews",
                score=8.5,
                count=100,
                summary="Great device",
                url="http://test.com/reviews"
            )
        ],
        average_score=8.5,
        total_count=100
    )
    
    mock_links = [
        PurchaseLink(
            retailer="test_retailer",
            url="http://test.com/buy",
            price=5000.0,
            currency="INR",
            availability=True
        )
    ]
    
    with patch.object(enrichment_service.image_fetcher, 'fetch_image', return_value=mock_image), \
         patch.object(enrichment_service.review_scraper, 'fetch_reviews', return_value=mock_reviews), \
         patch.object(enrichment_service.link_generator, 'generate_links', return_value=mock_links):
        
        devices = [
            {'name': 'Watch 1', 'brand': 'Brand A', 'price_inr': 5000},
            {'name': 'Watch 2', 'brand': 'Brand B', 'price_inr': 6000},
            {'name': 'Watch 3', 'brand': 'Brand C', 'price_inr': 7000}
        ]
        
        enriched_list = await enrichment_service.enrich_recommendations(devices)
        
        # Verify all devices were enriched
        assert len(enriched_list) == 3
        for enriched in enriched_list:
            assert 'enrichment' in enriched
            assert enriched['enrichment']['image'] is not None


@pytest.mark.asyncio
async def test_enrich_single_device_uses_cache(enrichment_service):
    """Test that enrichment uses cached data when available."""
    device = {
        'name': 'Test Watch',
        'brand': 'TestBrand',
        'price_inr': 5000
    }
    
    # Create cached data
    cached_enrichment = {
        'image': {'url': 'http://cached.com/image.jpg', 'alt_text': 'Cached', 'source': 'cache'},
        'reviews': {'average_score': 9.0, 'total_count': 200, 'sources': []},
        'purchase_links': [{'retailer': 'cached', 'url': 'http://cached.com', 'price': 5000, 'currency': 'INR', 'availability': True}],
        'enrichment_status': {
            'image_fetched': True,
            'reviews_fetched': True,
            'links_fetched': True,
            'errors': []
        }
    }
    
    # Set cache
    cache_key = enrichment_service.cache.generate_key('Test Watch', 'TestBrand', 'full')
    await enrichment_service.cache.set(cache_key, cached_enrichment)
    
    # Mock methods should not be called if cache is used
    with patch.object(enrichment_service.image_fetcher, 'fetch_image') as mock_fetch:
        enriched = await enrichment_service.enrich_single_device(device)
        
        # Verify cached data was used
        assert enriched['enrichment']['image']['url'] == 'http://cached.com/image.jpg'
        
        # Verify fetch was not called
        mock_fetch.assert_not_called()


@pytest.mark.asyncio
async def test_enrich_single_device_missing_name_or_brand(enrichment_service):
    """Test enrichment fails gracefully when device is missing name or brand."""
    device = {'price_inr': 5000}  # Missing name and brand
    
    enriched = await enrichment_service.enrich_single_device(device)
    
    # Verify enrichment failed gracefully
    assert 'enrichment' in enriched
    assert enriched['enrichment']['image'] is None
    assert enriched['enrichment']['reviews'] is None
    assert enriched['enrichment']['purchase_links'] is None
    
    status = enriched['enrichment']['enrichment_status']
    assert status['image_fetched'] is False
    assert len(status['errors']) > 0


@pytest.mark.asyncio
async def test_enrich_recommendations_empty_list(enrichment_service):
    """Test enrichment with empty recommendations list."""
    result = await enrichment_service.enrich_recommendations([])
    assert result == []


@pytest.mark.asyncio
async def test_error_aggregation(enrichment_service):
    """Test that errors from different components are properly aggregated."""
    # Mock all components to raise exceptions
    with patch.object(enrichment_service.image_fetcher, 'fetch_image', 
                     side_effect=Exception("Image error")), \
         patch.object(enrichment_service.review_scraper, 'fetch_reviews', 
                     side_effect=Exception("Review error")), \
         patch.object(enrichment_service.link_generator, 'generate_links', 
                     side_effect=Exception("Link error")):
        
        device = {
            'name': 'Test Watch',
            'brand': 'TestBrand',
            'price_inr': 5000
        }
        
        enriched = await enrichment_service.enrich_single_device(device)
        
        # Verify errors were captured
        errors = enriched['enrichment']['enrichment_status']['errors']
        assert len(errors) == 3
        
        # Verify error details
        error_components = [e['component'] for e in errors]
        assert 'image_fetcher' in error_components
        assert 'review_scraper' in error_components
        assert 'link_generator' in error_components


@pytest.mark.asyncio
async def test_parallel_execution(enrichment_service):
    """Test that enrichment components execute in parallel."""
    # Create slow mock functions to verify parallel execution
    async def slow_fetch_image(*args, **kwargs):
        await asyncio.sleep(0.5)
        return ImageResult(
            url="http://example.com/image.jpg",
            alt_text="Test",
            source="test",
            width=800,
            height=600
        )
    
    async def slow_fetch_reviews(*args, **kwargs):
        await asyncio.sleep(0.5)
        return ReviewAggregation(
            reviews=[ReviewData(source="test", score=8.0, count=100, summary="Good", url="http://test.com")],
            average_score=8.0,
            total_count=100
        )
    
    async def slow_generate_links(*args, **kwargs):
        await asyncio.sleep(0.5)
        return [PurchaseLink(retailer="test", url="http://test.com", price=5000, currency="INR", availability=True)]
    
    with patch.object(enrichment_service.image_fetcher, 'fetch_image', side_effect=slow_fetch_image), \
         patch.object(enrichment_service.review_scraper, 'fetch_reviews', side_effect=slow_fetch_reviews), \
         patch.object(enrichment_service.link_generator, 'generate_links', side_effect=slow_generate_links):
        
        device = {'name': 'Test Watch', 'brand': 'TestBrand', 'price_inr': 5000}
        
        start_time = time.time()
        enriched = await enrichment_service.enrich_single_device(device)
        elapsed = time.time() - start_time
        
        # If parallel, should take ~0.5s. If sequential, would take ~1.5s
        # Allow some margin for overhead
        assert elapsed < 1.0, f"Parallel execution took too long: {elapsed}s"
        
        # Verify all components succeeded
        status = enriched['enrichment']['enrichment_status']
        assert status['image_fetched'] is True
        assert status['reviews_fetched'] is True
        assert status['links_fetched'] is True
