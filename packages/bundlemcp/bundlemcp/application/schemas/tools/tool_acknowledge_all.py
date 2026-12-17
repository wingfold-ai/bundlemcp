from pydantic import BaseModel, Field, field_validator


class ToolVersionRef(BaseModel):
    """One tool of the server, at the version of its definition the caller reviewed."""

    name: str = Field(min_length=1, description="The tool's name as the upstream lists it")
    version: int = Field(
        ge=1, description="The version of the definition the caller reviewed and approves"
    )


class ToolAcknowledgeAll(BaseModel):
    """Changed tools of one server to approve together: all of them, or none."""

    tools: list[ToolVersionRef] = Field(
        min_length=1,
        max_length=500,
        description="The tools to approve, each at the version the caller reviewed. If any "
        "of them does not exist or has changed again since, nothing is approved",
    )

    @field_validator("tools")
    @classmethod
    def _unique_names(cls, tools: list[ToolVersionRef]) -> list[ToolVersionRef]:
        names = [t.name for t in tools]
        if len(set(names)) != len(names):
            raise ValueError("each tool may be named once")
        return tools
