from scripts.retrieval.vis_retriever import VisRetriever

def main():
    retriever = VisRetriever()
    
    query = "visualization"
    
    print("--- Test 1: Basic Search (No Filter) ---")
    results = retriever.search(query, n_results=3)
    for r in results:
        print(f"Title: {r['title']}, Tags: {r['metadata'].get('tag_visual_paradigms', 'N/A')}")
        
    print("\n--- Test 2: Inclusion Filter (Must have 'Node-Link Diagram') ---")
    results = retriever.search(
        query, 
        n_results=3, 
        filter_tags={"tag_visual_paradigms": "Node-Link Diagram"}
    )
    for r in results:
        print(f"Title: {r['title']}, Tags: {r['metadata'].get('tag_visual_paradigms', 'N/A')}")

    print("\n--- Test 3: Exclusion Filter (Must NOT have 'Node-Link Diagram') ---")
    results = retriever.search(
        query, 
        n_results=3, 
        exclude_tags={"tag_visual_paradigms": "Node-Link Diagram"}
    )
    for r in results:
        print(f"Title: {r['title']}, Tags: {r['metadata'].get('tag_visual_paradigms', 'N/A')}")

if __name__ == "__main__":
    main()
