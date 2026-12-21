from pathlib import Path
from PIL import Image
from rembg import remove, new_session
import sys

source = Path(sys.argv[1])
target = Path(sys.argv[2])

print("LOADING IS-NET", flush=True)

session = new_session("isnet-general-use")

with Image.open(source) as image:
    result = remove(
        image.convert("RGB"),
        session=session
    )

result.save(target)

print("ALPHA_RECOVERY_COMPLETE", flush=True)
