import urllib.request
import zipfile
import tempfile
import os
import re
from contextlib import contextmanager


class GithubDownloader:
    @contextmanager
    def download_repo(self, url: str):
        match = re.search(r"github\.com/([^/]+)/([^/.]+)", url)
        if not match:
            raise ValueError("Érvénytelen GitHub URL formátum.")

        owner, repo = match.groups()
        api_url = f"https://api.github.com/repos/{owner}/{repo}/zipball"

        with tempfile.TemporaryDirectory() as temp_dir:
            zip_path = os.path.join(temp_dir, "repo.zip")
            extract_dir = os.path.join(temp_dir, "extracted")
            os.makedirs(extract_dir, exist_ok=True)

            try:
                req = urllib.request.Request(
                    api_url, headers={"User-Agent": "CodeArchAnalyzer"}
                )
                with (
                    urllib.request.urlopen(req) as response,
                    open(zip_path, "wb") as out_file,
                ):
                    out_file.write(response.read())

                with zipfile.ZipFile(zip_path, "r") as zip_ref:
                    zip_ref.extractall(extract_dir)

                extracted_items = os.listdir(extract_dir)
                if len(extracted_items) == 1 and os.path.isdir(
                    os.path.join(extract_dir, extracted_items[0])
                ):
                    final_source_path = os.path.join(extract_dir, extracted_items[0])
                else:
                    final_source_path = extract_dir

                yield final_source_path

            except Exception as e:
                raise RuntimeError(
                    f"Nem sikerült a letöltés vagy kicsomagolás: {str(e)}"
                )
