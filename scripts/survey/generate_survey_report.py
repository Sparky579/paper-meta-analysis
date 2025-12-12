import os
from scripts.retrieval.vis_retriever import VisRetriever
from openai import OpenAI

# Configuration
from dotenv import load_dotenv
load_dotenv()

# Configuration
API_KEY = os.environ.get("OPENAI_API_KEY")
MODEL_NAME = "gpt-5" # Use a smart model for synthesis

def generate_report():
    # 1. Retrieve Relevant Papers
    print("Retrieving papers...")
    retriever = VisRetriever(api_key=API_KEY)
    
    # Search for usage scenarios of 2D dimensionality reduction
    # We look for "solution" descriptions that mention this, and expand to get context and data
    query = "2D dimensionality reduction usage scenarios visual analytics t-SNE UMAP PCA"
    
    results = retriever.search_and_expand(
        query=query,
        search_field="description_solution", # Search in the solution design
        expand_fields=["description_context", "description_data", "description_rationale"],
        n_results=8 # Get top 8 papers
    )
    
    print(f"Found {len(results)} relevant papers.")
    
    # 2. Prepare Context for LLM
    context_text = ""
    for i, paper in enumerate(results):
        title = paper['title']
        sol = paper['primary_match']['content']
        
        # Helper to safely get expanded content
        def get_ctx(field):
            val = paper['context'].get(field)
            return val if val else "N/A"

        context_text += f"--- Paper {i+1}: {title} ---\n"
        context_text += f"Solution Design: {sol}\n"
        context_text += f"Context (Domain/Users): {get_ctx('description_context')}\n"
        context_text += f"Data Characteristics: {get_ctx('description_data')}\n"
        context_text += f"Design Rationale: {get_ctx('description_rationale')}\n\n"

    # 3. Generate Summary with LLM
    print("Synthesizing report with LLM...")
    client = OpenAI(api_key=API_KEY)
    
    prompt = f"""
    You are an expert visualization researcher writing a survey section.
    
    Based ONLY on the following {len(results)} research papers, write a structured summary report about:
    "Usage Scenarios of 2D Dimensionality Reduction (DR) in Visual Analytics".
    
    Structure your report as follows:
    1. **Overview**: Briefly summarize the common goals of using DR in these papers.
    2. **Key Application Domains**: Group the papers by their domain (e.g., Biology, Network Security, etc.) and explain how DR is used in each.
    3. **Design Patterns**: What common visual metaphors are used with DR? (e.g., Scatterplots, Interactive linking).
    4. **Challenges & Solutions**: What specific data challenges (e.g., scale, clutter) did DR solve?
    
    Cite the papers by their Title in the text.
    
    --- Retrieved Papers ---
    {context_text}
    """
    
    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=[
            {"role": "system", "content": "You are a helpful research assistant."},
            {"role": "user", "content": prompt}
        ],
        temperature=0.5
    )
    
    report = response.choices[0].message.content
    
    # 4. Save and Output
    output_path = "generated_survey_report.md"
    with open(output_path, "w") as f:
        f.write(report)
        
    print(f"\nReport generated at: {output_path}")
    print("-" * 30)
    print(report)

if __name__ == "__main__":
    generate_report()
