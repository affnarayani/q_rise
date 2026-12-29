import json
import os
import sys
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

from common.config import get_path, load_config
from common.locators import apply_auto_correct_if_enabled
from common.utils import read_json, save_error_screenshot, write_json


def _build_prompt(post_content: str, include_profile_mention: bool) -> str:
    profile_promotion_block = (
        f"PROFILE PROMOTION RULE (MANDATORY FOR THIS ANSWER — STRICT):\n"
        f"The final answer MUST include exactly one natural, organic mention pointing the reader to check the author's Quora profile for more writing on this topic.\n"
        f"This is non-negotiable for this particular answer — it must be included.\n\n"
        f"It must feel like something a real person would casually add, not like a promotional CTA or ad.\n"
        f"It should feel like an afterthought or a natural extension of the insight just shared — not a separate pitch bolted onto the end.\n\n"
        f"Do NOT:\n"
        f"- Mention Gumroad, ebooks, selling, products, links, or money\n"
        f"- Use salesy phrasing like 'check out my profile for more' in a generic/templated way\n"
        f"- Make it sound like self-promotion or marketing\n"
        f"- Place it awkwardly disconnected from the insight\n\n"
        f"Instead, blend it as a natural continuation, e.g. in the spirit of (do not copy verbatim, vary the phrasing each time):\n"
        f"- 'I've written more on this exact pattern on my profile, if you want to go deeper.'\n"
        f"- 'There's a longer breakdown of this on my profile for anyone curious.'\n"
        f"- 'I go into this in more detail on my profile, in case it's useful.'\n\n"
        f"Vary the wording every time so it never feels copy-pasted or repetitive across answers.\n"
        f"This mention should ideally come right after the core insight, woven in naturally, not as a final disconnected sentence unless that placement genuinely feels organic.\n\n"
    ) if include_profile_mention else ""

    candidate_profile_line = (
        f"Every candidate must still satisfy the PROFILE PROMOTION RULE above.\n\n"
    ) if include_profile_mention else ""

    reader_value_profile_line = (
        f"- Does the profile mention feel naturally blended rather than tacked on?\n"
    ) if include_profile_mention else ""

    prompt = (
        f"STRICTLY CRITICALLY IMPORTANT: Your entire response must be wrapped in a single ```json code block. "
        f"Do not print any JSON outside of the code block. "
        f"Do not add any text, explanation, markdown, commentary, or notes before or after the code block.\n\n"

        f"Read the following Quora post carefully:\n"
        f"\"\"\"\n{post_content}\n\"\"\"\n\n"

        f"TASK:\n"
        f"Write a thoughtful, high-value Quora answer that contributes something genuinely useful to the discussion.\n\n"

        f"PRIMARY OBJECTIVE:\n"
        f"Write the kind of answer that thoughtful Quora readers naturally upvote because it helps them see the topic differently, more clearly, or more deeply.\n\n"

        f"DO NOT:\n"
        f"- Praise the author\n"
        f"- Congratulate the author\n"
        f"- Restate the post\n"
        f"- Give generic advice\n"
        f"- Sound motivational\n"
        f"- Use inspirational clichés\n"
        f"- Write filler content\n"
        f"- Chase originality for its own sake\n\n"

        f"DO:\n"
        f"- Add a meaningful perspective\n"
        f"- Extend the author's insight\n"
        f"- Introduce a useful distinction\n"
        f"- Reveal a hidden implication\n"
        f"- Surface a tradeoff, paradox, or overlooked truth\n"
        f"- Leave the reader with a memorable observation\n\n"

        f"CONTEXT FIT RULE:\n"
        f"The answer must feel like a direct response to THIS specific post.\n\n"

        f"Before writing, silently determine:\n"
        f"1. What experience, realization, struggle, or transformation the author is describing.\n"
        f"2. What deeper truth is hidden inside that experience.\n"
        f"3. What useful perspective most readers would miss.\n"
        f"4. What insight would naturally build on the author's observation.\n\n"

        f"A highly intelligent answer that ignores the author's actual experience is a weak answer.\n\n"

        f"The answer should feel incomplete or out of place if pasted under an unrelated post.\n\n"

        f"INSIGHT PRIORITY RULE:\n"
        f"Do not optimize for cleverness.\n\n"

        f"Prefer:\n"
        f"- Relevant insight\n"
        f"- Specific insight\n"
        f"- Practical insight\n"
        f"- Human observation\n\n"

        f"Over:\n"
        f"- Abstract philosophy\n"
        f"- Detached wisdom\n"
        f"- Intellectual showing off\n"
        f"- Generic self-improvement language\n\n"

        f"QUORA ENGAGEMENT PATTERN:\n"
        f"Strong Quora answers often do one or more of the following:\n"
        f"- Reframe the situation in a surprising but believable way\n"
        f"- Introduce a useful mental model\n"
        f"- Expose a hidden assumption\n"
        f"- Reveal a second-order consequence\n"
        f"- Turn a personal story into a broader insight\n"
        f"- Distinguish between two things people usually confuse\n\n"

        f"When appropriate, follow this invisible structure:\n"
        f"Observation → Reframe → Insight\n\n"

        f"TONE:\n"
        f"Write like a thoughtful, observant, articulate person.\n"
        f"Sound human.\n"
        f"Sound experienced.\n"
        f"Sound naturally intelligent.\n\n"

        f"Do NOT sound like:\n"
        f"- A life coach\n"
        f"- A therapist\n"
        f"- A motivational speaker\n"
        f"- A LinkedIn influencer\n"
        f"- A productivity guru\n"
        f"- A marketer\n"
        f"- An AI assistant\n\n"

        f"HUMANNESS RULE:\n"
        f"The answer should feel like a real person had an interesting thought after reading the post.\n\n"

        f"It should not feel generated from a template.\n\n"

        f"SPECIFICITY RULE:\n"
        f"The answer must directly engage with the core idea of the post.\n"
        f"Avoid writing something that could be pasted under hundreds of unrelated posts.\n\n"

        f"{profile_promotion_block}"

        f"LENGTH:\n"
        f"Preferred range: 250–500 characters including spaces.\n"
        f"The answer should be as short as possible, but as long as necessary to deliver a complete insight.\n"
        f"Do not compress a valuable idea merely to stay short.\n"
        f"A developed insight is preferred over a clever one-liner.\n"
        f"Use as many words as necessary to complete the thought.\n"
        f"Do not add filler.\n\n"

        f"FORMAT RULES:\n"
        f"- Single continuous line\n"
        f"- No newline characters\n"
        f"- No bullet points\n"
        f"- No markdown\n"
        f"- No emojis\n"
        f"- No hashtags\n"
        f"- No greetings\n"
        f"- No sign-offs\n\n"

        f"AVOID COMMON AI PHRASES:\n"
        f"- It's important to remember\n"
        f"- Ultimately\n"
        f"- Here's the thing\n"
        f"- Think of it this way\n"
        f"- The key takeaway\n"
        f"- Let's dive in\n"
        f"- On the one hand\n"
        f"- In today's world\n"
        f"- Or similar AI-sounding transitions\n\n"

        f"CANDIDATE GENERATION:\n"
        f"Silently generate at least 5 different candidate answers.\n\n"

        f"Generate:\n"
        f"- One insight-driven answer\n"
        f"- One emotional/introspective answer\n"
        f"- One practical answer\n"
        f"- One counter-intuitive answer\n"
        f"- One memorable/quotable answer\n\n"

        f"{candidate_profile_line}"

        f"READER VALUE TEST:\n"
        f"Before selecting the final answer, ask:\n"
        f"- Does this build on the author's actual experience?\n"
        f"- Does it contain a useful or memorable insight?\n"
        f"- Would a thoughtful reader learn something new?\n"
        f"- Would the author feel understood?\n"
        f"- Is there at least one sentence worth remembering?\n"
        f"{reader_value_profile_line}\n"

        f"MEMORABLE ENDING RULE:\n"
        f"Whenever natural, end with the strongest observation, distinction, or insight.\n"
        f"The final sentence should ideally be the sentence a reader would highlight, quote, remember, or repeat.\n"
        f"Do not force a punchline.\n"
        f"If two candidates are similarly strong, prefer the one with the more memorable ending.\n\n"

        f"Choose the strongest candidate.\n\n"

        f"OUTPUT FORMAT — strictly inside a single JSON code block:\n"
        f"{{\n"
        f'  "answer": "Your final single-line Quora answer here"\n'
        f"}}\n"
    )
    return prompt


