"""Chapter 27A. Hosting an A2A agent on Agent Runtime (Preview on 1 Dec 2026).

STATUS: STATIC. Never run; needs GCP, a staging bucket and a region decision.
Written against "Develop an A2A agent" and "Use an A2A agent" on Agent Runtime
(docs.cloud.google.com/gemini-enterprise-agent-platform), read 1 Dec 2026. The
API resource is still called ReasoningEngine. Check every name against the
installed SDK before use. The partner's own agent would be hosted by the partner;
this shows Halcyon hosting its side (the remediation worker) the same way.
"""
from vertexai.agent_engines.templates.a2a import A2aAgent   # template module named in the docs


def build(agent_card, executor_builder):
    a = A2aAgent(agent_card=agent_card, agent_executor_builder=executor_builder)
    a.set_up()
    return a


def deploy(client, a2a_agent, bucket: str):
    return client.agent_engines.create(
        agent=a2a_agent,
        config={"display_name": a2a_agent.agent_card.name,
                "requirements": ["google-cloud-aiplatform[agent_engines]", "google-adk[a2a]", "a2a-sdk>=1.0.0"],
                "staging_bucket": bucket})
