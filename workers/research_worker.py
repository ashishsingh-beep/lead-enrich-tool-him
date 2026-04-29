"""Research worker — Phase 2: Claude AI deep research with web search."""
import time
import json
from utils.claude_api import claude_call, extract_json
from agents import AGENTS


def research_worker(job_id, companies, cfg, job_emit, job_done, DATA):
    claude_key = cfg.get("claudeKey", "")
    agent_id   = cfg.get("agent", "wm")
    agent_cfg  = AGENTS[agent_id]
    research_prompt = agent_cfg["research_prompt"]

    job_emit(job_id, "log", msg=f"🧠 Starting AI research with web search ({len(companies)} companies)...", level="info")

    intelligence = []
    batch_size   = 3
    batches      = [companies[i:i+batch_size] for i in range(0, len(companies), batch_size)]

    for i, batch in enumerate(batches):
        names = ", ".join(c["companyName"] for c in batch)
        job_emit(job_id, "log", msg=f"Researching batch {i+1}/{len(batches)}: {names}", level="info")
        try:
            status, resp = claude_call(
                claude_key,
                research_prompt,
                f"Research these companies (batch {i+1}/{len(batches)}). Use web_search for each one:\n{json.dumps(batch)}",
                use_search=True,
            )
            if status == 401:
                job_emit(job_id, "log", msg="Anthropic API key invalid (401). Check your key.", level="err")
                break
            if status != 200:
                job_emit(job_id, "log", msg=f"Claude API error {status}: {str(resp)[:200]}", level="err")
                continue
            if "error" in resp:
                job_emit(job_id, "log", msg=f"Claude error: {resp['error'].get('message', str(resp['error']))[:200]}", level="err")
                continue

            parsed = extract_json(resp)
            if parsed and "companies" in parsed:
                for co in parsed["companies"]:
                    intelligence.append(co)
                    icon = "🔥" if co.get("tier") == "Hot" else "🟡" if co.get("tier") == "Warm" else "🔵"
                    job_emit(job_id, "log",
                        msg=f"{icon} {co.get('companyName','?')}: {co.get('companyScore',0)}/100 ({co.get('tier','Cold')}) — {co.get('scoreReasoning','')[:80]}",
                        level="ok")
            else:
                job_emit(job_id, "log", msg=f"Batch {i+1}: JSON parse failed", level="err")
        except Exception as e:
            job_emit(job_id, "log", msg=f"Batch {i+1} error: {str(e)}", level="err")

        if i < len(batches) - 1:
            time.sleep(4)

    DATA["intelligence"] = intelligence
    hot  = sum(1 for c in intelligence if c.get("tier") == "Hot")
    warm = sum(1 for c in intelligence if c.get("tier") == "Warm")
    cold = len(intelligence) - hot - warm
    job_emit(job_id, "log", msg=f"Research complete — 🔥 {hot} Hot | 🟡 {warm} Warm | 🔵 {cold} Cold", level="ok")
    job_done(job_id, {"intelligence": intelligence, "companies": DATA["companies"]})
