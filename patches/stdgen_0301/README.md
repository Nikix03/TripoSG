# AETHRYX 030.1 - StdGEN First Life

Validated A-pose, multiview and 3D reconstruction.

Four GLB, OBJ and rotation videos were recovered.
SDPA worked on RTX 5070 with PyTorch CUDA 12.8.
Windows reported GPU timeout events 141 and 117.
The safe reconstruction mode requires runtime validation.

Restore against the StdGEN commit in manifest.json.
Apply stdgen_compatibility.patch from the StdGEN root.
Copy infer_slrm.py to infer_slrm_safe_0301.py.
Apply stability_guardian.patch from the StdGEN root.
Copy the SDPA runner to AETHRYX_FirstLife.

Model weights and auxiliary dependency folders are excluded.
Local modifications inside installed dependencies may require separate restoration.
