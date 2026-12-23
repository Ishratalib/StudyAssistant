import os
import re
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

from agno.agent import Agent
from agno.db.postgres import PostgresDb
from agno.knowledge.chunking.recursive import RecursiveChunking
from agno.knowledge.embedder.ollama import OllamaEmbedder
from agno.knowledge.knowledge import Knowledge
from agno.models.groq import Groq
#from agno.vectordb.qdrant import Qdrant
from agno.vectordb.pgvector import PgVector
from agno.vectordb.search import SearchType
from agno.knowledge.reranker.cohere import CohereReranker
from retriever import create_retriever

load_dotenv()

# -----------------------------------------
# Configuration
# -----------------------------------------
#QDRANT_ROOT = "./qdrant_data"
#COLLECTION_NAME = "basic_rag"

DATABASE_URL = os.getenv("DATABASE_URL")
if DATABASE_URL and DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+psycopg://", 1)
TABLE_NAME = "study_notes"


EMBED_MODEL = "nomic-embed-text:latest"
EMBED_DIMENSIONS = 768

CHUNK_SIZE = 1000
CHUNK_OVERLAP = 100

LLM_ID = "openai/gpt-oss-20b"

SUPPORTED_FILES = {".pdf", ".docx"}


# -----------------------------------------
# Knowledge Base
# -----------------------------------------
# def build_knowledge(user_id: str) -> Knowledge:
#     """Create a separate Qdrant folder for every user."""
#     safe_user_id = re.sub(r"[^A-Za-z0-9_-]", "_", user_id).strip("_")

#     vector_db = Qdrant(
#         collection=COLLECTION_NAME,
#         path=f"{QDRANT_ROOT}/{safe_user_id}",
#         search_type=SearchType.vector,
#         embedder=OllamaEmbedder(
#             id=EMBED_MODEL,
#             dimensions=EMBED_DIMENSIONS,
#         ),
#     )

#     return Knowledge(vector_db=vector_db)

def build_knowledge(user_id: str) -> Knowledge:
    """Create an isolated PostgreSQL knowledge base for each user."""

    safe_user_id = re.sub(
        r"[^A-Za-z0-9_-]", "_", user_id
    ).strip("_")

    if not DATABASE_URL:
        raise ValueError("DATABASE_URL is missing from .env")

    vector_db = PgVector(
        table_name=TABLE_NAME,
        db_url=DATABASE_URL,
        search_type=SearchType.vector,
        embedder=OllamaEmbedder(
            id=EMBED_MODEL,
            dimensions=EMBED_DIMENSIONS,
        ),
    )

    return Knowledge(
    name=f"user_{safe_user_id}",
    vector_db=vector_db,
    isolate_vector_search=True,
    reranker=CohereReranker(
        model="rerank-multilingual-v3.0",
        candidate_multiplier=4,
        max_candidates=100,
    ),
    max_results=5,
)

def get_reader(extension: str):
    """Return the appropriate reader for PDF or DOCX."""
    chunking = RecursiveChunking(
        chunk_size=CHUNK_SIZE,
        overlap=CHUNK_OVERLAP,
    )

    try:
        if extension == ".pdf":
            from agno.knowledge.reader.pdf_reader import PDFReader

            return PDFReader(chunking_strategy=chunking)

        if extension == ".docx":
            from agno.knowledge.reader.docx_reader import DocxReader

            return DocxReader(chunking_strategy=chunking)

    except ImportError as error:
        print(f"[ERROR] Reader import error: {error}")

    return None


# -----------------------------------------
# File Upload
# -----------------------------------------
def ingest_file_for_user(
    knowledge: Knowledge,
    file_path: str,
    user_id: str,
    subject: str,
) -> tuple[bool, str]:
    """Insert one PDF or DOCX file into the user's knowledge base."""
    path = Path(file_path)

    if not path.exists():
        return False, f"File not found: {path.name}"

    if path.suffix.lower() not in SUPPORTED_FILES:
        return False, "Only PDF and DOCX files are supported."

    reader = get_reader(path.suffix.lower())

    if reader is None:
        return False, f"Reader unavailable for {path.suffix}"

    try:
        knowledge.insert(
    path=str(path),
    user_id=user_id,
    metadata={
        "subject": subject,
        "file": path.name,
        "document_type": "notes",
    },
    reader=reader,
    skip_if_exists=True,
)

    except Exception as error:
        return False, f"Could not ingest file: {error}"

    return True, f"Added {path.name}"


