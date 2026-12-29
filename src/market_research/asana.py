"""Dated Asana example. Editorial judgments are separate from search mentions."""

from .discovery import Case, Fit, rank
from .intake import PlanDraft

# First complete three-provider comparison on 30 Dec 2026. No raw responses.
SNAPSHOT = {
    "Morningmate": ("Tavily",),
    "ClickUp": ("Tavily", "Context", "Exa"),
    "Notion": ("Tavily", "Context"),
    "Monday.com": ("Tavily", "Context"),
    "SoWork": ("Tavily",),
    "Basecamp": ("Tavily",),
    "Jira": ("Context", "Exa"),
    "Trello": ("Context", "Exa"),
    "Wrike": ("Context",),
    "ONES.com": ("Exa",),
    "Linear": ("Exa",),
    "Shortcut": ("Exa",),
}
G2 = "https://www.g2.com/articles/project-management-for-software-teams"
REFERENCES = {
    "clickup.com": (G2,),
    "atlassian.com": (G2,),
    "wrike.com": ("https://www.techrepublic.com/article/asana-alternatives/",),
}


def product(
    name,
    url,
    product_reason,
    buyer_reason,
    *,
    substitution=4,
    buyer=3,
    aliases=(),
    usd=False,
):
    return Fit(
        name=name,
        official=url,
        substitution=substitution,
        product_reason=product_reason,
        buyer=buyer,
        buyer_reason=buyer_reason,
        aliases=aliases,
        geography=int(usd),
        region_reason="USD pricing is a partial US signal."
        if usd
        else "US fit unconfirmed.",
    )


TARGET = product(
    "Asana",
    "https://asana.com/features",
    "Project and task management.",
    "Main product.",
)
# Only alternatives participate in shortlist ranking.
PRODUCTS = (
    product(
        "ClickUp",
        "https://clickup.com/teams/software",
        "Combines sprint planning and bug tracking.",
        "Designed for software teams.",
    ),
    product(
        "Jira",
        "https://www.atlassian.com/software/jira/features/scrum-boards",
        "Scrum boards support sprint planning.",
        "Targets software delivery teams.",
        aliases=("Jira Software",),
    ),
    product(
        "monday dev",
        "https://monday.com/dev",
        "Connects roadmaps, sprints and releases.",
        "Proposed software product for the broader Monday.com match.",
        aliases=("Monday.com", "Monday"),
    ),
    product(
        "Trello",
        "https://trello.com/pricing",
        "Boards, cards and automation support task and sprint planning.",
        "Small teams are an explicit audience across disciplines.",
        buyer=2,
        usd=True,
    ),
    product(
        "Wrike",
        "https://www.wrike.com/price/",
        "Project and task planning overlap.",
        "Enterprise emphasis weakens the small-team match.",
        substitution=3,
        buyer=1,
    ),
    product(
        "SmartSuite",
        "https://www.smartsuite.com/",
        "Portfolio management overlaps some tasks.",
        "Governance and risk teams are the primary audience.",
        substitution=2,
        buyer=1,
    ),
)
INDEX = {
    alias.casefold(): fit for fit in PRODUCTS for alias in (fit.name, *fit.aliases)
}
SCOPE = PlanDraft.propose(
    "Asana", buyer="small software teams", market="project management", geography="US"
).spec


def rank_asana(mentions):
    providers = {}
    for name, sources in mentions.items():
        fit = INDEX.get(name.strip().casefold())
        if fit and sources:
            providers.setdefault(fit.domain, set()).update(sources)
    return rank(Case(SCOPE, PRODUCTS), providers, REFERENCES)
