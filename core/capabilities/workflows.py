"""Named skill combinations. Planning only; nothing is activated or executed."""
from __future__ import annotations

import argparse
import json
import re
from dataclasses import asdict, dataclass, replace


@dataclass(frozen=True)
class Stage:
    name: str
    skills: tuple[str, ...]
    gate: str


WEBSITE_FACTORY = (
    Stage("discovery", ("israel-site-scout", "agent-browser", "marketing-skills/prospecting"),
          "Two independent public sources; no website found is not proof of absence; owner outreach requires approval."),
    Stage("strategy", ("marketing-skills/competitor-profiling", "marketing-skills/marketing-psychology"),
          "Verified business details and a specific commercial goal. For an owner automation review, open "
          "skills/website-factory/references/automation-review.html and use the owner's answers."),
    Stage("design", ("ui-ux-pro-max/ui-ux-pro-max", "ui-ux-pro-max/brand", "ui-ux-pro-max/design-system", "impeccable"),
          "Unique client design brief; no generic shared template."),
    Stage("content", ("marketing-skills/copywriting", "humanizer", "anti-slop/antislop-copywriting"),
          "Accurate, natural Hebrew copy without invented claims."),
    Stage("development", ("ponytail", "anti-slop/antislop-code"),
          "Claude builds the approved site; no extra worktree, paid tools or backend without approval."),
    Stage("quality", ("impeccable", "anti-slop/antislop-ui", "anti-slop/antislop-layoutmobile", "agent-browser/dogfood", "marketing-skills/seo-audit"),
          "Browser, mobile, accessibility and quality checks; owner approval before publication."),
)

WORKFLOWS = {"website-factory": WEBSITE_FACTORY,
             "lead-discovery": WEBSITE_FACTORY[:2],
             "website-audit": WEBSITE_FACTORY[-1:]}


@dataclass(frozen=True)
class RuntimeStep:
    name: str
    adapter: str
    needs: tuple[str, ...] = ()
    instructions: tuple[str, ...] = ()


def reel_topics(brief):
    match = re.search(r'\breel series\s+about\s+(.+)', brief, re.I)
    return [part.strip() for part in match.group(1).split('|')] if match else []


def runtime_plan(workflow: str, brief: str) -> tuple[RuntimeStep, ...]:
    plan = _runtime_plan(workflow, brief)
    if workflow == 'reel' and not illustrated_draft(brief):
        steps = (RuntimeStep('footage', 'reel-footage'),
                 RuntimeStep('trend-evidence', 'trend-evidence', ('footage',)),
                 RuntimeStep('style', 'reel-auto-style', ('footage',)),
                 RuntimeStep('script', 'reel-production-script', ('footage', 'style', 'trend-evidence')))
        return (*steps, *(replace(step, needs=('footage', 'style', 'script', 'narration', 'captions'))
                          if step.name == 'render' else step for step in plan if step.name not in ('script', 'visuals')))
    if workflow in {'video-factory', 'reel', 'anime-edit', 'music'} and re.search(
        r'\btrend[- ]driven\b|\btrend (?:profile|platform)\b', brief, re.I
    ):
        plan = (RuntimeStep('trend-evidence', 'trend-evidence'),
                replace(plan[0], needs=('trend-evidence', *plan[0].needs)), *plan[1:])
    if workflow in {'reel', 'anime-edit'} and re.search(r'\bstyle profile\b', brief, re.I):
        plan = (RuntimeStep('style', 'style-use'), *(
            replace(step, needs=(*step.needs, 'style')) if step.adapter in
            {'reel-script', 'reel-visuals', 'reel-render', 'anime-sources', 'anime-render'} else step for step in plan
        ))
    return plan


def illustrated_draft(brief):
    return bool(re.search(r'\billustrated draft\b', brief, re.I))


