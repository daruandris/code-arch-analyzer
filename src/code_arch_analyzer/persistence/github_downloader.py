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
                "Érvénytelen GitHub URL formátum. Példa: https://github.com/user/repo"
            )

        owner = match.group(1)
        repo = match.group(2)
        mode = match.group(3)  # tree vagy pull
        ref = match.group(4)  # branch vagy PR szám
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
                        f"A GitHub repository nem található. Lehet, hogy privát a repó, vagy elírtad az URL-t? (Részletek: {e.reason})"
                    ) from e
                elif e.code == 403:
                    raise RuntimeError(
                        f"A GitHub API limitálta a kéréseket (403). Kérlek próbáld újra később! (Részletek: {e.reason})"
                    ) from e
                else:
                    raise
            except urllib.error.URLError as e:
                raise RuntimeError(
                    f"Hálózati hiba: Nem sikerült kapcsolódni a GitHub szervereihez. ({e.reason})"
                ) from e
            except IOError as e:
                raise RuntimeError(
                    f"Fájlírási hiba az ideiglenes mappa használatakor: {e}"
                ) from e

            try:
                with zipfile.ZipFile(zip_path, "r") as zip_ref:
                    zip_ref.extractall(extract_dir)
            except zipfile.BadZipFile as e:
                raise RuntimeError(
                    "A letöltött adat megsérült, vagy  nem érvényes ZIP fájl."
                ) from e
            except Exception as e:
                raise RuntimeError(
                    f"Váratlan hiba a fájlok kicsomagolása során: {e!s}"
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
                            f"A kért almappa '{subfolder_path}' nem található a repóban."
                        )
                    final_source_path = target_path
            except Exception as e:
                raise RuntimeError(
                    f"Nem sikerült beolvasni az ideiglenes fájlokat: {e!s}"
                ) from e

            yield final_source_path
