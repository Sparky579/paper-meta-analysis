import os
import json
import time
import pypdf
from openai import OpenAI
import requests
import re

import concurrent.futures
import threading

# Configuration
from dotenv import load_dotenv
load_dotenv()

# Configuration
API_KEY = os.environ.get("GEMINI_API_KEY_DESCRIBE")
BASE_URL = "https://byd.pekka.asia/v1"
PDF_DIR = "pdfs"
MODEL = "gemini-3-pro-preview"
OUTPUT_DIR = "describe"
OUTPUT_FILE = os.path.join(OUTPUT_DIR, "descriptions.json")
RPM_LIMIT = 30
MAX_WORKERS = 8

# Ensure output directory exists
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Initialize OpenAI client
client = OpenAI(
    api_key=API_KEY,
    base_url=BASE_URL
)

# Global locks and state
file_lock = threading.Lock()
rate_limit_lock = threading.Lock()
next_request_time = 0
results = {}

def wait_for_rate_limit():
    global next_request_time
    with rate_limit_lock:
        now = time.time()
        wait_time = 0
        if next_request_time > now:
            wait_time = next_request_time - now
            next_request_time += (60.0 / RPM_LIMIT)
        else:
            next_request_time = now + (60.0 / RPM_LIMIT)
    
    if wait_time > 0:
        time.sleep(wait_time)

def extract_text_from_pdf(pdf_path):
    try:
        reader = pypdf.PdfReader(pdf_path)
        text = ""
        # Read ALL pages as requested
        for page in reader.pages:
            text += page.extract_text() + "\n"
        return text
    except Exception as e:
        print(f"Error reading {pdf_path}: {e}")
        return None

def validate_json(data):
    """
    Validates that the JSON has the required top-level keys.
    """
    required_keys = [
        "data", "tasks", "context", "solution", 
        "rationale", "critique", "evaluation", "resources"
    ]
    missing = [key for key in required_keys if key not in data]
    if missing:
        return False, f"Missing keys: {missing}"
    return True, "Valid"

def extract_json(text):
    """
    Aggressively extracts JSON object from text using regex.
    """
    # Try to find the outer-most JSON object
    try:
        # Look for the first { and the last }
        match = re.search(r'(\{.*\})', text, re.DOTALL)
        if match:
            json_str = match.group(1)
            return json.loads(json_str)
    except:
        pass
    return None

def calculate_detail_score(data):
    """
    Calculates a score based on the length of string values to estimate detail.
    """
    score = 0
    if isinstance(data, dict):
        for k, v in data.items():
            score += calculate_detail_score(v)
    elif isinstance(data, list):
        for item in data:
            score += calculate_detail_score(item)
    elif isinstance(data, str):
        score += len(data)
    return score

