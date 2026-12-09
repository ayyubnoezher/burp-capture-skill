---
name: burp-capture
description: Convert HTTP test results into Burp Suite Repeater screenshots for pentest reports. Agent tests with any tool, builds raw HTTP strings, renders pixel-accurate HTML, takes professional screenshots.
---

# Burp Suite Capture — Pentest Report Screenshot Generator

Convert HTTP test results (from curl or any HTTP client) into pixel-accurate Burp Suite Professional Repeater screenshots for pentest reports.

## Purpose

Pentest agents test using various HTTP tools (curl, requests, httpx, etc.) but reports need Burp Suite-style evidence. This skill bridges that gap: take whatever HTTP test output you have, produce a professional Burp Repeater screenshot.

## File Locations

This skill is a self-contained directory. Both files live together:

```
skill/
├── burp-capture.md     ← this skill document
└── burp_capture.py     ← the HTML renderer
```

The renderer (`burp_capture.py`) is in the **same directory** as this skill file. To locate it at runtime, resolve relative to this skill file or use the project's skill directory path.

## Setup

Before using, ensure the Playwright browser is installed:

```bash
pip install playwright
playwright install chromium
```

## Complete Workflow

### Step 1: Execute the HTTP test

Run your HTTP test however you prefer — curl, Python requests, httpx, Burp, or any tool. The agent is free to choose the method. What matters is that you capture:

1. **The full request you sent** — method, path, headers, and body
2. **The full response received** — status line, headers, and body

#### Requirements for the response capture

The response body must arrive as **readable plain text** (not compressed binary). If using curl or similar tools, ensure the response is not gzip/br-encoded. Common approaches:
- Omit `Accept-Encoding` header entirely
- Do not use `--compressed` flag
- Use `--raw` to get the raw response

If using Python `requests`, the `.text` attribute already gives decoded text.

### Step 2: Build raw HTTP strings

The renderer needs raw HTTP format. Convert whatever tool output you have into two strings: `request_raw` and `response_raw`.

#### Raw HTTP format rules

**Request string format**:
```
METHOD /path?query HTTP/1.1\r\n
Header-Name: value\r\n
Another-Header: value\r\n
\r\n
body content here
```

**Required elements**:
- Request line: `METHOD /path?query HTTP/1.1`
- `Host` header (derive from URL if not explicitly set)
- `Content-Length` for requests with a body
- All headers the test actually sent (authentication, cookies, content-type, etc.)
- Body content after the blank line separator

**Line endings**: Every header line MUST end with `\r\n`. The blank line separating headers from body MUST be `\r\n`. Using `\n` alone will render incorrectly.

**What to include**: Include headers that are relevant to the test — the ones that demonstrate what was sent. You may omit noise headers (Accept-Language, Sec-Fetch-*, Cache-Control) if they don't add evidence value.

**Response string**: Use the raw HTTP response as-is (status line + headers + body). If the response had chunked transfer encoding, strip the hex chunk-size lines from the body before rendering.

#### Common curl flag → raw HTTP reference

If the agent uses curl, here is how flags translate to raw HTTP:

| Curl flag | Raw HTTP equivalent |
|---|---|
| `-X POST url` | `POST /path HTTP/1.1` |
| `-H "Name: Value"` | Add as header line |
| `-d 'data'` / `--data` | Body content; implies `Content-Type: application/x-www-form-urlencoded` |
| `--json '{}'` | Body content; implies `Content-Type: application/json` |
| `-b "cookie"` | `Cookie: cookie` header |
| `-u user:pass` | `Authorization: Basic <base64>` header |
| `-A "agent"` | `User-Agent: agent` header |
| `-e "url"` | `Referer: url` header |
| URL hostname | `Host: hostname` header |

**Example**:

```python
request_raw = (
    "POST /v1/users?role=admin HTTP/1.1\r\n"
    "Host: api.target.com\r\n"
    "Content-Type: application/json\r\n"
    "Authorization: Bearer token123\r\n"
    "Content-Length: 16\r\n"
    "\r\n"
    '{"user":"admin"}'
)
```

#### Cleaning the response

The raw response may need cleaning before rendering:

