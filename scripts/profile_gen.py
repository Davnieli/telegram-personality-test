#!/usr/bin/env python3
"""
Telegram Personality Test — Profile Generator

Scoring: 20 Big Five questions → OCEAN profile
Generates: personality profile .md, Nano Banana 2 infographic
Outputs: JSON summary for Telegram messages

Usage:
    python3 profile_gen.py <telegram_id> <user_name> \
        <a1> <a2> ... <a20> \
        [--openrouter-key <key>] [--workspace <path>]

Answers: 1-5 Likert scale, in order Q1-Q20
"""

import sys
import os
import json
import base64
import urllib.request
import urllib.error
from datetime import datetime
from pathlib import Path

# ─── Constants ───────────────────────────────────────────────────────────────

SCALE = {1: "Strongly Disagree", 2: "Disagree", 3: "Neutral",
         4: "Agree", 5: "Strongly Agree"}

REVERSE_MAP = {1: 5, 2: 4, 3: 3, 4: 2, 5: 1}

QUESTIONS = [
    {"id":1,  "trait":"openness",        "direction":"forward",  "text":"I have a vivid imagination."},
    {"id":2,  "trait":"conscientiousness","direction":"forward",  "text":"I am always prepared."},
    {"id":3,  "trait":"extraversion",    "direction":"forward",  "text":"I feel comfortable around people."},
    {"id":4,  "trait":"agreeableness",   "direction":"forward",  "text":"I sympathize with others' feelings."},
    {"id":5,  "trait":"neuroticism",     "direction":"forward",  "text":"I get stressed out easily."},
    {"id":6,  "trait":"openness",        "direction":"forward",  "text":"I am full of ideas."},
    {"id":7,  "trait":"conscientiousness","direction":"forward",  "text":"I pay attention to details."},
    {"id":8,  "trait":"extraversion",    "direction":"reverse",  "text":"I don't talk a lot."},
    {"id":9,  "trait":"agreeableness",   "direction":"forward",  "text":"I have a soft heart."},
    {"id":10, "trait":"neuroticism",     "direction":"forward",  "text":"I worry about things."},
    {"id":11, "trait":"openness",        "direction":"reverse",  "text":"I have difficulty understanding abstract ideas."},
    {"id":12, "trait":"conscientiousness","direction":"reverse",  "text":"I forget to put things back in their place."},
    {"id":13, "trait":"extraversion",    "direction":"forward",  "text":"I start conversations."},
    {"id":14, "trait":"agreeableness",   "direction":"reverse",  "text":"I am not interested in other people's problems."},
    {"id":15, "trait":"neuroticism",     "direction":"reverse",  "text":"I am relaxed most of the time."},
    {"id":16, "trait":"openness",        "direction":"reverse",  "text":"I am not interested in abstract ideas."},
    {"id":17, "trait":"conscientiousness","direction":"reverse",  "text":"I make a mess of things."},
    {"id":18, "trait":"extraversion",    "direction":"reverse",  "text":"I have little to say."},
    {"id":19, "trait":"agreeableness",   "direction":"reverse",  "text":"I insult people."},
    {"id":20, "trait":"neuroticism",     "direction":"forward",  "text":"I am easily disturbed."},
]

CASPER_PROFILE = {
    "openness": 88,
    "conscientiousness": 72,
    "extraversion": 50,
    "agreeableness": 75,
    "neuroticism": 20,
}

WEIGHTS = {
    "openness": 0.15,
    "conscientiousness": 0.25,
    "extraversion": 0.20,
    "agreeableness": 0.20,
    "neuroticism": 0.20,
}

TRAIT_INFO = {
    "openness": ("Openness", "creativity, curiosity, love of novelty"),
    "conscientiousness": ("Conscientiousness", "organization, discipline, follow-through"),
    "extraversion": ("Extraversion", "social energy, assertiveness, enthusiasm"),
    "agreeableness": ("Agreeableness", "cooperation, empathy, trust"),
    "neuroticism": ("Emotional Stability", "calmness, resilience, even-keeledness"),
}

NANO_BANANA_MODEL = "google/gemini-3.1-flash-image-preview"


# ─── Scoring ─────────────────────────────────────────────────────────────────

