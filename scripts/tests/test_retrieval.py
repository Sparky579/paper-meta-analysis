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
    
    query_text = "UMAP t-SNE 2D dimensionality reduction design"
    print(f"\nQuerying for: '{query_text}'")
    
    results = collection.query(
        query_texts=[query_text],
        n_results=5,
        # We can also filter by metadata if we wanted, e.g., where={"type": "description_solution"}
    )
    
    print(f"\nFound {len(results['documents'][0])} results:\n")
    
    for i in range(len(results['documents'][0])):
        doc = results['documents'][0][i]
        meta = results['metadatas'][0][i]
        dist = results['distances'][0][i]
        
        print(f"--- Result {i+1} (Distance: {dist:.4f}) ---")
        print(f"Type: {meta.get('type')}")
        print(f"Title: {meta.get('title')}")
        print(f"Content Snippet: {doc[:200]}...")
        print("-" * 50)

if __name__ == "__main__":
    main()
