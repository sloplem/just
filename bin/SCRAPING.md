# Scraping Justfiles from GitHub

This directory contains tools for scraping justfiles from GitHub for profiling and optimization purposes.

## ⚠️ Authentication Required

GitHub's Code Search API requires authentication. You **must** provide a GitHub personal access token to use this script.

## Quick Start

### 1. Create a GitHub Personal Access Token

1. Go to https://github.com/settings/tokens
2. Click "Generate new token (classic)"
3. Give it a name (e.g., "justfile-scraper")
4. **No special permissions needed** - leave all scopes unchecked
5. Click "Generate token"
6. Copy the generated token (starts with `ghp_`)

### 2. Run the Scraper

**Option A: Using environment variable (recommended)**

```bash
export GITHUB_TOKEN=ghp_xxxxxxxxxxxxxxxxxxxxx
python bin/scrape-justfiles.py
```

**Option B: Pass token directly**

```bash
python bin/scrape-justfiles.py --token ghp_xxxxxxxxxxxxxxxxxxxxx
```

You get **30 requests per minute** with authentication.

## Options

```bash
python bin/scrape-justfiles.py [OPTIONS]

Options:
  --token TOKEN    GitHub personal access token (or set GITHUB_TOKEN env var)
  --output DIR     Output directory (default: justfiles-corpus)
  --limit N        Maximum number of files to download (default: all)
  --help           Show help message
```

## Examples

### Download first 100 justfiles for testing

```bash
python bin/scrape-justfiles.py --limit 100 --output test-corpus
```

### Download all justfiles with custom output directory

```bash
python bin/scrape-justfiles.py --output ~/justfiles --token $GITHUB_TOKEN
```

### Quick test run

```bash
python bin/scrape-justfiles.py --limit 10
```

## Output Structure

The script creates files in the following format:

```
justfiles-corpus/
├── owner__repo__path__to__justfile       # The actual justfile content
├── owner__repo__path__to__justfile.json  # Metadata (repo, path, URL, SHA)
├── another__repo__justfile
├── another__repo__justfile.json
└── ...
```

Each `.json` file contains metadata:

```json
{
  "repository": "owner/repo",
  "path": "path/to/justfile",
  "url": "https://github.com/owner/repo/blob/main/path/to/justfile",
  "sha": "abc123...",
  "size": 1234
}
```

## Rate Limits

- **Authenticated requests**: 30 requests/minute (search API)
- **Note**: Authentication is required - the API does not work without a token
- GitHub Code Search API returns max 1,000 results (100 per page, 10 pages)

The script automatically handles rate limits and will wait when necessary.

## Notes

- The script searches for both `justfile` and `Justfile` (case variations)
- It skips already-downloaded files (idempotent)
- It includes a small delay (0.5s) between downloads to be respectful to GitHub
- Progress and statistics are shown during execution
- Metadata is saved alongside each file for traceability

## Using the Corpus

Once downloaded, you can use the corpus for:

### Profiling

```bash
# Profile parsing performance
for file in justfiles-corpus/*; do
  [[ "$file" == *.json ]] && continue
  just --justfile "$file" --summary > /dev/null
done
```

### Optimization Testing

```bash
# Benchmark against the corpus
hyperfine --warmup 3 \
  'for f in justfiles-corpus/*[^.json]; do just --justfile "$f" --dump > /dev/null; done'
```

### Analysis

```bash
# Find common patterns
cat justfiles-corpus/*[^.json] | grep -h '^[a-zA-Z]' | sort | uniq -c | sort -rn | head -20
```

```bash
# Collect statistics
echo "Total justfiles: $(ls justfiles-corpus/*[^.json] | wc -l)"
echo "Total size: $(du -sh justfiles-corpus | cut -f1)"
echo "Average size: $(find justfiles-corpus -type f -not -name '*.json' -exec wc -c {} + | awk '{sum+=$1; count++} END {print sum/count " bytes"}')"
```

## Troubleshooting

### "Authentication Required" Error

If you see a warning about authentication:
1. Make sure you've created a GitHub token at https://github.com/settings/tokens
2. Provide the token using `--token` or `GITHUB_TOKEN` environment variable
3. Verify the token is valid and not expired

### Rate Limit Issues

If you hit rate limits:
1. The script will automatically wait when rate limited
2. Run with `--limit` to download in smaller batches
3. The limit is 30 requests per minute for authenticated users

### Network Issues

The script includes basic error handling. If downloads fail:
- Check your internet connection
- Verify your GitHub token is valid
- GitHub may be experiencing issues (check https://www.githubstatus.com/)

### Large Corpus

The GitHub Code Search API has a hard limit of 1,000 results. To get more justfiles:
- Use different search queries (e.g., filter by language, size, etc.)
- The script can be modified to use additional search parameters
- Consider using GitHub's GraphQL API for more complex queries