def get_subjects(knowledge: Knowledge) -> list[str]:
    """Get all unique subject names from uploaded files."""
    try:
        results = knowledge.search(query="notes", max_results=1000)
    except Exception:
        return []

    subjects = set()

    for document in results:
        meta_data = document.to_dict().get("meta_data") or {}
        subject = meta_data.get("subject")

        if subject:
            subjects.add(subject)

    return sorted(subjects)


def ask_subject(subjects: list[str]) -> str:
    """
    Ask the user for a subject.
    If the typed subject already exists, keep its original capitalization.
    """
    while True:
        subject = input("Type subject name: ").strip()

        if not subject:
            print("[ERROR] Subject name is required.")
            continue

        existing_subject = next(
            (
                saved_subject
                for saved_subject in subjects
                if saved_subject.lower() == subject.lower()
            ),
            None,
        )

        return existing_subject or subject


def is_upload(text: str) -> bool:
    """Allow both upload and /upload commands."""
    clean_text = text.strip().lower()

    return (
        clean_text == "upload"
        or clean_text == "/upload"
        or clean_text.startswith("upload ")
        or clean_text.startswith("/upload ")
    )


def get_upload_path_from_command(command: str) -> str:
    """Extract file path if user writes: upload C:/file.pdf"""
    command = command.strip()

    if command.lower().startswith("/upload"):
        return command[len("/upload"):].strip().strip('"').strip("'")

    if command.lower().startswith("upload"):
        return command[len("upload"):].strip().strip('"').strip("'")

    return ""


def handle_upload(
    knowledge: Knowledge,
    user_id: str,
    command: str,
) -> Optional[str]:
    """Upload a file and return its subject."""
    file_path = get_upload_path_from_command(command)

    if not file_path:
        file_path = input("Enter file path: ").strip().strip('"').strip("'")

    if not file_path:
        print("[ERROR] No file path given.")
        return None

    subjects = get_subjects(knowledge)
    subject = ask_subject(subjects)

    success, message = ingest_file_for_user(
        knowledge=knowledge,
        file_path=file_path,
        user_id=user_id,
        subject=subject,
    )

    if not success:
        print(f"[ERROR] {message}")
        return None

    print(f"\n[SUCCESS] {message}")
    print(f"Subject: {subject}")

    return subject


# -----------------------------------------
# Agent
# -----------------------------------------

def build_agent(
    knowledge: Knowledge,
    user_id: str,
    subject: Optional[str] = None,
) -> Agent:
    if not DATABASE_URL:
        raise ValueError("DATABASE_URL is missing from .env")

    # Stable session ID: same user + same subject = same saved chat history
    safe_user_id = re.sub(r"[^A-Za-z0-9_-]", "_", user_id).strip("_")
    safe_subject = re.sub(
        r"[^A-Za-z0-9_-]", "_",
        subject or "all_subjects",
    ).strip("_")

    db = PostgresDb(
        db_url=DATABASE_URL,
        session_table="agent_sessions",
    )

    return Agent(
    model=Groq(id=LLM_ID),
    knowledge=knowledge,
    knowledge_retriever=create_retriever(
        knowledge=knowledge,
        user_id=user_id,
        subject=subject,
    ),

    db=db,
    user_id=user_id,
    session_id=f"study_{safe_user_id}_{safe_subject}",
    add_history_to_context=True,
    num_history_runs=2,

    search_knowledge=True,
    add_knowledge_to_context=False,
        instructions=[
            "You are a notes-only assistant.",
            "Answer strictly and only from the uploaded notes.",
            "Do not use outside knowledge, web search, or assumptions.",
            "If the answer is not in the notes, respond exactly: "
            "'I could not find this answer in your uploaded notes.'",
            "Do not invent facts or explanations.",
            "Mention the source file name when available.",
        ],
        markdown=True,
        debug_mode=False,
    )

# -----------------------------------------
# UI Helpers
# -----------------------------------------
def print_box(lines: list[str]) -> None:
    """Print a simple terminal box."""
    width = max(len(line) for line in lines)

    print("┌" + "─" * (width + 2) + "┐")

    for line in lines:
        print("│ " + line.ljust(width) + " │")

    print("└" + "─" * (width + 2) + "┘")


def is_exit(text: str) -> bool:
    """Check exit commands."""
    return text.strip().lower() in {"exit", "/exit", "quit"}


def print_question_menu() -> None:
    """Show options after every answer."""
    print("\nWhat would you like to do?")
    print("To ask another question, type q")
    print("To upload another file, type upload")
    print("To exit, type exit")


