from app.modules.agent.tools.base import BaseFinancialTool

class ToolNotFoundError(Exception):
    pass

class DuplicateToolError(Exception):
    pass


class FinancialToolRegistry:
    """
    Maintains the explicitly approved financial tools.
    """

    def __init__(self) -> None:
        self._tools: dict[str, BaseFinancialTool] = {}

    def register(self, tool: BaseFinancialTool) -> None:
        name = tool.contract.name

        if name in self._tools:
            raise DuplicateToolError(
                f"Tool '{name}' is already registered."
            )

        self._tools[name] = tool

    def get(self, name: str) -> BaseFinancialTool:
        tool = self._tools.get(name)

        if tool is None:
            raise ToolNotFoundError(
                f"Tool '{name}' is not registered."
            )

        return tool

    def list_tools(self) -> tuple[BaseFinancialTool, ...]:
        return tuple(self._tools.values())

    def has_tool(self, name: str) -> bool:
        return name in self._tools