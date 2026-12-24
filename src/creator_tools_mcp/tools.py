"""Tool implementations for Creator Tools MCP. Standard library only."""

from __future__ import annotations

import json
import math
import re
from datetime import datetime, timedelta, timezone
from fractions import Fraction


class ToolError(ValueError):
    """Raised for invalid tool input; reported to the client as isError."""


# ---------------------------------------------------------------- contrast

def _parse_color(value):
    if not isinstance(value, str):
        raise ToolError("color must be a string like '#1a2b3c'")
    text = value.strip().lower()
    match = re.fullmatch(r"#?([0-9a-f]{3}|[0-9a-f]{6})", text)
    if match:
        hexpart = match.group(1)
        if len(hexpart) == 3:
            hexpart = "".join(ch * 2 for ch in hexpart)
        return tuple(int(hexpart[i:i + 2], 16) for i in (0, 2, 4))
    match = re.fullmatch(r"rgb\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*\)", text)
    if match:
        rgb = tuple(int(part) for part in match.groups())
        if all(0 <= channel <= 255 for channel in rgb):
            return rgb
    raise ToolError(f"cannot parse color {value!r}; use #rgb, #rrggbb or rgb(r, g, b)")


def _relative_luminance(rgb):
    def linear(channel):
        c = channel / 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (linear(channel) for channel in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(foreground, background):
    fg = _parse_color(foreground)
    bg = _parse_color(background)
    lum_fg = _relative_luminance(fg)
    lum_bg = _relative_luminance(bg)
    lighter, darker = max(lum_fg, lum_bg), min(lum_fg, lum_bg)
    ratio = (lighter + 0.05) / (darker + 0.05)
    return {
        "foreground": "#%02x%02x%02x" % fg,
        "background": "#%02x%02x%02x" % bg,
        "ratio": round(ratio, 2),
        "aa_normal_text": ratio >= 4.5,
        "aa_large_text": ratio >= 3.0,
        "aaa_normal_text": ratio >= 7.0,
        "aaa_large_text": ratio >= 4.5,
        "summary": (
            f"Contrast ratio {ratio:.2f}:1. "
            f"AA normal text: {'pass' if ratio >= 4.5 else 'fail'}; "
            f"AA large text: {'pass' if ratio >= 3.0 else 'fail'}; "
            f"AAA normal text: {'pass' if ratio >= 7.0 else 'fail'}; "
            f"AAA large text: {'pass' if ratio >= 4.5 else 'fail'}."
        ),
    }


# -------------------------------------------------------------------- cron

_MONTH_NAMES = {name: i + 1 for i, name in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"])}
_DOW_NAMES = {name: i for i, name in enumerate(
    ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"])}
_MONTH_LABELS = ["January", "February", "March", "April", "May", "June", "July",
                 "August", "September", "October", "November", "December"]
_DOW_LABELS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]


def _parse_cron_field(field, low, high, names=None):
    values = set()
    for part in field.split(","):
        part = part.strip()
        if not part:
            raise ToolError(f"empty item in cron field {field!r}")
        step = 1
        if "/" in part:
            part, _, step_text = part.partition("/")
            if not step_text.isdigit() or int(step_text) == 0:
                raise ToolError(f"invalid step in cron field {field!r}")
            step = int(step_text)
        if part == "*":
            start, end = low, high
        elif "-" in part:
            start_text, _, end_text = part.partition("-")
            start = _cron_value(start_text, names, field)
            end = _cron_value(end_text, names, field)
        else:
            start = end = _cron_value(part, names, field)
        if start < low or end > high or start > end:
            raise ToolError(f"value out of range {low}-{high} in cron field {field!r}")
        values.update(range(start, end + 1, step))
    return values


def _cron_value(text, names, field):
    text = text.strip().upper()
    if names and text in names:
        return names[text]
    if text.isdigit():
        return int(text)
    raise ToolError(f"invalid value {text!r} in cron field {field!r}")


def _describe_values(values, full_range, singular, labels=None, fmt=str):
    if values == set(full_range):
        return f"every {singular}"
    ordered = sorted(values)
    if len(ordered) > 1 and ordered == list(range(ordered[0], ordered[-1] + 1)):
        first = labels[ordered[0]] if labels else fmt(ordered[0])
        last = labels[ordered[-1]] if labels else fmt(ordered[-1])
        return f"{singular} {first} through {last}"
    names = [labels[v] if labels else fmt(v) for v in ordered]
    return f"{singular} " + ", ".join(names)


def cron_explain(expression):
    if not isinstance(expression, str):
        raise ToolError("expression must be a string")
    fields = expression.strip().split()
    if len(fields) != 5:
        raise ToolError(
            "cron expression must have 5 fields: minute hour day-of-month month day-of-week")
    minutes = _parse_cron_field(fields[0], 0, 59)
    hours = _parse_cron_field(fields[1], 0, 23)
    dom = _parse_cron_field(fields[2], 1, 31)
    months = _parse_cron_field(fields[3], 1, 12, _MONTH_NAMES)
    dow_raw = _parse_cron_field(fields[4], 0, 7, _DOW_NAMES)
    dow = {0 if day == 7 else day for day in dow_raw}

    dom_restricted = fields[2] != "*"
    dow_restricted = fields[4] != "*"

    parts = []
    if len(minutes) == 1 and len(hours) == 1:
        parts.append(f"at {next(iter(hours)):02d}:{next(iter(minutes)):02d}")
    else:
        parts.append("at " + _describe_values(minutes, range(60), "minute"))
        parts.append("of " + _describe_values(hours, range(24), "hour"))
    if dom_restricted and dow_restricted:
        parts.append(
            "on " + _describe_values(dom, range(1, 32), "day of month")
            + " or on " + _describe_values(dow, range(7), "weekday",
                                           labels=_DOW_LABELS)
            + " (standard cron: either match runs)")
    elif dom_restricted:
        parts.append("on " + _describe_values(dom, range(1, 32), "day of month"))
    elif dow_restricted:
        parts.append("on " + _describe_values(dow, range(7), "weekday", labels=_DOW_LABELS))
    else:
        parts.append("every day")
    if months != set(range(1, 13)):
        parts.append("in " + _describe_values(
            {m - 1 for m in months}, range(12), "month", labels=_MONTH_LABELS))
    explanation = "Runs " + ", ".join(parts) + " (UTC)."

    now = datetime.now(timezone.utc).replace(second=0, microsecond=0) + timedelta(minutes=1)
    next_runs = []
    day = now.date()
    for _ in range(366 * 5):
        if len(next_runs) >= 5:
            break
        if day.month in months:
            cron_dow = (day.weekday() + 1) % 7  # Monday=0 -> Sunday=0 scheme
            dom_match = day.day in dom
            dow_match = cron_dow in dow
            if dom_restricted and dow_restricted:
                day_match = dom_match or dow_match
            elif dom_restricted:
                day_match = dom_match
            elif dow_restricted:
                day_match = dow_match
            else:
                day_match = True
            if day_match:
                for hour in sorted(hours):
                    for minute in sorted(minutes):
                        candidate = datetime(day.year, day.month, day.day,
                                             hour, minute, tzinfo=timezone.utc)
                        if candidate >= now:
                            next_runs.append(candidate.strftime("%Y-%m-%dT%H:%M:%SZ"))
                            if len(next_runs) >= 5:
                                break
                    if len(next_runs) >= 5:
                        break
        day += timedelta(days=1)
    if not next_runs:
        raise ToolError("no run time found in the next five years; check the expression")
    return {
        "expression": " ".join(fields),
        "explanation": explanation,
        "next_runs_utc": next_runs,
    }


# -------------------------------------------------------------------- json

def json_validate(text):
    if not isinstance(text, str):
        raise ToolError("text must be a string")
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as error:
        return {
            "valid": False,
            "error": error.msg,
            "line": error.lineno,
            "column": error.colno,
            "position": error.pos,
            "summary": f"Invalid JSON: {error.msg} at line {error.lineno}, column {error.colno}.",
        }
    type_names = {dict: "object", list: "array", str: "string", bool: "boolean",
                  int: "number", float: "number", type(None): "null"}
    top_type = type_names.get(type(parsed), type(parsed).__name__)
    result = {"valid": True, "top_level_type": top_type,
              "summary": f"Valid JSON. Top-level value is a {top_type}."}
    if isinstance(parsed, dict):
        result["keys"] = list(parsed.keys())
    if isinstance(parsed, list):
        result["item_count"] = len(parsed)
    return result


# --------------------------------------------------------------- narration

def narration_timing(script, words_per_second=2.3):
    if not isinstance(script, str) or not script.strip():
        raise ToolError("script must be a non-empty string")
    try:
        wps = float(words_per_second)
    except (TypeError, ValueError):
        raise ToolError("words_per_second must be a number")
    if wps <= 0:
        raise ToolError("words_per_second must be greater than 0")
    words = len(re.findall(r"\S+", script))
    seconds = words / wps
    targets = [15, 30, 40, 60]
    fits = [target for target in targets if seconds <= target]
    return {
        "word_count": words,
        "words_per_second": wps,
        "estimated_seconds": round(seconds, 1),
        "fits_within_seconds": fits,
        "words_for_targets": {str(t): int(t * wps) for t in targets},
        "summary": (
            f"{words} words at {wps} words/second reads in about {seconds:.1f} seconds. "
            + (f"Fits a {fits[0]}-second slot." if fits
               else "Longer than 60 seconds; trim the script or read faster.")),
    }


# --------------------------------------------------------------- safe zone

# Approximate 1080x1920 short-form safe area. Platforms move their interface
# around; treat these margins as planning guidance, not exact cut-offs.
SAFE_ZONE = {"left": 60, "top": 220, "right": 180, "bottom": 420}
CANVAS = {"width": 1080, "height": 1920}


def safe_zone_check(x, y, width, height):
    try:
        x, y, width, height = (float(v) for v in (x, y, width, height))
    except (TypeError, ValueError):
        raise ToolError("x, y, width and height must be numbers")
    if width <= 0 or height <= 0:
        raise ToolError("width and height must be greater than 0")
    safe_right = CANVAS["width"] - SAFE_ZONE["right"]
    safe_bottom = CANVAS["height"] - SAFE_ZONE["bottom"]
    warnings = []
    if x < 0 or y < 0 or x + width > CANVAS["width"] or y + height > CANVAS["height"]:
        warnings.append("element extends beyond the 1080x1920 canvas")
    if x < SAFE_ZONE["left"]:
        warnings.append(f"left edge at {x:g}px is inside the {SAFE_ZONE['left']}px left margin")
    if y < SAFE_ZONE["top"]:
        warnings.append(f"top edge at {y:g}px is under the top interface area "
                        f"(keep below {SAFE_ZONE['top']}px)")
    if x + width > safe_right:
        warnings.append(f"right edge at {x + width:g}px reaches the action-button column "
                        f"(keep left of {safe_right}px)")
    if y + height > safe_bottom:
        warnings.append(f"bottom edge at {y + height:g}px reaches the caption area "
                        f"(keep above {safe_bottom}px)")
    inside = not warnings
    return {
        "canvas": CANVAS,
        "safe_area": {"x_min": SAFE_ZONE["left"], "y_min": SAFE_ZONE["top"],
                      "x_max": safe_right, "y_max": safe_bottom},
        "inside_safe_area": inside,
        "warnings": warnings,
        "note": "Margins are approximate planning values for Reels, TikTok and Shorts interfaces.",
        "summary": ("Element sits inside the approximate safe area." if inside
                    else "Element may be covered: " + "; ".join(warnings) + "."),
    }


# ----------------------------------------------------------------- bitrate

def video_bitrate(duration_seconds, target_size_mb=None, bitrate_kbps=None):
    try:
        duration = float(duration_seconds)
    except (TypeError, ValueError):
        raise ToolError("duration_seconds must be a number")
    if duration <= 0:
        raise ToolError("duration_seconds must be greater than 0")
    if target_size_mb is None and bitrate_kbps is None:
        raise ToolError("give target_size_mb, bitrate_kbps, or both")
    result = {"duration_seconds": duration}
    notes = []
    if target_size_mb is not None:
        try:
            size_mb = float(target_size_mb)
        except (TypeError, ValueError):
            raise ToolError("target_size_mb must be a number")
        if size_mb <= 0:
            raise ToolError("target_size_mb must be greater than 0")
        required_kbps = size_mb * 8 * 1000 / duration
        result["target_size_mb"] = size_mb
        result["required_total_bitrate_kbps"] = round(required_kbps, 1)
        result["required_total_bitrate_mbps"] = round(required_kbps / 1000, 3)
        notes.append(f"to fit {size_mb:g} MB in {duration:g}s, keep total bitrate "
                     f"(video + audio) at or below {required_kbps:.0f} kbps")
    if bitrate_kbps is not None:
        try:
            kbps = float(bitrate_kbps)
        except (TypeError, ValueError):
            raise ToolError("bitrate_kbps must be a number")
        if kbps <= 0:
            raise ToolError("bitrate_kbps must be greater than 0")
        size_mb = kbps * duration / 8 / 1000
        result["bitrate_kbps"] = kbps
        result["estimated_file_size_mb"] = round(size_mb, 2)
        notes.append(f"at {kbps:g} kbps for {duration:g}s the file is about {size_mb:.2f} MB")
    result["summary"] = "Video bitrate: " + "; ".join(notes) + "."
    return result


# ------------------------------------------------------------- aspect ratio

_COMMON_FORMATS = [
    ("9:16 vertical (Reels, TikTok, Shorts)", Fraction(9, 16)),
    ("16:9 widescreen (YouTube, TV)", Fraction(16, 9)),
    ("1:1 square", Fraction(1, 1)),
    ("4:5 portrait feed post", Fraction(4, 5)),
    ("3:4 portrait", Fraction(3, 4)),
    ("4:3 classic", Fraction(4, 3)),
    ("21:9 ultrawide", Fraction(21, 9)),
    ("2.39:1 cinema scope", Fraction(239, 100)),
]


def aspect_ratio(width, height):
    try:
        width, height = float(width), float(height)
    except (TypeError, ValueError):
        raise ToolError("width and height must be numbers")
    if width <= 0 or height <= 0:
        raise ToolError("width and height must be greater than 0")
    if width == int(width) and height == int(height):
        divisor = math.gcd(int(width), int(height))
        reduced = f"{int(width) // divisor}:{int(height) // divisor}"
    else:
        fraction = Fraction(width / height).limit_denominator(100)
        reduced = f"{fraction.numerator}:{fraction.denominator}"
    value = width / height
    match = None
    for label, fraction in _COMMON_FORMATS:
        if abs(value - float(fraction)) / float(fraction) < 0.01:
            match = label
            break
    orientation = "landscape" if width > height else "portrait" if height > width else "square"
    return {
        "width": width,
        "height": height,
        "reduced_ratio": reduced,
        "decimal": round(value, 4),
        "orientation": orientation,
        "matching_format": match,
        "summary": (f"{width:g}x{height:g} is {reduced} ({orientation})"
                    + (f", matching {match}." if match else ", no common format match.")),
    }


TOOLS = [
    {
        "name": "contrast_ratio",
        "description": "Check the WCAG contrast ratio between a foreground and background "
                       "color, with AA and AAA pass/fail for normal and large text.",
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "inputSchema": {
            "type": "object",
            "properties": {
                "foreground": {"type": "string", "description": "Text color, e.g. #1a2b3c"},
                "background": {"type": "string", "description": "Background color, e.g. #ffffff"},
            },
            "required": ["foreground", "background"],
        },
        "handler": contrast_ratio,
    },
    {
        "name": "cron_explain",
        "description": "Explain a 5-field cron expression in plain words and list the "
                       "next 5 run times in UTC.",
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "inputSchema": {
            "type": "object",
            "properties": {
                "expression": {"type": "string",
                               "description": "Cron expression, e.g. '30 7 * * MON-FRI'"},
            },
            "required": ["expression"],
        },
        "handler": cron_explain,
    },
    {
        "name": "json_validate",
        "description": "Validate JSON text and report the exact error line and column "
                       "when it is invalid.",
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "The JSON text to validate"},
            },
            "required": ["text"],
        },
        "handler": json_validate,
    },
    {
        "name": "narration_timing",
        "description": "Estimate how long a narration script takes to read aloud and "
                       "whether it fits 15, 30, 40 or 60 second slots.",
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "inputSchema": {
            "type": "object",
            "properties": {
                "script": {"type": "string", "description": "The narration script text"},
                "words_per_second": {"type": "number", "default": 2.3,
                                     "description": "Reading pace, default 2.3"},
            },
            "required": ["script"],
        },
        "handler": narration_timing,
    },
    {
        "name": "safe_zone_check",
        "description": "Check whether an element rectangle sits inside the approximate "
                       "safe area of a 1080x1920 vertical video, clear of platform "
                       "interface elements.",
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "inputSchema": {
            "type": "object",
            "properties": {
                "x": {"type": "number", "description": "Left edge in pixels"},
                "y": {"type": "number", "description": "Top edge in pixels"},
                "width": {"type": "number", "description": "Element width in pixels"},
                "height": {"type": "number", "description": "Element height in pixels"},
            },
            "required": ["x", "y", "width", "height"],
        },
        "handler": safe_zone_check,
    },
    {
        "name": "video_bitrate",
        "description": "Work out the total bitrate needed to fit a video in a target "
                       "file size, or the file size a given bitrate produces.",
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "inputSchema": {
            "type": "object",
            "properties": {
                "duration_seconds": {"type": "number", "description": "Video length in seconds"},
                "target_size_mb": {"type": "number", "description": "Target file size in MB"},
                "bitrate_kbps": {"type": "number", "description": "Total bitrate in kbps"},
            },
            "required": ["duration_seconds"],
        },
        "handler": video_bitrate,
    },
    {
        "name": "aspect_ratio",
        "description": "Reduce a width and height to an aspect ratio and match it "
                       "against common formats such as 9:16, 16:9 and 4:5.",
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "inputSchema": {
            "type": "object",
            "properties": {
                "width": {"type": "number", "description": "Width in pixels"},
                "height": {"type": "number", "description": "Height in pixels"},
            },
            "required": ["width", "height"],
        },
        "handler": aspect_ratio,
    },
]

TOOL_HANDLERS = {tool["name"]: tool["handler"] for tool in TOOLS}
