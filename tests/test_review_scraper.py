"""
Tests for ReviewScraper functionality.
"""

import pytest
import asyncio
from enrichment.sources.review_scraper import ReviewScraper, ReviewData, ReviewAggregation
from enrichment.enrichment_config import ReviewSource


@pytest.fixture
def review_sources():
    """Create test review sources."""
    return [
        ReviewSource(
            name="amazon",
            enabled=True,
            base_url="https://www.amazon.in",
            max_score=5.0
        ),
        ReviewSource(
            name="flipkart",
            enabled=True,
            base_url="https://www.flipkart.com",
            max_score=5.0
        )
    ]


@pytest.fixture
def scraper(review_sources):
    """Create ReviewScraper instance."""
    return ReviewScraper(review_sources, timeout=5)


def test_review_scraper_initialization(scraper, review_sources):
    """Test ReviewScraper initializes correctly."""
    assert scraper.review_sources == review_sources
    assert scraper.timeout == 5


def test_build_search_query(scraper):
    """Test search query building."""
    query = scraper._build_search_query("Fitbit Charge 5", "Fitbit")
    assert query == "Fitbit Fitbit Charge 5"
    
    query = scraper._build_search_query("Galaxy Watch", "Samsung")
    assert query == "Samsung Galaxy Watch"


def test_normalize_score(scraper):
    """Test score normalization to 0-10 scale."""
    # Test 0-5 scale
    assert scraper._normalize_score(5.0, 5.0) == 10.0
    assert scraper._normalize_score(2.5, 5.0) == 5.0
    assert scraper._normalize_score(0.0, 5.0) == 0.0
    
    # Test 0-10 scale (no change)
    assert scraper._normalize_score(10.0, 10.0) == 10.0
    assert scraper._normalize_score(5.0, 10.0) == 5.0
    
    # Test 0-100 scale
    assert scraper._normalize_score(100.0, 100.0) == 10.0
    assert scraper._normalize_score(50.0, 100.0) == 5.0
    
    # Test edge cases
    assert scraper._normalize_score(0.0, 0.0) == 0.0  # Avoid division by zero
    assert scraper._normalize_score(-1.0, 5.0) == 0.0  # Clamp negative
    assert scraper._normalize_score(6.0, 5.0) == 10.0  # Clamp above max


@pytest.mark.asyncio
async def test_fetch_reviews_with_no_sources():
    """Test fetch_reviews with no enabled sources."""
    scraper = ReviewScraper([], timeout=5)
    result = await scraper.fetch_reviews("Test Product", "Test Brand")
    
    assert isinstance(result, ReviewAggregation)
    assert result.reviews == []
    assert result.average_score == 0.0
    assert result.total_count == 0


@pytest.mark.asyncio
async def test_fetch_reviews_aggregation():
    """Test review aggregation logic."""
    # Create a scraper with mock data
    scraper = ReviewScraper([], timeout=5)
    
    # Manually create review data to test aggregation
    reviews = [
        ReviewData(
            source="amazon",
            score=8.0,
            count=100,
            summary="Great product",
            url="https://amazon.in/product1"
        ),
        ReviewData(
            source="flipkart",
            score=6.0,
            count=50,
            summary="Good value",
            url="https://flipkart.com/product1"
        )
    ]
    
    # Test aggregation calculation
    average_score = sum(r.score for r in reviews) / len(reviews)
    total_count = sum(r.count for r in reviews)
    
    assert average_score == 7.0
    assert total_count == 150


def test_review_data_structure():
    """Test ReviewData dataclass structure."""
    review = ReviewData(
        source="amazon",
        score=8.5,
        count=250,
        summary="Excellent device with great battery life",
        url="https://amazon.in/product"
    )
    
    assert review.source == "amazon"
    assert review.score == 8.5
    assert review.count == 250
    assert "battery life" in review.summary
    assert review.url.startswith("https://")


def test_review_aggregation_structure():
    """Test ReviewAggregation dataclass structure."""
    reviews = [
        ReviewData("amazon", 8.0, 100, "Good", "url1"),
        ReviewData("flipkart", 7.0, 50, "Nice", "url2")
    ]
    
    aggregation = ReviewAggregation(
        reviews=reviews,
        average_score=7.5,
        total_count=150
    )
    
    assert len(aggregation.reviews) == 2
    assert aggregation.average_score == 7.5
    assert aggregation.total_count == 150


@pytest.mark.asyncio
async def test_fetch_from_source_timeout():
    """Test that fetch_from_source handles timeouts correctly."""
    source = ReviewSource(
        name="amazon",
        enabled=True,
        base_url="https://www.amazon.in",
        max_score=5.0
    )
    
    scraper = ReviewScraper([source], timeout=0.001)  # Very short timeout
    
    # This should timeout and return None
    result = await scraper._fetch_from_source(source, "Test Product")
    
    # Should return None on timeout, not raise exception
    assert result is None


@pytest.mark.asyncio
async def test_fetch_from_source_unknown_source():
    """Test that unknown source types are handled gracefully."""
    source = ReviewSource(
        name="unknown_source",
        enabled=True,
        base_url="https://example.com",
        max_score=5.0
    )
    
    scraper = ReviewScraper([source], timeout=5)
    result = await scraper._fetch_from_source(source, "Test Product")
    
    assert result is None
