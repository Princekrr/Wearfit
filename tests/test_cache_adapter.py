"""
Unit tests for CacheAdapter.

Tests cache functionality including get/set operations, TTL expiration,
key generation, and cache freshness tracking.
"""

import asyncio
import time
import tempfile
import shutil
from pathlib import Path

# Import the CacheAdapter
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from enrichment.cache import CacheAdapter


def test_cache_initialization():
    """Test that cache adapter initializes correctly."""
    with tempfile.TemporaryDirectory() as tmpdir:
        cache = CacheAdapter(backend="file", ttl=3600, cache_dir=tmpdir)
        
        assert cache.backend == "file"
        assert cache.default_ttl == 3600
        assert cache.cache_dir.exists()


def test_cache_set_and_get():
    """Test basic cache set and get operations."""
    with tempfile.TemporaryDirectory() as tmpdir:
        cache = CacheAdapter(backend="file", ttl=3600, cache_dir=tmpdir)
        
        # Set cache data
        key = "test_key"
        data = {"product": "Fitbit Charge 5", "brand": "Fitbit", "price": 12999}
        
        asyncio.run(cache.set(key, data))
        
        # Get cache data
        retrieved = asyncio.run(cache.get(key))
        
        assert retrieved is not None
        assert retrieved == data


def test_cache_key_generation():
    """Test cache key generation from product identifiers."""
    with tempfile.TemporaryDirectory() as tmpdir:
        cache = CacheAdapter(backend="file", cache_dir=tmpdir)
        
        # Generate keys
        key1 = cache.generate_key("Fitbit Charge 5", "Fitbit", "full")
        key2 = cache.generate_key("Fitbit Charge 5", "Fitbit", "full")
        key3 = cache.generate_key("Apple Watch Series 8", "Apple", "full")
        
        # Same inputs should generate same key
        assert key1 == key2
        
        # Different inputs should generate different keys
        assert key1 != key3
        
        # Keys should be deterministic and consistent
        assert len(key1) == 64  # SHA-256 hex digest length


def test_cache_key_normalization():
    """Test that cache keys are normalized (case-insensitive, whitespace-trimmed)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        cache = CacheAdapter(backend="file", cache_dir=tmpdir)
        
        # These should all generate the same key
        key1 = cache.generate_key("Fitbit Charge 5", "Fitbit", "full")
        key2 = cache.generate_key("FITBIT CHARGE 5", "FITBIT", "FULL")
        key3 = cache.generate_key("  fitbit charge 5  ", "  fitbit  ", "  full  ")
        
        assert key1 == key2 == key3


def test_cache_ttl_expiration():
    """Test that cache entries expire after TTL."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Use very short TTL for testing
        cache = CacheAdapter(backend="file", ttl=1, cache_dir=tmpdir)
        
        key = "test_key"
        data = {"test": "data"}
        
        # Set cache data
        asyncio.run(cache.set(key, data))
        
        # Should be retrievable immediately
        retrieved = asyncio.run(cache.get(key))
        assert retrieved == data
        
        # Wait for expiration
        time.sleep(1.5)
        
        # Should be None after expiration
        retrieved = asyncio.run(cache.get(key))
        assert retrieved is None


def test_cache_custom_ttl():
    """Test setting cache with custom TTL."""
    with tempfile.TemporaryDirectory() as tmpdir:
        cache = CacheAdapter(backend="file", ttl=3600, cache_dir=tmpdir)
        
        key = "test_key"
        data = {"test": "data"}
        
        # Set with custom short TTL
        asyncio.run(cache.set(key, data, ttl=1))
        
        # Should be retrievable immediately
        retrieved = asyncio.run(cache.get(key))
        assert retrieved == data
        
        # Wait for expiration
        time.sleep(1.5)
        
        # Should be None after expiration
        retrieved = asyncio.run(cache.get(key))
        assert retrieved is None


def test_cache_timestamp_tracking():
    """Test that cache tracks timestamps correctly."""
    with tempfile.TemporaryDirectory() as tmpdir:
        cache = CacheAdapter(backend="file", ttl=3600, cache_dir=tmpdir)
        
        key = "test_key"
        data = {"test": "data"}
        
        before_time = time.time()
        asyncio.run(cache.set(key, data))
        after_time = time.time()
        
        timestamp = cache.get_cache_timestamp(key)
        
        assert timestamp is not None
        assert before_time <= timestamp <= after_time


