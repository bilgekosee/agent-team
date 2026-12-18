# agent-team

A small multi-agent system built step by step, with most of the effort going into the parts around the agents: identity, permissions, logging and limits.

Built with Python, FastAPI, Agno and Gemini, with PostgreSQL for storage.

## What it does so far

- `POST /register` and `POST /login` with bcrypt password hashes and short-lived JWTs
- Two agents, `researcher` and `writer`, each with its own list of allowed tools
- Users have a role, and some agents are only open to admins (`403` otherwise)
- Every tool call goes through a guard that blocks anything not on the agent's list
- Every attempt, allowed or blocked, is written to an audit table with a summary of its arguments instead of the raw text
- Model calls have a timeout, and a failed run returns `503` instead of being saved as an answer

## Running it

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then fill in the values
uvicorn main:app --reload
```

Open `http://127.0.0.1:8000/docs` to try the endpoints. To make a user an admin:

```bash
python make_admin.py <username>
```

Permission rules can be tested without calling the model:

```bash
python test_permissions.py
```

## The series

1. [Connecting an AI Agent Took Me Ten Lines. That Is the Problem.](https://medium.com/@bilge.koosee/connecting-an-ai-agent-took-me-ten-lines-that-is-the-problem-df299997b884)
2. [You Can't Watch What You Don't Write Down](https://medium.com/@bilge.koosee/you-cant-watch-what-you-don-t-write-down-2ff589170152)
3. [My AI Agent Now Asks for ID at the Door](https://medium.com/@bilge.koosee/my-ai-agent-now-asks-for-id-at-the-door-15071bfcb5e7)
4. [My AI Agents Now Carry Only the Keys They Need](https://medium.com/@bilge.koosee/my-ai-agents-now-carry-only-the-keys-they-need-1ab415c0547d)

This is a learning project, not production code.
