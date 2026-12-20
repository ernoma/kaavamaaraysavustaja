"""Client of the Syke public plan validation API (Ryhti Plan Public Validate API), stdlib only.

Based on ``tools/syke_validate.py`` and the phase 0 test (docs/vaihe0_kayttajan_tehtavat.md,
task 2): ``planType`` is the bare code value (``21``), the test environment is the default
and rule ids are normalised (``quality__req_a_b`` → ``quality/req-a-b``) before they are
matched with ``knowledge/ryhti/validation_messages.csv``.

The key comes from the caller (QGIS: ``QgsAuthManager``; development: ``RYHTI_API_KEY``).
It is never logged or stored (CLAUDE.md rule 7).
"""

from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Any

from kaavamaaraysavustaja.knowledge.base import normalize_ryhti_rule_id

BASE_URLS = {
    "test": "https://api-test.ymparisto.fi/ryhti/plan-public",
    "prod": "https://api.ymparisto.fi/ryhti/plan-public",
}
VALIDATE_PATH = "/api/Plan/Validate"
ENV_KEY = "RYHTI_API_KEY"
# Each environment has its own developer portal and subscription keys (T-59, 20.12.2026).
ENV_KEYS = {"test": ENV_KEY, "prod": "RYHTI_PROD_API_KEY"}
PORTALS = {"test": "https://api-test-developer.ymparisto.fi/", "prod": "https://api-developer.ymparisto.fi/"}
ENV_NAMES = {"test": "testiympäristö", "prod": "tuotantoympäristö"}

# Rules about the plan as a whole (life cycle, plan boundary) that a synthetic test plan
# triggers but that say nothing about the regulation groups (plan 6.11 point 3).
PLAN_LEVEL_RULE_PREFIXES = ("lifecycle/",)
PLAN_LEVEL_RULE_PARTS = ("spatialplan-area-reservation-cover", "geographicarea", "spatialplancase")
OBJECT_INDEX = re.compile(r"planObjects\[(\d+)\]")


@dataclass
class SykeFinding:
    rule_id: str  # as returned by the API
    rule: str  # normalised, e.g. quality/req-planregulationgroup-letteridentifier-not-null
    message: str
    details: dict[str, Any] = field(default_factory=dict)

    @property
    def instance(self) -> str:
        """Where in the sent plan, e.g. ``planObjects[1].geometryData`` ("" = the whole plan)."""
        return str(self.details.get("instance") or "")

    @property
    def class_key(self) -> str | None:
        """The key of the object (``planObjectKey``) when Syke gives it."""
        value = self.details.get("classKey")
        return str(value) if value else None

    @property
    def object_index(self) -> int | None:
        """The index into ``planObjects`` of the sent plan, from ``instance``."""
        match = OBJECT_INDEX.search(self.instance)
        return int(match.group(1)) if match else None

    @property
    def plan_level(self) -> bool:
        return self.rule.startswith(PLAN_LEVEL_RULE_PREFIXES) or any(
            p in self.rule for p in PLAN_LEVEL_RULE_PARTS
        )


@dataclass
class SykeResult:
    status: int
    findings: list[SykeFinding]
    body: Any

    @property
    def ok(self) -> bool:
        return self.status == 200

    def regulation_findings(self) -> list[SykeFinding]:
        return [f for f in self.findings if not f.plan_level]


class SykeError(RuntimeError):
    pass


def api_key(env: str = "test") -> str | None:
    """Development key from ``RYHTI_API_KEY`` (production: ``RYHTI_PROD_API_KEY``; on Windows
    also the user environment in the registry)."""
    variable = ENV_KEYS[env]
    key = os.environ.get(variable)
    if key or sys.platform != "win32":
        return key
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as handle:
            return winreg.QueryValueEx(handle, variable)[0] or None
    except OSError:
        return None


def environment_name(env: str = "test") -> str:
    """``testiympäristö`` or ``tuotantoympäristö``."""
    return ENV_NAMES.get(env, env)


