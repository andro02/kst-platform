"""Description and validation of analysis parameters.

Every parameter an analysis accepts is described once: type, default,
allowed values and meaning. The same description is used to check
parameters before running, to build a form in the interface, and as JSON
Schema for the MCP description of the analysis.
"""

from __future__ import annotations

from dataclasses import dataclass, field

_JSON_TYPES = {"integer": int, "number": (int, float), "string": str, "boolean": bool}


class ParameterError(ValueError):
    """Raised when parameters do not match an analysis' description."""


@dataclass(frozen=True)
class Choice:
    value: object
    label: str


@dataclass(frozen=True)
class Parameter:
    name: str
    type: str  # "integer", "number", "string" or "boolean"
    description: str
    default: object = None
    choices: tuple[Choice, ...] = ()
    minimum: float | None = None
    maximum: float | None = None
    required: bool = field(default=False)

    def __post_init__(self) -> None:
        if self.type not in _JSON_TYPES:
            raise ValueError(f"Parameter {self.name}: unknown type '{self.type}'.")
        if self.default is not None:
            self.check(self.default)

    def check(self, value: object) -> None:
        """Raise ParameterError if `value` is not allowed for this parameter."""
        expected = _JSON_TYPES[self.type]
        # bool is a subclass of int in Python; do not accept True as an integer.
        if not isinstance(value, expected) or (isinstance(value, bool) and self.type != "boolean"):
            raise ParameterError(f"Parameter '{self.name}' must be of type {self.type}, got {value!r}.")
        if self.choices and value not in [choice.value for choice in self.choices]:
            allowed = ", ".join(repr(choice.value) for choice in self.choices)
            raise ParameterError(f"Parameter '{self.name}' must be one of {allowed}, got {value!r}.")
        if self.minimum is not None and value < self.minimum:
            raise ParameterError(f"Parameter '{self.name}' must be at least {self.minimum}, got {value!r}.")
        if self.maximum is not None and value > self.maximum:
            raise ParameterError(f"Parameter '{self.name}' must be at most {self.maximum}, got {value!r}.")

    def json_schema(self) -> dict:
        schema: dict = {"type": self.type, "description": self.description}
        if self.default is not None:
            schema["default"] = self.default
        if self.choices:
            schema["enum"] = [choice.value for choice in self.choices]
            schema["description"] += " " + "; ".join(f"{c.value} = {c.label}" for c in self.choices) + "."
        if self.minimum is not None:
            schema["minimum"] = self.minimum
        if self.maximum is not None:
            schema["maximum"] = self.maximum
        return schema

    def describe(self) -> dict:
        return {
            "name": self.name,
            "type": self.type,
            "description": self.description,
            "default": self.default,
            "required": self.required,
            "choices": [{"value": c.value, "label": c.label} for c in self.choices],
            "minimum": self.minimum,
            "maximum": self.maximum,
        }


def resolve(parameters: tuple[Parameter, ...], given: dict | None) -> dict:
    """Check `given` against the descriptions and fill in defaults."""
    given = dict(given or {})
    known = {parameter.name: parameter for parameter in parameters}
    unknown = set(given) - set(known)
    if unknown:
        allowed = ", ".join(sorted(known)) or "none"
        raise ParameterError(f"Unknown parameter(s) {', '.join(sorted(unknown))}. Allowed: {allowed}.")

    resolved = {}
    for parameter in parameters:
        if parameter.name in given:
            parameter.check(given[parameter.name])
            resolved[parameter.name] = given[parameter.name]
        elif parameter.required:
            raise ParameterError(f"Parameter '{parameter.name}' is required.")
        elif parameter.default is not None:
            resolved[parameter.name] = parameter.default
    return resolved
