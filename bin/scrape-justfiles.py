#!/usr/bin/env python3
"""
Scrape justfiles from GitHub for profiling and optimization.

This script uses the GitHub Code Search API to find all files named 'justfile'
and downloads them for analysis.

IMPORTANT: GitHub Code Search API requires authentication. You must provide a
GitHub personal access token.

Usage:
    python scrape-justfiles.py --token TOKEN [--output DIR] [--limit N]

Options:
    --token TOKEN    GitHub personal access token (REQUIRED)
    --output DIR     Output directory for downloaded justfiles (default: justfiles-corpus)
    --limit N        Maximum number of justfiles to download (default: all available)
    --help           Show this help message

Get a token at: https://github.com/settings/tokens (no special permissions needed)
"""

import argparse
import json
import os
import sys
import time
import urllib.request
import urllib.error
from pathlib import Path
from typing import Optional, Dict, List


class GitHubJustfileScraper:
    """Scraper for downloading justfiles from GitHub."""

    def __init__(self, token: Optional[str] = None, output_dir: str = "justfiles-corpus"):
        self.token = token
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # GitHub API endpoints
        self.search_api = "https://api.github.com/search/code"
        self.rate_limit_api = "https://api.github.com/rate_limit"

        # Statistics
        self.downloaded = 0
        self.skipped = 0
        self.errors = 0

        # Validate token
        if not self.token:
            print("\n⚠️  WARNING: GitHub Code Search API requires authentication!")
            print("   Please provide a GitHub token using one of these methods:")
            print("   1. --token argument: python scrape-justfiles.py --token ghp_xxxxx")
            print("   2. Environment variable: export GITHUB_TOKEN=ghp_xxxxx")
            print("\n   Create a token at: https://github.com/settings/tokens")
            print("   (No special permissions needed - leave all scopes unchecked)\n")
            sys.exit(1)

    def _make_request(self, url: str) -> Dict:
        """Make an authenticated request to GitHub API."""
        headers = {
            "Accept": "application/vnd.github.v3+json",
            "User-Agent": "just-justfile-scraper"
        }

        if self.token:
            headers["Authorization"] = f"token {self.token}"

        request = urllib.request.Request(url, headers=headers)

        try:
            with urllib.request.urlopen(request) as response:
                return json.loads(response.read().decode())
        except urllib.error.HTTPError as e:
            if e.code == 403:
                # Rate limit exceeded
                reset_time = int(e.headers.get('X-RateLimit-Reset', 0))
                if reset_time:
                    wait_time = reset_time - int(time.time()) + 5
                    if wait_time > 0:
                        print(f"\n⚠️  Rate limit exceeded. Waiting {wait_time} seconds...")
                        time.sleep(wait_time)
                        return self._make_request(url)
            raise

    def check_rate_limit(self):
        """Check current rate limit status."""
        try:
            data = self._make_request(self.rate_limit_api)
            search_limit = data['resources']['search']
            remaining = search_limit['remaining']
            limit = search_limit['limit']
            reset_time = search_limit['reset']

            print(f"Rate limit: {remaining}/{limit} requests remaining")

            if remaining == 0:
                wait_time = reset_time - int(time.time()) + 5
                if wait_time > 0:
                    print(f"⚠️  Rate limit exhausted. Waiting {wait_time} seconds...")
                    time.sleep(wait_time)
        except Exception as e:
            print(f"Warning: Could not check rate limit: {e}")

    def search_justfiles(self, page: int = 1) -> Dict:
        """Search for justfiles on GitHub."""
        # Search for files named exactly "justfile" or "Justfile"
        query = "filename:justfile OR filename:Justfile"
        url = f"{self.search_api}?q={urllib.parse.quote(query)}&per_page=100&page={page}"

        return self._make_request(url)

    def download_file(self, item: Dict) -> bool:
        """Download a single justfile."""
        try:
            repo_name = item['repository']['full_name']
            file_path = item['path']
            download_url = item.get('download_url')

            if not download_url:
                print(f"  ⚠️  No download URL for {repo_name}/{file_path}")
                self.skipped += 1
                return False

            # Create a safe filename
            safe_repo_name = repo_name.replace('/', '__')
            safe_file_path = file_path.replace('/', '__')
            output_file = self.output_dir / f"{safe_repo_name}__{safe_file_path}"

            # Skip if already downloaded
            if output_file.exists():
                print(f"  ⏭️  Already exists: {repo_name}/{file_path}")
                self.skipped += 1
                return False

            # Download the file
            headers = {"User-Agent": "just-justfile-scraper"}
            request = urllib.request.Request(download_url, headers=headers)

            with urllib.request.urlopen(request) as response:
                content = response.read()

            # Save the file
            output_file.write_bytes(content)

            # Also save metadata
            metadata = {
                'repository': repo_name,
                'path': file_path,
                'url': item.get('html_url', ''),
                'sha': item.get('sha', ''),
                'size': len(content)
            }

            metadata_file = output_file.with_suffix('.json')
            metadata_file.write_text(json.dumps(metadata, indent=2))

            print(f"  ✓ Downloaded: {repo_name}/{file_path} ({len(content)} bytes)")
            self.downloaded += 1

            # Be nice to GitHub
            time.sleep(0.5)

            return True

        except Exception as e:
            print(f"  ✗ Error downloading {item.get('path', 'unknown')}: {e}")
            self.errors += 1
            return False

    def scrape(self, limit: Optional[int] = None):
        """Scrape all justfiles from GitHub."""
        print("🔍 Starting justfile scraper...")
        print(f"📁 Output directory: {self.output_dir.absolute()}")
        print("🔑 Using authenticated requests")
        print()

        # Check initial rate limit
        self.check_rate_limit()
        print()

        page = 1
        total_results = 0
        processed = 0

        while True:
            try:
                print(f"📄 Fetching page {page}...")
                results = self.search_justfiles(page)

                if page == 1:
                    total_results = results.get('total_count', 0)
                    print(f"📊 Found {total_results} justfiles on GitHub")

                    if limit:
                        print(f"🎯 Will download up to {limit} files")
                    print()

                items = results.get('items', [])

                if not items:
                    print("✓ No more results")
                    break

                for item in items:
                    if limit and processed >= limit:
                        print(f"\n🎯 Reached limit of {limit} files")
                        break

                    self.download_file(item)
                    processed += 1

                if limit and processed >= limit:
                    break

                # Check if there are more pages
                # GitHub API returns max 1000 results (10 pages)
                if page >= 10 or len(items) < 100:
                    break

                page += 1

                # Check rate limit periodically
                if page % 3 == 0:
                    print()
                    self.check_rate_limit()
                    print()

            except KeyboardInterrupt:
                print("\n\n⚠️  Interrupted by user")
                break
            except Exception as e:
                print(f"\n✗ Error: {e}")
                self.errors += 1
                break

        # Print summary
        print("\n" + "="*60)
        print("📊 Summary:")
        print(f"   Downloaded: {self.downloaded} files")
        print(f"   Skipped:    {self.skipped} files")
        print(f"   Errors:     {self.errors} files")
        print(f"   Total:      {self.downloaded + self.skipped + self.errors} processed")
        print(f"   Location:   {self.output_dir.absolute()}")
        print("="*60)


