#!/usr/bin/env bash

# Exit immediately if a command exits with a non-zero status
set -e

# Configuration
BASE_URL="http://localhost"
USERNAME="demo"
PASSWORD="demo123"
SEARCH_QUERY="lung"

echo "🔐 Requesting access token..."
# Fetch the token and extract the field safely using Python
TOKEN=$(curl -s -X POST "${BASE_URL}/token" \
  -H "Content-Type: application/json" \
  -d "{\"username\":\"${USERNAME}\",\"password\":\"${PASSWORD}\"}" \
  | python -c "
import sys, json
try:
    data = json.load(sys.stdin)
    if 'access_token' in data:
        print(data['access_token'])
    else:
        print('ERROR: access_token not found in response', file=sys.stderr)
        print(json.dumps(data), file=sys.stderr)
        sys.exit(1)
except Exception as e:
    print(f'ERROR: Failed to parse JSON response: {e}', file=sys.stderr)
    sys.exit(1)
")

echo "✅ Token obtained successfully."
echo "🔍 Searching for query: '${SEARCH_QUERY}'..."
echo "----------------------------------------"

# Execute the search request with the Bearer token
curl -s "${BASE_URL}/search?q=${SEARCH_QUERY}" \
  -H "Authorization: Bearer ${TOKEN}" \
  | python -m json.tool
