from __future__ import annotations

from requests.exceptions import ConnectionError, Timeout
from huggingface_hub import HfApi
from huggingface_hub.utils import (
    GatedRepoError,
    HfHubHTTPError,
    RepositoryNotFoundError,
)

MODEL_ID = "sd2-community/stable-diffusion-2-1"
MODEL_REVISION = "bb2154823665391b4fb29b0b9cf82a198964ee05"


def main() -> int:
    api = HfApi()
    try:
        info = api.model_info(
            MODEL_ID,
            revision=MODEL_REVISION,
            files_metadata=True,
            token=False,
            timeout=60,
        )
    except GatedRepoError:
        print("MODEL_PERMISSION: model is gated or requires access approval")
        return 3
    except RepositoryNotFoundError:
        print("MODEL_PERMISSION: model unavailable or hidden by access policy")
        return 3
    except (ConnectionError, Timeout):
        print("CONNECTIVITY: unavailable during public-model check")
        return 4
    except HfHubHTTPError as exc:
        status = exc.response.status_code if exc.response is not None else None
        if status in (401, 403):
            print(f"MODEL_PERMISSION: public access denied (HTTP {status})")
            return 3
        print(f"MODEL_CHECK: failed (HTTP {status})")
        return 4

    print("AUTHENTICATION: not required (anonymous request)")
    if info.private or info.gated:
        print("MODEL_PERMISSION: configured model is not public")
        return 3

    print("MODEL_PERMISSION: public access confirmed")
    print(f"MODEL_ID: {MODEL_ID}")
    print(f"MODEL_REVISION: {info.sha}")
    license_name = getattr(info.card_data, "license", None) if info.card_data else None
    print(f"MODEL_LICENSE: {license_name or 'not declared in card metadata'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