# -- the key: cleaned when saved, checked on request (T-56, 0.15.3) ---------------------------------
# Syke's gateway (Azure API Management) answers 401 with a message that tells a missing key from
# one it does not accept (tested 20.12.2026). A key copied from a web page or a message may carry a
# no-break space or a zero-width character: the gateway refuses it (tested 20.12.2026).

KEY_SHAPE = re.compile(r"^[0-9a-fA-F]{32}$")
INVISIBLE = re.compile(r"[\s\u00a0\u1680\u180e\u2000-\u200f\u2028-\u202f\u205f-\u2064\u3000\ufeff]")


def clean_key(text: str) -> str:
    """The key as pasted without spaces, line breaks and invisible characters."""
    return INVISIBLE.sub("", text or "")


def key_note(key: str) -> str:
    """A warning when the key does not look like a subscription key (32 characters 0–9, a–f)."""
    if not key or KEY_SHAPE.match(key):
        return ""
    return (
        f"Avaimessa on {len(key)} merkkiä; Syken tilausavain on tavallisesti 32 merkkiä (0–9 ja a–f). "
        "Tarkista, että kopioit koko avaimen (Primary key tai Secondary key) eikä muuta tekstiä."
    )


def rejection_text(status: int, text: str, *, env: str = "test", url: str | None = None) -> str:
    """HTTP 401: why the gateway refused, and what to check. The response holds no key."""
    reason = ""
    try:
        reason = str((json.loads(text) or {}).get("message") or "")
    except (json.JSONDecodeError, AttributeError):
        reason = ""
    where = (url or BASE_URLS[env]).split("/ryhti")[0]
    if "missing" in reason.lower():
        cause = "Syke ei saanut API-avainta."
    elif "invalid" in reason.lower():
        cause = "Syke ei hyväksynyt API-avainta (väärä avain tai tilaus ei ole voimassa)."
    else:
        cause = "API-avain puuttuu, on väärä tai tilaus ei kata rajapintaa."
    if url:
        advice = f"Avustaja käyttää osoitetta {where}: avaimen on oltava sen palvelun tilauksen avain."
    else:
        other = "prod" if env == "test" else "test"
        advice = (
            f"Avustaja käyttää Syken {environment_name(env)}ä ({where}): avaimen on oltava sen "
            f"kehittäjäportaalin ({PORTALS[env]}) voimassa olevan tilauksen avain. "
            f"{environment_name(other).capitalize()}n ({PORTALS[other]}) avain ei käy. Ympäristön voi "
            "vaihtaa kohdassa API-avaimet…."
        )
    return (
        f"HTTP {status}: {cause} {advice} Tallenna avain uudelleen kohdassa API-avaimet… ja paina Testaa."
        + (f" Syken vastaus: {reason}" if reason else "")
    )


def check_key(
    key: str, *, env: str = "test", url: str | None = None, timeout: float = 30, opener=None
) -> tuple[bool, str]:
    """Does Syke accept the key? An empty request: 400 (the body) = accepted, 401/403 = refused.
    No plan is sent. ``opener`` is ``urllib.request.urlopen`` (tests give another)."""
    key = clean_key(key)
    if not key:
        return False, "API-avain puuttuu."
    opener = opener or urllib.request.urlopen
    request = urllib.request.Request(
        validate_url(env=env, url=url),
        data=b"{}",
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Ocp-Apim-Subscription-Key": key,
        },
    )
    try:
        with opener(request, timeout=timeout) as response:
            status, text = response.status, decode_body(response.read(), None)
    except urllib.error.HTTPError as error:
        status, text = error.code, decode_body(error.read(), None)
    except urllib.error.URLError as error:
        return False, f"Yhteysvirhe: {error.reason} (tarkista verkkoyhteys ja välityspalvelin: HTTPS_PROXY)"
    if status == 401:
        return False, rejection_text(status, text, env=env, url=url)
    if status == 403:
        return False, "HTTP 403: Syke ei hyväksynyt avainta tälle rajapinnalle (tilaus ei kata rajapintaa)."
    if status in (200, 400, 422):
        return True, "Syke hyväksyi API-avaimen."
    return False, f"Syke vastasi HTTP {status}: yritä myöhemmin uudelleen."


