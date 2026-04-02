#!/usr/bin/env python3
"""
eBay Sales History Scraper - Ultra-Simplified Version

Retrieves both active listings and sold item data from eBay using their REST APIs.

Usage:
    # Get active listings only (default)
    python3 ebay_scraper.py "macbook pro m2"
    
    # Get sold items only
    python3 ebay_scraper.py --sold "macbook pro m2"
    
    # Get both active and sold items
    python3 ebay_scraper.py --all "macbook pro m2"
"""

import os
import sys
import base64
import json
import datetime
import argparse
import csv
import requests
import pandas as pd

# Constants
CONFIG_FILENAME = "ebay-config.yaml"
API_ENDPOINTS = {
    'production': {
        'oauth': "https://api.ebay.com/identity/v1/oauth2/token",
        'marketplace_insights': "https://api.ebay.com/buy/marketplace-insights/v1_beta/item_sales/search",
        'browse': "https://api.ebay.com/buy/browse/v1/item_summary/search"
    },
    'sandbox': {
        'oauth': "https://api.sandbox.ebay.com/identity/v1/oauth2/token",
        'marketplace_insights': "https://api.sandbox.ebay.com/buy/marketplace-insights/v1_beta/item_sales/search",
        'browse': "https://api.sandbox.ebay.com/buy/browse/v1/item_summary/search"
    }
}

