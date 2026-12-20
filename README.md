# Mathie.AI

Mathie.AI is a Class 10 Maharashtra State Board Algebra practice app. Choose a chapter and exercise to review its concepts or generate additional practice questions with worked solutions.

## Live on : [Mathie.AI](https://mathie-ai-app.onrender.com/)


https://github.com/user-attachments/assets/206de3f8-9d30-4ccf-a8a9-fa39ef2963fa



## Features

- Chapter and exercise selection across six math chapters.
- Exercise-scoped textbook retrieval for question generation.
- AI-generated questions with solutions and explanations, checked by verification layers.
- A verified fallback question when the AI provider is unavailable.
- FastAPI backend and React/Vite frontend.

## Tech stack

- **Frontend:** React, TypeScript, Vite
- **Backend:** Python 3.12+, FastAPI, Pydantic
- **Local services:** Docker Compose and PostgreSQL

## Requirements

- Python 3.12 or newer
- Node.js 20 or newer
- An authorized copy of the textbook PDF for backend question generation
- An AI  API key for AI-generated questions

## Run locally

### 1. Provide the textbook PDF

The textbook PDF is intentionally excluded from Git. Place your authorized copy at:

```text
data/source/Maths_Textbook.pdf
