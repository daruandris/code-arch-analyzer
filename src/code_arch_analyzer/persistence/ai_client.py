import os
from abc import ABC, abstractmethod
from google import genai
from google.genai import types

from code_arch_analyzer.persistence.file_system import FileSystem


class BaseAIClient(ABC):
    def __init__(self, file_system: FileSystem):
        self._file_system = file_system

    @abstractmethod
    def start_chat_session(self, system_prompt: str, project_path: str):
        """Elindít egy állapottartó beszélgetést."""
        pass

    @abstractmethod
    def send_message(self, session, user_prompt: str) -> str:
        """Üzenetet küld az aktív beszélgetésbe, megőrizve a kontextust."""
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

    def _get_read_file_tool(self, project_path: str):
        """Létrehoz egy eszközt, amit a Gemini futtatni tud a fájlok beolvasására."""

        def read_file(file_path: str) -> str:
            """Reads the content of a file from the project."""
            self.current_calls += 1
            if self.current_calls > self.max_tool_calls:
                return "Error: Maximum tool call limit reached to save tokens."
            full_path = self._file_system.join_path(project_path, file_path)
            print(
                f"[AI AGENT - Gemini] 📈 Fájl kontextushoz adva ({self.current_calls}): {full_path}"
            )
            content = self._file_system.read_file(full_path)
            return (
                content if content else f"Error: File not found or empty: {full_path}"
            )

        return read_file

    def start_chat_session(self, system_prompt: str, project_path: str):
        config = types.GenerateContentConfig(
            system_instruction=system_prompt,
            tools=[self._get_read_file_tool(project_path)],
            temperature=0.0,  # Determinisztikus működés
        )
        # Ez a chat objektum fog emlékezni az előző kérésekre!
        return self.client.chats.create(model=self.model_name, config=config)

    def send_message(self, session, user_prompt: str) -> str:
        self.current_calls = 0  # Tool hívások nullázása körönként

        response = session.send_message(user_prompt)
        text_response = response.text.strip()

        # Tisztítjuk a JSON markdown formázást
        if text_response.startswith("```json"):
            text_response = text_response[7:]
        if text_response.endswith("```"):
            text_response = text_response[:-3]

        return text_response.strip()
