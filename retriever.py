from typing import Optional

from agno.knowledge.knowledge import Knowledge

TOP_K = 5


def create_retriever(
    knowledge: Knowledge,
    user_id: str,
    subject: Optional[str] = None,
):
    def docs_retriever(
        query: str,
        num_documents: Optional[int] = None,
        **kwargs,
    ) -> Optional[list[dict]]:
        limit = num_documents or TOP_K
        filters = {"subject": subject} if subject else None

        try:
            results = knowledge.search(
                query=query,
                max_results=limit,
                filters=filters,
                user_id=user_id,
            )
        except Exception as error:
            print(f"[retriever error] {error}")
            return None

        chunks = []

        for document in results:
            doc = document.to_dict()
            meta = doc.get("meta_data") or {}

            # Extra safety check for the selected subject.
            if subject and (meta.get("subject") or "").lower() != subject.lower():
                continue

            chunks.append(doc)

        print(
            f"[retriever] "
            f"subject={subject or 'ALL'} "
            f"returned={len(results)} "
            f"sent={len(chunks)}"
        )

        return chunks[:limit]

    return docs_retriever