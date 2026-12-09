#!/usr/bin/env python
"""
burp_capture.py  Burp Suite Professional screenshot generator.

Pixel-accurate HTML replication of Burp Suite Professional's Repeater and
Logger views, built from OpenSuite Theme.java / PillTabbedPaneUI / FlatButtonUI
source values and reference screenshots.

Usage as CLI:
    python burp_capture.py repeater --request req.txt --response resp.txt -o capture.html
    python burp_capture.py history  --entries req1.txt resp1.txt req2.txt resp2.txt -o history.html

Usage from agent (Python API):
    from burp_capture import render_repeater, render_history
    html = render_repeater(request_raw, response_raw, target="https://example.com")
"""

import argparse
import html as html_mod
import json
import os
import re
from dataclasses import dataclass
from datetime import datetime

# ---------------------------------------------------------------------------
# Theme  exact colours from OpenSuite Theme.java
# ---------------------------------------------------------------------------

LIGHT = {
    # Resolved from burp/theme/LightTheme.json + BurpLaf.properties
    # mono = @white swatch: [1]#FFFFFF [2]#FBFBFB [3]#EEEEEE [4]#DFDFDF [5]#C9C9C9 [6]#B0AFAF [7]#4B4B4B [8]#2B2B2B
    "bg":           "#FBFBFB",   # background.2 = mono[2]
    "content":      "#FFFFFF",   # background.1 = mono[1]
    "surface":      "#EEEEEE",   # background.3 = mono[3]
    "border":       "#DFDFDF",   # mono[4]
    "border_comp":  "#C9C9C9",   # Component.borderColor = mono[5]
    "text":         "#2B2B2B",   # text.body = mono[8]
    "text_header":  "#000000",   # text.header = @black
    "muted":        "#4B4B4B",   # text.disabled = mono[7]
    "accent":       "#DB612F",   # primary[2] = orange shade 2 (tab underline, Send btn)
    "accent_core":  "#FF6633",   # primary.core = lozenge underline
    "accent_text":  "#FFFFFF",   # text.white
    "control":      "#26649D",   # secondary.core = blue
    "header":       "#EEEEEE",   # background.3
    "icon":         "#2B2B2B",   # icon.default = mono[8]
    "icon_disabled":"#4B4B4B",   # icon.disabled = mono[7]
    "current_line": "#F0F0F0",   # editor.message.currentLineBackground
    "selected":     "#CADAF0",   # background.6 = secondary[6]
    "hover_bg":     "#EBF1F6",   # background.5 = secondary[7]
    "code_name":    "#000075",   # editor.message.headerName
    "code_hval":    "#202020",   # editor.message.headerValue
    "code_first":   "#141414",   # editor.message.httpFirstLine
    "code_key":     "#000075",   # editor.message.function (JSON keys)
    "code_string":  "#008000",   # editor.message.literalString
    "code_number":  "#0000FF",   # editor.message.literalNumber
    "code_param":   "#0000C0",   # editor.message.paramName / cookieName
    "code_value":   "#A01010",   # editor.message.paramValue / cookieValue
    "code_tag":     "#B000C0",   # editor.message.tagName
    "code_comment": "#005A00",   # editor.message.comment
    "code_text":    "#141414",   # editor.message.text
    "ok":           "#3BA317",   # success.core = green.core
    "error":        "#D6213F",   # error.core = red.core
    "warn":         "#D38C01",   # warning.core = yellow.core
    "tab_text":     "#2B2B2B",   # TabbedPane.foreground = text.body
    "tab_active":   "#000000",   # TabbedPane.selectedForeground = text.hover = @black
    "field_bg":     "#FBFBFB",   # TextField.background = bg.2
    "field_border": "#C9C9C9",   # Component.borderColor = mono[5]
    "gutter":       "#FFFFFF",   # editor.message.background = mono[1]
    "gutter_text":  "#787878",   # editor.message.lineNumbers
    "gutter_border":"#DDDDDD",   # editor.message.gutterBorder
    "badge_bg":     "#E1E0E0",   # editor.message.lozengeBackground
    "badge_text":   "#2B2B2B",   # editor.message.lozengeText = mono[8]
    "toggle_track": "#26649D",   # secondary.core (active toggle)
    "disabled_text":"#4B4B4B",   # text.disabled = mono[7]
    "ai_btn":       "#4B44AE",   # tertiary[2] = purple shade 2
    "ai_btn_hover": "#786FFF",   # tertiary[3] = purple shade 3
    "separator":    "#DFDFDF",   # Separator.foreground = mono[4]
    "menubar_bg":   "#FFFFFF",   # MenuBar.background = bg.1
    "suite_tab_bg": "#FFFFFF",   # TabbedPane.suite.background = bg.1
    "msg_tab_bg":   "#FFFFFF",   # TabbedPane.message.background = bg.1
    "loz_bg":       "#EEEEEE",   # TabbedPane.lozenge.lozengeBackground = bg.3
    "sb_thumb":     "#C9C9C9",   # ScrollBar.thumb = mono[5]
    "sb_thumb_hov": "#B0AFAF",   # ScrollBar.hoverThumbColor = mono[6]
    "sb_track":     "#EEEEEE",   # ScrollBar.track = background.3
}

DARK = {
    # Resolved from burp/theme/DarkTheme.json + BurpLaf.properties
    # mono = @black swatch: [1]#2B2B2B [2]#323334 [3]#424244 [4]#525255 [5]#6A6A6C [6]#818181 [7]#C5C7C8 [8]#FFFFFF
    "bg":           "#323334",   # background.2 = mono[2]
    "content":      "#2B2B2B",   # background.1 = mono[1]
    "surface":      "#424244",   # background.3 = mono[3]
    "border":       "#525255",   # mono[4]
    "border_comp":  "#6A6A6C",   # Component.borderColor = mono[5]
    "text":         "#C5C7C8",   # text.body = mono[7]
    "text_header":  "#FFFFFF",   # text.header = @white
    "muted":        "#818181",   # text.disabled = mono[6]
    "accent":       "#DB612F",   # primary[2]
    "accent_core":  "#FF6633",   # primary.core
    "accent_text":  "#FFFFFF",
    "control":      "#26649D",   # secondary.core
    "header":       "#424244",   # background.3
    "icon":         "#C5C7C8",   # icon.default = mono[7]
    "icon_disabled":"#818181",   # icon.disabled = mono[6]
    "current_line": "#35383A",   # editor.message.currentLineBackground
    "selected":     "#2C5175",   # background.6 = secondary[2]
    "hover_bg":     "#323945",   # background.5 = secondary[1]
    "code_name":    "#D1E8F9",   # editor.message.headerName
    "code_hval":    "#BABABA",   # editor.message.headerValue
    "code_first":   "#D1E8F9",   # editor.message.httpFirstLine
    "code_key":     "#E9C063",   # editor.message.function
    "code_string":  "#93C763",   # editor.message.literalString
    "code_number":  "#79C1F4",   # editor.message.literalNumber
    "code_param":   "#BBCDFF",   # editor.message.paramName
    "code_value":   "#A5C35B",   # editor.message.paramValue
    "code_tag":     "#E9C063",   # editor.message.tagName
    "code_comment": "#A3BABA",   # editor.message.comment
    "code_text":    "#CECECE",   # editor.message.text
    "ok":           "#3BA317",   # success.core
    "error":        "#D6213F",   # error.core
    "warn":         "#D38C01",   # warning.core
    "tab_text":     "#C5C7C8",   # TabbedPane.foreground = text.body
    "tab_active":   "#FFFFFF",   # TabbedPane.selectedForeground = text.hover
    "field_bg":     "#323334",   # TextField.background = bg.2
    "field_border": "#6A6A6C",   # Component.borderColor = mono[5]
    "gutter":       "#2B2B2B",   # editor.message.background = mono[1]
    "gutter_text":  "#A0A0A0",   # editor.message.lineNumbers
    "gutter_border":"#555555",   # editor.message.gutterBorder
    "badge_bg":     "#484C53",   # editor.message.lozengeBackground
    "badge_text":   "#FFFFFF",   # editor.message.lozengeText = mono[8]
    "toggle_track": "#26649D",   # secondary.core
    "disabled_text":"#818181",   # text.disabled
    "ai_btn":       "#4B44AE",   # tertiary[2]
    "ai_btn_hover": "#786FFF",   # tertiary[3]
    "separator":    "#525255",   # mono[4]
    "menubar_bg":   "#2B2B2B",   # bg.1
    "suite_tab_bg": "#2B2B2B",   # bg.1
    "msg_tab_bg":   "#2B2B2B",   # bg.1
    "loz_bg":       "#424244",   # bg.3
    "sb_thumb":     "#6A6A6C",   # ScrollBar.thumb = mono[5]
    "sb_thumb_hov": "#818181",   # ScrollBar.hoverThumbColor = mono[6]
    "sb_track":     "#424244",   # ScrollBar.track = background.3
}


# ---------------------------------------------------------------------------
# SVG Icons  compact, matching Burp Suite
# ---------------------------------------------------------------------------