class EbayApiClient:
    def __init__(self, config_path=CONFIG_FILENAME, sandbox=False, debug=False):
        self.debug = debug
        self.environment = 'sandbox' if sandbox else 'production'
        self.endpoints = API_ENDPOINTS[self.environment]
        self.client_id, self.client_secret = self._load_config(config_path)
        self.access_token = None
        
        if self.debug:
            print(f"Debug: Using {self.environment} environment")
    
    def _load_config(self, config_path):
        """Load eBay API credentials from config file."""
        try:
            try:
                import yaml
                with open(config_path, 'r') as f:
                    config = yaml.safe_load(f)
            except ImportError:
                import json
                with open(config_path, 'r') as f:
                    config = json.load(f)
            
            if 'api.ebay.com' in config:
                credentials = config['api.ebay.com']
                return credentials.get('appid'), credentials.get('certid')
            else:
                print(f"Error: Missing 'api.ebay.com' section in config file")
                return None, None
        except FileNotFoundError:
            print(f"Error: Config file '{config_path}' not found")
            return None, None
        except Exception as e:
            print(f"Error loading config: {e}")
            return None, None
    
    def authenticate(self):
        """Get OAuth token using client credentials flow."""
        if not self.client_id or not self.client_secret:
            print("Error: Client ID and Client Secret are required for OAuth")
            return False
        
        # Encode credentials for Basic auth
        auth_string = f"{self.client_id}:{self.client_secret}"
        encoded_auth = base64.b64encode(auth_string.encode('utf-8')).decode('utf-8')
        
        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
            "Authorization": f"Basic {encoded_auth}"
        }
        data = {
            "grant_type": "client_credentials",
            "scope": "https://api.ebay.com/oauth/api_scope"
        }
        
        try:
            print("Requesting OAuth token...")
            response = self._make_request(
                'POST', 
                self.endpoints['oauth'], 
                headers=headers, 
                data=data
            )
            
            if not response:
                return False
            
            self.access_token = response.get('access_token')
            expires_in = response.get('expires_in', 7200)
            
            print(f"Successfully obtained OAuth token (expires in {expires_in} seconds)")
            return True
        except Exception as e:
            print(f"Error getting OAuth token: {e}")
            return False
    
    def _make_request(self, method, url, headers=None, params=None, data=None):
        """Make an API request and handle common error cases."""
        try:
            if self.debug:
                print(f"Debug: Making {method} request to {url}")
                if params:
                    print(f"Debug: Parameters: {params}")
            
            response = requests.request(
                method=method,
                url=url,
                headers=headers,
                params=params,
                data=data
            )
            
            if response.status_code == 200:
                return response.json()
            elif response.status_code == 403:
                print(f"Error: Access forbidden (403). API access might be restricted.")
                print(f"Response: {response.text}")
                return None
            else:
                print(f"Error: API request failed with status {response.status_code}")
                print(f"Response: {response.text}")
                return None
        except Exception as e:
            print(f"Error making request: {e}")
            return None
    
    def _get_api_headers(self):
        """Get standard headers for eBay API requests."""
        return {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json",
            "X-EBAY-C-MARKETPLACE-ID": "EBAY_US"
        }
    
    def search_active_items(self, keyword, limit=100, offset=0):
        """Search for active listings only."""
        if not self.access_token:
            print("Error: Authentication required. Call authenticate() first.")
            return None
        
        params = {
            "q": keyword,
            "filter": "buyingOptions:{FIXED_PRICE|AUCTION}",  # Only active listings
            "limit": limit,
            "offset": offset
        }
        
        print(f"Searching for active items: '{keyword}'")
        response = self._make_request(
            'GET',
            self.endpoints['browse'],
            headers=self._get_api_headers(),
            params=params
        )
        
        if not response:
            return None
        
        items = self._parse_browse_api_response(response, is_active=True)
        
        if self.debug:
            print(f"Debug: Found {len(items)} active items")
        
        return items
    
    def search_sold_items(self, keyword, limit=100, offset=0):
        """Search for sold items, first try Marketplace Insights, then Browse API."""
        if not self.access_token:
            print("Error: Authentication required. Call authenticate() first.")
            return None
        
        # Try Marketplace Insights API first
        print(f"Searching for sold items using Marketplace Insights API: '{keyword}'")
        params = {
            "q": keyword,
            "limit": limit,
            "offset": offset
        }
        
        response = self._make_request(
            'GET',
            self.endpoints['marketplace_insights'],
            headers=self._get_api_headers(),
            params=params
        )
        
        if response:
            items = self._parse_marketplace_insights_response(response)
            if items:
                return items
        
        # Fall back to Browse API if Marketplace Insights fails
        print("Falling back to Browse API...")
        params = {
            "q": keyword,
            "filter": "soldItems:true",  # Critical filter for sold items
            "limit": limit,
            "offset": offset
        }
        
        response = self._make_request(
            'GET',
            self.endpoints['browse'],
            headers=self._get_api_headers(),
            params=params
        )
        
        if not response:
            return None
        
        items = self._parse_browse_api_response(response, is_active=False)
        
        if self.debug:
            if len(items) == 0:
                print("Debug: No sold items found. The 'soldItems:true' filter may not be supported for your eBay API access level.")
        
        return items
    
    def _parse_marketplace_insights_response(self, response_data):
        """Parse response from Marketplace Insights API."""
        if not response_data:
            return []
        
        try:
            items = response_data.get('itemSales', [])
            total = response_data.get('total', 0)
            
            print(f"Found {len(items)} sold items (total available: {total})")
            
            results = []
            for item in items:
                item_data = {
                    'ItemID': item.get('itemId', 'N/A'),
                    'Title': item.get('title', 'N/A'),
                    'LastSoldPrice': item.get('lastSoldPrice', {}).get('value', 'N/A'),
                    'Price': item.get('lastSoldPrice', {}).get('value', 'N/A'),  # For consistency
                    'Currency': item.get('lastSoldPrice', {}).get('currency', 'USD'),
                    'LastSoldDate': item.get('lastSoldDate', 'N/A'),
                    'TotalSoldQuantity': item.get('totalSoldQuantity', 0),
                    'BuyingOptions': ', '.join(item.get('buyingOptions', [])),
                    'Condition': item.get('condition', 'N/A'),
                    'URL': item.get('itemWebUrl', 'N/A'),
                    'ImageURL': item.get('image', {}).get('imageUrl', 'N/A'),
                    'ItemStatus': 'Sold'
                }
                
                if self._is_valid_sold_item(item_data):
                    results.append(item_data)
            
            return results
        except Exception as e:
            print(f"Error parsing Marketplace Insights response: {e}")
            return []
    
    def _parse_browse_api_response(self, response_data, is_active=True):
        """Parse response from Browse API."""
        if not response_data:
            return []
        
        try:
            items = response_data.get('itemSummaries', [])
            total = response_data.get('total', 0)
            
            status_type = "active" if is_active else "sold"
            print(f"Found {len(items)} {status_type} items (total available: {total})")
            
            results = []
            for item in items:
                item_data = {
                    'ItemID': item.get('itemId', 'N/A'),
                    'Title': item.get('title', 'N/A'),
                    'Price': item.get('price', {}).get('value', 'N/A'),
                    'Currency': item.get('price', {}).get('currency', 'USD'),
                    'BuyingOptions': ', '.join(item.get('buyingOptions', [])),
                    'Condition': item.get('condition', 'N/A'),
                    'URL': item.get('itemWebUrl', 'N/A'),
                    'ImageURL': item.get('image', {}).get('imageUrl', 'N/A'),
                    'ItemStatus': 'Active' if is_active else 'Sold'
                }
                
                # Validate item based on its status
                if is_active and self._is_valid_active_item(item_data):
                    results.append(item_data)
                elif not is_active and self._is_valid_sold_item(item_data):
                    results.append(item_data)
            
            return results
        except Exception as e:
            print(f"Error parsing Browse API response: {e}")
            return []
    
    def _is_valid_active_item(self, item):
        """Verify if an item is truly an active listing."""
        buying_options = item.get('BuyingOptions', '')
        return 'FIXED_PRICE' in buying_options or 'AUCTION' in buying_options
    
    def _is_valid_sold_item(self, item):
        """Verify if an item is truly a sold item."""
        has_sold_date = 'LastSoldDate' in item and item['LastSoldDate'] != 'N/A'
        has_price = 'Price' in item and item['Price'] != 'N/A'
        return has_sold_date or has_price

