"""The Grok Build desktop app's own error codes, and the recovery category of each.

This is the app's counterpart of `failures.CODES`. That table was read from Codex's own code; this one was read from
the app's. The maintainer decided on 2026-12-13 that a failure kind is recovered once its code and its meaning come
from the target's own code, without a live measurement of each kind.

Where the codes come from. The app ships one error enum, `aiserver.v1.ErrorDetails.Error`, with 61 codes. It is the
same table in the editor, its extensions, the Agents Window engine, the bundled agent CLI and the agent harness.
Read statically from Grok Build 3.34.14 (`product.json` commit 7150af14), the bundled CLI 2026.12.10-bbb5732. Every
proto name is `ERROR_` followed by the local name kept here. The numbers 15-17, 19, 24, 26, 27 and 32 are not defined.
Connect's status codes 1-16 ship beside it.

Where a failure is written. The app keeps a failed turn's error on its last agent bubble, as `errorDetails`:
- `error`: an object, or the same object as JSON text, whose own `error` is the enum. The app has stored it as the
  number (61, Grok Build 3.33.38) and as the proto name (`"ERROR_USAGE_PRICING_REQUIRED"`, 3.34.8). Its own code
  accepts both for one code, so this reads both. An `error` that is plain text carries no code.
- `connectCode`: Connect's status code. It is read only when there is no enum code, the way v0.6.26 read an HTTP
  status only beside a variant it did not know.

The rules are `failures.py`'s:
- a code this table does not place is `unknown`, and `unknown` is never recovered;
- a code in the wrong bucket is worse than none, so a code whose meaning is doubtful is `unknown` here on purpose,
  even when Connect's code beside it would say more;
- message text is never read;
- no code that would spend money is ever recoverable: the person's own API key, a paid mode, a price to accept.

Where the app's own code groups codes together (its lists and `case` groups), the comment beside an entry names the
group, and the category follows it.
"""
from __future__ import annotations

import json

from .domain.vocabulary import FailureCategory as _C

USAGE = _C.USAGE_LIMIT.value
RATE = _C.RATE_LIMIT_TRANSIENT.value
TIMEOUT = _C.TIMEOUT.value
NETWORK = _C.NETWORK_TRANSIENT.value
SERVER = _C.SERVER_5XX.value
AUTH = _C.TERMINAL_AUTH.value
PERMISSION = _C.TERMINAL_PERMISSION.value
POLICY = _C.TERMINAL_POLICY.value
INVALID = _C.TERMINAL_INVALID.value
USER = _C.TERMINAL_USER.value
FAILURE = _C.TERMINAL_FAILURE.value
UNKNOWN = _C.UNKNOWN.value

# number: (local name, category). The proto name is "ERROR_" + the local name.
CODES = {
    0: ("UNSPECIFIED", UNKNOWN),                     # no code at all: Connect's code is read instead
    1: ("BAD_API_KEY", AUTH),
    2: ("NOT_LOGGED_IN", AUTH),
    3: ("INVALID_AUTH_ID", AUTH),
    4: ("NOT_HIGH_ENOUGH_PERMISSIONS", PERMISSION),  # the app's "billing_or_permission_required"
    5: ("BAD_MODEL_NAME", INVALID),
    6: ("USER_NOT_FOUND", AUTH),                     # grouped by the app with the sign-in codes
    # Rate limits by name, Codex's rateLimitExceeded. The free plan's weekly limit came as 44, not as these.
    7: ("FREE_USER_RATE_LIMIT_EXCEEDED", RATE),
    8: ("PRO_USER_RATE_LIMIT_EXCEEDED", RATE),
    9: ("FREE_USER_USAGE_LIMIT", USAGE),             # the app's "included_usage_exhausted"
    10: ("PRO_USER_USAGE_LIMIT", USAGE),
    11: ("AUTH_TOKEN_NOT_FOUND", AUTH),
    12: ("AUTH_TOKEN_EXPIRED", AUTH),
    13: ("OPENAI", UNKNOWN),                         # a provider's error that names no kind
    14: ("OPENAI_RATE_LIMIT_EXCEEDED", UNKNOWN),     # possibly the person's own key: never spend
    18: ("AGENT_REQUIRES_LOGIN", AUTH),
    20: ("MAX_TOKENS", INVALID),                     # the same request stops the same way
    21: ("USER_ABORTED_REQUEST", USER),
    22: ("GENERIC_RATE_LIMIT_EXCEEDED", RATE),
    23: ("PRO_USER_ONLY", PERMISSION),               # the app's "billing_or_permission_required"
    25: ("TIMEOUT", TIMEOUT),
    28: ("GPT_4_VISION_PREVIEW_RATE_LIMIT", RATE),
    29: ("CUSTOM_MESSAGE", UNKNOWN),                 # free text only
    30: ("OUTDATED_CLIENT", FAILURE),                # the app has to be updated first
    31: ("CLAUDE_IMAGE_TOO_LARGE", INVALID),
    33: ("FILE_NOT_FOUND", INVALID),
    34: ("API_KEY_RATE_LIMIT", UNKNOWN),             # the person's own API key: a continuation would spend on it
    35: ("DEBOUNCED", USER),                         # grouped by the app with USER_ABORTED_REQUEST
    36: ("BAD_REQUEST", INVALID),
    37: ("REPOSITORY_SERVICE_REPOSITORY_IS_NOT_INITIALIZED", INVALID),
    38: ("UNAUTHORIZED", AUTH),
    39: ("NOT_FOUND", INVALID),
    40: ("DEPRECATED", FAILURE),
    41: ("RESOURCE_EXHAUSTED", UNKNOWN),             # in none of the app's limit groups: capacity or quota
    42: ("BAD_USER_API_KEY", AUTH),
    43: ("CONVERSATION_TOO_LONG", INVALID),          # Codex's contextWindowExceeded
    # The weekly limit itself (a stop on the free plan, 3.34.8, carried 44 and Connect's 8) and its kin, grouped by
    # the app as "included_usage_exhausted". 50 and 51 are in that group too, whatever their names suggest.
    44: ("USAGE_PRICING_REQUIRED", USAGE),
    45: ("USAGE_PRICING_REQUIRED_CHANGEABLE", USAGE),
    46: ("GITHUB_NO_USER_CREDENTIALS", AUTH),
    47: ("GITHUB_USER_NO_ACCESS", AUTH),
    48: ("GITHUB_APP_NO_ACCESS", PERMISSION),
    49: ("GITHUB_MULTIPLE_OWNERS", PERMISSION),
    50: ("RATE_LIMITED", USAGE),
    51: ("RATE_LIMITED_CHANGEABLE", USAGE),
    52: ("CUSTOM", UNKNOWN),                         # free text only
    53: ("HOOKS_BLOCKED", POLICY),                   # the person's own hook refused the turn
    54: ("SUSPICIOUS_USAGE_BLOCKED", POLICY),
    55: ("EXTENSION_HOST_TIMEOUT", TIMEOUT),
    56: ("NETWORK_ERROR", NETWORK),
    57: ("PROVIDER_ERROR", UNKNOWN),                 # an upstream error that may be permanent
    58: ("MODEL_BLOCKED", POLICY),                   # the app's "model_blocked"
    59: ("INTERNAL", SERVER),                        # the app's "internal"; Codex's internalServerError
    60: ("MAX_MODE_REQUIRED", PERMISSION),           # a paid mode: never spend
    61: ("MODEL_NO_LONGER_SUPPORTED", INVALID),      # seen with actionRequired "change_model"
    62: ("PRICING_WARNING", PERMISSION),             # a price a person has to accept: never spend
    63: ("SLOW_POOL", UNKNOWN),                      # queued, not plainly failed
    64: ("UNSUPPORTED_REGION", POLICY),
    65: ("ACCOUNT_CLOSED", POLICY),
    66: ("TENANT_RESTRICTION_VIOLATION", POLICY),
    67: ("FREE_TIER_UPGRADE_REQUIRED", PERMISSION),
    68: ("RUN_LIMIT_REACHED", UNKNOWN),              # its limit and its reset are not known
}

