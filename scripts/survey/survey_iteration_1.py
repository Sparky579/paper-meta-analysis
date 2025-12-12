from scripts.retrieval.vis_retriever import VisRetriever
import json

def main():
    retriever = VisRetriever()
    
    # Broad queries to capture the landscape
    queries = [
        "2D dimensionality reduction techniques",
        "projection methods for visual analytics",
        "visualizing high-dimensional data",
        "t-SNE application",
        "UMAP application",
        "MDS visualization",
        "PCA visual analytics"
    ]
    
    print("=== Iteration 1: Broad Technique Discovery ===\n")
    
    all_findings = []
    
    for q in queries:
        print(f"Querying: '{q}'...")
        # We search in 'description_solution' to find the technique itself
        results = retriever.search_and_expand(
            query=q,
            search_field="description_solution",
            expand_fields=["description_tasks", "description_data"], # Get the 'Why' and 'What Data'
            n_results=5
        )
        
        for paper in results:
            # Simple deduplication by title in the list
            if not any(f['title'] == paper['title'] for f in all_findings):
                all_findings.append(paper)

    print(f"\nFound {len(all_findings)} unique papers relevant to the broad scope.\n")
    
    # Output results in a readable format for analysis
    for i, paper in enumerate(all_findings):
        print(f"--- Paper {i+1} ---")
        print(f"Title: {paper['title']}")
        print(f"Technique (Solution): {paper['primary_match']['content'][:200]}...")
        
        tasks = paper['context'].get('description_tasks')
        if tasks:
            print(f"Application/Task: {tasks[:200]}...")
        else:
            print("Application/Task: N/A")
            
        data = paper['context'].get('description_data')
        if data:
            print(f"Data Domain: {data[:200]}...")
        else:
            print("Data Domain: N/A")
        print("")

if __name__ == "__main__":
    main()
