"""
Product Enrichment Module

This module provides functionality to enrich product recommendations with:
- Product images from external search APIs
- Aggregated reviews from multiple sources
- Purchase links from various retailers
"""

__version__ = "0.1.0"

from enrichment.enrichment_service import EnrichmentService
from enrichment.enrichment_config import EnrichmentConfig
from enrichment.cache.cache_adapter import CacheAdapter

__all__ = ['EnrichmentService', 'EnrichmentConfig', 'CacheAdapter']
