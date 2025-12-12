from scripts.retrieval.vis_retriever import VisRetriever
import json

def main():
    retriever = VisRetriever()
    
    # Targeted queries for the identified clusters
    clusters = {
        "AI_Model_Interpretation": [
            "dimensionality reduction for neural network interpretation",
            "visualizing latent spaces in deep learning",
            "projection errors in model explanation",
            "visualizing classifier decision boundaries"
        ],
        "Bioinformatics_Omics": [
            "dimensionality reduction for single-cell data",
            "preserving topology in biological data visualization",
            "visualizing high-dimensional genomic data"
        ],
        "General_Defects": [
            "distortion in non-linear projection",
            "crowding problem visualization",
            "false neighborhoods in t-SNE",
            "interpretability of projection"
        ]
    }
    
    print("=== Iteration 2: Targeted Scenario Analysis ===\n")
    
    for cluster_name, queries in clusters.items():
        print(f"\n>>> Analyzing Cluster: {cluster_name} <<<\n")
        
        cluster_findings = []
        
        for q in queries:
            # Search 'description_tasks' to find the 'Stage' (When is it used?)
            # Search 'description_critique' to find the 'Defect' (What is wrong?)
            # We use search_and_expand to get both context
            
            # Strategy A: Search by Task (Stage)
            results_task = retriever.search_and_expand(
                query=q,
                search_field="description_tasks",
                expand_fields=["description_critique", "description_solution"],
                n_results=3
            )
            
            # Strategy B: Search by Critique (Defect)
            results_critique = retriever.search_and_expand(
                query=q,
                search_field="description_critique",
                expand_fields=["description_tasks", "description_solution"],
                n_results=3
            )
            
            # Combine and deduplicate
            for res in results_task + results_critique:
                if not any(f['title'] == res['title'] for f in cluster_findings):
                    cluster_findings.append(res)
        
        # Output results for this cluster
        for i, paper in enumerate(cluster_findings):
            print(f"--- {cluster_name} Paper {i+1} ---")
            print(f"Title: {paper['title']}")
            
            # Try to extract Stage info from Tasks
            tasks = paper['context'].get('description_tasks')
            if not tasks and paper['primary_match']['field'] == 'description_tasks':
                tasks = paper['primary_match']['content']
            
            # Try to extract Defect info from Critique
            critique = paper['context'].get('description_critique')
            if not critique and paper['primary_match']['field'] == 'description_critique':
                critique = paper['primary_match']['content']
                
            print(f"Stage/Task: {str(tasks)[:200]}..." if tasks else "Stage/Task: N/A")
            print(f"Defect/Critique: {str(critique)[:200]}..." if critique else "Defect/Critique: N/A")
            print("")

if __name__ == "__main__":
    main()