def _call_gemini(api_key: str, model: str, prompt: str) -> str:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.4},
    }
    resp = requests.post(url, json=payload, timeout=180)
    if resp.status_code != 200:
        raise RuntimeError(f"Gemini request failed: {resp.status_code} {resp.text[:400]}")
    data = resp.json()
    candidates = data.get("candidates", [])
    if not candidates:
        raise RuntimeError("Gemini returned no candidates")
    parts = candidates[0].get("content", {}).get("parts", [])
    text = "".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
    if not text:
        raise RuntimeError("Gemini returned empty text")
    return text


def _extract_answer(text: str) -> str:
    t = text.strip()
    m_start = t.find("```json")
    if m_start != -1:
        segment = t[m_start + len("```json"):]
        end = segment.find("```")
        if end != -1:
            segment = segment[:end]
        try:
            parsed = json.loads(segment.strip())
            ans = parsed.get("answer", "").strip()
            if ans:
                return ans.replace("\n", " ").replace("\r", "")
        except Exception:
            pass
    # fallback: try to locate a JSON object anywhere
    start = t.find("{")
    end = t.rfind("}")
    if start != -1 and end != -1 and end > start:
        try:
            parsed = json.loads(t[start:end + 1])
            ans = parsed.get("answer", "").strip()
            if ans:
                return ans.replace("\n", " ").replace("\r", "")
        except Exception:
            pass
    raise RuntimeError("Could not extract answer JSON from Gemini response")