def test_cache_freshness_check():
    """Test cache freshness checking."""
    with tempfile.TemporaryDirectory() as tmpdir:
        cache = CacheAdapter(backend="file", ttl=3600, cache_dir=tmpdir)
        
        key = "test_key"
        data = {"test": "data"}
        
        asyncio.run(cache.set(key, data))
        
        # Should be fresh within 1 second
        assert cache.is_cache_fresh(key, max_age_seconds=1)
        
        # Wait a bit
        time.sleep(1.5)
        
        # Should not be fresh for 1 second max age
        assert not cache.is_cache_fresh(key, max_age_seconds=1)
        
        # But should still be fresh for longer max age
        assert cache.is_cache_fresh(key, max_age_seconds=10)


def test_cache_missing_key():
    """Test behavior when requesting non-existent cache key."""
    with tempfile.TemporaryDirectory() as tmpdir:
        cache = CacheAdapter(backend="file", ttl=3600, cache_dir=tmpdir)
        
        # Get non-existent key
        retrieved = asyncio.run(cache.get("nonexistent_key"))
        
        assert retrieved is None
        
        # Timestamp should also be None
        timestamp = cache.get_cache_timestamp("nonexistent_key")
        assert timestamp is None
        
        # Freshness check should return False
        assert not cache.is_cache_fresh("nonexistent_key", max_age_seconds=100)


def test_cache_clear():
    """Test clearing all cache entries."""
    with tempfile.TemporaryDirectory() as tmpdir:
        cache = CacheAdapter(backend="file", ttl=3600, cache_dir=tmpdir)
        
        # Add multiple cache entries
        asyncio.run(cache.set("key1", {"data": 1}))
        asyncio.run(cache.set("key2", {"data": 2}))
        asyncio.run(cache.set("key3", {"data": 3}))
        
        # Verify they exist
        assert asyncio.run(cache.get("key1")) is not None
        assert asyncio.run(cache.get("key2")) is not None
        assert asyncio.run(cache.get("key3")) is not None
        
        # Clear cache
        cache.clear_cache()
        
        # All should be None now
        assert asyncio.run(cache.get("key1")) is None
        assert asyncio.run(cache.get("key2")) is None
        assert asyncio.run(cache.get("key3")) is None


def test_cache_stats():
    """Test cache statistics reporting."""
    with tempfile.TemporaryDirectory() as tmpdir:
        cache = CacheAdapter(backend="file", ttl=2, cache_dir=tmpdir)
        
        # Initially empty
        stats = cache.get_cache_stats()
        assert stats['total_entries'] == 0
        assert stats['valid_entries'] == 0
        assert stats['expired_entries'] == 0
        
        # Add some entries
        asyncio.run(cache.set("key1", {"data": 1}))
        asyncio.run(cache.set("key2", {"data": 2}))
        
        stats = cache.get_cache_stats()
        assert stats['total_entries'] == 2
        assert stats['valid_entries'] == 2
        assert stats['expired_entries'] == 0
        assert stats['total_size_bytes'] > 0
        
        # Wait for expiration
        time.sleep(2.5)
        
        stats = cache.get_cache_stats()
        assert stats['total_entries'] == 2
        assert stats['valid_entries'] == 0
        assert stats['expired_entries'] == 2


def test_unsupported_backend():
    """Test that unsupported backends raise ValueError."""
    with tempfile.TemporaryDirectory() as tmpdir:
        try:
            cache = CacheAdapter(backend="redis", cache_dir=tmpdir)
            assert False, "Should have raised ValueError"
        except ValueError as e:
            assert "Unsupported cache backend" in str(e)


if __name__ == "__main__":
    # Run all tests
    print("Running cache adapter tests...")
    
    test_cache_initialization()
    print("✓ Cache initialization")
    
    test_cache_set_and_get()
    print("✓ Cache set and get")
    
    test_cache_key_generation()
    print("✓ Cache key generation")
    
    test_cache_key_normalization()
    print("✓ Cache key normalization")
    
    test_cache_ttl_expiration()
    print("✓ Cache TTL expiration")
    
    test_cache_custom_ttl()
    print("✓ Cache custom TTL")
    
    test_cache_timestamp_tracking()
    print("✓ Cache timestamp tracking")
    
    test_cache_freshness_check()
    print("✓ Cache freshness check")
    
    test_cache_missing_key()
    print("✓ Cache missing key")
    
    test_cache_clear()
    print("✓ Cache clear")
    
    test_cache_stats()
    print("✓ Cache stats")
    
    test_unsupported_backend()
    print("✓ Unsupported backend")
    
    print("\nAll tests passed! ✓")
