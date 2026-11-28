import json, sys
sys.path[:0] = ['src', 'tools']
import aoci_selfhost as sh
# The local gateway sometimes takes >200s for a long prompt; this is an
# operational override for this one run, not a new default.
sh.ENV["BOBANANA6_TIMEOUT_S"] = "600"
frame = sh.run_frame_stage(candidates=[{"path": "aoci.meta.txt", "object_ref": "code:aoci.meta.txt"}])
print("FRAME_JSON_BEGIN")
print(json.dumps(frame, ensure_ascii=False, indent=2))
print("FRAME_JSON_END")