class Icons:
    @staticmethod
    def _svg(body, w=16, h=16, rw=None, cls="", style=""):
        dw = rw if rw is not None else w
        dh = rw if rw is not None else h
        c = f' class="{cls}"' if cls else ''
        s = f' style="{style}"' if style else ''
        return f'<svg{c}{s} width="{dw}" height="{dh}" viewBox="0 0 {w} {h}" fill="none" xmlns="http://www.w3.org/2000/svg">{body}</svg>'

    @staticmethod
    def gear(color="currentColor"):
        return Icons._svg(f'<path d="M6.5 1L7.1 3.1C7.5 3.2 7.9 3.4 8.2 3.7L10.2 3L11.5 5L10 6.5C10 6.8 10 7.2 10 7.5L11.5 9L10.2 11L8.2 10.3C7.9 10.6 7.5 10.8 7.1 10.9L6.5 13H4.5L3.9 10.9C3.5 10.8 3.1 10.6 2.8 10.3L0.8 11L-0.5 9L1 7.5C1 7.2 1 6.8 1 6.5L-0.5 5L0.8 3L2.8 3.7C3.1 3.4 3.5 3.2 3.9 3.1L4.5 1H6.5ZM5.5 5C4.1 5 3 6.1 3 7.5S4.1 10 5.5 10S8 8.9 8 7.5S6.9 5 5.5 5Z" transform="translate(2.5,0.5)" fill="{color}"/>', 16, 14)

    @staticmethod
    def eye_off(color="currentColor"):
        return Icons._svg(f'<path d="M2 2L14 14M5.5 5.6C4.3 6.4 3.4 7.5 3 8C3.8 9.2 5.8 12 8 12C8.8 12 9.5 11.7 10.1 11.3M6.5 4.2C7 4.1 7.5 4 8 4C10.2 4 12.2 6.8 13 8C12.7 8.5 12.2 9.2 11.5 9.9" stroke="{color}" stroke-width="1.5" stroke-linecap="round"/>', 16, 16)

    @staticmethod
    def word_wrap(color="currentColor", active=False):
        fill = "#26639C" if active else "none"
        stroke = "#FFFFFF" if active else color
        body = f'<rect x="0.5" y="0.5" width="15" height="15" rx="2" fill="{fill}" stroke="{fill if active else "none"}"/>'
        body += f'<path d="M3 5H13M3 8H11C12.1 8 13 8.9 13 10C13 11.1 12.1 12 11 12H9M9 12L10.5 10.5M9 12L10.5 13.5" stroke="{stroke}" stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round"/>'
        return Icons._svg(body, 16, 16)

    @staticmethod
    def line_endings(color="currentColor"):
        return Icons._svg(f'<text x="2" y="12" font-family="monospace" font-size="11" font-weight="bold" fill="{color}">\\n</text>', 16, 16)

    @staticmethod
    def hamburger(color="currentColor"):
        return Icons._svg(f'<path d="M2 4H14M2 8H14M2 12H14" stroke="{color}" stroke-width="1.5" stroke-linecap="round"/>', 16, 16)

    @staticmethod
    def search_help(color="currentColor"):
        return Icons._svg(
            f'<circle cx="8" cy="8" r="6.5" stroke="{color}" stroke-width="1.2" fill="none"/>'
            f'<text x="8" y="11.8" font-family="Dialog,sans-serif" font-size="11" font-weight="700" fill="{color}" text-anchor="middle">?</text>',
            16, 16, 20)

    @staticmethod
    def search_gear(color="currentColor"):
        return Icons._svg(
            f'<path d="M7.0,2.7L6.6,0.6L9.4,0.6L9.0,2.7L11.0,3.5L12.2,1.8L14.2,3.8L12.5,5.0L13.3,7.0L15.4,6.6L15.4,9.4L13.3,9.0L12.5,11.0L14.2,12.2L12.2,14.2L11.0,12.5L9.0,13.3L9.4,15.4L6.6,15.4L7.0,13.3L5.0,12.5L3.8,14.2L1.8,12.2L3.5,11.0L2.7,9.0L0.6,9.4L0.6,6.6L2.7,7.0L3.5,5.0L1.8,3.8L3.8,1.8L5.0,3.5Z" '
            f'stroke="{color}" stroke-width="1.3" stroke-linejoin="round" fill="none"/>'
            f'<circle cx="8" cy="8" r="3.0" stroke="{color}" stroke-width="1.3" fill="none"/>',
            16, 16, 18)

    @staticmethod
    def arrow_left(color="currentColor"):
        return Icons._svg(f'<path d="M7 3L2 8L7 13" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" fill="none"/><line x1="3" y1="8" x2="14" y2="8" stroke="{color}" stroke-width="1.8" stroke-linecap="round"/>', 16, 16, 14)

    @staticmethod
    def arrow_right(color="currentColor"):
        return Icons._svg(f'<path d="M9 3L14 8L9 13" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" fill="none"/><line x1="2" y1="8" x2="13" y2="8" stroke="{color}" stroke-width="1.8" stroke-linecap="round"/>', 16, 16, 14)

    @staticmethod
    def search_mag(color="currentColor"):
        return Icons._svg(f'<circle cx="6.5" cy="6.5" r="4" stroke="{color}" stroke-width="1.3"/><path d="M9.5 9.5L13 13" stroke="{color}" stroke-width="1.3" stroke-linecap="round"/>', 16, 16)

    @staticmethod
    def close(color="currentColor"):
        return Icons._svg(f'<path d="M4 4L12 12M12 4L4 12" stroke="{color}" stroke-width="1.5" stroke-linecap="round"/>', 16, 16)

    @staticmethod
    def pencil(color="currentColor"):
        return Icons._svg(f'<path d="M11.5 1.5L14.5 4.5L5 14H2V11L11.5 1.5Z" stroke="{color}" stroke-width="1.2" stroke-linejoin="round"/>', 16, 16)

    @staticmethod
    def layout_pill(theme):
        """Pill-shaped layout switcher matching OpenSuite LayoutIcons.java.

        Three segments in a rounded pill: side-by-side (selected), stacked, single.
        Icons are simple filled rectangles as in the Java paintComponent.
        """
        bg = theme['border']
        sel = theme['control']
        icon_col = theme['text']
        return (
            f'<svg width="72" height="18" viewBox="0 0 72 18" xmlns="http://www.w3.org/2000/svg">'
            # pill background
            f'<rect x="0" y="0" width="72" height="18" rx="4" fill="{bg}"/>'
            # selected segment (first = side by side)
            f'<rect x="0" y="0" width="24" height="18" rx="4" fill="{sel}"/>'
            # fix: clip right corners of selected segment
            f'<rect x="12" y="0" width="12" height="18" fill="{sel}"/>'
            # side-by-side icon (white on selected blue) — two 4x8 rects
            f'<rect x="7" y="5" width="4" height="8" fill="white"/>'
            f'<rect x="13" y="5" width="4" height="8" fill="white"/>'
            # stacked icon (text color) — two 10x3 rects
            f'<rect x="31" y="5" width="10" height="3" fill="{icon_col}"/>'
            f'<rect x="31" y="10" width="10" height="3" fill="{icon_col}"/>'
            # single icon (text color) — one 10x8 rect
            f'<rect x="55" y="5" width="10" height="8" fill="{icon_col}"/>'
            f'</svg>'
        )

    @staticmethod
    def expand_all(color="currentColor"):
        return Icons._svg(f'<path d="M5 3L8 6L11 3M5 10L8 13L11 10" stroke="{color}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>', 16, 16)

    @staticmethod
    def chevron_down(color="currentColor"):
        return Icons._svg(f'<path d="M4 6L8 10L12 6" stroke="{color}" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round"/>', 16, 16)

    @staticmethod
    def filter_funnel(color="currentColor"):
        return Icons._svg(f'<path d="M1 2H15L10 8V13L6 15V8L1 2Z" stroke="{color}" stroke-width="1.2" stroke-linejoin="round" fill="none"/>', 16, 16)

    @staticmethod
    def globe(color="currentColor"):
        return Icons._svg(f'<circle cx="8" cy="8" r="6" stroke="{color}" stroke-width="1.2"/><path d="M2 8H14M8 2C6 4 5.5 6 5.5 8S6 12 8 14M8 2C10 4 10.5 6 10.5 8S10 12 8 14" stroke="{color}" stroke-width="1"/>', 16, 16)

    @staticmethod
    def dots_v(color="currentColor"):
        return Icons._svg(f'<circle cx="8" cy="3" r="1.3" fill="{color}"/><circle cx="8" cy="8" r="1.3" fill="{color}"/><circle cx="8" cy="13" r="1.3" fill="{color}"/>', 16, 16)

    @staticmethod
    def help_circle(color="currentColor"):
        return Icons._svg(f'<circle cx="8" cy="8" r="7" stroke="{color}" stroke-width="1.2"/><text x="5.2" y="12" font-family="sans-serif" font-size="11" font-weight="700" fill="{color}">?</text>', 16, 16)

    @staticmethod
    def sparkle(color="#FFFFFF"):
        return Icons._svg(f'<path d="M8 1L9.5 5.5L14 7L9.5 8.5L8 13L6.5 8.5L2 7L6.5 5.5Z" fill="{color}"/><circle cx="12" cy="3" r="1.2" fill="{color}"/><circle cx="4" cy="12" r="0.8" fill="{color}"/>', 16, 14)

    @staticmethod
    def lightning(color="currentColor"):
        return Icons._svg(f'<path d="M9 1L4 9H8L7 15L12 7H8L9 1Z" fill="{color}"/>', 16, 16)


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------

@dataclass
class HttpEntry:
    number: int = 0
    time: str = ""
    tool: str = "Repeater"
    method: str = "GET"
    host: str = ""
    port: int = 80
    secure: bool = False
    path: str = "/"
    query: str = ""
    param_count: int = 0
    status_code: int = 0
    length: int = 0
    duration_ms: int = 0
    comment: str = ""
    request_raw: str = ""
    response_raw: str = ""


# ---------------------------------------------------------------------------
# Annotation engine  highlights & redactions (like burp-screenshot-mode)
# ---------------------------------------------------------------------------

