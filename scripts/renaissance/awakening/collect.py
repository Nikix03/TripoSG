"""Build a local, path-free validation record after Blender, tests and Unity Play."""
import hashlib
import json
from pathlib import Path
import re
import sys

from PIL import Image


def read_log(path):
    raw = path.read_bytes()
    return raw.decode("utf-16" if raw.startswith(b"\xff\xfe") else "utf-8", errors="replace")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path):
    return json.loads(path.read_text(encoding="utf8"))


def check_images(paths):
    seen = set()
    for path in paths:
        with Image.open(path) as image:
            image.verify()
        seen.add(digest(path))
    assert len(seen)==len(paths)


def collect(stage, delivery, suite, memory, source):
    report = load(stage/"verified.json")
    review = load(stage/"final_review.json")
    audit = load(stage/"Mesh_Audit.json")
    refs = load(stage/"Facial_Reference_Analysis.json")
    assert len(refs["crops"])==14 and all(v["matches_sheet"] for v in refs["crops"].values())
    assert len(audit)==151 and not any(v["inside"] for v in review["contacts"].values())
    for names in [("A_Soft","B_Premium","C_Divine"), ("Shader1","Shader2","Shader3","Shader4")]:
        check_images([stage/(name+".png") for name in names])
    tests = read_log(suite)
    match = re.search(r"Ran (\d+) tests in ([\d.]+)s\s+OK\s*$",tests)
    assert match
    values = [int(v) for v in read_log(memory).split()]
    report.update(review)
    report.update(
        baseline_sha256=digest(source),
        tests=dict(passed=int(match[1]),seconds=float(match[2])),
        source_meshes=len(audit),source_vertices=sum(item["vertices"] for item in audit.values()),
        source_open_meshes=sum(item["boundary_edges"]>0 for item in audit.values()),
        source_edges_over_two=sum(item["nonmanifold_over_two"] for item in audit.values()),
        reference_matches=len(refs["crops"]),renderer="Cycles OptiX",
        render_seconds=round(sum(r["seconds"] for r in review["renders"].values()),3),
        global_vram_mib=dict(peak=max(values),min=min(values),samples=len(values),approx_period_ms=500),
        contact_tolerance_mm=.01,rig=False,distribution_approved=False,art_016_approved=False,
        limitations=["vertex samples in rest pose only","no rig or visemes","static exchange meshes",
                     "UV gaze on curved apertures","approval and licensing pending"])
    log = read_log(delivery/"finalplay.log")
    assert "REVIEW_PLAY_OK" in log and "REVIEW_GEOMETRY 162 VC 74" in log
    project = delivery/"Unity016"
    assert "Assets/Review016.unity" in read_log(project/"Library/LastSceneManagerSetup.txt")
    assert digest(project/"Assets/Niki_Anime_Final.fbx")==digest(stage/"Niki_Anime_Final.fbx")
    renders = sorted(delivery.glob("Unity_*.png"))
    assert len(renders)==13
    check_images([delivery/f"Unity_Style{i}.png" for i in range(1,5)])
    check_images([delivery/"Unity_Face.png",delivery/"Unity_Gaze.png"])
    report["unity"] = dict(version=read_log(project/"ProjectSettings/ProjectVersion.txt").splitlines()[0],
                           scene="Unity016/Assets/Review016.unity",renderers=162,vc=74,
                           play="8 views, 4 profiles, gaze, orbit, zoom",
                           captures=[p.name for p in renders])
    files = [stage/(s+".png") for s in review["renders"]]+renders
    files.extend(sorted(stage.glob("Textures_HD/*/*.png")))
    assert len(files)==44
    for file in files:
        with Image.open(file) as im:
            if file.parent.name in ("1024","2048"):
                assert im.size==(int(file.parent.name),)*2
            if file.stem in review["renders"]:
                params = review["renders"][file.stem]
                assert im.size==(params["width"],params["height"])
            im.verify()
    files.extend(stage.glob("Niki_*"))
    files.extend([stage/"Facial_Reference_Analysis.json",stage/"Mesh_Audit.json",project/"Assets/Review016.unity"])
    report["sha256"] = {path.relative_to(stage if stage in path.parents else delivery).as_posix():
                        digest(path) for path in files}
    (stage/"Validation_016.json").write_text(json.dumps(report,indent=2),encoding="utf8")


if __name__=="__main__":
    collect(*map(Path,sys.argv[1:]))
