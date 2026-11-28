import hashlib
import json
import sys
from pathlib import Path

sys.path[:0] = ['src', 'tools']
import aoci_selfhost as sh

sh.ENV["BOBANANA6_TIMEOUT_S"] = "600"

files = sorted(Path('src/bobanana6/services').glob('*.py'))
candidates = [
    {
        "path": path.as_posix(),
        "object_ref": f"code:{path.as_posix()}",
        "source_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }
    for path in files
]
batch = {
    "authoring_batch": {
        "batch_identity": "services-probe",
        "included": len(candidates),
        "remaining": 0,
        "total_targets": len(candidates),
    },
    "candidates": candidates,
}
batch_path = (Path.cwd() / '_run/services-batch.json').resolve()
batch_path.write_text(json.dumps(batch, ensure_ascii=False, indent=2), encoding='utf-8')
sh.BATCH_FILE = batch_path
sh.RUNS = (Path.cwd() / '_run/services-runs').resolve()
reading = sh.process_batch(1, chars=20000, files=5, dry_run=True, batch_override=batch, frame_enabled=True)
print("SERVICES_READING")
print(json.dumps({k: reading.get(k) for k in (
    "batch", "included", "accepted", "chunks", "requests", "wall_s", "frame", "normalized"
)}, ensure_ascii=False, indent=2))
