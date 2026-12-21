from pydantic import BaseModel, Field, HttpUrl


class URLRequest(BaseModel):
    url: HttpUrl
    alias: str | None = Field(default=None, pattern=r"^[a-zA-Z0-9_-]{3,32}$")
    expires_in_seconds: int | None = Field(default=None, ge=1, le=31536000)