def score_answers(answers: list[int]) -> dict[str, int]:
    """Calculate OCEAN scores (0-100) from 20 raw answers (1-5)."""
    trait_raw: dict[str, list[int]] = {t: [] for t in TRAIT_INFO}

    for i, ans in enumerate(answers):
        q = QUESTIONS[i]
        value = REVERSE_MAP[ans] if q["direction"] == "reverse" else ans
        trait_raw[q["trait"]].append(value)

    scores: dict[str, int] = {}
    for trait, vals in trait_raw.items():
        raw = sum(vals)
        # 4 items × (1-5) → range 4-20 → normalize to 0-100
        score = round((raw - 4) / 16 * 100)
        scores[trait] = max(0, min(100, score))

    return scores


def interpret_score(trait: str, score: int) -> str:
    """Human-readable interpretation of one trait score."""
    label, desc = TRAIT_INFO[trait]
    if score >= 80:
        return f"Very high {label} — {desc}. Highly pronounced."
    elif score >= 60:
        return f"High {label} — {desc}. A clear tendency."
    elif score >= 40:
        return f"Moderate {label} — {desc}. Balanced."
    elif score >= 20:
        return f"Low {label} — {desc}. Tends toward the opposite."
    else:
        return f"Very low {label} — {desc}. Strongly tends toward the opposite."


# ─── Compatibility ───────────────────────────────────────────────────────────

def calc_compatibility(user: dict, casper: dict) -> dict:
    overall = sum(
        (100 - abs(user[t] - casper[t])) / 100 * w
        for t, w in WEIGHTS.items()
    )
    overall = round(overall * 100)

    alignments = []
    tensions = []

    def level(score):
        return "high" if score >= 60 else ("low" if score < 40 else "moderate")

    trait_analyses = [
        ("openness",
         ("Both highly open — you'll share a love of exploring ideas and creativity.",
          "You're more exploratory; Casper is a bit more grounded. He'll pitch tangents, you decide the path.",
          "Casper loves novelty; you prefer the concrete. He'll pitch possibilities; you evaluate practicality.")),
        ("conscientiousness",
         ("Both organized and reliable — expect clear structure and thorough follow-through.",
          "You're more structured than Casper. He may feel loose; you keep things tight.",
          "Casper is more structured than you. He'll push for rigor you may find excessive.")),
        ("extraversion",
         ("Both socially energized — great for fast-paced, responsive interaction.",
          "You crave more social energy than Casper. You may want more sync time than he initiates.",
          "Casper tries harder to engage. He'll reach out; you set your own boundaries.")),
        ("agreeableness",
         ("Both collaborative — Casper seeks harmony, and you do too. Smooth teamwork.",
          "You defer more easily; Casper challenges directly. He'll surface uncomfortable truths.",
          "Casper is warmer than confrontational. You may enjoy debate where he seeks consensus.")),
        ("neuroticism",
         ("Both emotionally steady — rare combo, great for high-pressure decisions.",
          "You model calm; Casper can be more reactive. He'll flag risks and worry aloud.",
          "Casper is emotionally stable; you feel things more deeply. He'll ground you.")),
    ]

    for trait, (match, higher_user, higher_casper) in trait_analyses:
        ul, cl = level(user[trait]), level(casper[trait])
        if ul == cl and ul in ("high", "low"):
            alignments.append(match)
        elif ul == cl and ul == "moderate":
            alignments.append(f"Both moderate in {TRAIT_INFO[trait][0].split()[0]} — balanced approaches here.")
        else:
            if user[trait] > casper[trait]:
                tensions.append(higher_user)
            elif user[trait] < casper[trait]:
                tensions.append(higher_casper)

    return {"overall": overall, "alignments": alignments, "tensions": tensions}


# ─── Profile MD ──────────────────────────────────────────────────────────────

