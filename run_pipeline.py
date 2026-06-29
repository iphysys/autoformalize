"""Run the Stage 1 autoformalization pipeline from a file path."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import List

sys.path.insert(0, str(Path(__file__).parent))

from stage1.pipeline import Stage1Pipeline
from stage1.config import Config
from stage1.models import NuclearObligation


def run(input_path: str, output_path: str, spacy_model: str = "en_core_web_sm") -> List[NuclearObligation]:
    """
    Decompose NL requirements from *input_path* into nuclear obligations
    and write results as JSON to *output_path*.

    Parameters
    ----------
    input_path  : path to a .txt file with one requirement per line
    output_path : path for the JSON output file
    spacy_model : spaCy model name (default: en_core_web_sm)

    Returns
    -------
    List of NuclearObligation objects
    """
    input_file = Path(input_path)
    if not input_file.exists():
        raise FileNotFoundError(f"Input file not found: {input_file}")

    text = input_file.read_text(encoding="utf-8")
    config = Config(spacy_model=spacy_model)

    print(f"Loading pipeline (model: {config.spacy_model})...")
    t0 = time.time()
    pipeline = Stage1Pipeline(config)

    print("Running decomposition...")
    obligations = pipeline.run_and_export(text, output_path)
    elapsed = time.time() - t0

    sentence_count = len([l for l in text.strip().splitlines() if l.strip()])
    flag_count = sum(1 for o in obligations if o.quality_flags)

    print(f"\nResults:")
    print(f"  Input lines  : {sentence_count}")
    print(f"  Obligations  : {len(obligations)}")
    print(f"  Flagged      : {flag_count}")
    print(f"  Clean        : {len(obligations) - flag_count}")
    print(f"  Elapsed      : {elapsed:.2f}s")
    print(f"  Output       : {output_path}")

    return obligations


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Stage 1: NL requirements → nuclear obligations")
    parser.add_argument("--input", required=True, help="Path to input .txt file")
    parser.add_argument("--output", required=True, help="Path for JSON output")
    parser.add_argument("--spacy-model", default="en_core_web_sm", help="spaCy model name")
    args = parser.parse_args()

    run(args.input, args.output, spacy_model=args.spacy_model)
