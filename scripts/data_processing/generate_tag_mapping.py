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

PROMPT_TEMPLATE = """You are an expert taxonomist in Information Visualization.
Your task is to map a list of existing tags to a new standardized taxonomy.

**Taxonomy for {category}:**
{taxonomy_subset}

**List of Tags to Map:**
{tags_list}

**Instructions:**
1. For each tag in the list, find the most appropriate leaf node in the provided taxonomy.
2. If there is no perfect match, choose the closest semantic match.
3. If the tag is completely irrelevant or cannot be mapped, map it to "Other".
4. Return a STRICT JSON object where keys are the original tags and values are the mapped tags.

**Output Format:**
{{
  "Original Tag 1": "Mapped Tag A",
  "Original Tag 2": "Mapped Tag B"
}}
"""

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

def call_gemini(category, taxonomy_subset, tags_chunk):
    prompt = PROMPT_TEMPLATE.format(
        category=category,
        taxonomy_subset=json.dumps(taxonomy_subset, indent=2),
        tags_list=json.dumps(tags_chunk, indent=2)
    )
    
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json"}
    }
    
    headers = {'Content-Type': 'application/json'}
    
    try:
        response = requests.post(API_URL, headers=headers, json=payload, timeout=60)
        if response.status_code == 200:
            result = response.json()
            try:
                text_content = result['candidates'][0]['content']['parts'][0]['text']
                return json.loads(text_content)
            except (KeyError, json.JSONDecodeError, IndexError) as e:
                print(f"Error parsing API response: {e}")
                return None
        else:
            print(f"API Error {response.status_code}: {response.text}")
            return None
    except Exception as e:
        print(f"Exception: {e}")
        return None

def process_chunk(category, taxonomy_subset, chunk, rate_limiter):
    rate_limiter.wait()
    print(f"Processing chunk of {len(chunk)} tags for {category}...")
    return call_gemini(category, taxonomy_subset, chunk)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--threads", type=int, default=10)
    parser.add_argument("--rpm", type=int, default=20)
    args = parser.parse_args()

    # Load data
    try:
        with open('data/all_tags.json', 'r') as f:
            all_tags = json.load(f)
        with open('data/taxonomy.json', 'r') as f:
            taxonomy = json.load(f)
        with open('data/tag_mapping.json', 'r') as f:
            existing_mapping = json.load(f)
    except FileNotFoundError as e:
        print(f"Error loading files: {e}")
        return

    rate_limiter = RateLimiter(args.rpm)
    new_mappings = {}
    
    tasks = []
    
    # Identify unmapped tags
    for category, tags_map in existing_mapping.items():
        if category not in taxonomy:
            continue
            
        unmapped = [tag for tag, mapped in tags_map.items() if mapped is None]
        print(f"Category '{category}': {len(unmapped)} unmapped tags.")
        
        if not unmapped:
            continue
            
        # Chunk size
        chunk_size = 50
        chunks = [unmapped[i:i + chunk_size] for i in range(0, len(unmapped), chunk_size)]
        
        taxonomy_subset = taxonomy[category]
        
        for chunk in chunks:
            tasks.append((category, taxonomy_subset, chunk))

    print(f"Total tasks: {len(tasks)}")
    
    results = []
    with ThreadPoolExecutor(max_workers=args.threads) as executor:
        futures = [executor.submit(process_chunk, t[0], t[1], t[2], rate_limiter) for t in tasks]
        
        for future in as_completed(futures):
            res = future.result()
            if res:
                results.append(res)
                
    # Merge results into existing mapping
    success_count = 0
    for res in results:
        for tag, mapped in res.items():
            # Find which category this tag belongs to (a bit inefficient but safe)
            for cat, tags_map in existing_mapping.items():
                if tag in tags_map:
                    tags_map[tag] = mapped
                    success_count += 1
                    break
                    
    print(f"Successfully mapped {success_count} additional tags.")
    
    # Save updated mapping
    with open('data/tag_mapping_complete.json', 'w', encoding='utf-8') as f:
        json.dump(existing_mapping, f, indent=4, ensure_ascii=False)
        
    print("Saved complete mapping to tag_mapping_complete.json")

if __name__ == "__main__":
    main()
