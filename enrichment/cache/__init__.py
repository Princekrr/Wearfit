"""
Caching layer for enrichment data.

This package provides caching functionality to store and retrieve
enrichment data with TTL support.
"""

from .cache_adapter import CacheAdapter

__all__ = ['CacheAdapter']
