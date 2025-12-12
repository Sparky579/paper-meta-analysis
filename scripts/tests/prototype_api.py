import requests
import time

def test_semantic_scholar(title):
    print(f"Testing Semantic Scholar for: {title}")
    url = f"https://api.semanticscholar.org/graph/v1/paper/search?query={title}&limit=1&fields=title,authors,venue,year,externalIds"
    try:
        response = requests.get(url, timeout=10)
        if response.status_code == 200:
            data = response.json()
            if data['data']:
                print("Semantic Scholar: Found")
                print(data['data'][0])
            else:
                print("Semantic Scholar: Not Found")
        else:
            print(f"Semantic Scholar Error: {response.status_code}")
    except Exception as e:
        print(f"Semantic Scholar Exception: {e}")

def test_openalex(title):
    print(f"Testing OpenAlex for: {title}")
    url = f"https://api.openalex.org/works?search={title}&per-page=1"
    try:
        response = requests.get(url, timeout=10)
        if response.status_code == 200:
            data = response.json()
            if data['results']:
                print("OpenAlex: Found")
                print(data['results'][0]['title'])
                print(data['results'][0].get('doi'))
            else:
                print("OpenAlex: Not Found")
        else:
            print(f"OpenAlex Error: {response.status_code}")
    except Exception as e:
        print(f"OpenAlex Exception: {e}")

if __name__ == "__main__":
    title = "Semantics-Aware Avatar Locomotion Adaption for Indoor Cross-Scene AR Telepresence"
    test_semantic_scholar(title)
    print("-" * 20)
    test_openalex(title)
