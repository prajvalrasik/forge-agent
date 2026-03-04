# Setup Guide

## Requirements

- Python 3.11+
- Anthropic API key
- Optional Docker runtime for Weaviate

## Base Installation

```bash
pip install -r requirements.txt
```

Create a `.env` file from `.env.example` and set:

```env
ANTHROPIC_API_KEY=your_key_here
ANTHROPIC_MODEL=claude-3-5-haiku-latest
```

Run the assistant:

```bash
python main.py
```

## Optional Retrieval Stack

Start the vector services:

```bash
docker-compose up -d
```

Index the docs:

```bash
python index_doc.py --clear
```

If the vector stack is unavailable, the agent still searches `docs/` using a local ranking fallback.
