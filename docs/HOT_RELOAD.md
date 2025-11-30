# Configuration Hot-Reload

The Product Enrichment Service supports automatic configuration hot-reload, allowing you to modify enrichment sources and settings without restarting the application.

## Overview

When the EnrichmentService is initialized with a `config_path`, it automatically starts a file watcher that monitors the configuration file for changes. When changes are detected, the service automatically reloads the configuration and reinitializes all enrichment components.

## Features

- **Automatic Detection**: File system watcher detects configuration file changes in real-time
- **Zero Downtime**: Configuration changes are applied without restarting the application
- **Component Reinitialization**: All enrichment components (image fetcher, review scraper, link generator) are automatically reinitialized with new settings
- **Cache Preservation**: Existing cache data is preserved during configuration reload
- **Error Handling**: Invalid configuration changes are logged but don't crash the service

## Usage

### Enabling Hot-Reload

To enable hot-reload, pass the `config_path` parameter when initializing the EnrichmentService:

```python
from enrichment.enrichment_service import EnrichmentService
from enrichment.enrichment_config import EnrichmentConfig
from enrichment.cache.cache_adapter import CacheAdapter

config_path = "config/enrichment.json"
config = EnrichmentConfig.from_file(config_path)
cache = CacheAdapter(backend="file", ttl=config.cache_ttl)

# Enable hot-reload by passing config_path
service = EnrichmentService(config, cache, config_path=config_path)
```

### Manual Reload

You can also manually trigger a configuration reload:

```python
service.reload_configuration()
```

### Stopping the Watcher

To stop the file watcher (e.g., during shutdown):

```python
service.stop_config_watcher()
```

## Configuration Changes

The following configuration changes are supported via hot-reload:

### Enabling/Disabling Sources

```json
{
  "image_sources": [
    {
      "name": "google_images",
      "enabled": false  // Disable this source
    }
  ]
}
```

### Adding New Sources

```json
{
  "review_sources": [
    {
      "name": "amazon",
      "enabled": true,
      "base_url": "https://www.amazon.in"
    },
    {
      "name": "flipkart",  // Add new source
      "enabled": true,
      "base_url": "https://www.flipkart.com"
    }
  ]
}
```

### Modifying Timeouts

```json
{
  "timeout": 10,  // Change from 5 to 10 seconds
  "overall_timeout": 15,
  "cache_ttl": 43200  // Change from 24 hours to 12 hours
}
```

## Demo

Run the included demonstration script to see hot-reload in action:

```bash
python demo_hot_reload.py
```

While the script is running, modify `config/enrichment.json` and observe the automatic reload in the console output.

## Implementation Details

### File Watcher

The hot-reload feature uses the `watchdog` library to monitor the configuration file for changes. The watcher runs in a background thread and triggers the reload method when modifications are detected.

### Reload Process

1. File modification detected by watchdog observer
2. `reload_configuration()` method is called
3. New configuration is loaded from file
4. Configuration is validated
5. All enrichment components are reinitialized with new settings
6. Success/failure is logged

### Error Handling

If the configuration file contains invalid JSON or missing required fields, the reload will fail and the error will be logged. The service will continue running with the previous valid configuration.

## Testing

The hot-reload functionality is thoroughly tested:

- `tests/test_config_hot_reload.py`: Unit tests for reload functionality
- `tests/test_hot_reload_integration.py`: Integration tests for real-world scenarios

Run tests with:

```bash
pytest tests/test_config_hot_reload.py -v
pytest tests/test_hot_reload_integration.py -v
```

## Requirements

The hot-reload feature requires the `watchdog` package:

```bash
pip install watchdog>=3.0
```

This dependency is included in `requirements.txt`.

## Limitations

- Configuration changes take effect immediately for new enrichment requests
- In-flight enrichment operations continue with the old configuration
- Cache data is preserved across reloads (not invalidated)
- File watcher may have a small delay (typically < 1 second) in detecting changes

## Best Practices

1. **Test Configuration Changes**: Validate your configuration file before saving to avoid reload errors
2. **Monitor Logs**: Watch application logs to confirm successful reloads
3. **Gradual Changes**: Make incremental configuration changes rather than large batch updates
4. **Backup Configuration**: Keep a backup of working configuration before making changes
