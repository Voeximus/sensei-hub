# SENSEI

**A personalized AI-powered learning system.** Learn any topic through dynamically generated lessons, Socratic tutoring, and precision measurement of your understanding.

SENSEI creates interactive browser-based lessons with checkpoint gates, scores your reasoning across 5 dimensions, detects gaps in understanding, and adapts to how you think.

## What You Need

- **Python 3.10+** — [python.org/downloads](https://www.python.org/downloads/)
- **A web browser** — Chrome, Firefox, Edge, etc.
- **An AI assistant that can read files and run commands** — Claude Code, Cursor, etc.

No other dependencies. SENSEI is self-contained.

## Quick Start

### 1. Clone and open

```bash
git clone https://github.com/Voeximus/sensei-hub.git
cd sensei-hub
```

### 2. Verify it works

```bash
python -m librarian --help
python -m librarian status
```

You should see the help menu and an empty student status.

### 3. Start the Hub

```bash
python save_server.py
```

Open **http://localhost:8080** in your browser. You'll see the Courtyard with three doors: Journey, Library, and Chronicle.

### 4. Start an AI session

Open your AI assistant (Claude Code, etc.) in the `sensei-hub` folder. The AI will read `CLAUDE.md` and know how to run the entire system.

Tell the AI:
> "I want to learn [your topic]. Here are my source materials."

The AI will walk you through:
1. Building your knowledge graph (what concepts, in what order)
2. Processing your source material (textbooks, PDFs, articles)
3. Creating your first lesson
4. Scoring your understanding and adapting

### 5. Learn

Lessons open in your browser. You read, think, and respond to gates (checkpoints that test your reasoning). Your responses are saved automatically. The AI scores them and decides what to teach next.

## How It Works

SENSEI has five roles that the AI switches between:

| Role | What It Does |
|------|-------------|
| **Sculptor** | Creates interactive HTML lessons with gates |
| **Scientist** | Scores your reasoning, detects gaps |
| **Sensei** | Tutors you through Socratic dialogue when you're stuck |
| **Quartermaster** | Answers research questions with facts, not answers |
| **Librarian** | Manages all data — the engine underneath |

Your knowledge is tracked as a graph of concepts. Each concept moves through states:

```
LOCKED → AVAILABLE → LEARNING → TESTING → OPERATIONAL
```

A concept becomes OPERATIONAL when you pass its Mastery Exam (scoring >= 95% on all reasoning dimensions). This unlocks dependent concepts.

## Providing Source Material

SENSEI learns what to teach from YOUR sources. Provide:
- Textbook chapters (PDF, markdown, or text)
- Research papers
- Lecture notes
- Online course material

The AI processes these through the Quarry pipeline: register → extract → validate → admit into the knowledge library.

## Project Structure

```
sensei-hub/
├── CLAUDE.md              ← AI reads this to understand the system
├── PROGRESS.md            ← Session journal (updated by AI)
├── save_server.py         ← Hub server (run this first)
├── start.bat              ← Quick-start for Windows
├── librarian/             ← Core engine (CLI, data, config)
├── tools/                 ← Sculptor, Scientist, Inspector, Quarry
├── lessons/               ← Generated lessons (scripts, styles, HTML)
├── hub/                   ← Browser interface
├── sources/               ← Your source material and extractions
├── PROTOCOL.md            ← System rules
├── SCULPTOR.md            ← Lesson creation spec
├── COMMISSION.md          ← Lesson constraints
├── SCIENTIST.md           ← Scoring spec
├── SENSEI.md              ← Tutoring method
└── QUARTERMASTER.md       ← Research role spec
```

## License

See `LICENSE` file.
