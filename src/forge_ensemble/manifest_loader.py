import json
from pathlib import Path
from PIL import Image

class IncompatibleManifestError(Exception):
    pass

def load_manifest(path_or_dict: Path | dict) -> dict:
    if isinstance(path_or_dict, (str, Path)):
        manifest_path = Path(path_or_dict)
        if not manifest_path.is_file():
            raise FileNotFoundError(f"Manifest file not found: {manifest_path}")
        with open(manifest_path, "r", encoding="utf-8") as f:
            manifest_data = json.load(f)
        base_dir = manifest_path.parent
    else:
        manifest_data = path_or_dict
        base_dir = None

    schema_version = manifest_data.get("manifest_schema_version")
    if schema_version != "0.1":
        raise IncompatibleManifestError(f"Unsupported manifest_schema_version: {schema_version}")
    
    result = manifest_data.get("result")
    if not result:
        raise IncompatibleManifestError("Missing 'result' block in manifest.")

    views = result.get("views", [])
    if len(views) != 6:
        raise IncompatibleManifestError(f"Expected 6 views, got {len(views)}")

    # Load images if a base_dir is available
    images = []
    if base_dir:
        for view in views:
            filename = view.get("filename")
            if not filename:
                raise IncompatibleManifestError("View missing 'filename'")
            img_path = base_dir / filename
            if not img_path.is_file():
                raise FileNotFoundError(f"View image not found: {img_path}")
            # Ensure file exists and is readable, we don't hold the file pointer open
            with Image.open(img_path) as img:
                images.append(img.copy())
    
    return {
        "raw_manifest": manifest_data,
        "result_data": result,
        "images": images
    }
