import json
import os
import re
import chromadb
from chromadb.utils import embedding_functions
from openai import OpenAI
from tqdm import tqdm
import concurrent.futures
import time

# Configuration
DATA_DIR = "data"
DESC_DIR = "describe"
DB_DIR = "data/chroma_db"
from dotenv import load_dotenv
load_dotenv()

TAGGED_PAPERS_FILE = os.path.join(DATA_DIR, "tagged_mapped_papers.json")
DESCRIPTIONS_FILE = os.path.join(DESC_DIR, "descriptions.json")
API_KEY = os.environ.get("OPENAI_API_KEY")
MODEL_NAME = "text-embedding-3-large"
MAX_WORKERS = 50  # High concurrency for 10000 RPM
BATCH_SIZE = 100  # Items per API call

client = OpenAI(api_key=API_KEY)

def normalize_title(title):
    """Normalize title for matching: lowercase, remove non-alphanumeric."""
    return re.sub(r'[^a-z0-9]', '', title.lower())

def normalize_filename(filename):
    """Normalize filename to match title."""
    name = filename.replace('.pdf', '')
    return re.sub(r'[^a-z0-9]', '', name.lower())

def get_embeddings_batch(texts):
    """Generate embeddings for a batch of texts using OpenAI API."""
    try:
        # Replace newlines to avoid issues with some models
        cleaned_texts = [t.replace("\n", " ") for t in texts]
        response = client.embeddings.create(input=cleaned_texts, model=MODEL_NAME)
        return [data.embedding for data in response.data]
    except Exception as e:
        print(f"Error generating embeddings: {e}")
        return None

def main():
    # 1. Initialize ChromaDB
    print("Initializing ChromaDB...")
    chroma_client = chromadb.PersistentClient(path=DB_DIR)
    
    # We will provide embeddings manually, so we can set embedding_function to None or keep it as default
    collection = chroma_client.get_or_create_collection(name="vis_papers")

    # 2. Load Data
    print("Loading data...")
    with open(TAGGED_PAPERS_FILE, 'r') as f:
        papers = json.load(f)
    
    with open(DESCRIPTIONS_FILE, 'r') as f:
        descriptions = json.load(f)
    
    # Create mapping from normalized title to description key
    desc_map = {}
    for filename in descriptions:
        norm_name = normalize_filename(filename)
        desc_map[norm_name] = filename

    print(f"Loaded {len(papers)} papers and {len(descriptions)} descriptions.")

    # 3. Prepare Documents
    documents = []
    metadatas = []
    ids = []

    print("Processing papers to create document chunks...")
    for i, paper_entry in tqdm(enumerate(papers)):
        paper = paper_entry['original_paper']
        tags = paper_entry.get('tags', {})
        title = paper.get('title', '')
        abstract = paper.get('abstract', '')
        year = paper.get('publication_year', '')
        
        if not title:
            continue

        # --- Chunk 1: Abstract ---
        meta = {
            "type": "abstract",
            "title": title,
            "year": str(year),
            "source": "tagged_mapped_papers"
        }
        # Flatten tags
        for cat, tag_list in tags.items():
            meta[f"tag_{cat}"] = ", ".join(tag_list)

        documents.append(f"Title: {title}\nAbstract: {abstract}")
        metadatas.append(meta)
        ids.append(f"paper_{i}_abstract")

        # --- Chunk 2+: Description Fields ---
        norm_title = normalize_title(title)
        desc_key = desc_map.get(norm_title)
        
        if desc_key:
            desc_data = descriptions[desc_key]
            
            def add_desc_chunk(field_name, content_obj):
                if not content_obj:
                    return
                content_str = json.dumps(content_obj, indent=2) if isinstance(content_obj, (dict, list)) else str(content_obj)
                
                chunk_meta = meta.copy()
                chunk_meta["type"] = f"description_{field_name}"
                chunk_meta["description_file"] = desc_key
                
                documents.append(f"Title: {title}\nSection: {field_name}\nContent: {content_str}")
                metadatas.append(chunk_meta)
                ids.append(f"paper_{i}_desc_{field_name}")

            if "data" in desc_data: add_desc_chunk("data", desc_data["data"])
            if "tasks" in desc_data: add_desc_chunk("tasks", desc_data["tasks"])
            if "context" in desc_data: add_desc_chunk("context", desc_data["context"])
            if "solution" in desc_data: add_desc_chunk("solution", desc_data["solution"])
            if "rationale" in desc_data: add_desc_chunk("rationale", desc_data["rationale"])
            if "critique" in desc_data: add_desc_chunk("critique", desc_data["critique"])
            if "evaluation" in desc_data: add_desc_chunk("evaluation", desc_data["evaluation"])

    # 4. Generate Embeddings in Parallel
    print(f"Generating embeddings for {len(documents)} documents with {MAX_WORKERS} threads...")
    
    all_embeddings = [None] * len(documents)
    batches = []
    for i in range(0, len(documents), BATCH_SIZE):
        batch_texts = documents[i:i+BATCH_SIZE]
        batches.append((i, batch_texts))
        
    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        future_to_batch = {executor.submit(get_embeddings_batch, b[1]): b[0] for b in batches}
        
        for future in tqdm(concurrent.futures.as_completed(future_to_batch), total=len(batches)):
            start_index = future_to_batch[future]
            try:
                embeddings = future.result()
                if embeddings:
                    for j, emb in enumerate(embeddings):
                        if start_index + j < len(all_embeddings):
                            all_embeddings[start_index + j] = emb
            except Exception as e:
                print(f"Batch starting at {start_index} failed: {e}")

    # 5. Upsert to Chroma
    valid_indices = [i for i, e in enumerate(all_embeddings) if e is not None]
    
    final_docs = [documents[i] for i in valid_indices]
    final_metas = [metadatas[i] for i in valid_indices]
    final_ids = [ids[i] for i in valid_indices]
    final_embeddings = [all_embeddings[i] for i in valid_indices]

    print(f"Upserting {len(final_docs)} documents to ChromaDB...")
    
    UPSERT_BATCH_SIZE = 500
    for i in tqdm(range(0, len(final_docs), UPSERT_BATCH_SIZE)):
        collection.upsert(
            ids=final_ids[i:i+UPSERT_BATCH_SIZE],
            embeddings=final_embeddings[i:i+UPSERT_BATCH_SIZE],
            documents=final_docs[i:i+UPSERT_BATCH_SIZE],
            metadatas=final_metas[i:i+UPSERT_BATCH_SIZE]
        )

    print("Done! Vector database built in data/chroma_db")

if __name__ == "__main__":
    main()