def _apply_annotations(raw: str, html_out: str, annotations: list[dict], target: str) -> str:
    """Apply highlight/redaction annotations to already-rendered HTML.

    Works by: matching patterns on the RAW text to find matched strings,
    then building an HTML-entity-aware pattern to find and wrap them in the HTML output.

    Each annotation dict:
      pattern  : str         regex or literal to match
      target   : "request" | "response" | "both"
      mode     : "highlight" | "rectangle" | "blur" | "opaque" | "replace"
      color    : str         CSS color (default: #ffff00 for highlight, #ff0000 for rectangle)
      text     : str         replacement text (only for mode="replace", default: "[REDACTED]")
      case     : bool        case-sensitive matching (default: True)
    """
    if not annotations:
        return html_out

    relevant = []
    for ann in annotations:
        ann_target = ann.get("target", "both")
        if ann_target == "both" or ann_target == target:
            relevant.append(ann)

    if not relevant:
        return html_out

    for ann in relevant:
        pattern = ann.get("pattern", "")
        if not pattern:
            continue
        mode = ann.get("mode", "highlight")
        flags = 0 if ann.get("case", True) else re.IGNORECASE

        try:
            matches = list(re.finditer(pattern, raw, flags))
        except re.error:
            matches = list(re.finditer(re.escape(pattern), raw, flags))

        if not matches:
            continue

        matched_texts = []
        seen = set()
        for m in matches:
            t = m.group(0)
            if t not in seen:
                matched_texts.append(t)
                seen.add(t)

        for text in matched_texts:
            html_pattern = _text_to_html_pattern(text)

            if mode == "replace":
                repl = html_mod.escape(ann.get("text", "[REDACTED]"))
                wrapper = f'<span class="ann-replaced">{repl}</span>'
                html_out = _safe_replace_in_html(html_out, html_pattern, wrapper, flags, is_replace=True)
            elif mode == "blur":
                html_out = _safe_replace_in_html(html_out, html_pattern,
                    'ann-blur', flags, wrap_class="ann-blur")
            elif mode == "opaque":
                html_out = _safe_replace_in_html(html_out, html_pattern,
                    'ann-opaque', flags, wrap_class="ann-opaque")
            elif mode == "rectangle":
                color = ann.get("color", "#ff0000")
                html_out = _safe_replace_in_html(html_out, html_pattern,
                    f'ann-rectangle" style="border-color:{color}', flags,
                    wrap_class=f'ann-rectangle" style="border-color:{color}')
            else:
                color = ann.get("color", "#ffff00")
                html_out = _safe_replace_in_html(html_out, html_pattern,
                    f'ann-highlight" style="background-color:{color}', flags,
                    wrap_class=f'ann-highlight" style="background-color:{color}')

    return html_out


_HTML_ESCAPE_MAP = {
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#x27;',
}

def _text_to_html_pattern(text: str) -> str:
    """Convert a plain-text string to a regex that matches its HTML-escaped form,
    allowing HTML tags between characters (syntax-highlighting spans)."""
    parts = []
    for ch in text:
        escaped = _HTML_ESCAPE_MAP.get(ch)
        if escaped:
            parts.append(f'(?:{re.escape(escaped)})')
        else:
            parts.append(re.escape(ch))
    tag_gap = r'(?:<[^>]*>)*'
    return tag_gap.join(parts)


def _safe_replace_in_html(html_text: str, pattern: str, replacement: str,
                          flags: int = 0, is_replace: bool = False,
                          wrap_class: str = None) -> str:
    """Replace pattern matches only inside content lines (<span class="cl">...</span>)."""
    def replace_in_cl(m):
        content = m.group(1)
        if is_replace:
            new_content = re.sub(pattern, replacement, content, flags=flags)
        elif wrap_class:
            def wrap_match(mm):
                return f'<span class="{wrap_class}">{mm.group(0)}</span>'
            new_content = re.sub(pattern, wrap_match, content, flags=flags)
        else:
            new_content = content
        return '<span class="cl">' + new_content + '</span>'

    return re.sub(r'<span class="cl">(.*?)</span>(?=</span>)', replace_in_cl, html_text)


# ---------------------------------------------------------------------------
# HTTP syntax highlighting
# ---------------------------------------------------------------------------

def highlight_http(raw: str, is_response: bool = False, theme: dict = None) -> str:
    if theme is None:
        theme = LIGHT
    lines = raw.split("\n")
    # Strip trailing empty lines (Burp does not show dangling blank line numbers)
    while lines and lines[-1].strip() == "" and lines[-1].rstrip("\r") == "":
        lines.pop()
    out = []
    in_body = False

    for i, line in enumerate(lines, 1):
        line = line.rstrip("\r")
        escaped = html_mod.escape(line)
        ln = f'<span class="ln">{i}</span>'

        if not in_body and line.strip() == "":
            in_body = True
            out.append(f'<span>{ln}<span class="cl">{escaped}</span></span>')
            continue

        if not in_body:
            if i == 1:
                parts = escaped.split(" ", 2)
                if is_response and len(parts) >= 2:
                    proto = f'<span class="hl-start">{parts[0]}</span>'
                    code = parts[1]
                    code_cls = "hl-ok" if code.startswith("2") else "hl-error" if code.startswith(("4","5")) else "hl-warn"
                    rest = f' {parts[2]}' if len(parts) > 2 else ""
                    out.append(f'<span>{ln}<span class="cl">{proto} <span class="{code_cls}">{code}{rest}</span></span></span>')
                else:
                    if len(parts) >= 1:
                        method = f'<span class="hl-method">{parts[0]}</span>'
                        rest = " ".join(parts[1:])
                        out.append(f'<span>{ln}<span class="cl">{method} {rest}</span></span>' if rest else f'<span>{ln}<span class="cl">{method}</span></span>')
                    else:
                        out.append(f'<span>{ln}<span class="cl">{escaped}</span></span>')
            else:
                colon = line.find(":")
                if colon > 0:
                    name = html_mod.escape(line[:colon])
                    raw_val = line[colon+1:].strip()
                    hdr_lower = line[:colon].lower()
                    if hdr_lower == "cookie":
                        val_html = _highlight_cookie(raw_val)
                    elif "=" in raw_val and "&" in raw_val:
                        val_html = _highlight_params(raw_val)
                    else:
                        val_html = f'<span class="hl-hval">{html_mod.escape(raw_val)}</span>'
                    out.append(f'<span>{ln}<span class="cl"><span class="hl-name">{name}:</span> {val_html}</span></span>')
                else:
                    out.append(f'<span>{ln}<span class="cl">{escaped}</span></span>')
        else:
            colored = _highlight_body(line, theme)
            out.append(f'<span>{ln}<span class="cl">{colored}</span></span>')

    return "\n".join(out)


def _val_span(raw: str) -> str:
    escaped = html_mod.escape(raw)
    cls = "hl-number" if re.fullmatch(r'-?\d+', raw.strip()) else "hl-value"
    return f'<span class="{cls}">{escaped}</span>'


def _highlight_cookie(raw_val: str) -> str:
    parts = re.split(r'(;\s*)', raw_val)
    out = []
    for part in parts:
        if part.startswith(';') or part.strip() == '':
            out.append(html_mod.escape(part))
        elif '=' in part:
            eq = part.index('=')
            pname = html_mod.escape(part[:eq])
            pval_raw = part[eq+1:]
            pval_html = html_mod.escape(pval_raw)
            out.append(f'<span class="hl-param">{pname}</span>=<span class="hl-cookie-val">{pval_html}</span>')
        else:
            out.append(html_mod.escape(part))
    return ''.join(out)


def _highlight_params(raw_val: str) -> str:
    parts = re.split(r'(&)', raw_val)
    out = []
    for part in parts:
        if part == '&':
            out.append('&amp;')
        elif '=' in part:
            eq = part.index('=')
            pname = html_mod.escape(part[:eq])
            pval = part[eq+1:]
            out.append(f'<span class="hl-param">{pname}</span>={_val_span(pval)}')
        else:
            out.append(html_mod.escape(part))
    return ''.join(out)


def _highlight_body(line: str, theme: dict) -> str:
    escaped = html_mod.escape(line)
    escaped = re.sub(
        r'(&quot;)((?:[^&]|&(?!quot;))*?)(&quot;)\s*:',
        lambda m: f'<span class="hl-key">{m.group(1)}{m.group(2)}{m.group(3)}</span>:',
        escaped
    )
    escaped = re.sub(
        r':\s*(&quot;)((?:[^&]|&(?!quot;))*?)(&quot;)',
        lambda m: f': <span class="hl-string">{m.group(1)}{m.group(2)}{m.group(3)}</span>',
        escaped
    )
    escaped = re.sub(
        r'(?<![a-zA-Z0-9_&])(-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)(?![a-zA-Z0-9_])',
        r'<span class="hl-number">\1</span>',
        escaped
    )
    escaped = re.sub(r'\b(true|false|null)\b', r'<span class="hl-bool">\1</span>', escaped)
    escaped = re.sub(r'(&lt;/?)([\w:-]+)', r'<span class="hl-tag">\1\2</span>', escaped)
    escaped = re.sub(r'\b([\w:-]+)(=)(&quot;)', r'<span class="hl-param">\1</span>\2<span class="hl-value">\3', escaped)
    escaped = re.sub(r'(&lt;!--.*?--&gt;)', r'<span class="hl-comment">\1</span>', escaped)
    return escaped


# ---------------------------------------------------------------------------
# CSS  all values from OpenSuite Theme.java / PillTabbedPaneUI / FlatButtonUI
# ---------------------------------------------------------------------------

