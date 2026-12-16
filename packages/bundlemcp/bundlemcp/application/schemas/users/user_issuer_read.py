from pydantic import BaseModel, Field


class UserIssuerRead(BaseModel):
    """An identity provider users signed in with, and how many of them."""

    issuer: str = Field(description="Issuer of the identity provider")
    users: int = Field(ge=1, description="Number of users provisioned from it")
