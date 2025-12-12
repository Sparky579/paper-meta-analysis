import os
import json
import time
import pypdf
from openai import OpenAI
import requests
import re

# Configuration
from dotenv import load_dotenv
load_dotenv()

# Configuration
API_KEY = os.environ.get("GEMINI_API_KEY_CLASSIFY")
BASE_URL = "https://gemini-pro-api.zeabur.app/v1"
TAXONOMY_FILE = "data/taxonomy.json"
PDF_DIR = "pdfs"
OUTPUT_FILE = "detailed_classifications/detailed_classified_papers.json"
RPM_LIMIT = 5  # < 6 RPM
SLEEP_TIME = 60 / RPM_LIMIT + 1  # Ensure we stay below limit

# Ensure output directory exists
os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)

# Initialize OpenAI client
client = OpenAI(
    api_key=API_KEY,
    base_url=BASE_URL
)

def load_taxonomy():
    with open(TAXONOMY_FILE, 'r') as f:
        return json.load(f)

def extract_text_from_pdf(pdf_path):
    try:
        reader = pypdf.PdfReader(pdf_path)
        text = ""
        # Read first few pages to get the gist (abstract, intro, etc.)
        # Reading whole PDF might be too long for context window
        num_pages = min(len(reader.pages), 10) 
        for i in range(num_pages):
            text += reader.pages[i].extract_text() + "\n"
        return text
    except Exception as e:
        print(f"Error reading {pdf_path}: {e}")
        return None

def classify_paper(text, taxonomy):
    prompt = f"""
You are an expert in visualization research. Classify the following paper based on the provided taxonomy.
The taxonomy is a JSON object where keys are categories and values are subcategories or lists of specific types.

Taxonomy:
{json.dumps(taxonomy, indent=2)}

Paper Text (first 5 pages):
{text[:10000]} 

Instructions:
1. Analyze the paper text to identify which categories from the taxonomy it belongs to.
2. For each top-level category in the taxonomy (e.g., "data_characteristics", "visual_paradigms", etc.), select the most relevant subcategories and leaf nodes.
3. Output strictly valid JSON. The structure should mirror the taxonomy but only include the selected classifications.
4. If a paper fits multiple categories, include them.
5. Do not include categories that are not relevant.
6. Return ONLY the JSON object, no markdown formatting.
"""
    try:
        # Retry logic for API calls
        max_retries = 5
        base_delay = 10
        
        for attempt in range(max_retries):
            try:
                response = client.chat.completions.create(
                    model="Gemini 3 Pro", 
                    messages=[
                        {"role": "system", "content": "You are a helpful assistant for classifying visualization papers."},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=1.0
                )
                return response.choices[0].message.content
            except Exception as e:
                if "429" in str(e) or "Rate limit" in str(e):
                    delay = base_delay * (2 ** attempt)
                    print(f"Rate limit hit. Retrying in {delay}s...")
                    time.sleep(delay)
                else:
                    raise e
        return None
    except Exception as e:
        print(f"Error calling API: {e}")
        return None

def main():
    taxonomy = load_taxonomy()
    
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

    for i, pdf_file in enumerate(pdf_files):
        if pdf_file in results:
            print(f"Skipping {pdf_file} (already classified)")
            continue

        print(f"Processing {i+1}/{len(pdf_files)}: {pdf_file}")
        pdf_path = os.path.join(PDF_DIR, pdf_file)
        
        text = extract_text_from_pdf(pdf_path)
        if not text:
            print(f"Skipping {pdf_file} (no text extracted)")
            results[pdf_file] = {"error": "Could not extract text"}
            continue

        start_time = time.time()
        classification_json_str = classify_paper(text, taxonomy)

        if classification_json_str:
            try:
                # Clean up potential markdown code blocks and thought traces
                classification_json_str = re.sub(r'<think>.*?</think>', '', classification_json_str, flags=re.DOTALL).strip()
                classification_json_str = classification_json_str.replace("```json", "").replace("```", "").strip()
                
                classification = json.loads(classification_json_str)
                results[pdf_file] = classification
                print(f"Successfully classified {pdf_file}")
            except json.JSONDecodeError:
                print(f"Failed to parse JSON for {pdf_file}")
                print(f"Raw output: {classification_json_str}")
                results[pdf_file] = {"error": "JSON parse error", "raw_output": classification_json_str}
        else:
             results[pdf_file] = {"error": "API failure"}

        # Save incrementally
        with open(OUTPUT_FILE, 'w') as f:
            json.dump(results, f, indent=2)

        # Rate limiting
        elapsed = time.time() - start_time
        if elapsed < SLEEP_TIME:
            sleep_duration = SLEEP_TIME - elapsed
            print(f"Sleeping for {sleep_duration:.2f}s to respect rate limit...")
            time.sleep(sleep_duration)

if __name__ == "__main__":
    main()