**Chunked transfer encoding**: If the response has `Transfer-Encoding: chunked`, the body will contain hex chunk-size lines (e.g., `1a3f`, `0`). Strip these before rendering:

```python
import re

# Split headers and body
parts = re.split(r'\r?\n\r?\n', raw_response, maxsplit=1)
resp_headers = parts[0]
resp_body_raw = parts[1] if len(parts) > 1 else ""

# Remove chunk size lines
body_lines = resp_body_raw.strip().split("\n")
body_clean = []
for line in body_lines:
    if re.fullmatch(r'[0-9a-fA-F]+', line.strip()):
        continue
    body_clean.append(line)
resp_body = "\n".join(body_clean)

response_raw = resp_headers + "\r\n\r\n" + resp_body
```

**Pretty-print JSON body** for readability (optional but recommended):

```python
import json
try:
    parsed = json.loads(resp_body)
    resp_body = json.dumps(parsed, indent=2)
except (json.JSONDecodeError, ValueError):
    pass
```

### Step 3: Generate HTML

Locate the renderer relative to this skill's directory, then import and call it:

```python
import os, sys

# Resolve skill directory (where burp_capture.py lives alongside this .md)
SKILL_DIR = os.path.dirname(os.path.abspath(__file__))
# If running from a script elsewhere, set SKILL_DIR to the absolute path
# of the skill/ folder, e.g.:
# SKILL_DIR = r"/path/to/project/skill"

sys.path.insert(0, SKILL_DIR)
from burp_capture import render_report

html = render_report(
    request_raw=request_raw,
    response_raw=response_raw,
    theme_name="light",
    font_size=14,
)
# html is a string — pass it to Step 4 for screenshotting.
# Do NOT save it as a permanent file. Use tempfile in Step 4.
```

**Use `render_report`** for pentest reports — it shows only the Request/Response panes with view tabs and search bar, without menu bar, toolbar, inspector, or status bar.

**Use `render_repeater`** only if the full Burp window UI is needed (rare for reports).

**Available functions**:
- `render_report(request_raw, response_raw, theme_name, font_size)` — cropped report view (recommended)
- `render_repeater(request_raw, response_raw, target, tab_name, ...)` — full Repeater window
- `render_history(entries, selected_index, ...)` — Logger/HTTP History view

### Step 4: Take screenshot with Playwright

The HTML file is an intermediate artifact — generate it as a temp file and delete it after the screenshot is taken. Only the PNG is the deliverable.

The agent determines the viewport size based on the content. Use `full_page=False` and scroll to the evidence if content overflows.

```python
import os
import tempfile
from playwright.sync_api import sync_playwright

with tempfile.NamedTemporaryFile(suffix=".html", delete=False, mode="w", encoding="utf-8") as tmp:
    tmp.write(html)
    tmp_path = tmp.name

try:
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1500, "height": 860})
        page.goto(f"file:///{tmp_path.replace(os.sep, '/')}")
        page.wait_for_timeout(500)

        # Scroll to the evidence if content overflows
        req_body = page.locator(".msg-pane:first-child .msg-body")
        if req_body.evaluate("el => el.scrollHeight > el.clientHeight"):
            req_body.evaluate("el => el.scrollTop = el.scrollHeight - el.clientHeight")

        resp_body = page.locator(".msg-pane:nth-child(2) .msg-body")
        resp_body.evaluate("el => el.scrollTop = 0")

        page.wait_for_timeout(200)
        page.screenshot(path=screenshot_path, full_page=False)
        browser.close()
finally:
    os.unlink(tmp_path)
```

## Screenshot Naming Convention

Each finding gets its own folder inside the evidence directory. Screenshots inside the folder describe what they show, with iteration numbers when there are multiple.

### Directory structure

```
evidence/
├── sqli-login/
│   ├── input-payload-1.png
│   ├── input-payload-2.png
│   └── response-data-leak.png
├── xss-search/
│   ├── input-payload-1.png
│   ├── input-payload-2.png
│   └── reflected-script.png
├── idor-user-profile/
│   ├── request.png
│   └── response-unauthorized-data.png
└── auth-bypass/
    └── admin-access.png
```