def _runtime_plan(workflow: str, brief: str) -> tuple[RuntimeStep, ...]:
    if workflow == 'learning-admin':
        return (RuntimeStep('administration', 'learning-admin'),)
    if workflow == 'viral-radar':
        return (RuntimeStep('trend-evidence', 'trend-evidence'),)
    if workflow == 'video-style':
        return (RuntimeStep('analyze', 'style-analyze'),)
    if workflow == 'launch-proof':
        return (RuntimeStep('proof', 'launch-proof'),)
    if workflow == 'whatsapp-simulation':
        return (RuntimeStep('simulate', 'whatsapp-simulation'),)
    if workflow == 'business-center':
        return (RuntimeStep('crm', 'business-center'),)
    if workflow == 'website-factory':
        design = ('ui-ux-pro-max/ui-ux-pro-max', 'marketing-skills/copywriting')
        if any(word in brief.casefold() for word in ('mobile', 'rtl', 'hebrew', 'עברית')):
            design += ('anti-slop/antislop-layoutmobile',)
        return (RuntimeStep('facts', 'facts'),
                RuntimeStep('design', 'advisory', ('facts',), design),
                RuntimeStep('images', 'images', ('facts', 'design')),
                RuntimeStep('build', 'build', ('facts', 'design', 'images')),
                RuntimeStep('verify', 'audit', ('build',)))
    if workflow == 'website-audit':
        return (RuntimeStep('facts', 'facts'),
                RuntimeStep('verify', 'audit', ('facts',)),
                RuntimeStep('recommendations', 'advisory', ('verify',),
                            ('marketing-skills/seo-audit', 'anti-slop/antislop-ui')))
    if workflow == 'business-research':
        return (RuntimeStep('research', 'research'),)
    if workflow == 'code-review':
        return (RuntimeStep('review', 'code-review'),)
    if workflow == 'video-factory':
        return (RuntimeStep('story', 'story'), RuntimeStep('render', 'render', ('story',)),
                RuntimeStep('verify', 'video-audit', ('render',)),
                RuntimeStep('cover', 'images', ('story', 'verify')))
    if workflow == 'youtube-pilot':
        return (RuntimeStep('script', 'youtube-pilot-script'),
                RuntimeStep('narration', 'reel-voice', ('script',)),
                RuntimeStep('captions', 'youtube-pilot-captions', ('script', 'narration')),
                RuntimeStep('render', 'youtube-pilot-render', ('script', 'narration', 'captions')),
                RuntimeStep('verify', 'youtube-pilot-review', ('render', 'script', 'captions')))
    if workflow == 'reel':
        return (RuntimeStep('script', 'reel-script'),
                RuntimeStep('visuals', 'reel-visuals', ('script',)),
                RuntimeStep('narration', 'reel-voice', ('script',)),
                RuntimeStep('captions', 'reel-captions', ('narration',), ('remotion/remotion-captions',)),
                RuntimeStep('render', 'reel-render', ('script', 'visuals', 'narration', 'captions'),
                            ('remotion/remotion-render', 'remotion/remotion-best-practices')),
                RuntimeStep('verify', 'reel-verify', ('render',)))
    if workflow == 'reel-series':
        topics = reel_topics(brief)
        if not 2 <= len(topics) <= 3 or any(not 3 <= len(topic) <= 240 for topic in topics):
            return (RuntimeStep('episode-1', 'series-reel'),)
        names = tuple(f'episode-{i+1}' for i in range(len(topics)))
        return (*(
            RuntimeStep(name, 'series-reel', (names[i-1],) if i else ()) for i, name in enumerate(names)
        ), RuntimeStep('series', 'series-manifest', names))
    if workflow == 'anime-edit':
        return (RuntimeStep('sources', 'anime-sources'),
                RuntimeStep('render', 'anime-render', ('sources',)),
                RuntimeStep('verify', 'anime-verify', ('render',)))
    if workflow == 'music':
        return (RuntimeStep('master', 'music-master'),
                RuntimeStep('verify', 'music-verify', ('master',)),
                RuntimeStep('cover', 'music-cover', ('verify',)))
    if workflow == 'social-export':
        return (RuntimeStep('package', 'social-export'),)
    if workflow == 'marketing':
        return (RuntimeStep('facts', 'facts'), RuntimeStep('marketing', 'advisory', ('facts',),
                ('marketing-skills/marketing-plan', 'marketing-skills/marketing-psychology')))
    return ()  # Reserved factories have no adapter until their runtime is implemented.


def compose(name: str) -> tuple[Stage, ...]:
    return WORKFLOWS[name]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workflow", choices=WORKFLOWS)
    parser.add_argument("--stage", choices=tuple(s.name for s in WEBSITE_FACTORY))
    args = parser.parse_args()
    stages = compose(args.workflow)
    if args.stage:
        stages = tuple(s for s in stages if s.name == args.stage)
        if not stages:
            parser.error("Stage is not part of this workflow")
    print(json.dumps({"workflow": args.workflow, "mode": "plan-only",
                      "stages": [asdict(s) for s in stages]}, indent=2))


if __name__ == "__main__":
    main()
