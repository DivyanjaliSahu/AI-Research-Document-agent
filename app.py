from datetime import datetime
import hashlib
import streamlit as st

from pdf_assistant import run_research_agent


# Configuration constants
MAX_TOTAL_SIZE_MB = 20
ANSWER_MODES = [
    "Detailed Explanation",
    "Concise",
    "Exam / Flashcard Mode",
]
STARTER_QUESTIONS = [
    "Summarize the key concepts and save a study note.",
    "Explain any important diagrams, charts, or tables found in the document(s).",
    "What files are currently uploaded and what are their main definitions?",
]


def format_chat_as_markdown(messages, pdf_files):
    doc_names = ", ".join(pdf["name"] for pdf in pdf_files) or "None"
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")

    lines = [
        "# AI Research & Document Agent — Chat Notes",
        f"- **Documents:** {doc_names}",
        f"- **Exported:** {timestamp}",
        "",
        "---",
        "",
    ]

    for msg in messages:
        role_label = "You" if msg["role"] == "user" else "Agent"
        lines.append(f"### {role_label}")
        lines.append(msg["content"])
        if msg.get("tools_used"):
            lines.append(f"\n*Tools used: {', '.join(msg['tools_used'])}*")
        lines.append("")

    return "\n".join(lines)


def format_notes_as_markdown(notes):
    lines = ["# Saved Study Notes", ""]
    for i, note in enumerate(notes, start=1):
        lines.append(f"## {i}. {note['title']}")
        lines.append(note["content"])
        lines.append("")
    return "\n".join(lines)


def run_assistant_turn(question, answer_mode):
    st.session_state.messages.append({"role": "user", "content": question})

    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        with st.spinner(f"Agent is thinking in {answer_mode} mode..."):
            try:
                answer, tools_used = run_research_agent(
                    question,
                    st.session_state.pdf_files,
                    st.session_state.messages[:-1],
                    answer_mode=answer_mode,
                    saved_notes=st.session_state.saved_notes,
                )

                if not answer:
                    st.warning("No answer was returned. Please try again.")
                else:
                    st.markdown(answer)
                    if tools_used:
                        st.caption(f"🛠️ Tools used: {', '.join(tools_used)}")

            except Exception as error:
                st.error(f"Error while running agent: {error}")
                answer, tools_used = None, []

    if answer:
        st.session_state.messages.append(
            {
                "role": "assistant",
                "content": answer,
                "tools_used": tools_used,
            }
        )


# 1. Page configuration
st.set_page_config(
    page_title="AI Research Agent",
    page_icon="🤖",
    layout="wide",
)


# 2. Initialize session state
if "messages" not in st.session_state:
    st.session_state.messages = []

if "pdf_files" not in st.session_state:
    st.session_state.pdf_files = []

if "files_id" not in st.session_state:
    st.session_state.files_id = None

if "pending_question" not in st.session_state:
    st.session_state.pending_question = None

if "saved_notes" not in st.session_state:
    st.session_state.saved_notes = []


