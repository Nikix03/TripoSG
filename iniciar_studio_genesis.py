"""Inicio optativo de Studio con una instalación de confianza de KIRIA."""
from argparse import ArgumentParser
import os
from pathlib import Path
import sys
from threading import Event


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("kiria",type=Path)
    parser.add_argument("--python",type=Path,default=Path(sys.executable))
    parser.add_argument("--assets",type=Path)
    parser.add_argument("--probe",action="store_true")
    args=parser.parse_args()
    os.environ["AETHRYX_GENESIS_ROOT"]=str(args.kiria.resolve(strict=True))
    os.environ["AETHRYX_GENESIS_PYTHON"]=str(args.python.resolve(strict=True))
    if args.assets:
        assets=args.assets.resolve(strict=True)
        os.environ["KIRIA_ASSETS"]=str(assets)
        config=assets/"runtime-path.txt"
        if config.is_file():
            runtime=Path(config.read_text("utf-8-sig").strip())
            if runtime.is_absolute():
                os.environ["AETHRYX_KIRIA_RUNTIME"]=str(runtime/"external/kiria-runtime")
    from aethryx_genesis import call,configured
    configured()
    if args.probe:
        result=call(dict(tool="status"),Event())
        print("Genesis v1 · habilidades",result["stored"],"· contratos",result["contracts"])
    else:
        from app import main as studio
        studio()


if __name__=="__main__":
    main()