def generate_css(theme: dict, font_size: int = 14, max_lines: int = 99) -> str:
    # OpenSuite Theme.java / Ui.java dynamic font system:
    #   DEFAULT_FONT_SIZE = 11;  FONT_SIZE = baseFontSize() → 9..24
    #   fontGrowth() = FONT_SIZE - DEFAULT_FONT_SIZE
    #   MONO = new Font(Font.MONOSPACED, Font.PLAIN, FONT_SIZE)  → Courier New
    #   HEADING = new Font("Dialog", Font.BOLD, FONT_SIZE + 2)
    #   LineGutter width = charWidth('0') * max(2,digits) + 7
    #   Table rowHeight  = FONT_SIZE + 7
    #   Editor margin    = Insets(2, 5, 2, 4)
    #
    # BurpLaf.properties:
    #   Button.arc=8, Component.arc=8
    #   TabbedPane.suite.tabInsets=12,10,12,10
    #   TabbedPane.lozenge.tabInsets=7,10,7,10
    #   TabbedPane.message.tabInsets=10,15,10,15
    #   TabbedPane.tabSelectionHeight=3

    fs = font_size
    growth = fs - 11
    heading_fs = fs + 2
    # Java Swing Courier New FontMetrics: ascent+descent+leading ≈ fs + 2
    code_lh = fs + 2
    # OpenSuite LineGutter: charWidth('0') * max(2,digits) + 7
    # CSS box-sizing:border-box → width includes padding(2+3) + border(1)
    char_w = round(fs * 0.6 + 0.5)
    digits = max(2, len(str(max_lines)))
    gutter_w = char_w * digits + 6
    return f"""
* {{ margin:0; padding:0; box-sizing:border-box; }}
/* FlatLaf ScrollBar: width=10, thumbInsets=2,2,2,2, thumbArc=999 */
::-webkit-scrollbar {{ width:10px; height:10px; }}
::-webkit-scrollbar-track {{ background:{theme['sb_track']}; }}
::-webkit-scrollbar-thumb {{ background:{theme['sb_thumb']}; border:2px solid {theme['sb_track']}; border-radius:999px; }}
::-webkit-scrollbar-thumb:hover {{ background:{theme['sb_thumb_hov']}; }}
::-webkit-scrollbar-corner {{ background:{theme['sb_track']}; }}
body {{
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', system-ui, sans-serif;
    font-size: {fs}px;
    color: {theme['text']};
    background: {theme['bg']};
    overflow: hidden;
    -webkit-font-smoothing: antialiased;
    line-height: 1.35;
}}

/* ===== Window chrome ===== */
.burp-window {{
    display:flex; flex-direction:column;
    width:100%; height:100vh;
    border:1px solid {theme['border']}; background:{theme['content']};
}}

/* ===== Menu Bar ===== */
.menu-bar {{
    display:flex; align-items:center; height:28px; flex-shrink:0;
    background:{theme['menubar_bg']}; border-bottom:1px solid {theme['border']};
    padding:0 4px; font-size:13px; user-select:none;
}}
.menu-bar .m-logo {{
    display:flex; align-items:center; gap:6px; padding:0 8px 0 4px; font-weight:700; color:{theme['accent']};
}}
.menu-bar .m-item {{
    padding:3px 8px; color:{theme['text']}; cursor:default; font-size:13px; border-radius:3px;
}}
.menu-bar .m-item:hover {{ background:{theme['surface']}; }}
.menu-bar .m-title {{
    flex:1; text-align:center; color:{theme['disabled_text']}; font-size:12px;
    overflow:hidden; text-overflow:ellipsis; white-space:nowrap;
}}
.menu-bar .m-right {{
    display:flex; align-items:center; gap:2px; padding-right:2px;
}}
.menu-bar .m-icon {{
    display:flex; align-items:center; justify-content:center;
    width:22px; height:22px; cursor:pointer; color:{theme['icon']}; border-radius:3px;
}}
.menu-bar .m-icon:hover {{ background:{theme['surface']}; }}
.menu-bar .wc {{ display:flex; }}
.menu-bar .wc span {{
    width:46px; height:28px; display:flex; align-items:center;
    justify-content:center; color:{theme['text']}; font-size:13px; cursor:pointer;
}}
.menu-bar .wc span:hover {{ background:{theme['surface']}; }}
.menu-bar .wc span:last-child:hover {{ background:#E81123; color:#fff; }}

/* ===== Tool Tabs (suite style) ===== */
.tool-tabs {{
    display:flex; align-items:flex-end; height:38px; flex-shrink:0;
    background:{theme['suite_tab_bg']}; border-bottom:1px solid {theme['border']};
    padding:0 8px; overflow-x:auto; overflow-y:hidden; user-select:none;
}}
.tool-tabs::-webkit-scrollbar {{ display:none; }}
.tt {{
    padding:12px 10px 12px; font-size:13px; color:{theme['tab_text']};
    cursor:pointer; border-bottom:3px solid transparent; white-space:nowrap;
}}
.tt:hover {{ color:{theme['tab_active']}; }}
.tt.on {{
    color:{theme['tab_active']}; border-bottom-color:{theme['accent']}; font-weight:600;
}}
.tt .count {{
    display:inline-flex; align-items:center; justify-content:center;
    min-width:16px; height:16px; padding:0 4px; margin-left:5px;
    background:{theme['badge_bg']}; border-radius:8px; font-size:11px; color:{theme['badge_text']};
}}
.tt-right {{
    margin-left:auto; display:flex; align-items:center; gap:6px;
    padding:6px 8px 8px; font-size:13px; white-space:nowrap;
}}

/* ===== Repeater ===== */
.rep-wrap {{
    display:flex; flex-direction:column; flex:1; min-height:0; background:{theme['bg']};
}}

/* Sub-tab strip  lozenge style from BurpLaf.properties */
.rep-tabs {{
    display:flex; flex-wrap:wrap; align-items:center;
    background:{theme['bg']}; padding:7px 7px 7px 7px;
    gap:4px; min-height:46px; border-bottom:1px solid {theme['border']}; flex-shrink:0;
}}
.rep-t {{
    display:inline-flex; align-items:center; gap:6px;
    padding:7px 10px; height:auto;
    background:{theme['loz_bg']}; border-radius:8px;
    font-size:13px; color:{theme['tab_text']}; cursor:pointer;
    white-space:nowrap;
}}
.rep-t.on {{
    background:{theme['loz_bg']}; color:{theme['tab_active']};
    box-shadow:inset 0 -3px 0 {theme['accent_core']};
    font-weight:500;
}}
.rep-t .xt {{
    font-size:10px; color:{theme['disabled_text']}; cursor:pointer;
    line-height:1; display:flex; padding:2px; border-radius:3px;
}}
.rep-t .xt:hover {{ background:{theme['border']}; }}
.rep-t-plus {{
    padding:0 8px; color:{theme['disabled_text']}; cursor:pointer; font-size:14px;
    display:flex; align-items:center; height:26px; border-radius:4px;
}}
.rep-t-plus:hover {{ background:{theme['surface']}; }}

/* Toolbar */
.rep-toolbar {{
    display:flex; align-items:center; padding:5px 8px;
    border-bottom:1px solid {theme['border']}; background:{theme['bg']};
    gap:5px; min-height:40px; flex-shrink:0;
}}
.btn-send {{
    display:inline-flex; align-items:center; justify-content:center;
    background:{theme['accent']}; color:{theme['accent_text']};
    border:none; border-radius:4px; padding:0 18px;
    font-size:13px; font-weight:700; cursor:pointer;
    height:28px; white-space:nowrap; font-family:inherit;
}}
.btn-icon {{
    display:flex; align-items:center; justify-content:center;
    background:{theme['surface']}; border:1px solid {theme['border']};
    border-radius:4px; width:28px; height:28px; cursor:pointer; color:{theme['icon']};
}}
.btn-text {{
    display:inline-flex; align-items:center;
    background:{theme['surface']}; border:1px solid {theme['border']};
    border-radius:4px; padding:0 20px; height:28px; font-size:13px; font-weight:700;
    color:{theme['text']}; cursor:default; font-family:inherit;
}}
.btn-ai {{
    display:inline-flex; align-items:center; justify-content:center; gap:5px;
    background:{theme['ai_btn']};
    color:#FFFFFF; border:none; border-radius:4px; padding:0 14px;
    font-size:13px; font-weight:700; cursor:pointer;
    height:28px; white-space:nowrap; font-family:inherit;
}}
.btn-nav {{
    display:inline-flex; align-items:center;
    background:{theme['content']}; border:1px solid {theme['border']};
    border-radius:4px; height:24px; cursor:pointer;
    color:{theme['icon']}; gap:0; overflow:hidden;
}}
.btn-nav .nav-arrow {{
    display:flex; align-items:center; justify-content:center;
    width:28px; height:100%;
}}
.btn-nav .nav-chev {{
    display:flex; align-items:center; justify-content:center;
    width:16px; height:100%; font-size:8px; color:{theme['disabled_text']};
    border-left:1px solid {theme['border']};
}}
.tb-spacer {{ flex:1; }}
.tb-target {{
    font-size:13px; color:{theme['text']}; display:flex; align-items:center; gap:2px;
}}
.tb-target-label {{ color:{theme['text']}; font-weight:400; margin-right:3px; }}
.tb-target-url {{ font-weight:600; }}
.tb-sep {{ width:1px; height:18px; background:{theme['separator']}; margin:0 8px; }}
.tb-version {{ color:{theme['text']}; font-size:13px; }}

/* ===== Message Panes ===== */
.msg-split {{ display:flex; flex:1; overflow:hidden; min-height:0; }}
.msg-pane {{
    flex:1; display:flex; flex-direction:column; min-width:0;
    overflow:hidden; background:{theme['content']};
}}
.msg-pane + .msg-pane {{ border-left:1px solid {theme['border']}; }}

.pane-head {{
    padding:7px 12px 10px 16px; font-size:{heading_fs}px; font-weight:500;
    color:{theme['text_header']}; background:{theme['content']};
    display:flex; align-items:center; justify-content:space-between;
    min-height:{fs + 18}px; user-select:none; flex-shrink:0;
}}
.layout-btns {{ display:flex; align-items:center; }}

/* View tabs  message style: tabInsets 10,15,10,15 */
.view-tabs {{
    display:flex; align-items:flex-end; background:{theme['msg_tab_bg']};
    border-bottom:1px solid {theme['border']}; padding:0;
    height:32px; position:relative; user-select:none; flex-shrink:0;
    margin-top:2px;
}}
.vt {{
    padding:8px 12px 7px; font-size:{fs}px; color:{theme['tab_text']}; margin-left:4px;
    cursor:pointer; border-bottom:3px solid transparent; white-space:nowrap;
}}
.vt:first-child {{
    margin-left:0; padding-left:16px;
}}
.vt.on {{
    color:{theme['tab_active']}; border-bottom-color:{theme['accent']};
}}
.vt-bar {{
    position:absolute; right:6px; top:50%; transform:translateY(-50%);
    display:flex; gap:1px; align-items:center;
}}
.vt-btn {{
    width:22px; height:22px; display:flex; align-items:center; justify-content:center;
    cursor:pointer; color:{theme['icon']}; border-radius:4px;
}}

/* Code content — Java Swing Font.MONOSPACED (Courier New), line-height from FontMetrics */
.msg-body {{
    flex:1; overflow:auto; min-height:0;
    background: linear-gradient(to right,
        {theme['gutter']} {gutter_w}px,
        {theme['gutter_border']} {gutter_w}px,
        {theme['gutter_border']} {gutter_w + 1}px,
        {theme['content']} {gutter_w + 1}px);
}}
.msg-body pre {{
    font-family: 'Courier New', Courier, monospace;
    font-size: {fs}px; line-height:{code_lh}px; padding:0; margin:0;
    white-space:pre-wrap; word-break:break-all; color:{theme['code_text']};
    tab-size:4; display:table; width:100%; border-collapse:collapse;
}}
.msg-body pre > span {{ display:table-row; }}
.msg-body pre > span:hover {{ background:{theme['current_line']}; }}

/* Line numbers — compact gutter matching Burp JAR */
.ln {{
    display:table-cell; width:{gutter_w}px; min-width:{gutter_w}px; text-align:right;
    color:{theme['gutter_text']}; user-select:none; padding:0 3px 0 2px;
    font-size:{fs}px; background:{theme['gutter']}; border-right:1px solid {theme['gutter_border']};
    vertical-align:top; font-family:inherit; position:sticky; left:0;
}}
.cl {{ display:table-cell; padding:0 5px 0 4px; vertical-align:top; }}

/* Syntax colors */
.hl-method {{ color:{theme['code_first']}; }}
.hl-start {{ color:{theme['code_first']}; }}
.hl-name {{ color:{theme['code_name']}; }}
.hl-hval {{ color:{theme['code_hval']}; }}
.hl-key {{ color:{theme['code_key']}; }}
.hl-string {{ color:{theme['code_string']}; }}
.hl-number {{ color:{theme['code_number']}; }}
.hl-tag {{ color:{theme['code_tag']}; }}
.hl-param {{ color:{theme['code_name']}; }}
.hl-value {{ color:{theme['code_string']}; }}
.hl-cookie-val {{ color:{theme['code_value']}; }}
.hl-comment {{ color:{theme['code_comment']}; font-style:italic; }}
.hl-punc {{ color:{theme['code_text']}; }}
.hl-bool {{ color:{theme['code_number']}; }}
.hl-ok {{ color:{theme['code_first']}; }}
.hl-error {{ color:{theme['code_first']}; }}
.hl-warn {{ color:{theme['code_first']}; }}

/* Annotation: highlights & redactions */
.ann-highlight {{
    padding:1px 0;
    border-radius:2px;
}}
.ann-rectangle {{
    border:2px solid;
    border-radius:3px;
    padding:0 2px;
}}
.ann-blur {{
    color:transparent;
    background:linear-gradient(90deg,
        {theme['muted']}22 0%, {theme['muted']}88 15%, {theme['muted']}44 30%,
        {theme['muted']}99 45%, {theme['muted']}33 60%, {theme['muted']}77 75%,
        {theme['muted']}55 90%, {theme['muted']}22 100%);
    border-radius:3px;
    user-select:none;
    -webkit-user-select:none;
}}
.ann-opaque {{
    background:{theme['text']};
    color:{theme['text']};
    border-radius:2px;
    padding:0 2px;
    user-select:none;
    -webkit-user-select:none;
}}
.ann-replaced {{
    background:{theme['text']};
    color:{theme['content']};
    border-radius:2px;
    padding:0 4px;
    font-weight:600;
    letter-spacing:0.5px;
}}

/* Search bar */
.search-bar {{
    display:flex; align-items:center; padding:0 6px; height:40px;
    background:{theme['content']}; border-top:1px solid {theme['border']};
    gap:4px; min-height:40px; flex-shrink:0;
}}
.sb-btn {{
    width:22px; height:22px; display:flex; align-items:center; justify-content:center;
    color:{theme['icon']}; cursor:pointer; border-radius:3px; flex-shrink:0;
}}
.sb-arrow {{
    width:22px; height:22px; display:flex; align-items:center; justify-content:center;
    cursor:pointer; flex-shrink:0; border-radius:4px;
    border:1px solid {theme['sb_thumb_hov']}; background:{theme['sb_track']};
    transition:background 0.15s;
}}
.sb-arrow:hover {{
    background:{theme['sb_thumb']};
}}
.sb-input {{
    flex:1; height:22px;
    border:1px solid {theme['field_border']}; border-radius:4px;
    padding:3px 26px 3px 8px; font-size:12px; background:{theme['field_bg']};
    color:{theme['text']}; outline:none; font-family:inherit;
}}
.sb-wrap {{
    position:relative; flex:1; display:flex; align-items:center; margin-left:4px;
}}
.sb-wrap .sb-mag {{
    position:absolute; right:4px; top:50%; transform:translateY(-50%);
    display:flex; color:{theme['icon_disabled']}; pointer-events:none;
}}
.sb-hl {{ color:{theme['disabled_text']}; font-size:12px; white-space:nowrap; margin-left:12px; }}

/* ===== Inspector ===== */
.inspector {{
    width:280px; min-width:280px; border-left:1px solid {theme['border']};
    background:{theme['bg']}; display:flex; flex-direction:row; overflow:hidden;
}}
.insp-body {{ flex:1; display:flex; flex-direction:column; overflow-y:auto; }}
.insp-head {{
    display:flex; align-items:center; justify-content:space-between;
    padding:7px 8px; border-bottom:1px solid {theme['border']}; min-height:36px;
}}
.insp-title {{ font-weight:700; font-size:15px; color:{theme['text_header']}; }}
.insp-actions {{ display:flex; gap:3px; color:{theme['icon']}; }}
.insp-actions .ia-btn {{
    display:flex; align-items:center; justify-content:center;
    width:20px; height:20px; cursor:pointer; border-radius:3px;
}}
.insp-sec {{ border-bottom:1px solid {theme['border']}; }}
.insp-sec-head {{
    display:flex; align-items:center; justify-content:space-between;
    padding:8px 10px; cursor:pointer; font-size:13px; color:{theme['text']};
}}
.insp-sec-head .cnt {{ display:inline-flex; align-items:center; gap:4px; }}
.insp-sec-head .badge {{
    background:{theme['badge_bg']}; border-radius:10px; padding:1px 7px;
    font-size:12px; color:{theme['badge_text']}; min-width:20px; text-align:center;
}}
.insp-sec-head .chev {{ color:{theme['muted']}; display:flex; align-items:center; }}

/* Inspector side tabs */
.insp-side {{
    display:flex; flex-direction:column; border-left:1px solid {theme['border']};
    background:{theme['bg']}; width:26px; min-width:26px; padding-top:4px; gap:2px;
}}
.insp-side .is-tab {{
    writing-mode:vertical-rl; text-orientation:mixed; padding:8px 3px;
    font-size:11px; color:{theme['tab_text']}; cursor:pointer; white-space:nowrap;
    border-left:2px solid transparent; text-align:center; user-select:none;
}}
.insp-side .is-tab.on {{
    color:{theme['tab_active']}; border-left-color:{theme['accent']}; font-weight:500;
}}
.insp-side .is-gear {{
    display:flex; align-items:center; justify-content:center;
    padding:6px 3px; cursor:pointer;
}}

/* ===== Status / Bottom Bar ===== */
.rep-status {{
    display:flex; align-items:center; justify-content:space-between;
    padding:0 8px; height:24px; background:{theme['bg']};
    border-top:1px solid {theme['border']}; font-size:12px; color:{theme['text']};
}}
.bottom-bar {{
    display:flex; align-items:center; justify-content:space-between;
    height:24px; background:{theme['bg']}; border-top:1px solid {theme['border']};
    padding:0 8px; font-size:12px; color:{theme['text']}; user-select:none;
}}
.bottom-bar .left, .bottom-bar .right {{ display:flex; align-items:center; gap:10px; }}
.bottom-bar .dot {{
    display:inline-block; width:6px; height:6px; border-radius:50%;
    background:{theme['ok']}; margin-left:3px; vertical-align:middle;
}}

/* ===== Logger/History ===== */
.hist-wrap {{ display:flex; flex-direction:column; flex:1; min-height:0; }}
.filter-bar {{
    display:flex; align-items:center; padding:4px 8px; gap:8px;
    font-size:12px; color:{theme['text']}; background:{theme['bg']};
    border-bottom:1px solid {theme['border']};
}}
.f-pill {{
    display:inline-flex; align-items:center; gap:5px; padding:3px 8px;
    font-size:12px; color:{theme['text']}; cursor:pointer; flex:1;
}}
.f-pill .f-icon {{ color:{theme['icon']}; display:flex; flex-shrink:0; }}
.toggle {{
    display:inline-flex; align-items:center; gap:5px; cursor:pointer; white-space:nowrap;
}}
.toggle-track {{
    width:36px; height:18px; border-radius:9px; background:{theme['toggle_track']};
    position:relative; flex-shrink:0;
}}
.toggle-track .toggle-thumb {{
    width:14px; height:14px; border-radius:50%; background:white;
    position:absolute; top:2px; right:2px;
}}
.hist-table-wrap {{
    flex:0 0 auto; max-height:35%; overflow:auto;
    border-bottom:2px solid {theme['border']};
}}
table.ht {{
    width:100%; border-collapse:collapse; font-size:12px; table-layout:fixed;
}}
table.ht th {{
    background:{theme['header']}; color:{theme['text']}; font-weight:500;
    padding:4px 6px; text-align:left; border-bottom:1px solid {theme['border']};
    border-right:1px solid {theme['border']}; position:sticky; top:0; z-index:1;
    white-space:nowrap; font-size:12px; overflow:hidden; text-overflow:ellipsis;
}}
table.ht td {{
    padding:3px 6px; border-bottom:1px solid {theme['border']};
    border-right:1px solid {theme['border']}; white-space:nowrap;
    overflow:hidden; text-overflow:ellipsis; font-size:12px;
}}
table.ht tr.sel td {{ background:{theme['selected']}; }}
table.ht tr:hover td {{ background:{theme['current_line']}; }}
table.ht tr.sel:hover td {{ background:{theme['selected']}; }}
.hist-detail {{ flex:1; min-height:0; overflow:hidden; }}
"""