### Naming rules

**Folder name**: short kebab-case identifier for the finding (e.g., `sqli-login`, `xss-search`, `idor-user-profile`, `auth-bypass`)

**File name**: `{description}-{iteration}.png`
- `description`: what the screenshot shows — `input-payload`, `response-error`, `reflected-script`, `data-leak`, etc.
- `iteration`: number starting from 1, always present when there are or may be multiple screenshots (e.g., multiple payloads tested)
- For single unique screenshots, iteration is optional: `admin-access.png` is fine

### Creating the folder in code

```python
finding_dir = os.path.join(evidence_dir, "sqli-login")
os.makedirs(finding_dir, exist_ok=True)

screenshot_path = os.path.join(finding_dir, "input-payload-1.png")
```

### Bad structure (avoid)

```
evidence/
├── screenshot.png              — no context, no folder
├── capture_1.png               — generic name
├── sqli-login_payload_1.png    — flat, no folder separation
└── test_live.png               — meaningless
```

## Screenshot Guidelines

The key requirement: **the vulnerability evidence must be clearly visible and readable**. If content gets cropped because of scrolling, that's fine — what matters is the evidence shows.

The agent determines the best viewport size, scroll position, and whether to trim headers or take multiple screenshots. Use `full_page=False` to avoid elongated images.

## Complete Example

```python
import os, sys, tempfile

SKILL_DIR = os.path.join(os.path.dirname(__file__), "skill")
sys.path.insert(0, SKILL_DIR)
from burp_capture import render_report

finding_dir = os.path.join(os.path.dirname(__file__), "evidence", "sqli-login")
os.makedirs(finding_dir, exist_ok=True)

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

html = render_report(
    request_raw=request_raw,
    response_raw=response_raw,
    highlights=[
        {"pattern": "admin' OR '1'='1", "target": "request", "mode": "highlight"},
    ],
    redactions=[
        {"pattern": "(?<=PHPSESSID=)[^;]+", "target": "request", "mode": "replace", "text": "[REDACTED]"},
    ],
)

screenshot_path = os.path.join(finding_dir, "input-payload-1.png")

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
        page.screenshot(path=screenshot_path, full_page=False)
        browser.close()
finally:
    os.unlink(tmp_path)
```

## Annotations: Highlights & Redactions

Pass `highlights` and/or `redactions` lists to `render_report()` to mark evidence or hide sensitive data. Redactions are applied first, then highlights.

```python
html = render_report(
    request_raw=request_raw,
    response_raw=response_raw,
    highlights=[...],
    redactions=[...],
)
```

### Annotation dict fields

| Field | Type | Required | Description |
|---|---|---|---|
| `pattern` | str | yes | Regex or literal to match in raw HTTP text |
| `target` | str | no | `"request"`, `"response"`, or `"both"` (default) |
| `mode` | str | yes | One of the 5 modes below |
| `color` | str | no | CSS color for highlight/rectangle |
| `text` | str | no | Replacement text for `replace` mode |
| `case` | bool | no | Case-sensitive matching (default: `True`) |

### Available modes

| Mode | Visual effect |
|---|---|
| `highlight` | Background color behind text (default: yellow) |
| `rectangle` | Border around text (default: red) |
| `replace` | Black badge with replacement text (default: `[REDACTED]`) |
| `opaque` | Solid black box hiding text completely |
| `blur` | Gray gradient obscuring text |

## Theme

Always use `theme_name="light"` for pentest reports unless the report template specifically uses dark backgrounds.

## Syntax Highlighting Reference

The renderer automatically applies Burp-accurate syntax highlighting:
- **HTTP method** (GET, POST, etc.): dark text
- **Header names** (Host, Content-Type): blue
- **Header values**: dark gray
- **Cookie names**: blue, **cookie values**: red
- **URL parameter names**: blue, **string values**: green, **integer values**: blue
- **JSON keys**: dark blue, **strings**: green, **numbers**: blue, **booleans/null**: blue
- **Status codes**: green (2xx), red (4xx/5xx), yellow (3xx)
- **XML/HTML tags**: purple, **comments**: green italic
