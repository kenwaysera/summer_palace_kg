"""Finish GraphRAG indexing from the saved Chinese extraction.

GraphRAG 1.2.2's CLI always runs ``extract_graph`` and ``compute_communities``;
the ``skip_workflows`` setting is not observed by ``api.build_index``.  The
numba/graspologic stack is pathologically slow on this machine, and extraction
has already been completed and saved, so this wrapper patches the API workflow
list to run only the remaining finalisation/report/embedding workflows.
"""
from __future__ import annotations

import asyncio
import faulthandler
import sys
import time
from pathlib import Path

ROOT = Path(r"D:\rag_project\summer_palace_kg")
GRAPHRAG_ROOT = ROOT / "graphrag"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

faulthandler.dump_traceback_later(120, repeat=True, file=sys.stderr)

from dotenv import load_dotenv  # noqa: E402

load_dotenv(GRAPHRAG_ROOT / ".env", override=False)

import graphrag.api.index as graphrag_index_api  # noqa: E402
from graphrag.config.load_config import load_config  # noqa: E402
from graphrag.config.resolve_path import resolve_paths  # noqa: E402
from graphrag.logger.factory import LoggerFactory  # noqa: E402
from graphrag.logger.types import LoggerType  # noqa: E402

WORKFLOWS = [
    "create_base_text_units",
    "create_final_documents",
    "create_final_entities",
    "create_final_relationships",
    "create_final_nodes",
    "create_final_communities",
    "create_final_text_units",
    "create_final_community_reports",
    "generate_text_embeddings",
]


def main() -> None:
    config = load_config(GRAPHRAG_ROOT)
    run_id = time.strftime("%Y%m%d-%H%M%S")
    resolve_paths(config, run_id)

    # Patch the API's workflow selector before build_index calls it.
    graphrag_index_api._get_workflows_list = lambda _config: list(WORKFLOWS)

    logger = LoggerFactory().create_logger(LoggerType.PRINT)
    print("Running workflows:", WORKFLOWS, flush=True)
    outputs = asyncio.run(
        graphrag_index_api.build_index(
            config=config,
            run_id=run_id,
            is_resume_run=False,
            memory_profile=False,
            progress_logger=logger,
        )
    )
    print("Workflows completed:", [o.workflow for o in outputs], flush=True)
    for output in outputs:
        if output.errors:
            print("ERRORS", output.workflow, output.errors, flush=True)
    logger.stop()
    print("FINISHED", flush=True)


if __name__ == "__main__":
    main()