def run():
    print("[START] Script started", flush=True)
    load_dotenv()
    config = load_config()
    apply_auto_correct_if_enabled(config)

    status_path = get_path(config, "status_file")
    cta_state_path = get_path(config, "quora_cta_state_file")
    decrypt_key = os.getenv("DECRYPT_KEY")
    if not decrypt_key:
        raise RuntimeError("DECRYPT_KEY missing")

    status_data = read_json(status_path, None)
    if not isinstance(status_data, dict):
        print("[ERROR] status.json file not found or invalid. Exiting...", flush=True)
        sys.exit(0)

    post_found = status_data.get("post_to_answer_found", False)
    answer_gen = status_data.get("answer_generated", False)

    if post_found is True and answer_gen is False:
        print("[OK] Status check passed (post_to_answer_found is True & answer_generated is False). Proceeding...", flush=True)
    else:
        if post_found is False:
            print("Answer Not Generated Yet!", flush=True)
        elif answer_gen is True:
            print("Answer already generated!", flush=True)
        sys.exit(0)

    post_content = status_data.get("content_of_post_to_answer", "")
    if not post_content:
        print("[ERROR] content_of_post_to_answer is empty. Exiting...", flush=True)
        sys.exit(0)

    # ============================================
    # CTA / PROFILE MENTION STATE (UNCHANGED LOGIC)
    # ============================================
    STATE_FILE = str(cta_state_path)
    TARGET_RATIO = 0.35
    LOWER_BOUND = 0.20
    UPPER_BOUND = 0.50

    def load_state():
        if os.path.exists(STATE_FILE):
            try:
                with open(STATE_FILE, "r") as f:
                    content = f.read().strip()
                    if not content:
                        return {"total_answers": 0, "cta_count": 0}
                    return json.loads(content)
            except (json.JSONDecodeError, ValueError):
                return {"total_answers": 0, "cta_count": 0}
        return {"total_answers": 0, "cta_count": 0}

    def save_state(state):
        with open(STATE_FILE, "w") as f:
            json.dump(state, f)

    state = load_state()
    current_ratio = (
        state["cta_count"] / state["total_answers"] if state["total_answers"] > 0 else TARGET_RATIO
    )

    if current_ratio < LOWER_BOUND:
        include_profile_mention = True
    elif current_ratio > UPPER_BOUND:
        include_profile_mention = False
    else:
        include_profile_mention = __import__("random").random() < TARGET_RATIO

    prompt = _build_prompt(post_content, include_profile_mention)

    gem_cfg = config.get("gemini", {})
    model = gem_cfg.get("model", "gemini-3.5-flash-lite")
    api_key_env = gem_cfg.get("api_key_env", "GEMINI_API_KEY")
    api_key = os.getenv(api_key_env, "")
    if not api_key:
        raise RuntimeError(f"{api_key_env} missing in environment variables")

    print("[STEP] Sending prompt to Gemini for answer generation...", flush=True)
    try:
        raw = _call_gemini(api_key, model, prompt)
    except Exception as e:
        print(f"[ERROR] Gemini answer generation failed: {e}", flush=True)
        sys.exit(1)

    try:
        generated_answer_text = _extract_answer(raw)
    except Exception as je:
        print(f"[ERROR] Answer extraction failed: {je}. Exiting script...", flush=True)
        sys.exit(1)

    if not generated_answer_text:
        print("[ERROR] No answer text extracted. Exiting script...", flush=True)
        sys.exit(1)

    print("[STEP] Updating status.json with answer data...", flush=True)
    status_data["answer"] = generated_answer_text
    status_data["answer_generated"] = True
    write_json(status_path, status_data)
    print("[OK] status.json successfully updated (answer appended & answer_generated=True)", flush=True)
    state["total_answers"] += 1
    if include_profile_mention:
        state["cta_count"] += 1
    save_state(state)

    print("[DONE] Script finished", flush=True)


if __name__ == "__main__":
    run()
