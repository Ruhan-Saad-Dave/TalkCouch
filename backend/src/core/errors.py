"""Framework-agnostic domain exceptions shared by REST API and MCP server."""


class DomainError(Exception):
    def __init__(self, detail: str, status_code: int = 500):
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


class MissingApiKeyError(DomainError):
    def __init__(
        self,
        detail: str = "No API key provided. Please add your Google Gemini API key on the Settings page.",
    ):
        super().__init__(detail=detail, status_code=401)


class InvalidApiKeyError(DomainError):
    def __init__(
        self,
        detail: str = "Invalid Google Gemini API key. Please check your key on the Settings page.",
    ):
        super().__init__(detail=detail, status_code=401)


class RateLimitError(DomainError):
    def __init__(
        self,
        detail: str = "The AI model is currently overloaded or rate-limited. Please try again later.",
    ):
        super().__init__(detail=detail, status_code=503)


class AudioValidationError(DomainError):
    def __init__(self, detail: str, status_code: int = 400):
        super().__init__(detail=detail, status_code=status_code)


class PromptGuardError(DomainError):
    def __init__(self, detail: str, status_code: int = 400):
        super().__init__(detail=detail, status_code=status_code)


class UpstreamServiceError(DomainError):
    def __init__(self, detail: str, status_code: int = 503):
        super().__init__(detail=detail, status_code=status_code)