def validate_url(
    *, plan_type: str = "21", area: str = "837", env: str = "test", url: str | None = None
) -> str:
    # A full code URI is rejected with quality__req_invalid_query_param: send the bare value.
    plan_type = plan_type.rstrip("/").rsplit("/", 1)[-1]
    base = (url or BASE_URLS[env]).rstrip("/")
    if not base.endswith(VALIDATE_PATH):
        base += VALIDATE_PATH
    return f"{base}?{urllib.parse.urlencode({'planType': plan_type, 'administrativeAreaIdentifiers': area})}"


def parse_findings(body: Any) -> list[SykeFinding]:
    """Collect every object with a ``ruleId`` (any nesting); fall back to ``errors`` lists."""
    found: list[SykeFinding] = []

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            rule_id = node.get("ruleId") or node.get("RuleId")
            if isinstance(rule_id, str):
                message = node.get("localizedMessage") or node.get("message") or ""
                if isinstance(message, dict):
                    message = message.get("fi") or message.get("fin") or next(iter(message.values()), "")
                details = {
                    k: v for k, v in node.items() if k not in ("ruleId", "localizedMessage", "message")
                }
                found.append(SykeFinding(rule_id, normalize_ryhti_rule_id(rule_id), str(message), details))
                return
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(body)
    if not found and isinstance(body, dict) and isinstance(body.get("errors"), dict):
        for path, messages in body["errors"].items():
            for message in messages if isinstance(messages, list) else [messages]:
                found.append(SykeFinding(path, normalize_ryhti_rule_id(path), str(message)))
    return found


def decode_body(data: bytes, charset: str | None) -> str:
    """The response text: the declared character set, else UTF-8; Latin-1 when that fails (a
    response decoded with the wrong set garbles the Finnish messages)."""
    for encoding in (charset or "utf-8", "utf-8"):
        try:
            return data.decode(encoding)
        except (LookupError, UnicodeDecodeError):
            continue
    return data.decode("latin-1")


def validate_plan(
    plan: dict[str, Any],
    *,
    key: str,
    plan_type: str = "21",
    area: str = "837",
    env: str = "test",
    url: str | None = None,
    timeout: float = 60,
) -> SykeResult:
    key = clean_key(key)  # a key saved before 0.15.3 may carry an invisible character
    if not key:
        raise SykeError(f"API-avain puuttuu (kehityksessä ympäristömuuttuja {ENV_KEY}).")
    request = urllib.request.Request(
        validate_url(plan_type=plan_type, area=area, env=env, url=url),
        data=json.dumps(plan, ensure_ascii=False).encode("utf-8"),
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Ocp-Apim-Subscription-Key": key,
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            status = response.status
            text = decode_body(response.read(), response.headers.get_content_charset())
    except urllib.error.HTTPError as error:
        status = error.code
        text = decode_body(error.read(), error.headers.get_content_charset() if error.headers else None)
    except urllib.error.URLError as error:
        raise SykeError(f"Yhteysvirhe: {error.reason} (tarkista välityspalvelin: HTTPS_PROXY)") from error
    if status == 403:
        # Syken testiympäristö 15.12.2026: the gateway also answers 403 when a text has two
        # parenthesized parts, e.g. the plan description "Kaava (ab) (cd)" (one part passes).
        raise SykeError(
            "HTTP 403: API-avain puuttuu, on väärä tai tilaus ei kata rajapintaa, tai palvelun suodatin "
            "torjui sisällön. Syken testiympäristö torjui 15.12.2026 tekstin, jossa on kaksi sulkulauseketta "
            "(esim. kaavan kuvaus 'Kaava (luonnos) (yk053)'): muuta tällainen teksti ja yritä uudelleen."
        )
    if status == 401:
        raise SykeError(rejection_text(status, text, env=env, url=url))
    try:
        body: Any = json.loads(text) if text.strip() else None
    except json.JSONDecodeError:
        body = text
    return SykeResult(status, parse_findings(body) if body is not None else [], body)
