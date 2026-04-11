class AnalysisError(RuntimeError):
    def __init__(
        self,
        subsystem: str,
        message: str,
        *,
        stage: str | None = None,
        details: str | None = None,
    ):
        super().__init__(message)
        self.subsystem = subsystem
        self.stage = stage
        self.details = details or ""

    def to_dict(self) -> dict:
        return {
            "subsystem": self.subsystem,
            "stage": self.stage,
            "message": str(self),
            "details": self.details,
        }
