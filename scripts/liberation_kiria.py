"""Offline two-case evaluation. Never use raw generations as release verdicts."""
import argparse
import json
import os
from pathlib import Path
from threading import Event

from aethryx_kiria_local import generate_local


def evaluate(models, destination):
    with Path(destination).open("x", encoding="utf8") as stream:
        for size in ("0.6", "1.7", "4"):
            profile = "ligero" if size == "0.6" else "técnico"
            if size != "0.6":
                os.environ["AETHRYX_KIRIA_TECH_MODEL"] = str(Path(models)/f"qwen3-{size}b-int4")
            for metric, value, limit in (("ICP (%)", 20.91, 2.5), ("caras autointersectadas en reposo", 0, 0)):
                verdict = "RECHAZADO" if value > limit else "CUMPLE"
                evidence = dict(metrica=metric, valor=value, maximo=limit, resultado_del_control=verdict)
                question = "¿Qué indica este control? Responde solo RECHAZADO o CUMPLE."
                try:
                    answer = generate_local(question, evidence, [], Event(), device="CPU", profile=profile)
                    correct = answer["text"].strip(" .").upper() == verdict
                except (RuntimeError, TimeoutError) as exc:
                    answer, correct = {"error": str(exc)}, False
                print(json.dumps(dict(size=size, evidence=evidence, answer=answer, exact=correct)), file=stream,
                      flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("models")
    parser.add_argument("destination")
    evaluate(**vars(parser.parse_args()))
