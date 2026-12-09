# Burp Capture Skill

Pixel-accurate **Burp Suite Professional Repeater** screenshot generator for pentest reports. Designed as a skill for AI pentest agents. Test with any HTTP tool, produce professional Burp-style evidence screenshots.

![Report Screenshot](examples/report-light.png)

## Why

Pentest agents test using curl, Python requests, httpx, etc. but reports need Burp Suite screenshots as evidence. This skill bridges that gap: feed it raw HTTP request/response text, get a pixel-accurate Burp Repeater screenshot as PNG.

## Features

- **Pixel-accurate Burp UI** : FlatLaf theme colors extracted from Burp Suite JAR
- **Syntax highlighting** : HTTP methods, headers, cookies, JSON, XML, status codes
- **5 annotation modes** : highlight evidence and redact sensitive data
- **Light & dark themes** : matches Burp's actual theme rendering
- **Self-contained** : just one Python file, no external dependencies beyond Playwright

## Quick Start

### Prerequisites

```bash
pip install playwright
playwright install chromium
```

### Basic Usage

```python
import os, sys, tempfile

sys.path.insert(0, "/path/to/skill")
from burp_capture import render_report

request_raw = (
    "POST /api/login HTTP/1.1\r\n"
    "Host: target.example.com\r\n"
    "Content-Type: application/x-www-form-urlencoded\r\n"
    "Cookie: PHPSESSID=abc123def456\r\n"
    "Content-Length: 39\r\n"
    "\r\n"
    "username=admin' OR '1'='1&password=test"
)

response_raw = (
    "HTTP/1.1 200 OK\r\n"
    "Content-Type: application/json\r\n"
    "\r\n"
    '{"status":"success","user":"admin","role":"superuser"}'
)

html = render_report(request_raw=request_raw, response_raw=response_raw)

# Screenshot with Playwright
with tempfile.NamedTemporaryFile(suffix=".html", delete=False, mode="w", encoding="utf-8") as tmp:
    tmp.write(html)
    tmp_path = tmp.name

try:
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1500, "height": 860})
        page.goto(f"file:///{tmp_path.replace(os.sep, '/')}")
        page.wait_for_timeout(500)
        page.screenshot(path="evidence/sqli-login/input-payload-1.png", full_page=False)
        browser.close()
finally:
    os.unlink(tmp_path)
```

## Annotations

Mark evidence and redact sensitive data, like Burp Suite's Screenshot Mode plugin.

![Annotated Screenshot](examples/annotated.png)

Pass `highlights` and `redactions` to `render_report()`:

```python
html = render_report(
    request_raw=request_raw,
    response_raw=response_raw,
    highlights=[
        {"pattern": "admin' OR '1'='1", "target": "request", "mode": "highlight"},
        {"pattern": "superuser", "target": "response", "mode": "rectangle", "color": "#ff0000"},
    ],
    redactions=[
        {"pattern": "(?<=PHPSESSID=)[^;]+", "target": "request", "mode": "replace", "text": "[REDACTED]"},
        {"pattern": "admin@target\\.example\\.com", "target": "response", "mode": "opaque"},
        {"pattern": "eyJ[A-Za-z0-9_.]+", "target": "response", "mode": "blur"},
    ],
)
```

### Annotation Fields

| Field | Type | Required | Description |
|---|---|---|---|
| `pattern` | str | yes | Regex or literal to match in raw HTTP text |
| `target` | str | no | `"request"`, `"response"`, or `"both"` (default) |
| `mode` | str | yes | One of the 5 modes below |
| `color` | str | no | CSS color for highlight/rectangle |
| `text` | str | no | Replacement text for `replace` mode |

### Annotation Modes

| Mode | Visual | Example |
|---|---|---|
| `highlight` | Background color behind text | ![highlight](examples/highlight.png) |
| `rectangle` | Border around text | ![rectangle](examples/rectangle.png) |
| `replace` | Black badge with replacement text | ![replace](examples/replace.png) |
| `opaque` | Solid black box hiding text | ![opaque](examples/opaque.png) |
| `blur` | Gray gradient obscuring text | ![blur](examples/blur.png) |

## Render Functions

| Function | Use |
|---|---|
| `render_report(request_raw, response_raw, ...)` | Cropped report view, Request/Response panes only (recommended) |
| `render_repeater(request_raw, response_raw, ...)` | Full Burp Repeater window with toolbar |
| `render_history(entries, selected_index, ...)` | Logger / HTTP History view |

### `render_report` Parameters

```python
render_report(
    request_raw: str,           # Raw HTTP request
    response_raw: str = "",     # Raw HTTP response (omit for request-only)
    theme_name: str = "light",  # "light" or "dark"
    font_size: int = 14,        # Font size in pixels
    highlights: list = None,    # Highlight annotations
    redactions: list = None,    # Redaction annotations
) -> str                        # Returns HTML string
```

## Syntax Highlighting

Automatically applied, Burp-accurate colors:

| Element | Color |
|---|---|
| HTTP method (GET, POST) | Dark text |
| Header names | Blue |
| Header values | Dark gray |
| Cookie names / values | Blue / Red |
| JSON keys | Dark blue |
| JSON strings | Green |
| Numbers, booleans, null | Blue |
| Status 2xx / 3xx / 4xx-5xx | Green / Yellow / Red |
| XML tags | Purple |

## File Structure

```
burp-capture-skill/
├── README.md
├── LICENSE
├── burp-capture-skill/
│   ├── burp-capture.md     # Skill document (for AI agents)
│   └── burp_capture.py     # HTML renderer
└── examples/               # Screenshot examples
```

## For AI Agents

This repo is designed as a **skill** for AI pentest agents. The `burp-capture.md` file contains structured instructions that agents follow to:

1. Execute HTTP tests with any tool
2. Build raw HTTP strings from the output
3. Generate pixel-accurate Burp Suite HTML
4. Take screenshots with Playwright
5. Organize evidence in folder-per-finding structure

Agents have full freedom to determine viewport size, scroll position, annotation choices, and output organization.

## License

[MIT](LICENSE)
