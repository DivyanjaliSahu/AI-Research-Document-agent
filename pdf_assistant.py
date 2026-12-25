import ast
import operator
import os
import time

from ddgs import DDGS
from dotenv import load_dotenv
from google import genai
from google.genai import errors, types


# 1. Load API key
load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    raise ValueError(
        "Gemini API key not found. Check your .env file."
    )

client = genai.Client(api_key=api_key)

# Answer style instructions
ANSWER_MODE_INSTRUCTIONS = {
    "Concise": (
        "Keep the answer short and scannable using concise bullet points "
        "for quick revision. Avoid unnecessary filler."
    ),
    "Detailed Explanation": (
        "Give a thorough, step-by-step explanation as if teaching a student. "
        "Break down complex terms, equations, and diagram components clearly."
    ),
    "Exam / Flashcard Mode": (
        "Format the answer for exam prep: start with a 1-2 line direct definition, "
        "followed by short Q&A flashcard pairs and key points to memorize."
    ),
}

# Safe math operators for the calculator tool
_SAFE_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
}


def _safe_eval(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _SAFE_OPS:
        return _SAFE_OPS[type(node.op)](
            _safe_eval(node.left), _safe_eval(node.right)
        )
    if isinstance(node, ast.UnaryOp) and type(node.op) in _SAFE_OPS:
        return _SAFE_OPS[type(node.op)](_safe_eval(node.operand))
    raise ValueError("Unsupported math expression.")


# 2. Run the AI Agent with tool calling
def run_research_agent(
    question,
    pdf_files,
    chat_history=None,
    answer_mode="Detailed Explanation",
    saved_notes=None,
):
    """
    Runs a multimodal Gemini AI Agent that can read uploaded PDFs AND
    autonomously call Python tools (document metadata, calculator, note saver, web search).
    Returns: (answer_text, tools_used_list)
    """
    if not pdf_files:
        return "Please upload at least one PDF first.", []

    if saved_notes is None:
        saved_notes = []

    tools_used = []

    # --- Define tools the agent can decide to call ---
    def get_document_info() -> str:
        """Returns the list of currently uploaded PDF filenames and their sizes in MB."""
        tools_used.append("get_document_info")
        if not pdf_files:
            return "No PDFs are currently uploaded."
        lines = [
            f"- {pdf['name']} ({pdf['size_mb']:.2f} MB)"
            for pdf in pdf_files
        ]
        return f"Uploaded documents ({len(pdf_files)}):\n" + "\n".join(lines)

    def calculate_math(expression: str) -> str:
        """Safely evaluates a basic arithmetic expression (e.g., '0.059 / 2 * 3'). Use this for any numerical calculation."""
        tools_used.append(f"calculate_math(`{expression}`)")
        try:
            tree = ast.parse(expression, mode="eval").body
            result = _safe_eval(tree)
            return f"Result: {result}"
        except Exception as e:
            return f"Calculation error: {e}"

    def save_study_note(title: str, content: str) -> str:
        """Saves an important summary, definition, or flashcard into the user's Study Notes panel."""
        tools_used.append(f"save_study_note(`{title}`)")
        saved_notes.append({"title": title, "content": content})
        return f"Saved note titled '{title}' to Study Notes."

    def search_web(query: str) -> str:
        """Searches the web using DuckDuckGo. Call this ONLY when the answer is NOT in the uploaded PDFs or the user asks for web/latest info."""
        tools_used.append(f"search_web(`{query}`)")
        try:
            with DDGS() as ddgs:
                results = list(ddgs.text(query, max_results=3))
            if not results:
                return "No web results found."
            formatted = []
            for r in results:
                title = r.get("title", "Untitled")
                href = r.get("href", "")
                body = r.get("body", "")
                formatted.append(f"- **{title}** ({href})\n  {body}")
            return "\n".join(formatted)
        except Exception as e:
            return f"Web search error: {e}"

    mode_instruction = ANSWER_MODE_INSTRUCTIONS.get(
        answer_mode,
        ANSWER_MODE_INSTRUCTIONS["Detailed Explanation"],
    )

    system_instruction = f"""
You are an autonomous AI Research & Document Assistant Agent.

First, check the attached PDF document(s) (typed text, embedded slide images,
diagrams, charts, graphs, axes, labels, arrows, tables, and equations).

You have access to tools:
- `get_document_info`: call this if the user asks which files are uploaded, how many, or their sizes.
- `calculate_math`: call this whenever you need to compute a numerical value from a formula or equation.
- `save_study_note`: call this whenever the user asks you to save, bookmark, or record a note/flashcard/summary.
- `search_web`: call this ONLY if the requested information is NOT in the uploaded PDF(s), or if the user explicitly asks to search the web or get recent information.

Citation Rules (VERY IMPORTANT):
1. For information from the uploaded PDF(s), ALWAYS cite: ``
2. For information from `search_web`, ALWAYS clearly label it with `` and include the source title and clickable link from the tool output.
3. Never mix up PDF sources and Web Search sources. If neither has the answer, say so clearly.

Style instruction ({answer_mode}):
{mode_instruction}
"""

    contents = []

    for pdf in pdf_files:
        contents.append(f"DOCUMENT: {pdf['name']}")
        contents.append(
            types.Part.from_bytes(
                data=pdf["bytes"],
                mime_type="application/pdf",
            )
        )

    if chat_history:
        recent_context = "\n".join(
            f"{msg['role'].capitalize()}: {msg['content']}"
            for msg in chat_history[-6:]
        )
        contents.append(f"RECENT CONVERSATION:\n{recent_context}\n")

    contents.append(f"USER REQUEST:\n{question}")

    config = types.GenerateContentConfig(
        system_instruction=system_instruction,
        tools=[
            get_document_info,
            calculate_math,
            save_study_note,
            search_web,
        ],
    )

    for attempt in range(3):
        try:
            response = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=contents,
                config=config,
            )

            if response.text and response.text.strip():
                return response.text.strip(), tools_used

            return (
                "Gemini returned an empty response. Please try rephrasing your question.",
                tools_used,
            )

        except errors.APIError as error:
            if error.code == 503 and attempt < 2:
                time.sleep(4)
            else:
                return f"Gemini API error: {error}", tools_used

        except Exception as error:
            return f"Something went wrong: {error}", tools_used

    return "Gemini is currently unavailable. Please try again.", tools_used