# ---------------------------------------------------------------------------
# HTML builders
# ---------------------------------------------------------------------------

def _menu_bar(title: str = "Temporary Project", theme: dict = None) -> str:
    if theme is None:
        theme = LIGHT
    return f"""<div class="menu-bar">
    <div class="m-logo">
        <svg width="12" height="12" viewBox="0 0 14 14"><circle cx="7" cy="7" r="7" fill="#DB612F"/></svg>
    </div>
    <span class="m-item" style="color:#DB612F;font-weight:700">Burp</span>
    <span class="m-item">Project</span>
    <span class="m-item">Intruder</span>
    <span class="m-item">Repeater</span>
    <span class="m-item">View</span>
    <span class="m-item">Help</span>
    <span class="m-title">{html_mod.escape(title)} — Burp Suite Professional v2026.10.2</span>
    <div class="m-right">
        <span class="m-icon"><svg width="16" height="16" viewBox="0 0 16 16" fill="none"><path d="M8 1.5C5.8 1.5 4 3.3 4 5.5V8L2.5 10.5H13.5L12 8V5.5C12 3.3 10.2 1.5 8 1.5Z" stroke="{theme['icon']}" stroke-width="1.2"/><path d="M6.5 12.5C6.5 13.3 7.2 14 8 14C8.8 14 9.5 13.3 9.5 12.5" stroke="{theme['icon']}" stroke-width="1.2"/></svg></span>
        <span class="m-icon"><svg width="16" height="16" viewBox="0 0 16 16" fill="none"><circle cx="8" cy="8" r="2" stroke="{theme['icon']}" stroke-width="1.2"/><path d="M8 2V3.3M8 12.7V14M14 8H12.7M3.3 8H2M12 4L11 5M5 11L4 12M12 12L11 11M5 5L4 4" stroke="{theme['icon']}" stroke-width="1.2" stroke-linecap="round"/></svg></span>
        <div class="wc">
            <span title="Minimize">&#8211;</span>
            <span title="Maximize">&#9633;</span>
            <span title="Close">&#10005;</span>
        </div>
    </div>
</div>"""


