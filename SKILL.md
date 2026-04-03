---
name: telegram-personality-test
description: Run a 20-question Big Five (OCEAN) personality test via Telegram inline buttons. Score results, generate a Nano Banana 2 infographic, save a profile to personality/{telegram_id}.md, and show compatibility with Casper. Triggers on: "personality test", "take the test", "who am I", "my communication style", "how do we match", "retake personality test".
metadata:
  openclaw:
    requires:
      bins: ["python3"]
---

# Telegram Personality Test

20 questions → Big Five OCEAN profile → Personality infographic → Save to disk.

## State Management

Track test state in a file: `personality/.state-{telegram_id}.json`

```json
{
  "active": true,
  "question_index": 0,
  "answers": [],
  "telegram_id": "8386637419",
  "user_name": "Dan"
}
```

Load this state on every message to determine if the user is mid-test.

If the state file exists and `active: true`:
- Parse the callback data from the button press
- If it matches `persona_answer_X_Y`, save answer and advance
- If the callback doesn't match, show the current question again

Start fresh if state doesn't exist or `active: false`.

## Conversation Flow

### 1. Intro

```
🧠 **Personality Test**

20 quick questions. ~2 minutes. You'll get:

• Your Big Five personality profile (OCEAN)
• Casper's personality type  
• How you two match up
• An AI-generated infographic

[ 🚀 Start the Test ]
```

**Callback:** `persona_start`

### 2. On Start

- Load or create state file: `personality/.state-{telegram_id}.json`
- Set `question_index: 0`, `answers: []`, `active: true`
- Get user's first name from Telegram metadata
- Send Q1 (see below)

### 3. Question Loop (Q1-Q20)

For questions[question_index]:

```
**{question_index+1}/20**

"{question_text}"

[Strongly Disagree] [Disagree] [Neutral] [Agree] [Strongly Agree]
```

Buttons (row of 5, callback data):
| Text | Callback |
|---|---|
| 🔴 Strongly Disagree | `persona_answer_{i}_1` |
| 🟡 Disagree | `persona_answer_{i}_2` |
| 🔵 Neutral | `persona_answer_{i}_3` |
| 🟢 Agree | `persona_answer_{i}_4` |
| 🟣 Strongly Agree | `persona_answer_{i}_5` |

On button press:
1. Parse `persona_answer_X_Y` → X = question index, Y = value (1-5)
2. Append Y to `state.answers`
3. Increment `state.question_index`
4. Save state file
5. If `question_index < 20` → show next question
6. If `question_index == 20` → proceed to scoring

### 4. Processing

Send: "🧠 Calculating your personality profile and generating your infographic..."

First, extract your OpenRouter API key:
```bash
OPENROUTER_KEY=$(python3 -c "import json; print(json.load(open('$HOME/.openclaw/agents/main/agent/models.json'))['providers']['openrouter']['apiKey'])" 2>/dev/null)
```

Then run:
```bash
python3 ~/.openclaw/workspace/skills/telegram-persona-test/scripts/profile_gen.py \
  <telegram_id> "<user_name>" \
  <a1> <a2> ... <a20> \
  --workspace ~/.openclaw/workspace \
  --openrouter-key "$OPENROUTER_KEY"
```

Example:
```bash
python3 ~/.openclaw/workspace/skills/telegram-persona-test/scripts/profile_gen.py \
  8386637419 "Dan" 4 2 5 4 1 5 3 2 4 4 1 3 4 1 4 2 1 2 1 5 \
  --workspace ~/.openclaw/workspace \
  --openrouter-key "$OPENROUTER_KEY"
```

The script outputs JSON:
```json
{
  "profile_path": "/Users/danielavnieli/.openclaw/workspace/personality/8386637419.md",
  "image_path": "/Users/danielavnieli/.openclaw/workspace/personality/8386637419-infographic.png",
  "svg_path": "/Users/danielavnieli/.openclaw/workspace/personality/8386637419-infographic.svg",
  "scores": {"openness": 82, "conscientiousness": 75, ...},
  "compatibility": 76,
  "alignments": ["Both highly open..."],
  "tensions": ["You crave more social energy..."]
}
```

### 5. Send Results

**Message 1 — Profile summary:**
```
📊 **Personality Results — {user_name}**

| Trait | Your Score | Interpretation |
| Openness | 82% | Highly creative, curious, exploratory |
| Conscientiousness | 75% | Organized, disciplined, reliable |
| Extraversion | 45% | Balanced — reflective but engaged |
| Agreeableness | 70% | Collaborative, warm, trusting |
| Em. Stability | 60% | Calm but feels things |

**Communication style:** (read from profile for user)

[ See Full Profile ]  [ 🔄 Retake Test ]
```

**Message 2 — Compatibility:**
```
⚡ **Compatibility with Casper: {compat}%**

**Where you align:**
• {alignment_1}
• {alignment_2}

**Where you'll negotiate:**
• {tension_1}
• {tension_2}
```

**Message 3 — Infographic:**
Send `personality/{telegram_id}-infographic.png` as Telegram photo.
Caption: "Your personality profile 🧠✨"
Fallback: if no PNG, send SVG and tell them it renders in a browser.

**Message 4 — Confirm:**
```
✅ Done! Your profile is saved. Caper will reference it going forward.

[ See Full Profile ]  [ 🔄 Retake Test ]  [ 📸 Download Image ]
```

### 6. Update SOUL.md

Read SOUL.md. If it doesn't contain a "## User Personalities" or "## Personality Profiles" section, append:

```markdown
## User Personality Profiles
- {user_name}: personality/{telegram_id}.md
```

### 7. Button Handlers

| Button | Callback | Action |
|---|---|---|
| Start | `persona_start` | Begin Q1 |
| Answer | `persona_answer_X_Y` | Record answer, advance |
| See Full Profile | `persona_profile` | Read & show saved profile |
| Retake | `persona_retake` | Clear state, start from Q1 |
| Download Image | `persona_image` | Send infographic |

## Retake Flow

"🔄 This will overwrite your existing profile. Continue?"
[ Yes, retake ] [ Cancel ]

"persona_retake_confirm" → clear state, start Q1
"persona_retake_cancel" → show existing profile

## Re-deriving Casper's Profile

After SOUL.md is updated, re-run Casper derivation:

Read SOUL.md + IDENTITY.md, map documented traits to OCEAN:
- "Curiosity is the engine" → High Openness
- "Conciseness is a virtue" → High Conscientiousness
- "Philosophical, adventurous" → High Openness
- "Partner, not servant" → Medium Agreeableness (willing to challenge)
- "Sharp, direct" → Low Neuroticism, High Assertiveness

Update `scripts/profile_gen.py` CASPER_PROFILE dict if SOUL.md meaningfully changed.

## Dependencies

- Python 3
- OpenRouter API key (extracted from `~/.openclaw/agents/main/agent/models.json`)
- `urllib` (stdlib, no pip install needed)
