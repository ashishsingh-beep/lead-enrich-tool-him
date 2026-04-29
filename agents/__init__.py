"""
Agent registry — import all 12 agents and expose AGENTS dict.
Each agent defines: name, subtitle, industries, roles, sizeMin, sizeMax,
icon, color, techSignals, research_prompt, outreach_prompt.
"""

from agents.wealth_management import AGENT as WM
from agents.retail import AGENT as RETAIL
from agents.healthcare_tech import AGENT as HEALTH
from agents.saas_b2b import AGENT as SAAS
from agents.insurance_tech import AGENT as INSUR
from agents.real_estate_tech import AGENT as PROPTECH
from agents.edtech import AGENT as EDTECH
from agents.supply_chain import AGENT as SUPPLY
from agents.legal_tech import AGENT as LEGAL
from agents.manufacturing import AGENT as MFG
from agents.media_adtech import AGENT as MEDIA
from agents.energy_cleantech import AGENT as ENERGY

AGENTS = {
    "wm":       WM,
    "retail":   RETAIL,
    "health":   HEALTH,
    "saas":     SAAS,
    "insur":    INSUR,
    "proptech": PROPTECH,
    "edtech":   EDTECH,
    "supply":   SUPPLY,
    "legal":    LEGAL,
    "mfg":      MFG,
    "media":    MEDIA,
    "energy":   ENERGY,
}
