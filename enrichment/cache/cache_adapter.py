"""
Cache adapter for enrichment data.

Provides a caching layer with TTL support for storing and retrieving
product enrichment data (images, reviews, purchase links).
"""

import json
import hashlib
import time
import logging
from pathlib import Path
from typing import Optional, Dict, Any
from datetime import datetime, timedelta

# Configure logging
logger = logging.getLogger(__name__)


class CacheAdapter:
    """
    Cache adapter with file-based backend for enrichment data.
    
    Supports TTL-based expiration and automatic cache key generation
    from product identifiers.
    """
    
    def __init__(self, backend: str = "file", ttl: int = 86400, cache_dir: str = ".cache"):
        """
        Initialize cache adapter.
        
        Args:
            backend: Cache backend type (currently only "file" is supported)
            ttl: Default time-to-live in seconds (default: 86400 = 24 hours)
            cache_dir: Directory for file-based cache storage
            
        Raises:
            ValueError: If backend is not supported
        """
        if backend != "file":
            raise ValueError(f"Unsupported cache backend: {backend}. Only 'file' is supported.")
        
        self.backend = backend
        self.default_ttl = ttl
        self.cache_dir = Path(cache_dir)
        
        # Create cache directory if it doesn't exist
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"CacheAdapter initialized with backend={backend}, ttl={ttl}s, dir={cache_dir}")
    
    async def get(self, key: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve cached enrichment data.
        
        Args:
            key: Cache key (typically generated from product identifiers)
            
        Returns:
            Cached data dictionary if found and not expired, None otherwise
        """
        cache_file = self._get_cache_file_path(key)
        
        if not cache_file.exists():
            logger.debug(f"Cache miss: key={key[:16]}... (file not found)")
            return None
        
        try:
            with open(cache_file, 'r', encoding='utf-8') as f:
                cache_entry = json.load(f)
            
            # Check if cache entry has expired
            if self._is_expired(cache_entry):
                # Remove expired cache file
                cache_file.unlink()
                logger.debug(f"Cache expired: key={key[:16]}... (removed)")
                return None
            
            logger.debug(f"Cache hit: key={key[:16]}...")
            return cache_entry.get('data')
        
        except (json.JSONDecodeError, KeyError, IOError) as e:
            # If cache file is corrupted or unreadable, remove it
            logger.warning(f"Cache read error for key={key[:16]}...: {e}")
            if cache_file.exists():
                cache_file.unlink()
            return None
    
    async def set(self, key: str, value: Dict[str, Any], ttl: Optional[int] = None):
        """
        Store enrichment data in cache with TTL.
        
        Args:
            key: Cache key (typically generated from product identifiers)
            value: Data to cache (must be JSON-serializable)
            ttl: Time-to-live in seconds (uses default_ttl if None)
        """
        cache_file = self._get_cache_file_path(key)
        
        # Use provided TTL or default
        effective_ttl = ttl if ttl is not None else self.default_ttl
        
        # Create cache entry with timestamp and TTL
        cache_entry = {
            'data': value,
            'timestamp': time.time(),
            'ttl': effective_ttl,
            'expires_at': time.time() + effective_ttl
        }
        
        try:
            with open(cache_file, 'w', encoding='utf-8') as f:
                json.dump(cache_entry, f, indent=2)
            logger.debug(f"Cache write: key={key[:16]}... (ttl={effective_ttl}s)")
        except IOError as e:
            # Log error but don't raise - cache failures shouldn't break enrichment
            logger.error(f"Failed to write cache file {cache_file}: {e}")
    
    def generate_key(self, product_name: str, brand: str, enrichment_type: str = "full") -> str:
        """
        Generate cache key from product identifiers.
        
        Creates a deterministic hash-based key from product name, brand,
        and enrichment type to ensure consistent cache lookups.
        
        Args:
            product_name: Name of the product/device
            brand: Brand/manufacturer name
            enrichment_type: Type of enrichment (e.g., "full", "image", "reviews", "links")
            
        Returns:
            Cache key string (hex digest of hash)
        """
        # Normalize inputs to lowercase and strip whitespace
        normalized_name = product_name.lower().strip()
        normalized_brand = brand.lower().strip()
        normalized_type = enrichment_type.lower().strip()
        
        # Create composite key
        composite = f"{normalized_brand}:{normalized_name}:{normalized_type}"
        
        # Generate SHA-256 hash
        hash_obj = hashlib.sha256(composite.encode('utf-8'))
        
        return hash_obj.hexdigest()
    
    def get_cache_timestamp(self, key: str) -> Optional[float]:
        """
        Get the timestamp when cache entry was created.
        
        Args:
            key: Cache key
            
        Returns:
            Unix timestamp (seconds since epoch) or None if not found
        """
        cache_file = self._get_cache_file_path(key)
        
        if not cache_file.exists():
            return None
        
        try:
            with open(cache_file, 'r', encoding='utf-8') as f:
                cache_entry = json.load(f)
            
            return cache_entry.get('timestamp')
        
        except (json.JSONDecodeError, KeyError, IOError):
            return None
    
    def is_cache_fresh(self, key: str, max_age_seconds: int) -> bool:
        """
        Check if cached data is fresh (younger than max_age_seconds).
        
        Args:
            key: Cache key
            max_age_seconds: Maximum age in seconds for cache to be considered fresh
            
        Returns:
            True if cache exists and is fresh, False otherwise
        """
        timestamp = self.get_cache_timestamp(key)
        
        if timestamp is None:
            return False
        
        age = time.time() - timestamp
        return age < max_age_seconds
    
    def _get_cache_file_path(self, key: str) -> Path:
        """
        Get file path for a cache key.
        
        Args:
            key: Cache key
            
        Returns:
            Path object for the cache file
        """
        return self.cache_dir / f"{key}.json"
    
    def _is_expired(self, cache_entry: Dict[str, Any]) -> bool:
        """
        Check if a cache entry has expired.
        
        Args:
            cache_entry: Cache entry dictionary with 'expires_at' field
            
        Returns:
            True if expired, False otherwise
        """
        expires_at = cache_entry.get('expires_at')
        
        if expires_at is None:
            # If no expiration time, consider it expired
            return True
        
        return time.time() > expires_at
    
    def clear_cache(self):
        """
        Clear all cached data by removing all cache files.
        
        Useful for testing or manual cache invalidation.
        """
        if self.cache_dir.exists():
            count = 0
            for cache_file in self.cache_dir.glob("*.json"):
                try:
                    cache_file.unlink()
                    count += 1
                except IOError as e:
                    logger.warning(f"Failed to delete cache file {cache_file}: {e}")
            logger.info(f"Cache cleared: {count} files removed")
    
    def get_cache_stats(self) -> Dict[str, Any]:
        """
        Get statistics about the cache.
        
        Returns:
            Dictionary with cache statistics (total entries, expired entries, etc.)
        """
        if not self.cache_dir.exists():
            return {
                'total_entries': 0,
                'expired_entries': 0,
                'valid_entries': 0,
                'total_size_bytes': 0
            }
        
        total = 0
        expired = 0
        valid = 0
        total_size = 0
        
        for cache_file in self.cache_dir.glob("*.json"):
            total += 1
            total_size += cache_file.stat().st_size
            
            try:
                with open(cache_file, 'r', encoding='utf-8') as f:
                    cache_entry = json.load(f)
                
                if self._is_expired(cache_entry):
                    expired += 1
                else:
                    valid += 1
            except (json.JSONDecodeError, KeyError, IOError):
                expired += 1
        
        return {
            'total_entries': total,
            'expired_entries': expired,
            'valid_entries': valid,
            'total_size_bytes': total_size
        }