def _tool_tabs(active: str = "Repeater", tab_count: int = 1, theme: dict = None) -> str:
    if theme is None:
        theme = LIGHT
    tools = [
        ("Dashboard", None), ("Target", None), ("Proxy", 3),
        ("Intruder", None), ("Repeater", tab_count),
        ("Sequencer", None), ("Decoder", None), ("Comparer", None),
        ("Logger", None), ("Organizer", None), ("Extensions", 2),
        ("Discover", None), ("HaE", None),
    ]
    tabs = []
    for t, cnt in tools:
        cls = "tt on" if t == active else "tt"
        badge = f' <span class="count">{cnt}</span>' if cnt else ""
        tabs.append(f'<span class="{cls}">{t}{badge}</span>')
    right = f"""<div class="tt-right">
        <span class="vt-btn" title="Extensions">{Icons.globe(theme['icon'])}</span>
        <span class="vt-btn" title="Search">{Icons.search_mag(theme['icon'])}</span>
        <span class="vt-btn" title="Settings">{Icons.gear(theme['icon'])}</span>
        <span style="color:#FF6633;font-weight:700;display:flex;align-items:center;gap:4px;margin-left:6px">{Icons.lightning("#FF6633")} Burp AT</span>
    </div>"""
    return f'<div class="tool-tabs">{"".join(tabs)}{right}</div>'


def _view_tabs(has_render: bool = False, theme: dict = None, is_request: bool = False) -> str:
    if theme is None:
        theme = LIGHT
    render_tab = '<span class="vt">Render</span>' if has_render else ""
    markinfo_tab = '<span class="vt">MarkInfo</span>' if is_request else ""
    return f"""<div class="view-tabs">
    <span class="vt on">Pretty</span>
    <span class="vt">Raw</span>
    <span class="vt">Hex</span>
    {markinfo_tab}{render_tab}
    <div class="vt-bar">
        <span class="vt-btn">{Icons.eye_off(theme['icon'])}</span>
        <span class="vt-btn">{Icons.word_wrap(theme['icon'], active=True)}</span>
        <span class="vt-btn">{Icons.line_endings(theme['icon'])}</span>
        <span class="vt-btn">{Icons.hamburger(theme['icon'])}</span>
    </div>
</div>"""


def _search_bar(theme: dict = None) -> str:
    if theme is None:
        theme = LIGHT
    return f"""<div class="search-bar">
    <span class="sb-btn" title="Help">{Icons.search_help(theme['icon'])}</span>
    <span class="sb-btn" title="Settings">{Icons.search_gear(theme['icon'])}</span>
    <span class="sb-arrow" title="Previous match">{Icons.arrow_left(theme['icon_disabled'])}</span>
    <span class="sb-arrow" title="Next match">{Icons.arrow_right(theme['icon_disabled'])}</span>
    <div class="sb-wrap">
        <input class="sb-input" type="text" placeholder="Search" readonly>
        <span class="sb-mag">{Icons.search_mag(theme['icon_disabled'])}</span>
    </div>
    <span class="sb-hl">0 highlights</span>
</div>"""


def _parse_start_line(raw: str) -> dict:
    lines = raw.strip().split("\n")
    if not lines:
        return {}
    first = lines[0].strip().rstrip("\r")
    info = {"start_line": first}
    m = re.match(r'^(GET|POST|PUT|DELETE|PATCH|HEAD|OPTIONS|TRACE|CONNECT)\s+(\S+)\s+(HTTP/\S+)', first)
    if m:
        info["method"] = m.group(1)
        info["path"] = m.group(2)
        info["version"] = m.group(3)
    m2 = re.match(r'^(HTTP/\S+)\s+(\d+)\s*(.*)', first)
    if m2:
        info["version"] = m2.group(1)
        info["status"] = int(m2.group(2))
        info["reason"] = m2.group(3)
    for line in lines[1:]:
        line = line.strip().rstrip("\r")
        if line == "":
            break
        if line.lower().startswith("host:"):
            info["host"] = line.split(":", 1)[1].strip()
    return info


