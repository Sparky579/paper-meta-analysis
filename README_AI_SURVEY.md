# AI Survey System Usage Guide

This project provides a vector database of visualization papers, enabling semantic search and retrieval-augmented generation (RAG) for survey creation.

## 1. Setup

Ensure you have the required dependencies installed:

```bash
pip install chromadb openai tqdm
```

## 2. Database Structure

The vector database is stored in `data/chroma_db`. It contains **5533** document chunks derived from:
*   **1501 Papers**: Abstracts and metadata.
*   **576 Detailed Descriptions**: Breakdown of Data, Tasks, Context, Solution, Rationale, Critique, and Evaluation.

## 3. How to Search

You can query the database using the provided script `scripts/test_retrieval.py` or by writing your own Python code.

### Example Code

```python
import chromadb
from chromadb.utils import embedding_functions

# 1. Connect to Database
client = chromadb.PersistentClient(path="data/chroma_db")
openai_ef = embedding_functions.OpenAIEmbeddingFunction(
    api_key="YOUR_API_KEY",
    model_name="text-embedding-3-large"
)
collection = client.get_collection(name="vis_papers", embedding_function=openai_ef)

# 2. Query
results = collection.query(
    query_texts=["Your query here"],
    n_results=5,
    # Optional: Filter by metadata
    # where={"type": "description_solution"} 
)

# 3. Print Results
for doc, meta in zip(results['documents'][0], results['metadatas'][0]):
    print(f"Title: {meta['title']}")
    print(f"Type: {meta['type']}")
    print(doc)
```

## 4. Metadata Filters

You can filter results using the `where` argument in `collection.query()`. Available metadata fields:

*   `type`: 
    *   `abstract` (Paper Abstract)
    *   `description_data`
    *   `description_tasks`
    *   `description_context`
    *   `description_solution`
    *   `description_rationale`
    *   `description_critique`
    *   `description_evaluation`
*   `year`: Publication year (e.g., "2024")
*   `tag_{category}`: Contains tags for specific categories (e.g., `tag_visual_paradigms`). Note: Since Chroma simple filtering is exact match or simple operators, and tags are stored as comma-separated strings, robust tag filtering might require client-side post-filtering or advanced Chroma operators ($contains is not fully supported in all versions for string fields).

## 5. Scripts

*   `scripts/build_vector_db.py`: Re-builds the database from source JSON files.
*   `scripts/test_retrieval.py`: Simple CLI tool to test search queries.
*   `scripts/vis_retriever.py`: Reusable Python class for advanced retrieval logic.

## 6. Advanced Usage: VisRetriever

For more complex applications, use the `VisRetriever` class in `scripts/vis_retriever.py`. It supports "Linked Retrieval" (e.g., search for a Solution, get the corresponding Data description).

```python
from scripts.vis_retriever import VisRetriever

retriever = VisRetriever()

# Search for papers with a specific solution, and get their Data and Evaluation context
results = retriever.search_and_expand(
    query="immersive analytics for network data",
    search_field="description_solution",
    expand_fields=["description_data", "description_evaluation"],
    n_results=5
)

for paper in results:
    print(f"Title: {paper['title']}")
    print(f"Solution Match: {paper['primary_match']['content']}")
    print(f"Linked Data Context: {paper['context']['description_data']}")
```