def main():
    parser = argparse.ArgumentParser(
        description="Scrape justfiles from GitHub for profiling and optimization",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Using environment variable for token (recommended)
  export GITHUB_TOKEN=ghp_xxxxxxxxxxxxx
  python scrape-justfiles.py

  # Passing token directly
  python scrape-justfiles.py --token ghp_xxxxxxxxxxxxx

  # Custom output directory and limit
  python scrape-justfiles.py --output my-corpus --limit 500 --token ghp_xxxxx

Note: A GitHub token is REQUIRED for the Code Search API.
      Get a token at: https://github.com/settings/tokens
      No special permissions needed - leave all scopes unchecked.
        """
    )

    parser.add_argument(
        '--token',
        help='GitHub personal access token (REQUIRED - or set GITHUB_TOKEN env var)',
        default=os.environ.get('GITHUB_TOKEN'),
        required=False
    )

    parser.add_argument(
        '--output',
        help='Output directory for downloaded justfiles (default: justfiles-corpus)',
        default='justfiles-corpus'
    )

    parser.add_argument(
        '--limit',
        type=int,
        help='Maximum number of justfiles to download (default: all)',
        default=None
    )

    args = parser.parse_args()

    scraper = GitHubJustfileScraper(token=args.token, output_dir=args.output)
    scraper.scrape(limit=args.limit)


if __name__ == '__main__':
    main()
