from pydantic import BaseModel, Field


class IssuerUserCount(BaseModel):
    """How many users came from one identity provider."""

    issuer: str = Field(description="Issuer of the identity provider")
    users: int = Field(ge=1, description="Number of users provisioned from it")
