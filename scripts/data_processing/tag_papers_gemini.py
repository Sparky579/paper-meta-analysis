import json
import requests
import time
import os
import argparse
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

# Configuration
API_KEY = "AIzaSyCqVg3CbqjJS1CERlnuz0pI36Y1JPEBEtI"
MODEL_NAME = "models/gemini-2.5-pro" 

API_URL = f"https://generativelanguage.googleapis.com/v1beta/{MODEL_NAME}:generateContent?key={API_KEY}"

INPUT_FILE = "/home/chengsizhe/codes/vis-paper-analysis/filtered_papers.json"
OUTPUT_FILE = "/home/chengsizhe/codes/vis-paper-analysis/tagged_papers.json"

PROMPT_TEMPLATE = """You are an expert taxonomist and researcher in Information Visualization (InfoVis) and Visual Analytics (VA). Your task is to extract structured metadata tags from research papers based on their **Title** and **Abstract**.

**Objective:**
Generate a strict JSON object describing the paper. Do NOT limit yourself to a pre-defined list of tags. Instead, generate specific, canonical, and technically accurate tags based on the standard terminology used in the IEEE VIS/TVCG community.

**Tagging Categories & Instructions:**

1.  **`data_characteristics`**:
    * Describe the data structure, topology, and dimensionality.
    * *Good Examples (Open-ended):* "Dynamic Graph", "High-dimensional Tensor", "Geospatial Trajectory", "Multivariate Time-series", "Hierarchical Data", "Unstructured Text".
    * *Constraint:* Be specific. Don't just say "Data".

2.  **`visual_paradigms`**:
    * Describe the visual encodings, idioms, or metaphors used.
    * *Good Examples (Open-ended):* "Sankey Diagram", "Small Multiples", "Parallel Coordinates", "Force-directed Layout", "Pixel-based Visualization", "Volumetric Rendering", "Glyph-based Design".

3.  **`analytic_tasks`**:
    * What is the user trying to achieve? (The "Why" of the visualization).
    * *Good Examples (Open-ended):* "Outlier Detection", "Trend Analysis", "Cluster Identification", "Comparison", "Causal Reasoning", "Situation Awareness".

4.  **`application_domains`**:
    * Specific field of application.
    * *Good Examples (Open-ended):* "Genomic Sequence Analysis", "NBA Sports Analytics", "Financial Fraud Detection", "Urban Traffic Planning", "Machine Learning Interpretability".
    * *Note:* If the paper is a general technique with no specific domain, use ["Domain Agnostic"].

5.  **`target_audience`**:
    * Who is the tool for?
    * *Examples:* "Data Scientists", "Medical Experts", "General Public", "Model Developers".

**Output Format Rules:**
* **Format:** STRICT JSON only. No markdown, no conversational text.
* **Style:** Use Title Case for tags.
* **Granularity:** Tags should be concise phrases (1-3 words usually).
* **Quantity:** Provide 1-5 most relevant tags per category.

**Input Data:**
Title: {title}
Abstract: {abstract}

**JSON Output Structure:**
{{
  "data_characteristics": ["tag1", "tag2"],
  "visual_paradigms": ["tag1", "tag2"],
  "analytic_tasks": ["tag1", "tag2"],
  "application_domains": ["tag1"],
  "target_audience": ["tag1"]
}}"""

class RateLimiter:
    def __init__(self, max_per_minute):
        self.interval = 60.0 / max_per_minute
        self.last_call = 0
        self.lock = threading.Lock()

    def wait(self):
        with self.lock:
            now = time.time()
            elapsed = now - self.last_call
            if elapsed < self.interval:
                time.sleep(self.interval - elapsed)
            self.last_call = time.time()

def generate_tags(title, abstract):
    prompt = PROMPT_TEMPLATE.format(title=title, abstract=abstract)
    payload = {
        "contents": [{
            "parts": [{"text": prompt}]
        }],
        "generationConfig": {
            "responseMimeType": "application/json"
        }
    }
    
    headers = {'Content-Type': 'application/json'}
    
    try:
        response = requests.post(API_URL, headers=headers, json=payload, timeout=30)
        if response.status_code == 200:
            result = response.json()
            try:
                text_content = result['candidates'][0]['content']['parts'][0]['text']
                return json.loads(text_content)
            except (KeyError, json.JSONDecodeError) as e:
                print(f"Error parsing API response for '{title}': {e}")
                return None
        else:
            print(f"API Error {response.status_code} for '{title}': {response.text}")
            return None
    except Exception as e:
        print(f"Exception for '{title}': {e}")
        return None

