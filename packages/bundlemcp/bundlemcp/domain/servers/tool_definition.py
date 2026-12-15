from typing import Any, Protocol

from pydantic import BaseModel, ConfigDict, Field


class _Defined(Protocol):
    title: str | None
    description: str | None
    input_schema: dict[str, Any]
    output_schema: dict[str, Any] | None
    annotations: dict[str, Any] | None


class ToolDefinition(BaseModel):
    """What an upstream says about one tool: the part a client is shown and a model reads."""

    model_config = ConfigDict(frozen=True)

    title: str | None = Field(default=None, description="Display title")
    description: str | None = Field(default=None, description="Description")
    input_schema: dict[str, Any] = Field(
        default_factory=dict, description="JSON Schema of the arguments"
    )
    output_schema: dict[str, Any] | None = Field(
        default=None, description="JSON Schema of the structured result, when declared"
    )
    annotations: dict[str, Any] | None = Field(default=None, description="MCP tool annotations")

    @classmethod
    def of(cls, source: _Defined) -> ToolDefinition:
        """The definition a cached tool or a probed tool carries."""
        return cls(
            title=source.title,
            description=source.description,
            input_schema=source.input_schema,
            output_schema=source.output_schema,
            annotations=source.annotations,
        )