def _inspector_html(request_raw: str, response_raw: str, theme: dict) -> str:
    req_headers = []
    resp_headers = []
    req_cookies = []
    req_params = []
    req_info = _parse_start_line(request_raw)

    for line in request_raw.strip().split("\n")[1:]:
        line = line.strip().rstrip("\r")
        if line == "":
            break
        if ":" in line:
            req_headers.append(line)
            if line.lower().startswith("cookie:"):
                cookies = line.split(":", 1)[1].strip().split(";")
                req_cookies.extend(c.strip() for c in cookies if c.strip())

    path = req_info.get("path", "/")
    if "?" in path:
        qs = path.split("?", 1)[1]
        req_params = [p for p in qs.split("&") if p]

    for line in (response_raw or "").strip().split("\n")[1:]:
        line = line.strip().rstrip("\r")
        if line == "":
            break
        if ":" in line:
            resp_headers.append(line)

    attrs = []
    if req_info.get("method"):
        attrs.append(("Method", req_info["method"]))
    if req_info.get("path"):
        attrs.append(("Path", req_info["path"]))
    if req_info.get("version"):
        attrs.append(("Protocol", req_info["version"]))

    sections = [
        ("Request attributes", len(attrs)),
        ("Request query parameters", len(req_params)),
        ("Request cookies", len(req_cookies)),
        ("Request headers", len(req_headers)),
    ]
    if resp_headers:
        sections.append(("Response headers", len(resp_headers)))

    sec_html = []
    for name, count in sections:
        sec_html.append(f"""<div class="insp-sec">
    <div class="insp-sec-head">
        <span>{html_mod.escape(name)}</span>
        <span class="cnt">
            <span class="badge">{count}</span>
            <span class="chev">{Icons.chevron_down(theme['muted'])}</span>
        </span>
    </div>
</div>""")

    return f"""<div class="inspector">
    <div class="insp-body">
        <div class="insp-head">
            <span class="insp-title">Inspector</span>
            <div class="insp-actions">
                <span class="ia-btn"><svg width="14" height="14" viewBox="0 0 16 16" fill="none"><rect x="1" y="2" width="6" height="12" rx="1" stroke="{theme['icon']}" stroke-width="1.2"/><rect x="9" y="2" width="6" height="12" rx="1" stroke="{theme['icon']}" stroke-width="1.2"/></svg></span>
                <span class="ia-btn"><svg width="14" height="14" viewBox="0 0 16 16" fill="none"><rect x="2" y="1" width="12" height="14" rx="1" fill="{theme['icon']}"/></svg></span>
                <span class="ia-btn">{Icons.chevron_down(theme['muted'])}</span>
                <span class="ia-btn">{Icons.close(theme['icon'])}</span>
            </div>
        </div>
        {"".join(sec_html)}
    </div>
    <div class="insp-side">
        <span class="is-tab on">Inspector</span>
        <span class="is-tab">Notes</span>
        <span class="is-tab">Explanations</span>
        <span style="flex:1"></span>
        <span class="is-gear">{Icons.gear(theme['icon_disabled'])}</span>
    </div>
</div>"""


# ---------------------------------------------------------------------------
# Repeater view
# ---------------------------------------------------------------------------

def render_repeater(
    request_raw: str,
    response_raw: str = "",
    target: str = "",
    tab_name: str = "1",
    status_text: str = "Ready",
    response_info: str = "",
    theme_name: str = "light",
    project_name: str = "Temporary Project",
    show_inspector: bool = True,
    font_size: int = 14,
) -> str:
    theme = DARK if theme_name == "dark" else LIGHT

    if not target:
        info = _parse_start_line(request_raw)
        host = info.get("host", "")
        if host:
            target = f"https://{host}" if "443" in host else f"http://{host}"

    target_display = target if target else "Not specified"

    resp_info = _parse_start_line(response_raw) if response_raw else {}
    if not response_info and response_raw:
        resp_len = len(response_raw.encode())
        response_info = f"{resp_len:,} bytes | 85 millis"

    version = resp_info.get("version", "HTTP/1")
    version_display = "HTTP/2" if version.startswith("HTTP/2") else "HTTP/1"

    req_hl = highlight_http(request_raw, is_response=False, theme=theme)
    resp_hl = highlight_http(response_raw, is_response=True, theme=theme) if response_raw else ""

    max_lines = max(len(request_raw.split("\n")), len(response_raw.split("\n")) if response_raw else 0)

    inspector = ""
    if show_inspector and response_raw:
        inspector = _inspector_html(request_raw, response_raw, theme)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Burp Suite Professional — Repeater</title>
<style>{generate_css(theme, font_size=font_size, max_lines=max_lines)}</style>
</head>
<body>
<div class="burp-window">

{_menu_bar(project_name, theme)}
{_tool_tabs("Repeater", theme=theme)}

<div class="rep-wrap">
    <div class="rep-tabs">
        <div class="rep-t on">
            <span>{html_mod.escape(tab_name)}</span>
            <span class="xt">&#10005;</span>
        </div>
        <span class="rep-t-plus">+</span>
    </div>

    <div class="rep-toolbar">
        <button class="btn-send">Send</button>
        <span class="btn-icon" title="Settings">{Icons.gear(theme['icon'])}</span>
        <span class="btn-text">Cancel</span>
        <div class="btn-nav"><span class="nav-arrow" title="Previous"><svg width="12" height="12" viewBox="0 0 16 16" fill="none"><path d="M10 3L5 8L10 13" stroke="{theme['icon']}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg></span><span class="nav-chev">▾</span></div>
        <div class="btn-nav"><span class="nav-arrow" title="Next"><svg width="12" height="12" viewBox="0 0 16 16" fill="none"><path d="M6 3L11 8L6 13" stroke="{theme['icon']}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg></span><span class="nav-chev">▾</span></div>
        <button class="btn-ai">{Icons.sparkle()} Burp AI</button>
        <div class="tb-spacer"></div>
        <div class="tb-target">
            <span class="tb-target-label">Target:</span>
            <span class="tb-target-url">{html_mod.escape(target_display)}</span>
            <span style="margin-left:4px;cursor:pointer;display:flex;color:{theme['icon']}">{Icons.pencil(theme['icon'])}</span>
        </div>
        <div class="tb-sep"></div>
        <span class="tb-version">{version_display}</span>
        <span style="margin-left:6px;display:flex;cursor:pointer;color:{theme['icon']}">{Icons.help_circle(theme['icon'])}</span>
    </div>

    <div class="msg-split">
        <div class="msg-pane">
            <div class="pane-head">
                <span>Request</span>
            </div>
            {_view_tabs(has_render=False, theme=theme, is_request=True)}
            <div class="msg-body"><pre>{req_hl}</pre></div>
            {_search_bar(theme)}
        </div>

        <div class="msg-pane">
            <div class="pane-head">
                <span>Response</span>
                <div class="layout-btns">
                    {Icons.layout_pill(theme)}
                </div>
            </div>
            {_view_tabs(has_render=True, theme=theme, is_request=False)}
            <div class="msg-body"><pre>{resp_hl}</pre></div>
            {_search_bar(theme)}
        </div>

        {inspector}
    </div>

    <div class="bottom-bar">
        <div class="left">
            <span>1 item</span>
            <span>&#8226;</span>
            <span>{html_mod.escape(status_text)}<span class="dot"></span></span>
        </div>
        <div class="right">
            <span>{html_mod.escape(response_info)}</span>
        </div>
    </div>
</div>

