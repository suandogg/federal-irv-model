"""Run existing candidate and category compilers using pinned 2025 evidence."""
import gzip
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from build_candidate_round_audit import DOP_FILE, build_candidate_round_audit, write_outputs
from build_shadow_category_flows import compile_shadow_category_flows, FLOW_OUTPUT
from build_production_category_evidence import build_production_category_evidence, write_outputs as write_production

ROOT = Path(__file__).resolve().parent

if __name__ == "__main__":
    with TemporaryDirectory() as temporary:
        directory = Path(temporary)
        with gzip.open(ROOT / "data/phase2" / (DOP_FILE + ".gz"), "rb") as source:
            with (directory / DOP_FILE).open("wb") as output:
                shutil.copyfileobj(source, output)
        write_outputs(*build_candidate_round_audit(directory))
        flows, _, _, _ = compile_shadow_category_flows(directory)
        flows.to_csv(FLOW_OUTPUT, index=False)
        write_production(*build_production_category_evidence(FLOW_OUTPUT))
