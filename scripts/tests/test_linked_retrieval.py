import chromadb
from chromadb.utils import embedding_functions
import os

# Configuration
DB_DIR = "data/chroma_db"
from dotenv import load_dotenv
load_dotenv()

# Configuration
DB_DIR = "data/chroma_db"
API_KEY = os.environ.get("OPENAI_API_KEY")
MODEL_NAME = "text-embedding-3-large"

def main():
    print("Connecting to ChromaDB...")
    client = chromadb.PersistentClient(path=DB_DIR)
    
    openai_ef = embedding_functions.OpenAIEmbeddingFunction(
        api_key=API_KEY,
        model_name=MODEL_NAME
    )
    
    collection = client.get_collection(name="vis_papers", embedding_function=openai_ef)
    
    # 1. Search for a specific Solution
    query_text = "immersive VR environment for data analysis"
    print(f"\nStep 1: Searching Solutions for: '{query_text}'")
    
    results = collection.query(
        query_texts=[query_text],
        n_results=3,
        where={"type": "description_solution"} # Filter: Only look at Solutions
    )
    
    # 2. For each result, fetch the corresponding Data description
    print(f"\nFound {len(results['documents'][0])} solutions. Fetching linked Data context...\n")
    
    for i in range(len(results['documents'][0])):
        sol_doc = results['documents'][0][i]
        meta = results['metadatas'][0][i]
        title = meta.get('title')
        
        print(f"=== Paper: {title} ===")
        print(f"[Matched Solution]:\n{sol_doc[:200]}...\n")
        
        # Linked Retrieval: Find the 'description_data' for this specific title
        # We use 'get' with a where filter since we want an exact match, not semantic search
        data_results = collection.get(
            where={
                "$and": [
                    {"title": {"$eq": title}},
                    {"type": {"$eq": "description_data"}}
                ]
            }
        )
        
        if data_results['documents']:
            print(f"[Linked Data Context]:\n{data_results['documents'][0]}")
        else:
            print("[Linked Data Context]: Not found (Description might be incomplete)")
            
        print("\n" + "="*60 + "\n")

if __name__ == "__main__":
    main()
