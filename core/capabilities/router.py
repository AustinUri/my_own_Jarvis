from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Iterable


@dataclass(frozen=True)
class CapabilityRoute:
    domain: str
    capabilities: tuple[str, ...]
    reason: str


# These direct requests also work when the conversational model is offline.
# More specific creative briefs stay with the normal conversation handler.
_EPISODE_REQUEST = re.compile(
    r"(?:please\s+)?(?:create|make|generate|render|produce)\s+"
    r"(?:(?:a|an|another|one|new|original|english|animated|children's|kids'?|2d)\s+)*"
    r"(?:nori\s*(?:&|and)\s*blink\s+episode|cartoon(?:\s+episode)?|kids'?\s+animation|"
    r"children's\s+animation|animation\s+draft)(?:\s+draft)?"
    r"|(?:תכין|תייצר|צור)\s+(?:פרק חדש של נורי ובלינק|סרטון ילדים מקורי(?: ליוטיוב)?)",
    re.IGNORECASE,
)


def requests_local_episode(request: str) -> bool:
    words = re.sub(r"^(?:hey\s+)?(?:jarvis|ג'רוויס)[\s,:]+", "", request.strip(), flags=re.I)
    if not re.search(r"\b(?:kids?|children|nori)\b|ילדים|נורי", words, re.I):
        return False
    return bool(_EPISODE_REQUEST.fullmatch(words.rstrip(".!? ").replace("’", "'")))


def workstation_workflow(request: str) -> str | None:
    """Route explicit workstation requests. Generic chat keeps its existing tool policy."""
    text = re.sub(r"^(?:hey\s+)?(?:jarvis|please)[\s,:]+", "", request.strip().lower())
    text = re.sub(r"^please\s+", "", text)
    if re.fullmatch(r'retry workflow \d{8}-\d{6}-[a-f0-9]{8}', text):
        return 'workflow-retry'
    if re.fullmatch(r'create an offline youtube factory pilot for ai tech academy(?: about sorting json keys)?[.!]?', text):
        return 'youtube-pilot'
    if re.fullmatch(r'(?:open|show|check) (?:controlled )?learning (?:status|admin)[.!]?', text):
        return 'learning-admin'
    if re.match(r'^(?:refresh|run|open) viral radar\b', text):
        return 'viral-radar'
    if re.match(r'^(?:analyze|analyse) video style\b', text):
        return 'video-style'
    if re.match(r'^verify launch readiness for website run\b', text):
        return 'launch-proof'
    if re.fullmatch(r'(?:run|start) (?:the )?local whatsapp lead simulation[.!]?', text):
        return 'whatsapp-simulation'
    if re.match(r'^(?:open business center|create synthetic business lead|track business lead|book business lead|plan business follow-up for lead)\b', text):
        return 'business-center'
    if re.match(r'^repurpose\b', text) and re.search(r'\breel\b', text):
        return 'reel'
    text = re.sub(r'\btrend (?:profile|platform) [a-z0-9-]+\b', '', text)
    if re.match(r"^(?:create|generate|make|produce)\b", text) and re.search(
        r'\b(?:original animated video|original cartoon|animated episode)\b', text
    ):
        return 'video-factory'
    if (re.match(r'^(?:prepare|queue|package|create)\b', text)
            and re.search(r'\b(?:instagram|youtube|music distribution|digital music product)\b', text)
            and re.search(r'\b(?:export|distribution|product)\b', text)):
        return 'social-export'
    if re.match(r"^(?:create|generate|make|produce)\b", text):
        if re.search(r'\breel series\b', text):
            return 'reel-series'
        for family, pattern in {
            "reel": r"\breels?\b", "anime-edit": r"\b(?:anime edit|original edit)\b",
            "music": r"\b(?:music|song)\b", "whatsapp-business": r"\bwhatsapp business\b",
        }.items():
            if re.search(pattern, text) and (family in {"reel", "anime-edit", "music"} or "factory" in text):
                return family
    if re.match(r"^(?:audit|qa|test)\b", text) and re.search(r"\b(?:website|seo|site)\b", text):
        return "website-audit"
    if re.match(r"^(?:research|verify)\b", text) and re.search(r"\b(?:facts|business|https?)\b", text):
        return "business-research"
    if re.match(r"^(?:review|improve)\b", text) and re.search(r"\b(?:code|python)\b", text):
        return "code-review"
    if re.match(r"^(?:create|build|write|draft|generate|make)\b", text):
        if re.search(r"\b(?:marketing plan|marketing brief|marketing strategy)\b", text):
            return "marketing"
        if re.search(r"\b(?:business website|website)\b", text):
            return "website-factory"
    if re.match(r"^(?:תבנה|בנה|צור)\s+אתר", text):
        return "website-factory"
    if requests_local_episode(request):
        return "video-factory"
    return None


