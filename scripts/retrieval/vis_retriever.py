import chromadb
from chromadb.utils import embedding_functions
import os
from typing import List, Dict, Optional, Union

class VisRetriever:
    """
    A wrapper around ChromaDB to facilitate semantic search and linked retrieval 
    for the Visualization Paper Analysis system.
    """
    
    def __init__(self, db_dir: str = "data/chroma_db", api_key: Optional[str] = None, model_name: str = "text-embedding-3-large"):
        """
        Initialize the retriever.
        
        Args:
            db_dir: Path to the ChromaDB directory.
            api_key: OpenAI API Key. If None, tries to read from env var OPENAI_API_KEY.
            model_name: OpenAI embedding model name.
        """
        if api_key is None:
            from dotenv import load_dotenv
            load_dotenv()
            api_key = os.environ.get("OPENAI_API_KEY")
            if api_key is None:
                raise ValueError("OPENAI_API_KEY not found in environment variables.")
        
        self.client = chromadb.PersistentClient(path=db_dir)
        self.openai_ef = embedding_functions.OpenAIEmbeddingFunction(
            api_key=api_key,
            model_name=model_name
        )
        self.collection = self.client.get_collection(name="vis_papers", embedding_function=self.openai_ef)

    def search(self, query: str, n_results: int = 5, filter_type: Optional[str] = None, filter_tags: Optional[Dict[str, str]] = None, exclude_tags: Optional[Dict[str, str]] = None) -> List[Dict]:
        """
        Perform a semantic search with optional filtering.
        
        Args:
            query: The search query string.
            n_results: Number of results to return (after filtering).
            filter_type: Optional filter by document type (e.g., 'abstract', 'description_solution').
            filter_tags: Optional dictionary of tags to INCLUDE (must contain). 
                         Logic: For each key-value, the document's metadata field must contain the value substring.
            exclude_tags: Optional dictionary of tags to EXCLUDE (must NOT contain).
                          Logic: For each key-value, the document's metadata field must NOT contain the value substring.
        
        Returns:
            List of dictionaries containing 'title', 'content', 'metadata', and 'distance'.
        """
        # 1. Construct basic Chroma 'where' clause for efficient pre-filtering
        where_clause = {}
        if filter_type:
            where_clause["type"] = filter_type
        
        # We fetch more results than needed to allow for client-side filtering
        fetch_k = n_results * 5 if (filter_tags or exclude_tags) else n_results
        
        results = self.collection.query(
            query_texts=[query],
            n_results=fetch_k,
            where=where_clause if where_clause else None
        )
        
        output = []
        if results['documents']:
            for i in range(len(results['documents'][0])):
                doc_meta = results['metadatas'][0][i]
                
                # 2. Client-Side Filtering
                keep = True
                
                # Inclusion Check (Must contain)
                if filter_tags:
                    for key, val in filter_tags.items():
                        meta_val = doc_meta.get(key, "")
                        # Case-insensitive substring match
                        if val.lower() not in str(meta_val).lower():
                            keep = False
                            break
                
                if not keep:
                    continue
                    
                # Exclusion Check (Must NOT contain)
                if exclude_tags:
                    for key, val in exclude_tags.items():
                        meta_val = doc_meta.get(key, "")
                        # Case-insensitive substring match
                        if val.lower() in str(meta_val).lower():
                            keep = False
                            break
                
                if keep:
                    output.append({
                        "title": doc_meta.get('title'),
                        "content": results['documents'][0][i],
                        "metadata": doc_meta,
                        "distance": results['distances'][0][i]
                    })
                    
                    if len(output) >= n_results:
                        break
                        
        return output

    def search_and_expand(self, query: str, search_field: str, expand_fields: List[str], n_results: int = 5) -> List[Dict]:
        """
        Search on one field (e.g., Solution) and retrieve additional context (e.g., Data, Evaluation) 
        for the found papers.
        
        Args:
            query: The search query.
            search_field: The type field to search on (e.g., 'description_solution').
            expand_fields: List of other type fields to retrieve (e.g., ['description_data', 'abstract']).
            n_results: Number of primary results to find.
            
        Returns:
            List of paper objects, each containing the 'primary_result' and 'expanded_context'.
        """
        # 1. Primary Search
        primary_results = self.search(query, n_results=n_results, filter_type=search_field)
        
        expanded_output = []
        
        for res in primary_results:
            title = res['title']
            paper_package = {
                "title": title,
                "metadata": res['metadata'],
                "primary_match": {
                    "field": search_field,
                    "content": res['content'],
                    "distance": res['distance']
                },
                "context": {}
            }
            
            # 2. Expand Context
            # We construct a where clause to find specific types for this specific title
            # We can fetch all requested types in one go using $or if supported, or loop.
            # Looping is safer for precise mapping.
            
            for field in expand_fields:
                context_res = self.collection.get(
                    where={
                        "$and": [
                            {"title": {"$eq": title}},
                            {"type": {"$eq": field}}
                        ]
                    }
                )
                
                if context_res['documents']:
                    paper_package["context"][field] = context_res['documents'][0]
                else:
                    paper_package["context"][field] = None
            
            expanded_output.append(paper_package)
            
        return expanded_output

# Example usage block
if __name__ == "__main__":
    retriever = VisRetriever()
    
    print("--- Test: Search Solution, Expand Data ---")
    results = retriever.search_and_expand(
        query="immersive analytics for network data",
        search_field="description_solution",
        expand_fields=["description_data", "description_evaluation"],
        n_results=2
    )
    
    for paper in results:
        print(f"\nTitle: {paper['title']}")
        print(f"Matched Solution (Dist: {paper['primary_match']['distance']:.3f}):\n{paper['primary_match']['content'][:100]}...")
        print(f"Linked Data:\n{str(paper['context']['description_data'])[:100]}...")
