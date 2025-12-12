import chromadb
from collections import Counter
import os

DB_DIR = "data/chroma_db"

def check_stats():
    if not os.path.exists(DB_DIR):
        print(f"Database directory {DB_DIR} does not exist.")
        return

    client = chromadb.PersistentClient(path=DB_DIR)
    try:
        collection = client.get_collection(name="vis_papers")
    except Exception as e:
        print(f"Could not get collection: {e}")
        return

    count = collection.count()
    print(f"Total documents in collection: {count}")

    if count == 0:
        return

    # Fetch all metadata to analyze types
    # Fetching in batches to avoid memory issues if huge, but 10k is fine for now
    data = collection.get(include=['metadatas'])
    metadatas = data['metadatas']

    types = [m.get('type', 'unknown') for m in metadatas]
    type_counts = Counter(types)

    print("\n--- Document Counts by Type ---")
    for t, c in type_counts.items():
        print(f"{t}: {c}")

    # Check for empty embeddings? 
    # Chroma doesn't easily let us check "if embedding exists" without fetching them, 
    # but count() implies they are indexed.
    # We can check if 'embeddings' are None if we fetch them, but that's heavy.
    
    # Let's check a sample to see if they look valid
    sample = collection.peek(limit=1)
    print("\n--- Sample Document ---")
    print(sample)

if __name__ == "__main__":
    check_stats()
