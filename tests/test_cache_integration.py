"""
Integration test for CacheAdapter with enrichment data.

Demonstrates cache adapter working with realistic product enrichment scenarios.
"""

import asyncio
import time
import tempfile
from pathlib import Path

# Import the CacheAdapter
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from enrichment.cache import CacheAdapter


def test_enrichment_data_caching():
    """Test caching complete enrichment data for a product."""
    with tempfile.TemporaryDirectory() as tmpdir:
        cache = CacheAdapter(backend="file", ttl=86400, cache_dir=tmpdir)
        
        # Simulate enrichment data for a wearable device
        product_name = "Fitbit Charge 5"
        brand = "Fitbit"
        
        enrichment_data = {
            "image": {
                "url": "https://example.com/fitbit-charge-5.jpg",
                "alt_text": "Fitbit Charge 5",
                "source": "google_images",
                "width": 1200,
                "height": 800
            },
            "reviews": {
                "average_score": 8.5,
                "total_count": 1523,
                "sources": [
                    {
                        "source": "amazon",
                        "score": 8.4,
                        "count": 892,
                        "summary": "Great fitness tracker with accurate heart rate monitoring",
                        "url": "https://amazon.in/fitbit-charge-5"
                    },
                    {
                        "source": "flipkart",
                        "score": 8.6,
                        "count": 631,
                        "summary": "Excellent battery life and sleep tracking features",
                        "url": "https://flipkart.com/fitbit-charge-5"
                    }
                ]
            },
            "purchase_links": [
                {
                    "retailer": "amazon",
                    "url": "https://amazon.in/fitbit-charge-5/buy",
                    "price": 12999.0,
                    "currency": "INR",
                    "availability": True
                },
                {
                    "retailer": "flipkart",
                    "url": "https://flipkart.com/fitbit-charge-5/buy",
                    "price": 12799.0,
                    "currency": "INR",
                    "availability": True
                }
            ],
            "enrichment_status": {
                "image_fetched": True,
                "reviews_fetched": True,
                "links_fetched": True,
                "errors": []
            }
        }
        
        # Generate cache key
        cache_key = cache.generate_key(product_name, brand, "full")
        
        # Store enrichment data
        asyncio.run(cache.set(cache_key, enrichment_data))
        
        # Retrieve and verify
        retrieved = asyncio.run(cache.get(cache_key))
        
        assert retrieved is not None
        assert retrieved["image"]["url"] == enrichment_data["image"]["url"]
        assert retrieved["reviews"]["average_score"] == 8.5
        assert len(retrieved["purchase_links"]) == 2
        assert retrieved["enrichment_status"]["image_fetched"] is True
        
        print("✓ Enrichment data cached and retrieved successfully")


def test_partial_enrichment_caching():
    """Test caching partial enrichment data when some sources fail."""
    with tempfile.TemporaryDirectory() as tmpdir:
        cache = CacheAdapter(backend="file", ttl=86400, cache_dir=tmpdir)
        
        product_name = "Apple Watch Series 8"
        brand = "Apple"
        
        # Simulate partial enrichment (image failed, but reviews and links succeeded)
        partial_data = {
            "image": None,
            "reviews": {
                "average_score": 9.2,
                "total_count": 2341,
                "sources": [
                    {
                        "source": "amazon",
                        "score": 9.1,
                        "count": 1456,
                        "summary": "Premium smartwatch with excellent health features",
                        "url": "https://amazon.in/apple-watch-8"
                    }
                ]
            },
            "purchase_links": [
                {
                    "retailer": "amazon",
                    "url": "https://amazon.in/apple-watch-8/buy",
                    "price": 45900.0,
                    "currency": "INR",
                    "availability": True
                }
            ],
            "enrichment_status": {
                "image_fetched": False,
                "reviews_fetched": True,
                "links_fetched": True,
                "errors": ["Image API timeout after 5s"]
            }
        }
        
        cache_key = cache.generate_key(product_name, brand, "full")
        asyncio.run(cache.set(cache_key, partial_data))
        
        retrieved = asyncio.run(cache.get(cache_key))
        
        assert retrieved is not None
        assert retrieved["image"] is None
        assert retrieved["reviews"]["average_score"] == 9.2
        assert retrieved["enrichment_status"]["image_fetched"] is False
        assert len(retrieved["enrichment_status"]["errors"]) == 1
        
        print("✓ Partial enrichment data cached correctly")


def test_review_cache_freshness_requirement():
    """Test that review cache freshness is tracked (Requirement 2.5)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # 24 hours = 86400 seconds
        cache = CacheAdapter(backend="file", ttl=86400, cache_dir=tmpdir)
        
        product_name = "Garmin Forerunner 255"
        brand = "Garmin"
        
        review_data = {
            "reviews": {
                "average_score": 8.8,
                "total_count": 456,
                "sources": [
                    {
                        "source": "amazon",
                        "score": 8.8,
                        "count": 456,
                        "summary": "Excellent GPS accuracy for runners",
                        "url": "https://amazon.in/garmin-forerunner-255"
                    }
                ]
            }
        }
        
        cache_key = cache.generate_key(product_name, brand, "reviews")
        asyncio.run(cache.set(cache_key, review_data))
        
        # Check freshness immediately - should be fresh
        assert cache.is_cache_fresh(cache_key, max_age_seconds=86400)
        
        # Get timestamp
        timestamp = cache.get_cache_timestamp(cache_key)
        assert timestamp is not None
        
        # Verify age calculation
        age = time.time() - timestamp
        assert age < 1  # Should be less than 1 second old
        
        print("✓ Review cache freshness tracking works (Requirement 2.5)")


def test_different_enrichment_types():
    """Test caching different types of enrichment separately."""
    with tempfile.TemporaryDirectory() as tmpdir:
        cache = CacheAdapter(backend="file", ttl=86400, cache_dir=tmpdir)
        
        product_name = "Samsung Galaxy Watch 5"
        brand = "Samsung"
        
        # Cache different enrichment types separately
        image_data = {"url": "https://example.com/samsung-watch-5.jpg"}
        review_data = {"average_score": 8.3, "total_count": 789}
        link_data = [{"retailer": "amazon", "price": 27999.0}]
        
        # Generate different keys for different enrichment types
        image_key = cache.generate_key(product_name, brand, "image")
        review_key = cache.generate_key(product_name, brand, "reviews")
        link_key = cache.generate_key(product_name, brand, "links")
        
        # All keys should be different
        assert image_key != review_key
        assert review_key != link_key
        assert image_key != link_key
        
        # Cache each type
        asyncio.run(cache.set(image_key, image_data))
        asyncio.run(cache.set(review_key, review_data))
        asyncio.run(cache.set(link_key, link_data))
        
        # Retrieve and verify each type
        assert asyncio.run(cache.get(image_key)) == image_data
        assert asyncio.run(cache.get(review_key)) == review_data
        assert asyncio.run(cache.get(link_key)) == link_data
        
        print("✓ Different enrichment types cached separately")


if __name__ == "__main__":
    print("Running cache integration tests...\n")
    
    test_enrichment_data_caching()
    test_partial_enrichment_caching()
    test_review_cache_freshness_requirement()
    test_different_enrichment_types()
    
    print("\nAll integration tests passed! ✓")
