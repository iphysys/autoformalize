#!/usr/bin/env python3
"""CLI entry point for Stage 1 pipeline."""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from stage1.pipeline import Stage1Pipeline
from stage1.config import Config


def main():
    parser = argparse.ArgumentParser(
        description="Stage 1: Decompose NL requirements into nuclear obligations"
    )
    parser.add_argument("--input", required=True, help="Path to input text file")
    parser.add_argument("--output", required=True, help="Path for JSON output")
    parser.add_argument("--spacy-model", default="en_core_web_sm",
                        help="spaCy model name (default: en_core_web_sm)")
    parser.add_argument("--use-srl", action="store_true",
                        help="Enable AllenNLP SRL refinement (requires GPU)")
    args = parser.parse_args()

    input_path = Path(args.input)
    if not input_path.exists():
        print(f"Error: input file not found: {input_path}", file=sys.stderr)
        sys.exit(1)

    text = input_path.read_text(encoding="utf-8")

    config = Config(spacy_model=args.spacy_model, use_srl=args.use_srl)

    print(f"Loading pipeline (model: {config.spacy_model})...")
    t0 = time.time()
    pipeline = Stage1Pipeline(config)

    print("Running decomposition...")
    obligations = pipeline.run_and_export(text, args.output)
    elapsed = time.time() - t0

    sentence_count = len(text.strip().splitlines())
    flag_count = sum(1 for o in obligations if o.quality_flags)
    print(f"\nResults:")
    print(f"  Input lines  : {sentence_count}")
    print(f"  Obligations  : {len(obligations)}")
    print(f"  Flagged      : {flag_count}")
    print(f"  Clean        : {len(obligations) - flag_count}")
    print(f"  Elapsed      : {elapsed:.2f}s")
    print(f"  Output       : {args.output}")


if __name__ == "__main__":
    main()
