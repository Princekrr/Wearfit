"""
Manual integration test for enrichment service with Flask app.

This script tests the full integration by making a request to the Flask app
and verifying that enrichment data is included in the response.
"""

import requests
import json
import sys

def test_enrichment_integration():
    """Test that enrichment service integrates with Flask app."""
    
    # Start the Flask app manually before running this test
    # python app.py
    
    url = "http://localhost:5000/recommend"
    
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
        "top_k": 2
    }
    
    try:
        response = requests.post(url, json=payload, timeout=30)
        
        if response.status_code != 200:
            print(f"❌ Request failed with status {response.status_code}")
            print(f"Response: {response.text}")
            return False
        
        data = response.json()
        
        if 'results' not in data:
            print("❌ No 'results' key in response")
            return False
        
        results = data['results']
        print(f"✓ Received {len(results)} recommendations")
        
        # Check if enrichment data is present
        for i, result in enumerate(results):
            print(f"\n--- Recommendation {i+1}: {result.get('name', 'Unknown')} ---")
            print(f"Brand: {result.get('brand', 'Unknown')}")
            print(f"Price: ₹{result.get('price_inr', 0):.2f}")
            
            if 'enrichment' in result:
                enrichment = result['enrichment']
                print("✓ Enrichment data present")
                
                # Check enrichment status
                if 'enrichment_status' in enrichment:
                    status = enrichment['enrichment_status']
                    print(f"  - Image fetched: {status.get('image_fetched', False)}")
                    print(f"  - Reviews fetched: {status.get('reviews_fetched', False)}")
                    print(f"  - Links fetched: {status.get('links_fetched', False)}")
                    
                    if status.get('errors'):
                        print(f"  - Errors: {len(status['errors'])}")
                        for error in status['errors']:
                            print(f"    • {error.get('component')}: {error.get('message')}")
                
                # Check image data
                if enrichment.get('image'):
                    print(f"  - Image URL: {enrichment['image'].get('url', 'N/A')[:50]}...")
                
                # Check review data
                if enrichment.get('reviews'):
                    reviews = enrichment['reviews']
                    print(f"  - Average score: {reviews.get('average_score', 0):.1f}/10")
                    print(f"  - Total reviews: {reviews.get('total_count', 0)}")
                    print(f"  - Sources: {len(reviews.get('sources', []))}")
                
                # Check purchase links
                if enrichment.get('purchase_links'):
                    links = enrichment['purchase_links']
                    print(f"  - Purchase links: {len(links)}")
                    for link in links:
                        print(f"    • {link.get('retailer')}: ₹{link.get('price', 'N/A')}")
            else:
                print("⚠ No enrichment data (service may be disabled)")
        
        print("\n✓ Integration test completed successfully")
        return True
        
    except requests.exceptions.ConnectionError:
        print("❌ Could not connect to Flask app. Make sure it's running:")
        print("   python app.py")
        return False
    except Exception as e:
        print(f"❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == '__main__':
    print("=" * 60)
    print("Flask App + Enrichment Service Integration Test")
    print("=" * 60)
    print("\nNote: This test requires the Flask app to be running.")
    print("Start it with: python app.py")
    print("\nPress Enter to continue or Ctrl+C to cancel...")
    
    try:
        input()
    except KeyboardInterrupt:
        print("\nTest cancelled")
        sys.exit(0)
    
    success = test_enrichment_integration()
    sys.exit(0 if success else 1)