def describe_paper(text):
    prompt = """You are a visualization research analyst. Extract structured information from the given TVCG paper.

## Principles:

1. **Data**: Describe RAW input data BEFORE any processing. Domain-agnostic.
2. **Tasks**: Abstract analytical goals. Remove all domain nouns.
3. **Context**: The ONLY place for domain-specific information.
4. **Channels**: Detailed enough to reproduce the design.
5. **Be Faithful**: Only extract what authors claim.

---

## Output JSON:

```json
{

  "data": {
    "structure": "Data topology and attributes (e.g., 'DAG with 10K nodes, 5 quantitative + 2 categorical attributes per node, ~50K edges with weights')",
    "temporal": "null if static, otherwise describe",
    "uncertainty": "null if none, otherwise describe",
    "scale": "Typical data size",
    "key_challenge": "What specific combination of data properties makes this hard? Why do existing approaches break?"
  },

  "tasks": [
    "Abstract, domain-free task descriptions"
  ],

  "context": {
    "domain": "",
    "scenario": "",
    "users": ""
  },

  "solution": {
    "metaphor": "Primary visual form and its novelty",
    "channels": [
      "Channel -> Binding (details). E.g., 'Color hue -> cluster ID (8 discrete, ColorBrewer Set2)'"
    ],
    "layout": "Spatial arrangement strategy",
    "interactions": "Key interactions",
    "views": "null if single, otherwise describe coordination"
  },

  "rationale": [
    {
      "challenge": "Data/task problem",
      "decision": "Design choice",
      "basis": "Why it works (perceptual/cognitive principle)"
    }
  ],

  "critique": {
    "strengths": "Why this works, with evidence",
    "limitations": "When it breaks",
    "rejected_alternatives": "What else was tried and why it failed"
  },

  "evaluation": "How validated and key findings",

  "resources": {
    "code": "URL or null",
    "data": "URL or null"
  }
}
```

data.Task Abstraction example: Large dynamic graph vis	"Graph has high density (avg degree >50) AND temporal dynamics (edge additions/deletions per timestep) AND node attributes that change asynchronously with topology. The combination means layout stability conflicts with showing structural changes."
Multivariate time-series	"Hundreds of time-series AND strong inter-series correlations AND multiple temporal scales (seconds to days) co-exist. Correlation patterns only visible at certain scales, but scale selection affects which correlations are perceivable."
Abstraction Rules:

Remove ALL domain nouns (proteins, neurons, transactions, users, etc.)
Keep only data-centric verbs and structural descriptors
Test: "If I swap this dataset with another domain having same structure, does the task still make sense?"
prior gap example: "Standard node-link diagrams assume sparse graphs. This data has avg degree >100, causing hairball effect where no structure is discernible."	
"Treemaps require strict hierarchy. Cross-links in this data have no natural placement, either omitted (losing information) or drawn as overlays (causing clutter)."

Paper Text:
"""
    # Truncate text if it's extremely long
    prompt_content = prompt + text[:100000] 

    max_retries = 3
    best_candidate = None
    best_score = -1
    
    for attempt in range(max_retries):
        try:
            wait_for_rate_limit() # Respect rate limit before API call
            
            print(f"  Attempt {attempt + 1}/{max_retries}...")
            response = client.chat.completions.create(
                model=MODEL,
                messages=[
                    {"role": "system", "content": "You are a helpful assistant for analyzing visualization papers."},
                    {"role": "user", "content": prompt_content}
                ],
                temperature=0.2 + (attempt * 0.2) # Increase temp slightly on retries
            )
            content = response.choices[0].message.content
            
            # 1. Try standard clean
            clean_content = re.sub(r'<think>.*?</think>', '', content, flags=re.DOTALL).strip()
            clean_content = clean_content.replace("```json", "").replace("```", "").strip()
            
            data = None
            try:
                data = json.loads(clean_content)
            except json.JSONDecodeError:
                # 2. Try aggressive extraction
                print("  Standard parse failed, trying aggressive extraction...")
                data = extract_json(content)

            if data:
                is_valid, message = validate_json(data)
                score = calculate_detail_score(data)
                print(f"  Candidate score: {score}. Valid: {is_valid}")

                if is_valid:
                    # If valid, we prefer it. But if we are "merging/taking most detailed",
                    # maybe we should check if a previous invalid one was WAY more detailed?
                    # For now, let's assume a valid one is always better than an invalid one.
                    # But if we have multiple valid ones (unlikely to retry if valid), we'd pick best.
                    # Since we return immediately on valid, let's just return.
                    return data
                
                # If invalid but parsed, check if it's the best so far
                if score > best_score:
                    best_score = score
                    best_candidate = data
                    print(f"  New best candidate (score {score})")
            else:
                 print("  Failed to extract any JSON")

        except Exception as e:
            print(f"  Error calling API: {e}")
            # The wait_for_rate_limit handles general rate limiting.
            # Specific 429 errors might still occur if the API has burst limits
            # or other internal rate limiting not covered by our simple model.
            # For now, we'll let the thread fail and potentially retry.
            
    if best_candidate:
        print(f"  Returning best candidate (score {best_score}) despite validation errors.")
        return best_candidate

    return None

def process_single_paper(pdf_file):
    global results
    
    # Double check if already processed (in case of race condition or reload)
    # Though we filter before submitting, it's good practice.
    with file_lock:
        if pdf_file in results:
             return

    print(f"Processing: {pdf_file}")
    pdf_path = os.path.join(PDF_DIR, pdf_file)
    
    text = extract_text_from_pdf(pdf_path)
    if not text:
        print(f"Skipping {pdf_file} (no text extracted)")
        with file_lock:
            results[pdf_file] = {"error": "Could not extract text"}
            # Save incrementally
            with open(OUTPUT_FILE, 'w') as f:
                json.dump(results, f, indent=2)
        return

    description = describe_paper(text)

    with file_lock:
        if description:
            results[pdf_file] = description
            print(f"Successfully described {pdf_file}")
        else:
            print(f"Failed to describe {pdf_file} after retries")
            results[pdf_file] = {"error": "Failed to generate valid description"}

        # Save incrementally
        with open(OUTPUT_FILE, 'w') as f:
            json.dump(results, f, indent=2)

def main():
    global results
    # Load existing results if any
    if os.path.exists(OUTPUT_FILE):
        with open(OUTPUT_FILE, 'r') as f:
            try:
                results = json.load(f)
            except json.JSONDecodeError:
                results = {}
    else:
        results = {}

    pdf_files = [f for f in os.listdir(PDF_DIR) if f.endswith('.pdf')]
    pdf_files.sort()

    print(f"Found {len(pdf_files)} PDFs.")
    
    # Filter out already processed papers
    papers_to_process = [f for f in pdf_files if f not in results]
    print(f"Remaining papers to process: {len(papers_to_process)}")

    TEST_LIMIT = -1  # For testing

    if TEST_LIMIT > 0:
        papers_to_process = papers_to_process[:TEST_LIMIT]
        print(f"Limited to {TEST_LIMIT} papers for testing.")

    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        executor.map(process_single_paper, papers_to_process)

if __name__ == "__main__":
    main()
