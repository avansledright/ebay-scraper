# eBay Sales Data Scraper

This tool allows you to gather both active listing data and historical sales data from eBay for specific products and export the data to CSV files for analysis.

## Features

- Authenticate with eBay using OAuth 2.0
- Search for active listings on eBay
- Search for sold/completed items on eBay
- Export results to CSV files (one per product)
- Support for both production and sandbox environments
- Configurable pagination for retrieving large datasets
- Debug mode for troubleshooting

## Requirements

- Python 3.6+
- eBay Developer account and API credentials
- Required Python packages:
  - requests
  - pandas
  - pyyaml (for YAML config support)

## Installation

1. Clone this repository or download the script files
2. Install required dependencies:

```bash
pip install requests pandas pyyaml
```

## Getting eBay API Credentials

Before using the script, you need to obtain eBay API credentials:

1. Create a developer account:
   - Go to the [eBay Developers Program](https://developer.ebay.com/) website
   - Click "Sign In" and create an account if you don't already have one

2. Create a new application:
   - Navigate to your [Applications](https://developer.ebay.com/my/keys) page
   - Click "Create a New App"
   - Select "Production" environment (and optionally "Sandbox" for testing)
   - Choose "Traditional Application" as the application type
   - Give your application a name (e.g., "Sales Data Scraper")
   - For OAuth Scopes, select at least "https://api.ebay.com/oauth/api_scope"
   - Click "Create Keys"

3. Save your API credentials:
   - Copy your App ID (Client ID), Cert ID (Client Secret), and Dev ID
   - Create a file named `ebay-config.yaml` in the same directory as the script with the following structure:

```yaml
api.ebay.com:
  appid: YOUR_APP_ID_HERE
  certid: YOUR_CERT_ID_HERE
  devid: YOUR_DEV_ID_HERE
```

## Usage

### Basic Usage

Search for active (currently listed) items (default behavior):

```bash
python ebay_scraper.py "macbook pro m2"
```

Search for sold/completed items only:

```bash
python ebay_scraper.py --sold "macbook pro m2"
```

Search for both active and sold items:

```bash
python ebay_scraper.py --all "macbook pro m2"
```

### Additional Options

Search for multiple products at once:

```bash
python ebay_scraper.py "macbook pro m2" "ipad pro" "airpods pro"
```

Retrieve more pages of results (default is 1 page with 100 items):

```bash
python ebay_scraper.py "macbook pro m2" --pages 5
```

Use the sandbox environment for testing:

```bash
python ebay_scraper.py "macbook pro m2" --sandbox
```

Enable debug mode to see detailed information:

```bash
python ebay_scraper.py --sold --debug "macbook pro m2"
```

Override credentials from command line:

```bash
python ebay_scraper.py "macbook pro m2" --clientid YOUR_APP_ID --clientsecret YOUR_CERT_ID
```

## Output

The script generates CSV files named `{product_name}_{type}_{timestamp}.csv`, where `type` is either `active` or `sold` depending on the listing type. The files contain the following data:

### For active listings:
- Item ID
- Title
- Price and Currency
- Buying Options
- Condition
- Item URL
- Image URL
- ItemStatus

### For sold items:
- Item ID
- Title
- Price/LastSoldPrice and Currency
- LastSoldDate (when available)
- TotalSoldQuantity (when available)
- Buying Options
- Condition
- Item URL
- Image URL
- ItemStatus

## Important Notes

1. The eBay Finding API (including `findCompletedItems`) is deprecated and will be decommissioned
2. This script uses the new REST APIs (Browse API and Marketplace Insights API)
3. The Marketplace Insights API (best for sold items) requires special eBay approval for production use
4. The script will automatically fall back to using the Browse API with `soldItems:true` filter if Marketplace Insights access is not available

## Troubleshooting

### Common Issues

If you encounter errors:

1. Verify your API credentials are correct in the `ebay-config.yaml` file
2. Try using the sandbox environment first with the `--sandbox` flag
3. Check for any rate limiting issues (the APIs have limits on calls per day)
4. Enable debugging with the `--debug` flag to see detailed request/response information

### Troubleshooting Sold Items

If you're having issues with the `--sold` flag not returning sold/completed items:

1. Run the script with `--debug` flag: `python ebay_scraper.py --sold --debug "your search term"`
2. Check if you have access to the Marketplace Insights API (requires special approval)
3. Verify that your eBay Developer account has the necessary permissions to access sold items data
4. The Browse API's `soldItems:true` filter may have limitations based on your account access level
5. Look at the resulting CSV file and check the "ItemStatus" column to verify that only sold items are included

## License

This project is licensed under the MIT License.