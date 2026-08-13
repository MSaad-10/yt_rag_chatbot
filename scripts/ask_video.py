import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from src.youtube_rag.generation import answer_question

parser = argparse.ArgumentParser(description="Ask a question about a YouTube transcript.")
parser.add_argument("video_id")
parser.add_argument("question")
parser.add_argument("--k", type=int, default=4)
args = parser.parse_args()
answer, sources = answer_question(args.video_id, args.question, args.k)
print(f"\nAnswer:\n{answer}\n\nSources:\n" + "\n".join(f"- {source}" for source in sources))
