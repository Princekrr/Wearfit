"""
External source integrations for product enrichment.

This package contains modules for fetching data from external sources:
- Image search APIs
- Review websites
- Retailer APIs
"""

from enrichment.sources.image_fetcher import ImageFetcher, ImageResult
from enrichment.sources.review_scraper import ReviewScraper, ReviewData, ReviewAggregation
from enrichment.sources.link_generator import LinkGenerator, PurchaseLink

__all__ = [
    'ImageFetcher', 'ImageResult', 
    'ReviewScraper', 'ReviewData', 'ReviewAggregation',
    'LinkGenerator', 'PurchaseLink'
]