ROUTES = {
    "video-production": (
        "youtube-video-factory",
        "video-lens",
    ),
    "website-production": (
        "website-factory",
        "ui-ux-pro-max",
        "anti-slop",
    ),
    "coding": (
        "superpowers",
        "ponytail",
        "grill-me",
    ),
    "ui": (
        "ui-ux-pro-max",
        "impeccable",
        "anti-slop",
        "diagram-design",
    ),
    "research": (
        "last30days",
        "agent-browser",
        "video-lens",
    ),
    "marketing": (
        "marketing-skills",
        "pricing-strategy",
        "seo-audit",
        "humanizer",
    ),
    "writing": (
        "humanizer",
        "anti-slop",
    ),
    "architecture": (
        "superpowers",
        "grill-me",
        "diagram-design",
        "ponytail",
    ),
}


KEYWORDS = {
    "video-production": {
        "youtube video", "youtube shorts", "cartoon", "animation", "animated video",
        "video factory", "video autopilot", "create a video", "generate video",
        "produce a video", "nori", "blink", "אנימציה", "סרטון", "סרטונים",
        "יוטיוב", "פרק מצויר", "סרטוני ילדים",
    },
    "website-production": {
        "build a website", "create a website", "make a website", "website factory",
        "business website", "react website", "website demo", "generate website",
        "lead discovery", "אתר לעסק", "אתר אינטרנט", "בניית אתר", "תבנה אתר",
        "בנה אתר", "צור אתר", "דמו לאתר",
    },
    "coding": {
        "code",
        "python",
        "javascript",
        "typescript",
        "bug",
        "fix",
        "debug",
        "refactor",
        "test",
        "implement",
        "function",
        "class",
    },
    "ui": {
        "ui",
        "ux",
        "dashboard",
        "design",
        "interface",
        "screen",
        "layout",
        "frontend",
        "react",
        "android ui",
    },
    "research": {
        "research",
        "find",
        "latest",
        "browser",
        "website",
        "youtube",
        "reddit",
        "compare",
    },
    "marketing": {
        "marketing",
        "seo",
        "pricing",
        "conversion",
        "landing page",
        "growth",
        "campaign",
        "content strategy",
    },
    "writing": {
        "rewrite",
        "humanize",
        "copy",
        "email",
        "article",
        "post",
        "description",
    },
    "architecture": {
        "architecture",
        "system design",
        "orchestration",
        "agent",
        "runtime",
        "service",
        "integration",
    },
}


def _score(text: str, keywords: Iterable[str]) -> int:
    text = text.lower()
    return sum(1 for keyword in keywords if keyword in text)


def route_capabilities(
    request: str,
    *,
    max_capabilities: int = 4,
) -> CapabilityRoute:
    scores = {
        domain: _score(request, keywords)
        for domain, keywords in KEYWORDS.items()
    }

    # Explicit creation intents beat generic matches like 'website' (research)
    # and 'design' (UI). This only SELECTS a capability; it does NOT execute it.
    specialist_domains = ("video-production", "website-production")
    domain = next(
        (key for key in specialist_domains if scores[key] > 0),
        max(scores, key=scores.get),
    )

    if scores[domain] == 0:
        return CapabilityRoute(
            domain="general",
            capabilities=(),
            reason="No specialist capability matched strongly enough.",
        )

    capabilities = ROUTES[domain][:max_capabilities]

    return CapabilityRoute(
        domain=domain,
        capabilities=capabilities,
        reason=f"Matched {scores[domain]} keyword signal(s) for {domain}.",
    )


def available_capabilities(
    route: CapabilityRoute,
) -> tuple[str, ...]:
    from core.capabilities.registry import capability_available

    return tuple(
        name
        for name in route.capabilities
        if capability_available(name)
    )