# -----------------------------------------
# Main Application
# -----------------------------------------
def main() -> None:
    current_user_id = input("Enter your user ID: ").strip()

    if not current_user_id:
        print("[ERROR] User ID is required.")
        return

    knowledge = build_knowledge(current_user_id)
    selected_subject: Optional[str] = None

    # True means the user already chose q and should be asked for a question.
    ask_question_now = False

    # -----------------------------------------
    # Step 1: User selects what to do
    # -----------------------------------------
    while True:
        subjects = get_subjects(knowledge)

        # New user: no documents uploaded yet.
        if not subjects:
            print("\nYou have no notes yet.")
            print("To upload your first file, type upload")
            print("To exit, type exit")

            choice = input("\nYour choice: ").strip()

            if is_exit(choice):
                print("Application closed successfully.")
                return

            if is_upload(choice):
                handle_upload(
                    knowledge=knowledge,
                    user_id=current_user_id,
                    command=choice,
                )
                continue

            print("\n[ERROR] Please type upload or exit.")
            continue

        # Only one subject, for example CA.
        # Even if CA has many files, this screen remains the same.
        if len(subjects) == 1:
            only_subject = subjects[0]

            print(f"\nYour uploaded subject is: {only_subject}")
            print("\nWhat would you like to do?")
            print("To ask a question, type q")
            print("To upload another file, type upload")
            print("To exit, type exit")

            choice = input("\nYour choice: ").strip()

            if is_exit(choice):
                print("Application closed successfully.")
                return

            if is_upload(choice):
                handle_upload(
                    knowledge=knowledge,
                    user_id=current_user_id,
                    command=choice,
                )
                continue

            if choice.lower() == "q":
                selected_subject = only_subject
                ask_question_now = True
                break

            print("\n[ERROR] Please type q, upload, or exit.")
            continue

        # Multiple subjects, for example CA and DBMS.
        print(f"\nYour uploaded subjects are: {', '.join(subjects)}")
        print("\nType a subject name to ask questions from that subject.")
        print("Press Enter to ask questions from all subjects.")
        print("To upload another file, type upload")
        print("To exit, type exit")

        choice = input("\nYour choice: ").strip()

        if is_exit(choice):
            print("Application closed successfully.")
            return

        if is_upload(choice):
            handle_upload(
                knowledge=knowledge,
                user_id=current_user_id,
                command=choice,
            )
            continue

        # Empty input means search all uploaded notes.
        if not choice:
            selected_subject = None
            ask_question_now = True
            break

        matched_subject = next(
            (
                subject
                for subject in subjects
                if subject.lower() == choice.lower()
            ),
            None,
        )

        if matched_subject:
            selected_subject = matched_subject
            ask_question_now = True
            break

        print(f"\n[ERROR] No subject named '{choice}' exists.")

    # -----------------------------------------
    # Step 2: Question Mode
    # -----------------------------------------
    agent = build_agent(
    knowledge=knowledge,
    user_id=current_user_id,
    subject=selected_subject,
)

    print()

    print_box([
        f"Active subject: {selected_subject or 'All notes'}",
        "Ask questions only from uploaded notes.",
        "Type upload to add another file.",
        "Type exit to close the application.",
    ])

    while True:
        # User selected q from the menu.
        if ask_question_now:
            question = input("\nType your question: ").strip()
            ask_question_now = False

            if not question:
                print("[ERROR] Please type a question.")
                ask_question_now = True
                continue

            if is_exit(question):
                print("Application closed successfully.")
                break

            if is_upload(question):
                new_subject = handle_upload(
                    knowledge=knowledge,
                    user_id=current_user_id,
                    command=question,
                )

                if (
                    new_subject
                    and selected_subject
                    and new_subject.lower() != selected_subject.lower()
                ):
                    print(
                        f"\n[INFO] Current active subject is '{selected_subject}'. "
                        f"The newly uploaded '{new_subject}' file is not included "
                        "in this current subject chat."
                    )

                continue

            # Answer the question.
            agent.print_response(question)
            continue

        # This menu appears after each answer.
        print_question_menu()

        action = input("\nYour choice: ").strip()

        if is_exit(action):
            print("Application closed successfully.")
            break

        if action.lower() == "q":
            ask_question_now = True
            continue

        if is_upload(action):
            new_subject = handle_upload(
                knowledge=knowledge,
                user_id=current_user_id,
                command=action,
            )

            if (
                new_subject
                and selected_subject
                and new_subject.lower() != selected_subject.lower()
            ):
                print(
                    f"\n[INFO] Current active subject is '{selected_subject}'. "
                    f"The newly uploaded '{new_subject}' file is not included "
                    "in this current subject chat."
                )

            continue

        print("[ERROR] Please type q, upload, or exit.")


if __name__ == "__main__":
    main()