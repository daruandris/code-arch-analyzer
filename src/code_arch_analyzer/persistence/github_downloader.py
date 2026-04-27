import urllib.request
import urllib.error
import zipfile
import tempfile
import os
import re
from contextlib import contextmanager


class GithubDownloader:
    @contextmanager
    def download_repo(self, url: str):
        match = re.search(
            r"github\.com/([^/]+)/([^/]+)(?:/(tree|pull)/([^/]+)(?:/(.*))?)?",
            url,
        )
        if not match:
            raise ValueError(
                "Invalid github url. Its need to be like this: https://github.com/user/repo"
            )

        owner = match.group(1)
        repo = match.group(2)
        mode = match.group(3)  # tree or pull
        ref = match.group(4)  # branch or PR
        subfolder_path = match.group(5)

        if mode == "pull":
            api_url = (
                f"https://api.github.com/repos/{owner}/{repo}/zipball/pull/{ref}/head"
            )
        elif mode == "tree" and ref:
            api_url = f"https://api.github.com/repos/{owner}/{repo}/zipball/{ref}"
        else:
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

            except urllib.error.HTTPError as e:
                if e.code == 404:
                    raise ValueError(
                        f"No github rep was found, the url is incorrects, or the repo is private (details: {e.reason})"
                    ) from e
                elif e.code == 403:
                    raise RuntimeError(
                        f"A GitHub API limited the requests. (Details: {e.reason})"
                    ) from e
                else:
                    raise
            except urllib.error.URLError as e:
                raise RuntimeError(
                    f"Network issue: cannot connect to github ({e.reason})"
                ) from e
            except IOError as e:
                raise RuntimeError(
                    f"Error writing files, using the temp folder: {e}"
                ) from e

            try:
                with zipfile.ZipFile(zip_path, "r") as zip_ref:
                    zip_ref.extractall(extract_dir)
            except zipfile.BadZipFile as e:
                raise RuntimeError(
                    "Zip is damaged, or incorrect."
                ) from e
            except Exception as e:
                raise RuntimeError(
                    f"Error unzipping the files: {e!s}"
                ) from e

            try:
                extracted_items = os.listdir(extract_dir)
                if len(extracted_items) == 1 and os.path.isdir(
                    os.path.join(extract_dir, extracted_items[0])
                ):
                    final_source_path = os.path.join(extract_dir, extracted_items[0])
                else:
                    final_source_path = extract_dir

                if subfolder_path:
                    target_path = os.path.join(
                        final_source_path, os.path.normpath(subfolder_path)
                    )
                    if not os.path.exists(target_path):
                        raise ValueError(
                            f"The folder '{subfolder_path}' cannot be found in the repo."
                        )
                    final_source_path = target_path
            except Exception as e:
                raise RuntimeError(
                    f"Cannot read temporary files: {e!s}"
                ) from e

            yield final_source_path