def process_paper(entry, rate_limiter, processed_count_lock, stats):
    # Check if the paper was kept
    if entry.get('analysis', {}).get('decision') != 'KEEP':
        return None

    original_paper = entry.get('original_paper', {})
    title = original_paper.get('title', 'No Title')
    abstract = original_paper.get('abstract', '')
    
    if not abstract:
        return None

    # Rate limit before API call
    rate_limiter.wait()
    
    with processed_count_lock:
        stats['processed'] += 1
        current_idx = stats['processed']
        print(f"Tagging [{current_idx}]: {title}")

    tags = generate_tags(title, abstract)
    
    if tags:
        # Create a new entry with tags
        tagged_entry = entry.copy()
        tagged_entry['tags'] = tags
        return tagged_entry
    return None

def main():
    parser = argparse.ArgumentParser(description="Tag papers using Gemini API")
    parser.add_argument("--limit", type=int, default=None, help="Limit the number of papers to process")
    parser.add_argument("--threads", type=int, default=16, help="Number of threads")
    parser.add_argument("--rpm", type=int, default=24, help="Requests per minute limit")
    args = parser.parse_args()

    # Load existing tagged papers to skip them
    already_tagged = set()
    if os.path.exists(OUTPUT_FILE):
        print(f"Loading existing tagged papers from {OUTPUT_FILE}...")
        try:
            with open(OUTPUT_FILE, 'r') as f:
                existing_tagged = json.load(f)
                for entry in existing_tagged:
                    title = entry.get('original_paper', {}).get('title', '')
                    if title:
                        already_tagged.add(title)
            print(f"Found {len(already_tagged)} papers already tagged.")
        except Exception as e:
            print(f"Warning: Could not load existing tagged papers: {e}")

    print(f"Loading filtered papers from {INPUT_FILE}...")
    try:
        with open(INPUT_FILE, 'r') as f:
            papers = json.load(f)
    except FileNotFoundError:
        print(f"Error: Input file {INPUT_FILE} not found.")
        return

    # Filter only KEEP papers first to know the total count
    keep_papers = [p for p in papers if p.get('analysis', {}).get('decision') == 'KEEP']
    print(f"Found {len(keep_papers)} papers marked as KEEP out of {len(papers)} total.")

    # Filter out already tagged papers
    untagged_papers = []
    for p in keep_papers:
        title = p.get('original_paper', {}).get('title', '')
        if title not in already_tagged:
            untagged_papers.append(p)
    
    print(f"Skipping {len(keep_papers) - len(untagged_papers)} already tagged papers.")
    print(f"Processing {len(untagged_papers)} untagged papers.")
    
    keep_papers = untagged_papers

    if args.limit:
        keep_papers = keep_papers[:args.limit]

    tagged_results = []
    stats = {'processed': 0}
    processed_count_lock = threading.Lock()
    rate_limiter = RateLimiter(args.rpm)
    
    print(f"Tagging {len(keep_papers)} papers with {args.threads} threads, RPM limit {args.rpm}...")
    
    try:
        with ThreadPoolExecutor(max_workers=args.threads) as executor:
            futures = [executor.submit(process_paper, paper, rate_limiter, processed_count_lock, stats) for paper in keep_papers]
            
            for future in as_completed(futures):
                result = future.result()
                if result:
                    tagged_results.append(result)
    except KeyboardInterrupt:
        print("\nInterrupted! Saving current results...")
    finally:
        # Merge with existing tagged papers
        if os.path.exists(OUTPUT_FILE) and len(already_tagged) > 0:
            print(f"Merging {len(tagged_results)} new tagged papers with existing ones...")
            try:
                with open(OUTPUT_FILE, 'r') as f:
                    existing_tagged = json.load(f)
                all_tagged = existing_tagged + tagged_results
                print(f"Total tagged papers: {len(all_tagged)}")
                with open(OUTPUT_FILE, 'w') as f:
                    json.dump(all_tagged, f, indent=4)
            except Exception as e:
                print(f"Error merging: {e}. Saving only new results.")
                with open(OUTPUT_FILE, 'w') as f:
                    json.dump(tagged_results, f, indent=4)
        else:
            print(f"Saving {len(tagged_results)} tagged papers to {OUTPUT_FILE}...")
            with open(OUTPUT_FILE, 'w') as f:
                json.dump(tagged_results, f, indent=4)
        print("Done.")

if __name__ == "__main__":
    main()
