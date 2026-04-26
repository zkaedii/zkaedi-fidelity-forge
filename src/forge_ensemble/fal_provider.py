import os
import json
import base64
import time
from typing import Union
from pathlib import Path
from io import BytesIO

from .provider import ForgeProvider, ForgeResult, ForgeConfig
from .manifest_loader import load_manifest

class FalApiError(Exception):
    pass

class FalProvider(ForgeProvider):
    @property
    def provider_id(self) -> str:
        return "fal-trellis-v0.1"
    
    def is_available(self) -> bool:
        if os.environ.get("FORGE_ENSEMBLE_CASSETTE_PATH"):
            return True
        return bool(os.environ.get("FAL_KEY"))
        
    def _image_to_data_uri(self, img) -> str:
        buffered = BytesIO()
        img.save(buffered, format="PNG")
        encoded = base64.b64encode(buffered.getvalue()).decode("utf-8")
        return f"data:image/png;base64,{encoded}"

    def reconstruct(self, manifest: Union[Path, dict], config: ForgeConfig) -> ForgeResult:
        import httpx  # Lazy import
        
        if not self.is_available():
            raise RuntimeError("FalProvider is not available (missing FAL_KEY or cassette).")

        loaded = load_manifest(manifest)
        images = loaded["images"]
        if len(images) != 6:
            raise ValueError("FalProvider requires exactly 6 images.")

        image_urls = [self._image_to_data_uri(img) for img in images]

        cassette_path = os.environ.get("FORGE_ENSEMBLE_CASSETTE_PATH")
        if cassette_path:
            return self._run_cassette(cassette_path, config.seed)
        
        return self._run_live(image_urls, config.seed)

    def _run_cassette(self, cassette_path: str, seed: int) -> ForgeResult:
        with open(cassette_path, "r") as f:
            cassette = json.load(f)
            
        submit_res = cassette["submit_response"]
        if submit_res["status_code"] >= 400:
            raise FalApiError(f"HTTP {submit_res['status_code']}: {json.dumps(submit_res['json'])}")

        poll_idx = 0
        while poll_idx < len(cassette["polling_responses"]):
            poll_res = cassette["polling_responses"][poll_idx]
            if poll_res["status_code"] >= 400:
                raise FalApiError(f"Poll Error {poll_res['status_code']}")
            if poll_res["json"].get("status") == "COMPLETED":
                break
            poll_idx += 1

        glb_res = cassette["glb_download_response"]
        if not glb_res or glb_res["status_code"] != 200:
            raise FalApiError("GLB download failed in cassette")

        glb_bytes = base64.b64decode(glb_res["base64_glb_bytes"])

        return ForgeResult(
            glb_bytes=glb_bytes,
            provider_id=self.provider_id,
            seed=seed,
            is_deterministic=False,
            extra={"fal_request_id": submit_res["json"].get("request_id", "cassette-id")}
        )

    def _run_live(self, image_urls: list[str], seed: int) -> ForgeResult:
        import httpx
        api_key = os.environ["FAL_KEY"]
        headers = {
            "Authorization": f"Key {api_key}",
            "Content-Type": "application/json"
        }
        
        submit_url = "https://queue.fal.run/fal-ai/trellis"
        payload = {"image_urls": image_urls}
        
        with httpx.Client(timeout=30.0) as client:
            resp = self._request_with_retry(client, "POST", submit_url, headers=headers, json=payload)
            if resp.status_code >= 400:
                raise FalApiError(f"Submit HTTP {resp.status_code}: {resp.text}")
            
            submit_data = resp.json()
            status_url = submit_data.get("status_url")
            req_id = submit_data.get("request_id")
            if not status_url:
                raise FalApiError("No status_url in response")

            while True:
                poll_resp = self._request_with_retry(client, "GET", status_url, headers=headers)
                if poll_resp.status_code >= 400:
                    raise FalApiError(f"Poll HTTP {poll_resp.status_code}: {poll_resp.text}")
                
                poll_data = poll_resp.json()
                status = poll_data.get("status")
                
                if status == "COMPLETED":
                    break
                elif status in ("IN_QUEUE", "IN_PROGRESS"):
                    time.sleep(2)
                else:
                    raise FalApiError(f"Unexpected fal status: {status}")

            mesh_url = poll_data.get("model_mesh", {}).get("url")
            if not mesh_url:
                response_url = submit_data.get("response_url")
                if response_url:
                    final_resp = self._request_with_retry(client, "GET", response_url, headers=headers)
                    final_data = final_resp.json()
                    mesh_url = final_data.get("model_mesh", {}).get("url")
                
            if not mesh_url:
                raise FalApiError("Could not locate model_mesh URL in final response")

            dl_resp = self._request_with_retry(client, "GET", mesh_url)
            if dl_resp.status_code != 200:
                raise FalApiError(f"GLB Download failed: HTTP {dl_resp.status_code}")
            glb_bytes = dl_resp.content

        return ForgeResult(
            glb_bytes=glb_bytes,
            provider_id=self.provider_id,
            seed=seed,
            is_deterministic=False,
            extra={"fal_request_id": req_id}
        )

    def _request_with_retry(self, client, method: str, url: str, **kwargs):
        import httpx
        retries = 3
        for i in range(retries):
            resp = client.request(method, url, **kwargs)
            if resp.status_code >= 500:
                time.sleep(2 ** i)
                continue
            return resp
        return resp
