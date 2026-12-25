# AI Research & Document Agent
An autonomous, multimodal **AI Research & Document Agent** built with Python, Streamlit, and the Google Gemini API (`google-genai`). Unlike traditional text-only PDF chatbots that fail on lecture slides and diagrams, this agent processes **typed text, embedded slide images, tables, equations, and technical diagrams** across multiple PDFs simultaneously—and autonomously uses Python tools to calculate values, search the web, inspect document metadata, and save study notes.

## Key Features
- Multimodal Multi-PDF Analysis: Reads typed text, embedded slide images, charts, axes, labels, chemical reactions, and mathematical equations across multiple uploaded PDFs using Gemini's native PDF vision (`types.Part.from_bytes`).
- Autonomous Agent Tool-Calling: Powered by `google-genai` automatic function calling, the agent decides when to invoke:
  - `get_document_info` — Inspects uploaded filenames and file sizes.
  - `calculate_math` — Safely evaluates arithmetic expressions from formulas/equations.
  - `search_web` — Searches the web via DuckDuckGo (`ddgs`) when information isn't present in the uploaded PDFs, citing web sources clearly.
  - `save_study_note` — Automatically saves summaries, definitions, or flashcards into the sidebar study notes panel.
- Clear Source Attribution: Distinguishes between document-grounded answers (with filename and page citations) and external web search results (with clickable links).
- Answer Mode Selector: Switch between Detailed Explanation, Concise, and Exam / Flashcard Mode depending on how you want to study.
- Study Notes & Export: Save any reply with one click (Save to Notes), ask the agent to save notes for you, and export either your full chat or collected study notes as clean `.md` files.
- Production Guardrails: Includes file-size validation (20 MB combined inline limit), instant state cleanup when files are removed, retry handling for transient API errors, and clickable starter prompts.

## Why Multimodal Instead of Basic Text-Only RAG?
Many standard "Chat with PDF" projects rely solely on `pypdf` text extraction and vector embeddings. While that works for plain-text documents, it breaks down on real-world **academic slide decks and engineering PDFs**, where crucial definitions, reactions, and diagrams are embedded as images rather than selectable text.
This project evolved from a basic `pypdf` + embedding pipeline into a vision-first multimodal agent architecture—eliminating OCR failures, reducing unnecessary dependencies, and delivering accurate comprehension of both text and visual diagrams.


## Tech Stack
- Language: Python
- Frontend/UI: Streamlit
- LLM & Agent Framework: Google Gemini API (`google-genai` SDK, `gemini-3.5-flash-lite`)
- Web Search Tool: DuckDuckGo Search (`ddgs`)
- Environment Management:`python-dotenv`

## Project Structure
```text
├── app.py              # Streamlit UI, file management, chat loop, and note exports
├── pdf_assistant.py    # Multimodal Gemini agent and autonomous tool definitions
├── requirements.txt    # Python dependencies
├── .gitignore          # Excludes .env, cache files, and local editor settings
└── README.md           # Project documentation
