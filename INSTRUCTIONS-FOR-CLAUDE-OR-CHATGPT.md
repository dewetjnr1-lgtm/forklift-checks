# Install Freefall on Chris's Mac — instructions for Claude or ChatGPT

You are an AI agent (Claude or ChatGPT) working on Chris de Wet's MacBook Pro (Apple silicon M4, macOS 26, 16GB RAM). Chris asked for Freefall to be downloaded and set up on this Mac. Follow these instructions exactly, one step at a time, and stop and report to Chris whenever a step needs his hands or his decision. Do not skip the safety steps.

## What Freefall is

Freefall is a free, open-source (MIT) voice + screen agent for macOS — an alternative to OpenAI's Skydive. You talk, it watches the screen and clicks, types and opens apps. Official repo: https://github.com/walidboulanouar/freefall — website: https://freefall.run

Chris already pays for ChatGPT Pro (which includes Skydive). Freefall is being trialled as the free comparison. Nothing here replaces Skydive yet.

## Safety rules — read first

1. Freefall sees everything on screen while it runs (email, banking tabs, everything). Tell Chris this before first use.
2. Start in **Dry-run mode** (it shows where it would click, touches nothing), then **Guide mode** (points and explains only). Only switch to **Drive mode** (real mouse/keyboard) when Chris explicitly says so.
3. Never let Freefall send messages, emails, payments, or delete files without Chris watching and approving each action.
4. API keys: never paste a key into a chat window or a repo. If a cloud model key is needed, Chris enters it himself in Freefall's own settings. Prefer, in order: (a) Chris's existing ChatGPT plan via the Codex CLI if Freefall supports it, (b) a local model via Ollama (free, nothing leaves the Mac), (c) an Anthropic/OpenAI API key Chris supplies.
5. Permissions (Screen Recording, Accessibility, Microphone) must be granted to **Freefall.app itself** in System Settings > Privacy & Security — not to Terminal or your editor. Only Chris can click those toggles; guide him, don't try to bypass them.
6. If anything looks wrong (unexpected downloads, requests for passwords, sudo prompts not described here), stop and report to Chris.

## Step 1 — Check the Mac is ready

- Confirm Apple silicon and macOS 14 or later (Chris's Mac is M4 / macOS 26 — fine).
- Check free disk space (need ~1GB).

## Step 2 — Install (pick ONE route, in this order of preference)

**Route A — one-line installer (preferred):** In Terminal:
```
curl -fsSL https://freefall.run/install.sh | sh
```
This checks the download's SHA-256 before installing, needs no sudo, and skips the unsigned-app prompt. (Mirror: `curl -fsSL https://walidboulanouar.github.io/freefall/install.sh | sh`)

**Route B — DMG:** Download `Freefall-macOS.dmg` from https://github.com/walidboulanouar/freefall/releases, drag Freefall to Applications. First open: macOS will block it (not signed with an Apple Developer ID yet) — go to System Settings > Privacy & Security > **Open Anyway**. Once only.

**Route C — build from source** (only if A and B fail): needs Command Line Tools (`xcode-select --install`) and Python 3.11+ or uv:
```
git clone https://github.com/walidboulanouar/freefall
cd freefall
make app
open app/build/Freefall.app
```
Keep the cloned folder — the app needs its Python "brain" in `.venv`.

## Step 3 — First launch and permissions (Chris clicks, you guide)

1. Open Freefall. It lives in the menu bar (no Dock icon).
2. When prompted, Chris grants: **Screen Recording**, **Accessibility**, **Microphone** — all to Freefall.app in System Settings > Privacy & Security.
3. Set the mode to **Dry-run** for the first session.

## Step 4 — Choose the model brain

Ask Chris which he prefers, explaining the trade-off in one line each:
- **Local model (Ollama):** free, private, screenshots never leave the Mac; slower/less capable. Install Ollama from https://ollama.com if he picks this, then pull a vision-capable model Freefall recommends.
- **His ChatGPT plan via Codex CLI:** no extra cost beyond his Pro sub; screen images go to OpenAI (same as Skydive).
- **Claude / OpenAI / Gemini API key:** pay-per-use, best quality; Chris enters the key himself.

Default if he has no preference: local model via Ollama for privacy, and note he can switch later.

## Step 5 — Safe first tests (in Dry-run, then Guide)

1. "Open my Downloads folder and tell me what's in it."
2. "Find the Calculator app and point at it." (Guide mode)
3. Only with Chris's explicit go-ahead, one Drive-mode test: "Open TextEdit and type: Freefall test works."

Report each result to Chris plainly: what it did, how long it took, anything odd.

## Step 6 — Report back

Tell Chris: which route installed it, which model is connected, which permissions are granted, test results, and how to quit Freefall (menu-bar icon > Quit) and how to uninstall (drag Freefall.app to Trash; remove its Privacy & Security entries). Remind him: Drive mode only when he says so, and Freefall sees the whole screen while running.

## Trial context (for your report, not action)

Chris is comparing Freefall against Skydive over about a week on real desk work. Note anything that would matter for that comparison: speed, accuracy of clicks, times it needed rescuing, privacy differences. Do not uninstall Skydive/ChatGPT — both stay installed during the trial.
