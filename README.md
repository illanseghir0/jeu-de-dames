# Dam'eirb: international draughts (10×10) on the web, with a Gemini AI

**[▶ Live demo: 2-player mode](https://illanseghir0.github.io/jeu-de-dames/jeu-offline/)**: two players on the same screen, desktop only.

Web app for international draughts: play a friend on the same screen, play online, or play an AI driven by Google Gemini with a minimax fallback.
Team project, 6 students, ENSEIRB-MATMECA / Bordeaux INP, 2nd year (spring 2026).

![Game board](screenshots/board.png)

## Features

- **Rules engine**: 10×10 board, forced captures, multi-capture sequences, flying kings (`prototype-front/app/engine/`).
- **3 game modes**:
  - 2 players on the same screen, with optional clocks;
  - online play in real time over WebSockets;
  - player vs AI, with 4 difficulty levels.
- **AI** (`nuxt_IA/`): Gemini 2.5 Flash with level-specific prompts. An alpha-beta minimax (depth ≤ 3) takes over when Gemini's move is rejected by the engine.
- **Gemini coach**: comments on the player's moves during the game and gives a debrief at the end.
- **Accounts**: email/password or Google sign-in, saved games, statistics, admin page.

## Stack

Nuxt 4 · Vue 3 · Nitro (API + WebSockets) · MongoDB / Mongoose · nuxt-auth-utils · Google Gemini API · deployed on Railway (Docker/Nixpacks).

| Folder | Content |
|---|---|
| `prototype-front/` | Main app: Vue pages, game engine, API (auth, games, stats, WebSockets) |
| `nuxt_IA/` | AI service: Gemini prompts per level, minimax fallback |
| `ai-benchmark/` | Gemini benchmark, see below |

## My part: integrating Gemini as a game AI

With Gabriel Meleiro, I worked on the AI integration. First, an Express proxy that keeps the API key server-side and validates each move returned by Gemini (`ai-benchmark/server/`). Then a **benchmark of 15 configurations × 10 runs** to decide how to query the model (`ai-benchmark/test_ia_gemini.py`). Each answer is checked automatically: valid JSON, a single move, the right piece, diagonal move, right direction, forced capture.

![Request flow: game → AI server → Gemini → move played](ai-benchmark/architecture.png)

| Configuration (Gemini 2.5 Flash, mid-game position) | Diagonal move | Mean latency |
|---|---:|---:|
| Baseline: minimal prompt, returns the full board, T=1.0 | 60% | 6.1 s |
| **Returns only `{from, to}`** | **100%** | **4.9 s** |
| Full game rules in the prompt | 90% | 21.2 s |
| "Expert" prompt | 60% | 18.5 s |
| Temperature 0.0 | 30% | 5.8 s |
| **Temperature 0.3** | **100%** | 7.5 s |
| Temperature 0.7 | 40% | 7.3 s |

What we learned:
- **Ask for less.** Returning two coordinates instead of the whole 10×10 board is 20% faster, and every move becomes diagonal.
- **Explaining the rules backfires.** It makes answers 3.5× slower and less reliable; the model already knows the game.
- **Temperature 0 is not the safest setting.** The model gets stuck on a stereotyped answer (30% diagonal moves), while T=0.3 gives 100% valid moves.
- Gemini 1.5 Flash and 2.0 Flash no longer answered at test time: only 2.5 Flash was usable.
- **Latency (~5 s per move) remains the main limit.** That is why the final version falls back to a local minimax.

Raw results: [`ai-benchmark/results_raw.csv`](ai-benchmark/results_raw.csv). Full report, in French: [`ai-benchmark/report_gemini_benchmark_fr.pdf`](ai-benchmark/report_gemini_benchmark_fr.pdf).

## Run it locally

```sh
cd prototype-front
npm install
npx nuxt dev   # http://localhost:3000
```

The 2-player mode works as is. Accounts, online play and the AI need environment variables:
- `MONGODB_URI` for a MongoDB database;
- `NUXT_SESSION_PASSWORD` for sessions (32+ characters);
- `GEMINI_API_KEY` and `NUXT_IA_URL` for the AI service in `nuxt_IA/`.

The online demo above is a static build (`.github/workflows/pages.yml`). Without a backend, only the 2-player mode works.

To rerun the benchmark: `cd ai-benchmark/server && npm install`, put your key in a `.env` file (see `.env.example`), run `node index.js`, then `python3 ../test_ia_gemini.py`.

## Team

Adrien de Chivré, Mattis Ghezal, Matthieu Kollen, Gabriel Meleiro, Mohamed Yassine Ait M'hand, Illan Seghir.