</div>
</body>
</html>"""


# ---------------------------------------------------------------------------
# Report-style: cropped Request/Response panes only (for pentest reports)
# ---------------------------------------------------------------------------

def render_report(
    request_raw: str,
    response_raw: str = "",
    theme_name: str = "light",
    font_size: int = 14,
    highlights: list[dict] = None,
    redactions: list[dict] = None,
) -> str:
    """Render just the Request/Response message panes for pentest report screenshots.

    No menu bar, toolbar, inspector, or status bar — just the two panes
    side by side, matching the cropped view commonly used in reports.

    highlights: list of annotation dicts for visual marking (highlight/rectangle).
    redactions: list of annotation dicts for hiding data (blur/opaque/replace).

    Each annotation dict:
      pattern : str   regex or literal string to match
      target  : str   "request", "response", or "both" (default: "both")
      mode    : str   "highlight", "rectangle", "blur", "opaque", "replace"
      color   : str   CSS color (highlight default: #ffff00, rectangle default: #ff0000)
      text    : str   replacement text for mode="replace" (default: "[REDACTED]")
      case    : bool  case-sensitive matching (default: True)
    """
    theme = DARK if theme_name == "dark" else LIGHT
    annotations = (redactions or []) + (highlights or [])

    req_hl = highlight_http(request_raw, is_response=False, theme=theme)
    resp_hl = highlight_http(response_raw, is_response=True, theme=theme) if response_raw else ""

    if annotations:
        req_hl = _apply_annotations(request_raw, req_hl, redactions or [], "request")
        req_hl = _apply_annotations(request_raw, req_hl, highlights or [], "request")
        if response_raw:
            resp_hl = _apply_annotations(response_raw, resp_hl, redactions or [], "response")
            resp_hl = _apply_annotations(response_raw, resp_hl, highlights or [], "response")

    max_lines = max(len(request_raw.split("\n")), len(response_raw.split("\n")) if response_raw else 0)

    resp_pane = ""
    if response_raw:
        resp_pane = f"""<div class="msg-pane">
            <div class="pane-head">
                <span>Response</span>
                <div class="layout-btns">
                    {Icons.layout_pill(theme)}
                </div>
            </div>
            {_view_tabs(has_render=True, theme=theme, is_request=False)}
            <div class="msg-body"><pre>{resp_hl}</pre></div>
            {_search_bar(theme)}
        </div>"""

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Burp Suite Professional — Report View</title>
<style>{generate_css(theme, font_size=font_size, max_lines=max_lines)}
body {{ overflow:hidden; }}
.report-wrap {{
    display:flex; border:1px solid {theme['border']};
    height:100vh; background:{theme['content']};
}}
.report-wrap .msg-body {{ overflow:auto; }}
</style>
</head>
<body>
<div class="report-wrap">
    <div class="msg-pane">
        <div class="pane-head">Request</div>
        {_view_tabs(has_render=False, theme=theme, is_request=True)}
        <div class="msg-body"><pre>{req_hl}</pre></div>
        {_search_bar(theme)}
    </div>
    {resp_pane}
</div>
</body>
</html>"""


# ---------------------------------------------------------------------------
# Logger / HTTP History view
# ---------------------------------------------------------------------------

def render_history(
    entries: list[HttpEntry],
    selected_index: int = 0,
    theme_name: str = "light",
    project_name: str = "Temporary Project",
    show_inspector: bool = True,
    font_size: int = 14,
) -> str:
    theme = DARK if theme_name == "dark" else LIGHT

    rows = []
    for i, e in enumerate(entries):
        cls = ' class="sel"' if i == selected_index else ""
        sc = e.status_code
        sc_style = ""
        if sc:
            if 200 <= sc < 300:
                sc_style = f' style="color:{theme["ok"]}"'
            elif 400 <= sc < 600:
                sc_style = f' style="color:{theme["error"]}"'
            elif 300 <= sc < 400:
                sc_style = f' style="color:{theme["warn"]}"'
        rows.append(f"""<tr{cls}>
    <td style="text-align:right;width:50px">{e.number}</td>
    <td style="width:160px">{html_mod.escape(e.time)}</td>
    <td style="width:70px">{html_mod.escape(e.tool)}</td>
    <td style="width:60px">{html_mod.escape(e.method)}</td>
    <td style="width:180px">{html_mod.escape(e.host)}</td>
    <td>{html_mod.escape(e.path)}</td>
    <td>{html_mod.escape(e.query)}</td>
    <td style="text-align:center;width:90px">{e.param_count}</td>
    <td style="text-align:center;width:85px"{sc_style}>{sc if sc else ''}</td>
    <td style="text-align:right;width:70px">{e.length if e.length else ''}</td>
    <td style="text-align:right;width:140px">{e.duration_ms if e.duration_ms else ''}</td>
    <td style="width:120px">{html_mod.escape(e.comment)}</td>
</tr>""")

    sel = entries[selected_index] if entries and 0 <= selected_index < len(entries) else None
    req_hl = highlight_http(sel.request_raw, theme=theme) if sel and sel.request_raw else ""
    resp_hl = highlight_http(sel.response_raw, is_response=True, theme=theme) if sel and sel.response_raw else ""

    max_lines = 0
    if sel:
        if sel.request_raw:
            max_lines = max(max_lines, len(sel.request_raw.split("\n")))
        if sel.response_raw:
            max_lines = max(max_lines, len(sel.response_raw.split("\n")))

    inspector = ""
    if show_inspector and sel and sel.response_raw:
        inspector = _inspector_html(sel.request_raw, sel.response_raw, theme)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Burp Suite Professional — Logger</title>
<style>{generate_css(theme, font_size=font_size, max_lines=max_lines)}</style>
</head>
<body>
<div class="burp-window">
{_menu_bar(project_name, theme)}
{_tool_tabs("Logger", theme=theme)}

<div class="hist-wrap">
    <div class="filter-bar">
        <div class="f-pill">
            <span class="f-icon">{Icons.filter_funnel(theme['icon'])}</span>
            <span>Capture filter: Logger memory limit set to 100MB | Capturing requests up to 1MB; capturing responses up to 1MB</span>
        </div>
        <div class="toggle">
            <div class="toggle-track"><div class="toggle-thumb"></div></div>
            <span>Logging on</span>
        </div>
    </div>
    <div class="filter-bar">
        <div class="f-pill">
            <span class="f-icon">{Icons.filter_funnel(theme['icon'])}</span>
            <span>View filter: Showing all items</span>
        </div>
        <div class="sb-wrap" style="margin-left:auto;max-width:180px;">
            <input class="sb-input" type="text" placeholder="Search" readonly>
            <span class="sb-mag">{Icons.search_mag(theme['icon_disabled'])}</span>
        </div>
        <span class="sb-btn">{Icons.dots_v(theme['icon'])}</span>
    </div>

    <div class="hist-table-wrap">
        <table class="ht">
            <thead><tr>
                <th style="width:50px">#</th>
                <th style="width:160px">Time</th>
                <th style="width:70px">Tool</th>
                <th style="width:60px">Method</th>
                <th style="width:180px">Host</th>
                <th>Path</th>
                <th>Query</th>
                <th style="width:90px">Param count</th>
                <th style="width:85px">Status code</th>
                <th style="width:70px">Length</th>
                <th style="width:140px">Start response timer</th>
                <th style="width:120px">Comment</th>
            </tr></thead>
            <tbody>{"".join(rows)}</tbody>
        </table>
    </div>

    <div class="hist-detail">
        <div class="msg-split" style="height:100%">
            <div class="msg-pane">
                <div class="pane-head">Request</div>
                {_view_tabs(has_render=False, theme=theme, is_request=True)}
                <div class="msg-body"><pre>{req_hl}</pre></div>
                {_search_bar(theme)}
            </div>

            <div class="msg-pane">
                <div class="pane-head">
                    <span>Response</span>
                    <div class="layout-btns">
                        {Icons.layout_pill(theme)}
                    </div>
                </div>
                {_view_tabs(has_render=True, theme=theme, is_request=False)}
                <div class="msg-body"><pre>{resp_hl}</pre></div>
                {_search_bar(theme)}
            </div>

            {inspector}
        </div>
    </div>
</div>

</div>
</body>
</html>"""


# ---------------------------------------------------------------------------
# Convenience: build entries from raw HTTP text
# ---------------------------------------------------------------------------

def parse_http_exchange(request_raw: str, response_raw: str = "",
                        tool: str = "Repeater", number: int = 1) -> HttpEntry:
    req_info = _parse_start_line(request_raw)
    resp_info = _parse_start_line(response_raw) if response_raw else {}

    host = req_info.get("host", "")
    path_full = req_info.get("path", "/")
    path = path_full.split("?")[0] if "?" in path_full else path_full
    query = path_full.split("?", 1)[1] if "?" in path_full else ""
    params = len(query.split("&")) if query else 0

    return HttpEntry(
        number=number,
        time=datetime.now().strftime("%H:%M:%S %d %b %Y"),
        tool=tool,
        method=req_info.get("method", "GET"),
        host=host,
        port=443 if "443" in host else 80,
        secure="443" in host,
        path=path,
        query=query,
        param_count=params,
        status_code=resp_info.get("status", 0),
        length=len(response_raw.encode()) if response_raw else 0,
        duration_ms=0,
        request_raw=request_raw,
        response_raw=response_raw,
    )


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Generate Burp Suite-style HTTP capture screenshots")
    sub = parser.add_subparsers(dest="command")

    rep = sub.add_parser("repeater", help="Render a Repeater view")
    rep.add_argument("--request", "-r", required=True, help="Raw HTTP request file")
    rep.add_argument("--response", "-R", default="", help="Raw HTTP response file")
    rep.add_argument("--target", "-t", default="", help="Target URL")
    rep.add_argument("--tab-name", default="1", help="Tab name")
    rep.add_argument("--status", default="Ready", help="Status text")
    rep.add_argument("--theme", choices=["light", "dark"], default="light")
    rep.add_argument("--output", "-o", default="burp_repeater.html")
    rep.add_argument("--no-inspector", action="store_true")
    rep.add_argument("--font-size", type=int, default=13,
                     help="Code font size in px (9-24, like Burp Settings)")

    rpt = sub.add_parser("report", help="Render cropped Request/Response panes for reports")
    rpt.add_argument("--request", "-r", required=True, help="Raw HTTP request file")
    rpt.add_argument("--response", "-R", default="", help="Raw HTTP response file")
    rpt.add_argument("--theme", choices=["light", "dark"], default="light")
    rpt.add_argument("--output", "-o", default="burp_report.html")
    rpt.add_argument("--font-size", type=int, default=13,
                     help="Code font size in px (9-24, like Burp Settings)")

    hist = sub.add_parser("history", help="Render a Logger view")
    hist.add_argument("--entries", "-e", required=True, nargs="+",
                      help="Pairs: req1.txt resp1.txt req2.txt resp2.txt ...")
    hist.add_argument("--selected", "-s", type=int, default=0)
    hist.add_argument("--theme", choices=["light", "dark"], default="light")
    hist.add_argument("--output", "-o", default="burp_history.html")
    hist.add_argument("--no-inspector", action="store_true")
    hist.add_argument("--font-size", type=int, default=13,
                     help="Code font size in px (9-24, like Burp Settings)")

    args = parser.parse_args()

    if args.command == "repeater":
        with open(args.request, "r", encoding="utf-8", errors="replace") as f:
            req = f.read()
        resp = ""
        if args.response:
            with open(args.response, "r", encoding="utf-8", errors="replace") as f:
                resp = f.read()
        html = render_repeater(
            request_raw=req, response_raw=resp,
            target=args.target, tab_name=args.tab_name,
            status_text=args.status, theme_name=args.theme,
            show_inspector=not args.no_inspector,
            font_size=max(9, min(24, args.font_size)),
        )
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(html)
        print(f"Wrote {args.output}")

    elif args.command == "report":
        with open(args.request, "r", encoding="utf-8", errors="replace") as f:
            req = f.read()
        resp = ""
        if args.response:
            with open(args.response, "r", encoding="utf-8", errors="replace") as f:
                resp = f.read()
        html = render_report(
            request_raw=req, response_raw=resp,
            theme_name=args.theme,
            font_size=max(9, min(24, args.font_size)),
        )
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(html)
        print(f"Wrote {args.output}")

    elif args.command == "history":
        files = args.entries
        if len(files) % 2 != 0:
            files.append("")
        entries = []
        for i in range(0, len(files), 2):
            with open(files[i], "r", encoding="utf-8", errors="replace") as f:
                req = f.read()
            resp = ""
            if files[i + 1] and os.path.exists(files[i + 1]):
                with open(files[i + 1], "r", encoding="utf-8", errors="replace") as f:
                    resp = f.read()
            entries.append(parse_http_exchange(req, resp, number=i // 2 + 1))
        html = render_history(
            entries=entries, selected_index=args.selected,
            theme_name=args.theme, show_inspector=not args.no_inspector,
            font_size=max(9, min(24, args.font_size)),
        )
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(html)
        print(f"Wrote {args.output}")

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
