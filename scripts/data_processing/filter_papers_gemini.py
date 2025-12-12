import json
import requests
import time
import os
import argparse

# Configuration
API_KEY = "AIzaSyCqVg3CbqjJS1CERlnuz0pI36Y1JPEBEtI"
MODEL_NAME = "models/gemini-2.5-flash"
API_URL = f"https://generativelanguage.googleapis.com/v1beta/{MODEL_NAME}:generateContent?key={API_KEY}"

INPUT_FILE = "/home/chengsizhe/codes/vis-paper-analysis/papers_with_metadata.json"
OUTPUT_FILE = "/home/chengsizhe/codes/vis-paper-analysis/filtered_papers.json"

PROMPT_TEMPLATE = """You are an expert editor for IEEE TVCG (Transactions on Visualization and Computer Graphics). Your task is to filter papers to build a specific dataset for a "Visualization Recommendation System". We ONLY want papers that focus on **Information Visualization (InfoVis)** or **Visual Analytics (VA)**. We specifically need papers that **propose, design, or utilize visual encodings/views** to represent abstract data. **Classification Criteria:** **[KEEP] This paper is relevant if it:** 1. **Design Study:** Proposes a visualization system/dashboard for a specific domain (e.g., medical, sports, finance) containing multiple views. 2. **Technique/Metaphor:** Proposes a new visual encoding technique (e.g., a new layout for graphs, a new glyph for multi-dimensional data). 3. **Application:** Applies existing visualization techniques in a novel combination to solve a data problem. **[DISCARD] This paper is IRRELEVANT if it is about:** 1. **Computer Graphics:** Rendering, lighting, ray tracing, mesh processing, texture mapping, 3D modeling. 2. **Pure Algorithms (Non-Visual):** Data compression, database indexing, or graph algorithms *without* a focus on the visual outcome/layout. 3. **Hardware/Interaction Only:** VR/AR headsets, haptic devices, or interaction techniques (e.g., "gaze tracking") *unless* they specifically discuss new visual designs for data. 4. **Image/Video Processing:** Image segmentation, style transfer, video compression (unless used for video *data visualization*). 5. **SciVis**: Scientific Flow Visualization should not be covered. **Input Format:** Title: {title} Abstract: {abstract} **Output Format:** Return a JSON object: {{  "decision": "KEEP" or "DISCARD",  "reason": "Brief explanation focused on whether data-to-visual mapping exists.",  "category": "Design Study" | "Technique" | "Evaluation" | "Graphics/Other" }} Pay attention that "Other" here should not be directly output as "Other", but should output its corresponding category."""

def generate_content(title, abstract):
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
                # Extract JSON from the response text
                text_content = result['candidates'][0]['content']['parts'][0]['text']
                return json.loads(text_content)
            except (KeyError, json.JSONDecodeError) as e:
                print(f"Error parsing API response for '{title}': {e}")
                print(f"Raw response: {result}")
                return None
        else:
            print(f"API Error {response.status_code} for '{title}': {response.text}")
            return None
    except Exception as e:
        print(f"Exception for '{title}': {e}")
        return None


BLOCKLIST_KEYWORDS = [
    "Rendering", "Ray Tracing", "Mesh", "Geometry", "Texture", "Shader", 
    "Illumination", "Radiance", "Compression", "Haptics", "VR Hardware", 
    "AR Display", "Image Processing", "Computer Vision", "Reconstruction", 
    "Simulation", "Animation", "Deformation"
]

VISUALIZATION_KEYWORDS = [
    "Visualization", "Visual Analytics", "InfoVis", "Data Vis"
]

def check_blocklist(title, abstract):
    text = (title + " " + abstract).lower()
    
    # Check for visualization keywords (Positive filter)
    has_vis_keyword = any(k.lower() in text for k in VISUALIZATION_KEYWORDS)
    
    # Check for blocklist keywords (Negative filter)
    has_blocklist_keyword = any(k.lower() in text for k in BLOCKLIST_KEYWORDS)
    
    # Logic: If NOT has_vis_keyword AND has_blocklist_keyword -> DISCARD
    if not has_vis_keyword and has_blocklist_keyword:
        return True # Should be blocked
    return False # Keep for API check

def main():
    parser = argparse.ArgumentParser(description="Filter papers using Gemini API")
    parser.add_argument("--limit", type=int, default=None, help="Limit the number of papers to process")
    args = parser.parse_args()

    print(f"Loading papers from {INPUT_FILE}...")
    try:
        with open(INPUT_FILE, 'r') as f:
            papers = json.load(f)
    except FileNotFoundError:
        print(f"Error: Input file {INPUT_FILE} not found.")
        return

import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

# ... (imports and constants remain the same)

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

def process_paper(paper, rate_limiter, processed_count_lock, stats):
    title = paper.get('title', 'No Title')
    abstract = paper.get('abstract', '')
    
    if not abstract:
        return None

    # Pre-filtering
    if check_blocklist(title, abstract):
        with processed_count_lock:
            stats['skipped'] += 1
            print(f"Skipping '{title}' (Blocklisted)")
        return {
            "original_paper": paper,
            "analysis": {
                "decision": "DISCARD",
                "reason": "Pre-filtered by blocklist keywords",
                "category": "Graphics/Other"
            }
        }

    # Rate limit before API call
    rate_limiter.wait()
    
    with processed_count_lock:
        stats['processed'] += 1
        current_idx = stats['processed']
        print(f"Processing [{current_idx}]: {title}")

    analysis = generate_content(title, abstract)
    
    if analysis:
        with processed_count_lock:
            print(f"  Decision: {analysis.get('decision')} - {analysis.get('category')}")
        return {
            "original_paper": paper,
            "analysis": analysis
        }
    return None

def main():
    parser = argparse.ArgumentParser(description="Filter papers using Gemini API")
    parser.add_argument("--limit", type=int, default=None, help="Limit the number of papers to process")
    parser.add_argument("--threads", type=int, default=16, help="Number of threads")
    parser.add_argument("--rpm", type=int, default=60, help="Requests per minute limit")
    args = parser.parse_args()

    print(f"Loading papers from {INPUT_FILE}...")
    try:
        with open(INPUT_FILE, 'r') as f:
            papers = json.load(f)
    except FileNotFoundError:
        print(f"Error: Input file {INPUT_FILE} not found.")
        return

    if args.limit:
        papers = papers[:args.limit]

    filtered_results = []
    stats = {'processed': 0, 'skipped': 0}
    processed_count_lock = threading.Lock()
    rate_limiter = RateLimiter(args.rpm)
    
    print(f"Processing {len(papers)} papers with {args.threads} threads, RPM limit {args.rpm}...")
    
    try:
        with ThreadPoolExecutor(max_workers=args.threads) as executor:
            futures = [executor.submit(process_paper, paper, rate_limiter, processed_count_lock, stats) for paper in papers]
            
            for future in as_completed(futures):
                result = future.result()
                if result:
                    filtered_results.append(result)
    except KeyboardInterrupt:
        print("\nInterrupted! Saving current results...")
    finally:
        print(f"Saving {len(filtered_results)} results (Processed: {stats['processed']}, Blocklisted: {stats['skipped']}) to {OUTPUT_FILE}...")
        with open(OUTPUT_FILE, 'w') as f:
            json.dump(filtered_results, f, indent=4)
        print("Done.")

if __name__ == "__main__":
    main()