# 3. Sidebar
with st.sidebar:
    st.title("🤖 Research Agent")
    st.write("Upload one or more PDFs (text, slides, or diagrams) to get started.")

    uploaded_files = st.file_uploader(
        f"Choose PDF(s) (max {MAX_TOTAL_SIZE_MB} MB total)",
        type=["pdf"],
        accept_multiple_files=True,
    )

    if uploaded_files:
        new_files = []
        hash_parts = []

        for file in uploaded_files:
            file_bytes = file.getvalue()
            size_mb = len(file_bytes) / (1024 * 1024)
            new_files.append(
                {"name": file.name, "bytes": file_bytes, "size_mb": size_mb}
            )
            hash_parts.append(
                f"{file.name}:{hashlib.sha256(file_bytes).hexdigest()}"
            )

        current_files_id = hashlib.sha256(
            "|".join(sorted(hash_parts)).encode()
        ).hexdigest()

        if st.session_state.files_id != current_files_id:
            st.session_state.pdf_files = new_files
            st.session_state.files_id = current_files_id
            st.session_state.messages = []
            st.session_state.pending_question = None
    else:
        if st.session_state.files_id is not None:
            st.session_state.pdf_files = []
            st.session_state.files_id = None
            st.session_state.messages = []
            st.session_state.pending_question = None

    total_size_mb = sum(pdf["size_mb"] for pdf in st.session_state.pdf_files)
    is_oversized = total_size_mb > MAX_TOTAL_SIZE_MB

    st.divider()

    st.subheader("Answer style")
    answer_mode = st.radio(
        "Choose how responses are formatted:",
        options=ANSWER_MODES,
        index=0,
    )

    st.divider()

    st.subheader("Current documents")
    if st.session_state.pdf_files:
        for pdf in st.session_state.pdf_files:
            st.write(f"📄 **{pdf['name']}** ({pdf['size_mb']:.2f} MB)")

        st.caption(f"Total size: {total_size_mb:.2f} MB / {MAX_TOTAL_SIZE_MB} MB")

        if is_oversized:
            st.error(
                f"Total file size exceeds {MAX_TOTAL_SIZE_MB} MB. "
                "Please remove a file or upload smaller PDFs."
            )
    else:
        st.write("No documents uploaded yet.")

    st.divider()

    # Agent-saved study notes panel
    st.subheader(f"Saved Study Notes ({len(st.session_state.saved_notes)})")
    if st.session_state.saved_notes:
        for note in st.session_state.saved_notes:
            with st.expander(note["title"]):
                st.markdown(note["content"])

        st.download_button(
            label="📝 Download notes (.md)",
            data=format_notes_as_markdown(st.session_state.saved_notes),
            file_name="saved_study_notes.md",
            mime="text/markdown",
            use_container_width=True,
        )
        if st.button("Clear notes", use_container_width=True):
            st.session_state.saved_notes = []
            st.rerun()
    else:
        st.caption("Ask the agent to 'save a note' or click 'Save to Notes' below any reply.")

    st.divider()

    if st.session_state.messages:
        export_md = format_chat_as_markdown(
            st.session_state.messages,
            st.session_state.pdf_files,
        )
        st.download_button(
            label="📥 Download chat (.md)",
            data=export_md,
            file_name="research_agent_chat.md",
            mime="text/markdown",
            use_container_width=True,
        )

    if st.button(
        "Clear chat",
        disabled=not st.session_state.messages,
        use_container_width=True,
    ):
        st.session_state.messages = []
        st.session_state.pending_question = None
        st.rerun()


# 4. Main heading
st.title("AI Research & Document Agent")
st.write(
    "Upload one or more PDFs—including lecture slides, charts, and diagrams. "
    "This multimodal agent can read text and visuals, run calculations, "
    "inspect uploaded files, search the web, and save study notes automatically."
)


# 5. Chat interface
if st.session_state.pdf_files:
    st.divider()

    if is_oversized:
        st.warning(
            f"Your uploaded PDFs total **{total_size_mb:.2f} MB**, which is over the "
            f"**{MAX_TOTAL_SIZE_MB} MB** limit. Remove a file in the sidebar to start chatting."
        )
    else:
        st.subheader("💬 Ask the agent about your documents")

        # Starter question buttons (shown only before the first message)
        if not st.session_state.messages:
            st.caption("Try a starter prompt:")
            cols = st.columns(len(STARTER_QUESTIONS))
            for col, starter in zip(cols, STARTER_QUESTIONS):
                with col:
                    if st.button(starter, use_container_width=True):
                        st.session_state.pending_question = starter
                        st.rerun()

        # Display chat history with one-click Save to Notes button
        for i, message in enumerate(st.session_state.messages):
            with st.chat_message(message["role"]):
                st.markdown(message["content"])
                if message.get("tools_used"):
                    st.caption(f"🛠️ Tools used: {', '.join(message['tools_used'])}")

                if message["role"] == "assistant":
                    prev_question = (
                        st.session_state.messages[i - 1]["content"]
                        if i > 0 and st.session_state.messages[i - 1]["role"] == "user"
                        else f"Note {i}"
                    )
                    note_title = (
                        prev_question[:60] + "..."
                        if len(prev_question) > 60
                        else prev_question
                    )

                    already_saved = any(
                        n["content"] == message["content"]
                        for n in st.session_state.saved_notes
                    )

                    if already_saved:
                        st.caption("✅ Saved to Study Notes")
                    elif st.button("📌 Save to Notes", key=f"save_note_{i}"):
                        st.session_state.saved_notes.append(
                            {
                                "title": note_title,
                                "content": message["content"],
                            }
                        )
                        st.rerun()

        # Chat input box (ALWAYS visible at the bottom)
        typed_question = st.chat_input(
            "Ask a question, request a calculation, or say 'save a note about...'!"
        )
        question = st.session_state.pending_question or typed_question
        st.session_state.pending_question = None

        if question:
            run_assistant_turn(question, answer_mode)
            st.rerun()
else:
    st.info("Upload one or more PDFs using the sidebar to start chatting.")