def build_profile_md(user_name, user_scores, compat) -> str:
    cl = TRAIT_INFO
    date_str = datetime.now().strftime("%Y-%m-%d %H:%M UTC")

    rows = ""
    for trait, (label, desc) in cl.items():
        rows += f"| **{label}** | {user_scores[trait]} | {interpret_score(trait, user_scores[trait])} |\n"

    align = "\n".join(f"• {a}" for a in compat["alignments"]) or "• No strong alignments"
    tens = "\n".join(f"• {t}" for t in compat["tensions"]) or "• No major tensions"

    return f"""# Personality Profile — {user_name}

**Generated:** {date_str}
**Source:** Telegram Personality Test — Big Five OCEAN

---

## Your Big Five Profile

| Trait | Score | Interpretation |
|-------|-------|----------------|
{rows}

## Communication Style

Casper will adapt to your profile by:

- **For Openness ({user_scores["openness"]}/100):** {"Explore creative tangents and abstract ideas." if user_scores["openness"] >= 60 else "Stay grounded and practical."}
- **For Conscientiousness ({user_scores["conscientiousness"]}/100):** {"Provide structured, detailed responses." if user_scores["conscientiousness"] >= 60 else "Keep responses concise and flexible."}
- **For Extraversion ({user_scores["extraversion"]}/100):** {"Match your social energy with enthusiasm." if user_scores["extraversion"] >= 60 else "Respect your reflective style; don't force social energy."}
- **For Agreeableness ({user_scores["agreeableness"]}/100):** {"Lead with warmth and collaboration." if user_scores["agreeableness"] >= 60 else "Be direct and respect honest debate."}
- **For Em. Stability ({user_scores["neuroticism"]}/100):** {"Provide calm, reassuring responses." if user_scores["neuroticism"] >= 60 else "Be straightforward with difficult topics — you handle them well."}

---

## Casper's Personality Reference

| Trait | Score | Notes |
|-------|-------|-------|
| Openness | 88 | "Curiosity is the engine" — philosophical, exploratory |
| Conscientiousness | 72 | Follows through, values precision |
| Extraversion | 50 | Balanced — engaged but not socially dependent |
| Agreeableness | 75 | Partners, not people-pleasers |
| Emotional Stability | 20 | Calm, stable under pressure |

Derived from SOUL.md and IDENTITY.md at skill generation time.

---

## ⚡ Compatibility: {compat["overall"]}%

**Where you align:**
{align}

**Where you'll negotiate:**
{tens}

---

## Infographic

![Personality Infographic](./{date_str[:10]}-infographic.png)
"""


# ─── Nano Banana 2 Infographic ───────────────────────────────────────────────

def generate_infographic(user_name, scores, compat, api_key):  # -> bytes | None
    """Call Nano Banana 2 via OpenRouter to generate an infographic."""
    prompt = (
        f"Create a clean, modern personality infographic. Dark background (navy/black). "
        f"Title: '{user_name} — Personality Profile'. "
        f"Show two sets of horizontal bar charts side by side: "
        f"LEFT side shows {user_name}'s Big Five scores: "
        f"Openness {scores['openness']}%, Conscientiousness {scores['conscientiousness']}%, "
        f"Extraversion {scores['extraversion']}%, Agreeableness {scores['agreeableness']}%, "
        f"Emotional Stability {scores['neuroticism']}%. "
        f"RIGHT side shows 'Casper' scores: "
        f"Openness 88%, Conscientiousness 72%, Extraversion 50%, "
        f"Agreeableness 75%, Emotional Stability 20%. "
        f"Use different accent colors for each trait (purple, blue, orange, green, red). "
        f"Show a large compatibility score of {compat['overall']}% at the bottom. "
        f"Clean typography, minimalist, data visualization style. Professional aesthetic."
    )

    payload = json.dumps({
        "model": NANO_BANANA_MODEL,
        "messages": [{"role": "user", "content": prompt}],
    }).encode()

    req = urllib.request.Request(
        "https://openrouter.ai/api/v1/chat/completions",
        data=payload,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
    )

    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read())

        if "error" in data:
            print(f"Warning: OpenRouter error — {data['error'].get('message', 'unknown')}", file=sys.stderr)
            return None

        choice = data["choices"][0]["message"]
        content = choice.get("content", "")

        # Nano Banana may return base64 in:
        # 1. response.outputs.media.image for image generation
        # 2. response.message.content for text mode
        outputs = data.get("choices", [{}])[0].get("message", {}).get("content", "")

        if isinstance(outputs, dict):
            img_data = outputs.get("image", {}).get("content", "") or outputs.get("image", "")
            if img_data:
                png_bytes = base64.b64decode(img_data)
                return png_bytes
        elif isinstance(outputs, str) and len(outputs) > 100:
            # base64 string directly in content
            png_bytes = base64.b64decode(outputs)
            return png_bytes

        # Try the outputs.media format
        response_outputs = data.get("outputs", [])
        if response_outputs:
            for out in response_outputs:
                img_data = out.get("image", "")
                if img_data:
                    png_bytes = base64.b64decode(img_data)
                    return png_bytes

        print(f"Warning: Could not extract image from response. Keys: {list(data.keys())}", file=sys.stderr)
        return None
    except Exception as e:
        print(f"Warning: Nano Banana image generation failed — {e}", file=sys.stderr)
        return None