def save_to_csv(items, keyword, item_type):
    """Save items to a CSV file."""
    if not items:
        print("No items to save")
        return None
    
    # Create filename
    safe_keyword = keyword.replace(' ', '_').replace('/', '_').replace('\\', '_')
    timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    filename = f"{safe_keyword}_{item_type}_{timestamp}.csv"
    
    try:
        df = pd.DataFrame(items)
        df.to_csv(filename, index=False, quoting=csv.QUOTE_NONNUMERIC)
        print(f"Successfully saved {len(items)} items to {filename}")
        return filename
    except Exception as e:
        print(f"Error saving to CSV: {e}")
        return None

def get_items_for_keyword(client, keyword, item_type, pages=1, limit=100):
    """Get multiple pages of items for a keyword."""
    all_items = []
    
    # First page
    if item_type == 'active':
        items = client.search_active_items(keyword, limit)
    else:  # sold
        items = client.search_sold_items(keyword, limit)
    
    if not items:
        return []
    
    all_items.extend(items)
    
    # Get additional pages if requested
    if pages > 1 and len(items) > 0:
        for page in range(2, pages + 1):
            offset = (page - 1) * limit
            print(f"Fetching page {page} of {pages} (offset: {offset})...")
            
            if item_type == 'active':
                more_items = client.search_active_items(keyword, limit, offset)
            else:  # sold
                more_items = client.search_sold_items(keyword, limit, offset)
            
            if more_items:
                all_items.extend(more_items)
            else:
                break
    
    return all_items

def main():
    # Parse arguments
    parser = argparse.ArgumentParser(description='eBay Sales History Scraper - Ultra-Simplified Version')
    parser.add_argument('items', nargs='+', help='Item(s) to search for')
    parser.add_argument('--config', default=CONFIG_FILENAME, help='Path to config file')
    parser.add_argument('--clientid', help='Override client ID from config file')
    parser.add_argument('--clientsecret', help='Override client secret from config file')
    parser.add_argument('--pages', type=int, default=1, help='Number of pages to retrieve')
    parser.add_argument('--limit', type=int, default=100, help='Items per page (max 100)')
    parser.add_argument('--debug', action='store_true', help='Show debug information')
    parser.add_argument('--sandbox', action='store_true', help='Use eBay Sandbox environment')
    
    # Create a mutually exclusive group for listing type
    listing_type = parser.add_mutually_exclusive_group()
    listing_type.add_argument('--active', action='store_true', help='Get active listings only')
    listing_type.add_argument('--sold', action='store_true', help='Get sold/completed items only')
    listing_type.add_argument('--all', action='store_true', help='Get both active and sold items')
    
    args = parser.parse_args()
    
    # Create eBay API client
    client = EbayApiClient(
        config_path=args.config,
        sandbox=args.sandbox,
        debug=args.debug
    )
    
    # Override credentials if provided
    if args.clientid and args.clientsecret:
        client.client_id = args.clientid
        client.client_secret = args.clientsecret
        print("Using credentials from command line arguments")
    
    # Authenticate
    if not client.authenticate():
        print("Authentication failed. Cannot proceed.")
        return 1
    
    # Determine which types of items to get
    get_active = args.active or (not args.sold and not args.all)  # Default to active
    get_sold = args.sold or args.all
    
    if args.debug:
        print(f"Debug: Retrieving active items: {get_active}")
        print(f"Debug: Retrieving sold items: {get_sold}")
    
    # Process each item
    success = False
    for item in args.items:
        # Get active items if requested
        if get_active:
            print(f"\n=== Getting Active Listings for '{item}' ===")
            active_items = get_items_for_keyword(client, item, 'active', args.pages, args.limit)
            
            if active_items:
                filename = save_to_csv(active_items, item, "active")
                if filename:
                    print(f"\nCompleted search for active '{item}'")
                    print(f"Total active items found: {len(active_items)}")
                    print(f"Data saved to: {filename}")
                    success = True
            else:
                print(f"No active items found for '{item}'")
        
        # Get sold items if requested
        if get_sold:
            print(f"\n=== Getting Sold Items for '{item}' ===")
            sold_items = get_items_for_keyword(client, item, 'sold', args.pages, args.limit)
            
            if sold_items:
                filename = save_to_csv(sold_items, item, "sold")
                if filename:
                    print(f"\nCompleted search for sold '{item}'")
                    print(f"Total sold items found: {len(sold_items)}")
                    print(f"Data saved to: {filename}")
                    success = True
            else:
                print(f"No sold items found for '{item}'")
    
    # Return success if we found any items
    if success:
        return 0
    else:
        print("No items found for any of the specified items")
        return 1

if __name__ == "__main__":
    sys.exit(main())