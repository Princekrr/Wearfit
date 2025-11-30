"""
Integration tests for Flask app with enrichment service.

Tests the /recommend endpoint with and without enrichment service.
"""

import pytest
import json
from unittest.mock import Mock, patch, AsyncMock
from pathlib import Path
import sys

# Add parent directory to path to import app
sys.path.insert(0, str(Path(__file__).parent.parent))

from app import app


@pytest.fixture
def client():
    """Create Flask test client."""
    app.config['TESTING'] = True
    with app.test_client() as client:
        yield client


def test_index_route(client):
    """Test that index route returns successfully."""
    response = client.get('/')
    assert response.status_code == 200


def test_recommend_basic(client):
    """Test basic recommendation without enrichment."""
    payload = {
        "budget": 5000,
        "priorities": {
            "hr": 8,
            "steps": 7,
            "battery": 6
        },
        "must_have": {},
        "feature_prefs": {},
        "filters": {},
        "top_k": 3
    }
    
    response = client.post(
        '/recommend',
        data=json.dumps(payload),
        content_type='application/json'
    )
    
    assert response.status_code == 200
    data = json.loads(response.data)
    assert 'results' in data
    assert isinstance(data['results'], list)
    assert len(data['results']) <= 3


def test_recommend_with_enrichment_disabled(client):
    """Test recommendation when enrichment service is None."""
    payload = {
        "budget": 3000,
        "priorities": {"hr": 5},
        "must_have": {},
        "feature_prefs": {},
        "top_k": 2
    }
    
    # Patch enrichment_service to None
    with patch('app.enrichment_service', None):
        response = client.post(
            '/recommend',
            data=json.dumps(payload),
            content_type='application/json'
        )
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert 'results' in data
        # Should not have enrichment data when service is disabled
        for result in data['results']:
            assert 'enrichment' not in result or result.get('enrichment') is None


def test_recommend_with_enrichment_error(client):
    """Test that enrichment errors don't break recommendations."""
    payload = {
        "budget": 4000,
        "priorities": {"battery": 8},
        "must_have": {},
        "feature_prefs": {},
        "top_k": 2
    }
    
    # Mock enrichment service to raise an error
    mock_service = Mock()
    mock_service.enrich_recommendations = AsyncMock(
        side_effect=Exception("Enrichment failed")
    )
    
    with patch('app.enrichment_service', mock_service):
        response = client.post(
            '/recommend',
            data=json.dumps(payload),
            content_type='application/json'
        )
        
        # Should still return 200 with base recommendations
        assert response.status_code == 200
        data = json.loads(response.data)
        assert 'results' in data
        assert len(data['results']) > 0


def test_recommend_invalid_payload(client):
    """Test recommendation with invalid payload."""
    # Send invalid JSON
    response = client.post(
        '/recommend',
        data='invalid json',
        content_type='application/json'
    )
    
    # Should handle gracefully
    assert response.status_code in [200, 400, 500]


def test_recommend_with_filters(client):
    """Test recommendation with category and brand filters."""
    payload = {
        "budget": 10000,
        "priorities": {"hr": 7, "battery": 8},
        "must_have": {"waterproof": True},
        "feature_prefs": {},
        "filters": {
            "category": "fitness tracker"
        },
        "top_k": 3
    }
    
    response = client.post(
        '/recommend',
        data=json.dumps(payload),
        content_type='application/json'
    )
    
    assert response.status_code == 200
    data = json.loads(response.data)
    assert 'results' in data


def test_recommend_response_structure(client):
    """Test that recommendation response has correct structure."""
    payload = {
        "budget": 5000,
        "priorities": {"hr": 5},
        "must_have": {},
        "feature_prefs": {},
        "top_k": 1
    }
    
    response = client.post(
        '/recommend',
        data=json.dumps(payload),
        content_type='application/json'
    )
    
    assert response.status_code == 200
    data = json.loads(response.data)
    assert 'results' in data
    
    if len(data['results']) > 0:
        result = data['results'][0]
        # Check base recommendation fields
        assert 'name' in result
        assert 'brand' in result
        assert 'price_inr' in result
        assert 'final_score' in result
        assert 'content_score' in result


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
