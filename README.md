# ⚡ Wildnet Edge v6

> AI-powered B2B sales intelligence engine — 12 industries, Apollo enrichment, Claude deep research, LinkedIn automation via Expandi, Apollo email sequences.

---

## 🚀 Quick Start

```bash
# 1. Clone the repo
git clone https://github.com/YOUR_USERNAME/wildnet-edge.git
cd wildnet-edge

# 2. Install dependencies (Python 3.9+)
pip3 install flask requests openpyxl

# 3. Run
python3 app.py

# 4. Open in browser
open http://localhost:5001
```

---

## 🧠 What it does

**4-phase automated pipeline:**

```
Apollo Search → Claude AI Research (web search) → Apollo Enrich → Personalized Outreach
                                                                 ↓
                                              Apollo Sequences + Expandi LinkedIn
```

1. **Search** — Apollo finds companies + decision makers matching your ICP, geography, and filters
2. **Research** — Claude AI researches each company with live web search, scores them 0–100, identifies buying triggers and pain points
3. **Enrich** — Apollo enriches contacts with verified emails, phone, LinkedIn
4. **Outreach** — Claude generates hyper-personalized 3-email sequences + 3 LinkedIn messages per contact
5. **Automate** — Push to Apollo email sequences and Expandi LinkedIn campaigns in one click

---

## 🏭 12 Industry Agents

| Agent | Target ICP |
|-------|-----------|
| 💼 Wealth Management | RIAs · Family Offices · WealthTech · Broker-Dealers |
| 🛍️ Retail & E-Commerce | D2C · Omnichannel · Marketplace · Luxury/Fashion |
| 🏥 Healthcare Tech | DigitalHealth · Payer/Provider IT · MedTech SaaS |
| ⚙️ SaaS & B2B Software | B2B SaaS · PLG · Enterprise Software · Dev Tools |
| 🛡️ Insurance Tech | InsurTech · Carrier IT · MGA/MGU · Embedded Insurance |
| 🏢 Real Estate Tech | PropTech · CRE Platforms · iBuying · Smart Buildings |
| 🎓 EdTech | K-12 · Higher Ed · Corporate L&D · LMS Platforms |
| 🚚 Supply Chain & Logistics | LogTech · TMS · WMS · Last-Mile · Visibility |
| ⚖️ Legal Tech | CLM · eDiscovery · Law Firm Tech · Legal AI |
| 🏭 Manufacturing Tech | Industry 4.0 · IIoT · Smart Factory · Digital Twin |
| 📺 Media & AdTech | DSP/SSP · MarTech · Streaming · Publisher Tech |
| ⚡ Energy & CleanTech | Grid Software · EV · Carbon Tech · VPP/DERMS |

---

## 🔧 API Keys Required

| Key | Where to get it |
|-----|----------------|
| **Apollo API key** | [apollo.io](https://apollo.io) → Settings → API Keys |
| **Anthropic API key** | [console.anthropic.com](https://console.anthropic.com) |
| **Expandi API key** *(optional — LinkedIn automation)* | [expandi.io](https://expandi.io) → Settings → API |

---

## 🌍 Geography Filters

**38 cities across 4 regions** — multi-select with country drill-down:

- 🇺🇸 **North America** — New York, San Francisco, Chicago, Boston, Austin, Seattle, Miami, LA, Denver, Atlanta, Dallas, DC, Toronto, Vancouver, Montreal
- 🇬🇧 **Europe** — London, Manchester, Berlin, Munich, Frankfurt, Amsterdam, Paris, Stockholm
- 🇦🇪 **Middle East** — Dubai, Abu Dhabi, Riyadh
- 🌏 **Asia Pacific** — Mumbai, Bangalore, Delhi, Singapore, Sydney, Melbourne, Tokyo, Gurugram, Hyderabad, Pune, Chennai

---

## 🔬 Advanced Apollo Filters

Beyond the standard industry/role/size filters, v6 exposes:

| Filter | What it does |
|--------|-------------|
| **Exclude keywords** | Remove irrelevant companies (e.g. "staffing, recruiting") |
| **Person keywords** | Target people with specific terms in their bio |
| **Tech stack UIDs** | Filter by technology used (Salesforce, Snowflake, etc.) |
| **Funding stage** | Seed, Series A–D+, PE, Public, Bootstrapped |
| **Revenue range** | From under $1M to $1B+ |

---

## 🔗 LinkedIn Automation (Expandi)

After enrichment, push Hot + Warm contacts to Expandi:

1. Sign up at [expandi.io](https://expandi.io)
2. Connect your LinkedIn account inside Expandi dashboard
3. Settings → API → copy your key
4. Paste into **Automate** tab → Expandi section → Launch

Expandi automatically:
- Sends personalized connection requests (<300 chars)
- Follows up with Message 1 after connection accepted
- Sends follow-up after a few days
- Respects LinkedIn daily limits (25–50 connections/day) to keep your account safe

---

## 📨 Apollo Email Sequences

After enrichment, push contacts to an Apollo email sequence:

1. Requires Apollo Growth plan or higher
2. Enter sequence name → click **Push to Apollo Sequences**
3. Apollo creates the sequence and adds all contacts with verified email
4. Activate inside Apollo dashboard

---

## 📁 Project Structure

```
wildnet-edge/
├── app.py                     ← Flask app + HTML frontend (single file)
├── requirements.txt
├── README.md
├── agents/
│   ├── __init__.py            ← Agent registry (12 agents)
│   ├── wealth_management.py
│   ├── retail.py
│   ├── healthcare_tech.py
│   ├── saas_b2b.py
│   ├── insurance_tech.py
│   ├── real_estate_tech.py
│   ├── edtech.py
│   ├── supply_chain.py
│   ├── legal_tech.py
│   ├── manufacturing.py
│   ├── media_adtech.py
│   └── energy_cleantech.py
├── workers/
│   ├── search_worker.py       ← Phase 1: Apollo search + company grouping
│   ├── research_worker.py     ← Phase 2: Claude AI research with web search
│   ├── enrich_worker.py       ← Phase 3+4: Apollo enrich + Claude outreach
│   └── automation_workers.py  ← Phase 5: Apollo sequences + Expandi LinkedIn
└── utils/
    ├── apollo.py              ← Apollo API client (all filter params)
    ├── claude_api.py          ← Anthropic API client
    ├── expandi.py             ← Expandi LinkedIn API client
    ├── geo_data.py            ← 38 cities across 4 regions
    └── excel_export.py        ← Styled Excel export
```

---

## 📋 Requirements

- Python 3.9+
- `flask`, `requests`, `openpyxl`
- Apollo API key (free tier works for search; Growth plan for sequences)
- Anthropic API key (Claude Sonnet)
- Expandi account (optional, for LinkedIn automation)

---

## ⚠️ Notes

- `wildnet_history.json` is auto-created on first run (gitignored)
- All API keys are entered in the UI — never stored in code
- LinkedIn automation stays within safe daily limits via Expandi's cloud infrastructure
- Designed to run locally; not hardened for public deployment
