import requests
import json

def get_openalex_abstract(title):
    url = f"https://api.openalex.org/works?search={title}&per-page=1"
    try:
        response = requests.get(url, timeout=10)
        data = response.json()
        if data['results']:
            result = data['results'][0]
            print("OpenAlex Keys:", result.keys())
            if 'abstract_inverted_index' in result:
                print("OpenAlex has abstract_inverted_index")
                return result['abstract_inverted_index']
            else:
                print("OpenAlex NO abstract_inverted_index")
    except Exception as e:
        print(f"OpenAlex Error: {e}")

def get_semanticscholar_abstract(title):
    url = f"https://api.semanticscholar.org/graph/v1/paper/search?query={title}&limit=1&fields=abstract"
    try:
        response = requests.get(url, timeout=10)
        data = response.json()
        if data['data']:
            print("Semantic Scholar Abstract:", data['data'][0].get('abstract')[:100] + "...")
        else:
            print("Semantic Scholar NO data")
    except Exception as e:
        print(f"Semantic Scholar Error: {e}")

title = "Semantics-Aware Avatar Locomotion Adaption for Indoor Cross-Scene AR Telepresence"
print(f"Testing for: {title}")
idx = get_openalex_abstract(title)
if idx:
    # Reconstruct
    abstract_words = {}
    for word, positions in idx.items():
        for pos in positions:
            abstract_words[pos] = word
    full_abstract = " ".join([abstract_words[i] for i in sorted(abstract_words.keys())])
    print("Reconstructed OpenAlex Abstract:", full_abstract[:100] + "...")

print("-" * 20)
get_semanticscholar_abstract(title)