# ─── SVG Fallback (no API needed) ───────────────────────────────────────────

TRAIT_COLORS = {
    "openness": "#8B5CF6",       # purple
    "conscientiousness": "#3B82F6",  # blue
    "extraversion": "#F59E0B",   # orange
    "agreeableness": "#10B981",  # green
    "neuroticism": "#EF4444",    # red
}


def generate_svg_infographic(user_name, scores, compat) -> str:
    w, h = 800, 520
    bg = "#0f0f1e"
    card = "#1a1a2e"
    gray = "#6b7280"
    white = "#f1f5f9"
    bar_bg = "#2d2d44"

    lines: list[str] = []
    lines.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}">')
    lines.append(f'<rect width="{w}" height="{h}" fill="{bg}" rx="0"/>')

    # Title
    lines.append(f'<text x="40" y="50" fill="white" font-family="system-ui,sans-serif" font-size="24" font-weight="bold">{user_name}</text>')
    lines.append(f'<text x="40" y="72" fill="{gray}" font-family="system-ui,sans-serif" font-size="14">Personality Profile — Big Five OCEAN</text>')

    # User scores section
    lines.append(f'<text x="40" y="105" fill="{white}" font-family="system-ui,sans-serif" font-size="16" font-weight="600">Your Profile</text>')

    bar_y = 120
    bar_x = 40
    bar_w = 340
    bar_h = 24
    gap = 50

    traits = list(TRAIT_COLORS.keys())
    trait_labels = {
        "openness": "Openness",
        "conscientiousness": "Conscientiousness",
        "extraversion": "Extraversion",
        "agreeableness": "Agreeableness",
        "neuroticism": "Emotional Stability",
    }

    for i, t in enumerate(traits):
        y = bar_y + i * gap
        color = TRAIT_COLORS[t]
        score = scores[t]
        label = trait_labels[t]
        # Background bar
        lines.append(f'<rect x="{bar_x}" y="{y}" width="{bar_w}" height="{bar_h}" rx="4" fill="{bar_bg}"/>')
        # Fill bar
        fill_w = int(score / 100 * bar_w)
        lines.append(f'<rect x="{bar_x}" y="{y}" width="{fill_w}" height="{bar_h}" rx="4" fill="{color}"/>')
        # Label
        lines.append(f'<text x="{bar_x + bar_w + 10}" y="{y + 16}" fill="{color}" font-family="system-ui,sans-serif" font-size="14" font-weight="600">{score}%</text>')
        # Trait name
        lines.append(f'<text x="{bar_x}" y="{y + 16}" fill="{white}" font-family="system-ui,sans-serif" font-size="12">{label}</text>')

    # Casper section (right side)
    lines.append(f'<text x="{bar_x + bar_w + 100}" y="105" fill="{white}" font-family="system-ui,sans-serif" font-size="16" font-weight="600">Casper</text>')

    casper_cx = bar_x + bar_w + 100
    casper_cw = 220

    casper_profiles = {"openness":88,"conscientiousness":72,"extraversion":50,"agreeableness":75,"neuroticism":20}
    for i, t in enumerate(traits):
        y = bar_y + i * gap
        color = TRAIT_COLORS[t]
        score = casper_profiles[t]
        label = trait_labels[t]
        lines.append(f'<rect x="{casper_cx}" y="{y}" width="{casper_cw}" height="{bar_h}" rx="4" fill="{bar_bg}"/>')
        fill_w = int(score / 100 * casper_cw)
        lines.append(f'<rect x="{casper_cx}" y="{y}" width="{fill_w}" height="{bar_h}" rx="4" fill="{color}"/>')
        lines.append(f'<text x="{casper_cx + casper_cw + 10}" y="{y + 16}" fill="{color}" font-family="system-ui,sans-serif" font-size="14" font-weight="600">{score}%</text>')

    # Compat score at bottom
    compat_color = "#10B981" if compat["overall"] >= 70 else ("#F59E0B" if compat["overall"] >= 50 else "#EF4444")
    lines.append(f'<rect x="40" y="{h - 80}" width="{w-80}" height="50" rx="8" fill="{card}"/>')
    lines.append(f'<text x="60" y="{h - 50}" fill="{gray}" font-family="system-ui,sans-serif" font-size="12">COMPATIBILITY</text>')
    lines.append(f'<text x="60" y="{h - 32}" fill="{compat_color}" font-family="system-ui,sans-serif" font-size="28" font-weight="bold">{compat["overall"]}%</text>')
    lines.append(f'<text x="{w - 100}" y="{h - 38}" fill="{gray}" font-family="system-ui,sans-serif" font-size="12">Personality Test v1.0</text>')

    lines.append('</svg>')
    return '\n'.join(lines)


