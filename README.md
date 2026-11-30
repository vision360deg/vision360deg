<!-- The cards in assets/ are drawn by scripts/build_assets.py; .github/workflows/cards.yml redraws them monthly. -->

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/hero-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="assets/hero-light.svg">
  <img alt="Terminal window. whoami prints Fred Pal, I build stuff. cat motto.txt prints: Seeing the problem is already half the solution. Then you can code the other half out. Beside it, a radar sweeps over rag, agents, devops, ios, vision, legal-ai and automation." src="assets/hero-dark.svg" width="100%">
</picture>

<p align="center">
  <img alt="Profile views" src="https://komarev.com/ghpvc/?username=vision360deg&label=profile%20views&color=26a641&style=flat-square">
</p>

## ~/about

- 🔭 Right now I'm building a legal-research RAG platform with a small team.
- 🐳 On the side: coding agents in Docker workspaces, and a macOS menu bar I keep tweaking.
- 📱 I come from iOS, Objective-C first and then Swift.
- 🎓 My earliest project was in computer vision: I trained a Haar-cascade classifier for an Objective-C app.
- ⚡ The repetitive stuff runs on n8n.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/neofetch-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="assets/neofetch-light.svg">
  <img alt="neofetch-style card with my time on GitHub, repositories, organizations, commits, contributions and language mix, private repositories included" src="assets/neofetch-dark.svg" width="100%">
</picture>

## ~/projects

<table>
<tr>
<td width="50%" valign="top">

**⚖️ Legal-research RAG platform** 🔒

My main project, built with a small team. Lawyers ask questions and get answers that cite their sources, drawn from their own documents and a case-law corpus. Identity, chat, retrieval and ingestion run as separate services, deployed with Docker Compose behind Caddy.

Around it: an append-only, versioned mirror of a public case-law archive (millions of records), a Safari Web Extension that connects an external legal database, and the marketing site.

`Python` `FastAPI` `Streamlit` `Qdrant` `LangChain` `OpenAI` `Docker` `Caddy`

</td>
<td width="50%" valign="top">

**🐳 [Pi-Agent-Containers](https://github.com/vision360deg/Pi-Agent-Containers) · [Claude-Code-Containers](https://github.com/vision360deg/Claude-Code-Containers)**

Run the [Pi](https://pi.dev/) and [Claude Code](https://code.claude.com/) coding agents in Docker while the terminal stays on the host. Each workspace gets its own container, network and persistent agent state, so several sessions run side by side. Chromium and agent-browser are preinstalled, with optional CDP access to a browser you already have open.

`Bash` `Docker Compose` `Node.js` `Chromium`

</td>
</tr>
<tr>
<td width="50%" valign="top">

**🧭 [Sketchybar-pP](https://github.com/vision360deg/Sketchybar-pP)**

My macOS menu bar. SketchyBar is configured in Lua, native C helpers feed it system events, and a Swift/AppKit overlay renders the spaces row with trackpad momentum scrolling. It runs alongside yabai.

`Lua` `C` `Swift` `AppKit` `yabai`

</td>
<td width="50%" valign="top">

**⚡ [AutoZones](https://github.com/vision360deg/AutoZones)**

Versioned backups of the n8n workflows on my local n8n container: AI Instagram auto-posters, a Telegram + Notion productivity assistant, a Notion knowledge-base agent, a founder-onboarding orchestrator with five sub-workflows, and the workflow that backs all of them up to GitHub.

`n8n` `OpenAI` `LangChain` `Notion` `Telegram`

</td>
</tr>
<tr>
<td width="50%" valign="top">

**🔎 [qdrant_search_cli](https://github.com/vision360deg/qdrant_search_cli)**

A menu-driven CLI for testing retrieval on Qdrant. It chunks PDFs with Unstructured, upserts them, then searches by keyword with BM25 sparse vectors or by page and chunk metadata.

`Python` `Qdrant` `LangChain` `FastEmbed` `OpenAI`

</td>
<td width="50%" valign="top">

**🗣️ [MiaLingua](https://github.com/vision360deg/MiaLingua-pub)**

A language tutor in Flutter. GPT-4 plans lessons and exercises around your level and goals, Whisper transcribes what you say, OpenAI TTS talks back, and Supabase keeps accounts and progress.

`Flutter` `Dart` `Supabase` `OpenAI`

</td>
</tr>
<tr>
<td width="50%" valign="top">

**📱 iOS and Swift**

[Imagine](https://github.com/vision360deg/Imagine) downloads, caches and displays images, alone or inside UIKit table and collection views. [SimpleNetwork](https://github.com/vision360deg/SimpleNetwork) is a small networking layer for REST APIs. In private repos: DullDailyDeets, a SwiftUI journaling app, and BitlyClicksParser, a Swift command-line tool for macOS.

`Swift` `SwiftUI` `UIKit` `Objective-C` `CocoaPods`

</td>
<td width="50%" valign="top">

**👁️ [Bonsai Due](https://github.com/vision360deg/Thesis-Project---Bonsai-Due)**, my thesis

A home-made classifier cascade on Haar-like features, trained up to stage 11 and embedded in an Objective-C app. The thesis and the slides are in the repo, in Italian.

`C++` `Objective-C++` `Computer vision`

</td>
</tr>
</table>

<sub>Also: an entry for the <a href="https://github.com/vision360deg/SkyItalia-Customer-Support">Yellotech × ElevenLabs hackathon</a> (Milan, March 2026) · an LLM-powered web scraper (OpenAI, Gemini, Groq, Selenium) · a customer-service prototype · a brand site in React and Framer Motion · <a href="https://github.com/vision360deg/digimarketball">digimarketball</a>, a site for digital-marketing agencies · <a href="https://github.com/vision360deg/YouTube-Downloader">YouTube-Downloader</a>, a playlist downloader.</sub>

## ~/journey

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/journey-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="assets/journey-light.svg">
  <img alt="git log style timeline of my contributions per year since 2015, from Objective-C and Swift to AI and RAG" src="assets/journey-dark.svg" width="100%">
</picture>

## ~/stack

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/stack-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="assets/stack-light.svg">
  <img alt="Tech stack. AI: OpenAI, Claude, LangChain, LangGraph, Qdrant, Hugging Face, Streamlit, n8n, ElevenLabs. Languages: Python, Swift, TypeScript, JavaScript, Dart, Lua, C++, C, Objective-C, Bash. Mobile: iOS, Xcode, Flutter, Firebase, Realm, CocoaPods, fastlane. Backend: FastAPI, Node.js, Express, PostgreSQL, SQLite, MongoDB, MySQL, Supabase, pandas, Hive. Web: React, Angular, Vite, Tailwind CSS, HTML5, CSS, Sass, Netlify. Infra: Docker, GitHub Actions, Caddy, NGINX, Git, AWS, Azure, Linux, Homebrew. ML and QA: OpenCV, PyTorch, TensorFlow, pytest, Playwright, Selenium, Jasmine, Karma." src="assets/stack-dark.svg" width="100%">
</picture>

## ~/contributions

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/vision360deg/vision360deg/output/github-snake-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/vision360deg/vision360deg/output/github-snake.svg">
  <img alt="A snake eating my contribution graph" src="https://raw.githubusercontent.com/vision360deg/vision360deg/output/github-snake-dark.svg" width="100%">
</picture>

<p align="center"><sub>Cards redrawn monthly from the GitHub API by <a href="scripts/build_assets.py">scripts/build_assets.py</a>. Totals include private and organization repositories.</sub></p>
