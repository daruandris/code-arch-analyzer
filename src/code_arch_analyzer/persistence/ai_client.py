import os
from abc import ABC, abstractmethod
from google import genai
from google.genai import types

from code_arch_analyzer.persistence.file_system import FileSystem


class BaseAIClient(ABC):
    def __init__(self, file_system: FileSystem):
        self._file_system = file_system

    @abstractmethod
    def discover_edges(
        self, system_prompt: str, user_prompt: str, project_path: str
    ) -> str:
        pass


class GeminiClient(BaseAIClient):
    def __init__(
        self,
        file_system: FileSystem,
        model_name: str = "gemini-2.5-flash",
        api_key: str = "",
    ):
        super().__init__(file_system)

        resolved_api_key = (
            api_key
            or os.environ.get("GEMINI_API_KEY")
            or os.environ.get("GOOGLE_API_KEY")
        )
        if not resolved_api_key:
            raise ValueError(
                "Az API kulcs nincs megadva, és a környezeti változókban sem található!"
            )

        self.client = genai.Client(api_key=resolved_api_key)
        self.model_name = model_name

        self.max_tool_calls = 10
        self.current_calls = 0

    def discover_edges(
        self, system_prompt: str, user_prompt: str, project_path: str
    ) -> str:
        self.current_calls = 0

        initial_chars = len(system_prompt) + len(user_prompt)
        initial_tokens = initial_chars // 4
        total_chars_sent = initial_chars
        total_tokens_sent = initial_tokens
        print(
            f"[AI AGENT] Kezdeti prompt mérete: {initial_chars} karakter (becsült: ~{initial_tokens} token)"
        )

        def read_file(path: str) -> str:
            nonlocal total_chars_sent, total_tokens_sent
            if self.current_calls >= self.max_tool_calls:
                print(
                    f"[AI AGENT] Elérte a limitet ({self.max_tool_calls}). Fájl megtagadva: {path}"
                )
                return "ERROR: Tool call limit reached. You must stop reading files and output the final JSON immediately."
            self.current_calls += 1
            full_path = self._file_system.join_path(project_path, path)
            print(
                f"[AI AGENT - Gemini] Fájl beolvasása folyamatban ({self.current_calls}/{self.max_tool_calls}): {full_path}"
            )
            content = self._file_system.read_file(full_path)
            if not content:
                return f"Error: File not found or empty at path: {full_path}"
            # max_chars = 15000
            # if len(content) > max_chars:
            # print("[FILE TRUNCATED DUE TO LENGTH LIMIT TO SAVE TOKENS]")
            # content = content[:max_chars] + "\n\n... [FILE TRUNCATED DUE TO LENGTH LIMIT TO SAVE TOKENS]"
            file_chars = len(content)
            file_tokens = file_chars // 4
            total_chars_sent += file_chars
            total_tokens_sent += file_tokens

            print(
                f"[AI AGENT - Gemini] 📈 Fájl kontextushoz adva: +{file_chars} karakter (~{file_tokens} token)"
            )
            return content

        config = types.GenerateContentConfig(
            system_instruction=system_prompt,
            tools=[read_file],
            temperature=0.0,  # Alacsony, hogy minél determinisztikusabb legyen a JSON generálás
        )

        chat = self.client.chats.create(model=self.model_name, config=config)

        response = chat.send_message(user_prompt)

        text_response = response.text.strip()
        if text_response.startswith("```json"):
            text_response = text_response[7:]
        if text_response.endswith("```"):
            text_response = text_response[:-3]

        return text_response.strip()
