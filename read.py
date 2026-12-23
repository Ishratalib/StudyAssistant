
from qdrant_client import QdrantClient
import json

QDRANT_PATH = "./qdrant_data"
COLLECTION_NAME = "basic_rag"

POINT_ID = "9e80333b-cf60-f1c1-da57-d28226d7ab86"

client = QdrantClient(path=QDRANT_PATH)

records = client.retrieve(
    collection_name=COLLECTION_NAME,
    ids=[POINT_ID],
    with_payload=True,
    with_vectors=True
)

if records:
    for record in records:
        print("ID:", record.id)

        print("\nPAYLOAD:")
        print(json.dumps(record.payload, indent=4, ensure_ascii=False))

        print("\nVECTOR:")
        print(record.vector)
else:
    print("No record found with this ID.")

client.close()