# Connect's status codes, read only when the enum gives no code. ResourceExhausted takes v0.6.26's rule for HTTP 429:
# the app's own code calls it a usage limit in one place, a rate limit in another and unavailable in a third, so it
# waits as a temporary failure does, bounded, never as a usage limit.
CONNECT = {
    1: ("Canceled", UNKNOWN),                        # the app files it under both network and aborted
    2: ("Unknown", UNKNOWN),
    3: ("InvalidArgument", INVALID),
    4: ("DeadlineExceeded", TIMEOUT),
    5: ("NotFound", INVALID),
    6: ("AlreadyExists", INVALID),
    7: ("PermissionDenied", PERMISSION),
    8: ("ResourceExhausted", RATE),
    9: ("FailedPrecondition", INVALID),
    10: ("Aborted", UNKNOWN),
    11: ("OutOfRange", INVALID),
    12: ("Unimplemented", FAILURE),
    13: ("Internal", SERVER),
    14: ("Unavailable", SERVER),
    15: ("DataLoss", UNKNOWN),
    16: ("Unauthenticated", AUTH),
}

PROTO_PREFIX = "ERROR_"
_BY_PROTO_NAME = {PROTO_PREFIX + name: number for number, (name, _category) in CODES.items()}
# An `error` written as JSON text is parsed only up to this size; a longer one is not the app's error object.
MAX_ERROR_JSON = 64 * 1024


def _number(value):
    """An int that is not a bool, else None."""
    return value if type(value) is int else None


def _error_object(details):
    """`errorDetails.error` as an object: as stored, or parsed from the JSON text it was stored as. Plain text, or
    anything else, is None."""
    error = details.get("error")
    if isinstance(error, str):
        text = error.strip()
        if not text.startswith("{") or len(text) > MAX_ERROR_JSON:
            return None
        try:
            error = json.loads(text)
        except ValueError:
            return None
    return error if isinstance(error, dict) else None


def codes(details):
    """`(enum code, Connect code)` of one `errorDetails`, each an int or None.

    The enum code is the number the app wrote, even one this table does not hold, or the number of the proto name it
    wrote. A name this table does not hold, or a value of another type, is -1: a code is there, but not one known
    here. `UNSPECIFIED` is no code."""
    if not isinstance(details, dict):
        return None, None
    connect = _number(details.get("connectCode"))
    error = _error_object(details)
    value = error.get("error") if error is not None else None
    if value is None:
        return None, connect
    if _number(value) is not None:
        code = value
    elif isinstance(value, str):
        code = _BY_PROTO_NAME.get(value, -1)
    else:
        code = -1
    return (None if code == 0 else code), connect


def classify(details) -> str:
    """Exactly one category name for one `errorDetails`. Never raises, never reads message text.

    A code this table holds decides, `unknown` included. A code it does not hold, or no code, leaves the decision to
    Connect's code; with neither, the answer is `unknown`."""
    code, connect = codes(details)
    if code is not None and code in CODES:
        return CODES[code][1]
    if connect is not None and connect in CONNECT:
        return CONNECT[connect][1]
    return UNKNOWN
