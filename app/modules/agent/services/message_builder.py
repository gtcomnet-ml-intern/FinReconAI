from app.modules.agent.domain.context import AgentExecutionContext
from app.modules.agent.domain.messages import AgentMessage
from app.modules.agent.prompts.system import FINRECON_SYSTEM_PROMPT
from app.modules.agent.schemas.agent_request import AgentRequest

class AgentMessageBuilder:
    """
    Builds the initial message sequence for an agent request.
    """

    def build_initial_messages(
        self,
        *,
        request: AgentRequest,
        context: AgentExecutionContext,
    ) -> list[AgentMessage]:

        system_content = (
            f"{FINRECON_SYSTEM_PROMPT}\n\n"
            f"Customer timezone: {context.timezone}.\n"
            "Use this timezone when interpreting dates only when "
            "the customer has not specified another timezone."
        )

        return [
            AgentMessage(
                role="system",
                content=system_content,
            ),
            AgentMessage(
                role="user",
                content=request.question
            ),
        ]