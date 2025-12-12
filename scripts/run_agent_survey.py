import argparse
import sys
import os

# Ensure the project root is in sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from scripts.multi_agent.orchestrator import SurveyOrchestrator

def main():
    parser = argparse.ArgumentParser(description="Run Multi-Agent Survey System")
    parser.add_argument("--query", type=str, required=True, help="The research query")
    parser.add_argument("--output", type=str, default="survey_report.md", help="Output file path")
    
    args = parser.parse_args()
    
    orchestrator = SurveyOrchestrator()
    report = orchestrator.run(args.query)
    
    with open(args.output, "w") as f:
        f.write(report)
        
    print(f"\nSurvey written to {args.output}")

if __name__ == "__main__":
    main()