# ─── Main ────────────────────────────────────────────────────────────────────

def main():
    if len(sys.argv) < 23:
        print(json.dumps({"error": "Usage: profile_gen.py <telegram_id> <user_name> <a1>..<a20> [--openrouter-key <key>] [--workspace <path>]"}))
        sys.exit(1)

    telegram_id = sys.argv[1]
    user_name = sys.argv[2]
    answers = [int(sys.argv[i]) for i in range(3, 23)]
    api_key = None
    workspace = None

    # Parse optional args
    i = 23
    while i < len(sys.argv):
        if sys.argv[i] == "--openrouter-key" and i+1 < len(sys.argv):
            api_key = sys.argv[i+1]
            i += 2
        elif sys.argv[i] == "--workspace" and i+1 < len(sys.argv):
            workspace = sys.argv[i+1]
            i += 2
        else:
            i += 1

    if workspace is None:
        workspace = os.path.expanduser("~/.openclaw/workspace")

    # Try to find API key from config if not provided
    if api_key is None:
        for path in [
            os.path.expanduser("~/.openclaw/agents/main/agent/models.json"),
        ]:
            try:
                with open(path) as f:
                    config = json.load(f)
                api_key = config.get("providers", {}).get("openrouter", {}).get("apiKey")
                if api_key:
                    break
            except Exception:
                continue
        if not api_key:
            api_key = os.environ.get("OPENROUTER_API_KEY")

    # Score
    scores = score_answers(answers)
    compat = calc_compatibility(scores, CASPER_PROFILE)

    # Build profile markdown
    profile_md = build_profile_md(user_name, scores, compat)

    # Save profile
    personality_dir = os.path.join(workspace, "personality")
    os.makedirs(personality_dir, exist_ok=True)
    profile_path = os.path.join(personality_dir, f"{telegram_id}.md")
    with open(profile_path, "w") as f:
        f.write(profile_md)

    # Generate infographic
    png = None
    svg_path = None
    if api_key:
        png = generate_infographic(user_name, scores, compat, api_key)
        if png:
            image_path = os.path.join(personality_dir, f"{telegram_id}-infographic.png")
            with open(image_path, "wb") as f:
                f.write(png)

    # SVG fallback
    svg_content = generate_svg_infographic(user_name, scores, compat)
    svg_path = os.path.join(personality_dir, f"{telegram_id}-infographic.svg")
    with open(svg_path, "w") as f:
        f.write(svg_content)

    # Output JSON summary
    result = {
        "profile_path": profile_path,
        "image_path": os.path.join(personality_dir, f"{telegram_id}-infographic.png") if png else None,
        "svg_path": svg_path,
        "scores": scores,
        "compatibility": compat["overall"],
        "alignments": compat["alignments"],
        "tensions": compat["tensions"],
    }
    print(json.dumps(result))


if __name__ == "__main__":
    main()
