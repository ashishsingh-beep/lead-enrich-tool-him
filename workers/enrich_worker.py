"""Enrich + Outreach worker — Phase 3 & 4: Apollo enrich, Claude outreach generation."""
import time
import json
from utils.apollo import apollo_enrich
from utils.claude_api import claude_call, extract_json
from agents import AGENTS


def build_master(contacts, outreach):
    master = []
    for c in contacts:
        o = next((
            x for x in outreach
            if x.get("fullName","").lower() == c.get("fullName","").lower()
            and x.get("company","").lower() == c.get("company","").lower()
        ), {})
        master.append({
            "Name":             c.get("fullName",""),
            "Email":            c.get("email",""),
            "All Emails":       c.get("all_emails",""),
            "Phone":            c.get("phone",""),
            "Title":            c.get("title",""),
            "Company":          c.get("company",""),
            "Tier":             c.get("tier","Cold"),
            "Score":            c.get("companyScore", 0),
            "LinkedIn":         c.get("linkedin",""),
            "City":             c.get("city",""),
            "State":            c.get("state",""),
            "IndustrySegment":  c.get("industrySegment",""),
            "TechStack":        c.get("techStackSignals",""),
            "BuyingTriggers":   c.get("buyingTriggers",""),
            "RecentNews":       c.get("recentNews",""),
            "Pain Point 1":     c.get("painPoint1",""),
            "Offering 1":       c.get("offering1",""),
            "Pain Point 2":     c.get("painPoint2",""),
            "Offering 2":       c.get("offering2",""),
            "Suggested Hook":   c.get("suggestedHook",""),
            "Score Reasoning":  c.get("scoreReasoning",""),
            "Country":          c.get("country",""),
            "Timezone":         c.get("timezone",""),
            "email1Subject":    o.get("email1Subject",""),
            "email1Body":       o.get("email1Body",""),
            "followUp1Subject": o.get("followUp1Subject",""),
            "followUp1Body":    o.get("followUp1Body",""),
            "followUp2Subject": o.get("followUp2Subject",""),
            "followUp2Body":    o.get("followUp2Body",""),
            "linkedinConnect":  o.get("linkedinConnect",""),
            "linkedinMsg1":     o.get("linkedinMsg1",""),
            "linkedinFollowUp": o.get("linkedinFollowUp",""),
        })
    return master


def enrich_worker(job_id, selected_names, cfg, job_emit, job_done, DATA, save_history_fn):
    apollo_key      = cfg.get("apolloKey", "")
    claude_key      = cfg.get("claudeKey", "")
    agent_id        = cfg.get("agent", "wm")
    agent_cfg       = AGENTS[agent_id]
    outreach_prompt = agent_cfg["outreach_prompt"]
    selected_lower  = {n.lower() for n in selected_names}

    DATA["contacts"] = []
    DATA["outreach"] = []

    job_emit(job_id, "log", msg=f"💎 Enriching {len(selected_names)} selected companies...", level="info")
    enriched = []

    for co_intel in DATA["intelligence"]:
        co_name = co_intel.get("companyName", "")
        if co_name.lower() not in selected_lower:
            continue
        orig = next((c for c in DATA["companies"] if c["companyName"].lower() == co_name.lower()), None)
        if not orig:
            continue

        for person in orig["people"]:
            pid = person.get("id", "")
            if not pid:
                continue
            try:
                data        = apollo_enrich(apollo_key, pid)
                p           = data.get("person", {})
                if p.get("email") or p.get("first_name"):
                    org           = p.get("organization", {}) or {}
                    work_email    = p.get("email", "")
                    personal_emails = p.get("personal_emails") or []
                    all_emails    = [e for e in ([work_email] + personal_emails) if e and "@" in str(e)]
                    best_email    = all_emails[0] if all_emails else ""
                    all_emails_str = ", ".join(all_emails) if len(all_emails) > 1 else ""

                    enriched.append({
                        "fullName":         p.get("name") or f"{p.get('first_name','')} {p.get('last_name','')}".strip(),
                        "email":            best_email,
                        "all_emails":       all_emails_str,
                        "phone":            org.get("phone", ""),
                        "title":            p.get("title", ""),
                        "seniority":        p.get("seniority", ""),
                        "linkedin":         p.get("linkedin_url", ""),
                        "city":             p.get("city", ""),
                        "state":            p.get("state", ""),
                        "country":          p.get("country", ""),
                        "timezone":         p.get("timezone", ""),
                        "company":          co_name,
                        "tier":             co_intel.get("tier", "Cold"),
                        "companyScore":     co_intel.get("companyScore", 0),
                        "industrySegment":  co_intel.get("industrySegment", ""),
                        "techStackSignals": co_intel.get("techStackSignals", ""),
                        "digitalGaps":      co_intel.get("digitalGaps", ""),
                        "hiringSignals":    co_intel.get("hiringSignals", ""),
                        "buyingTriggers":   co_intel.get("buyingTriggers", ""),
                        "recentNews":       co_intel.get("recentNews", ""),
                        "painPoint1":       co_intel.get("painPoint1", ""),
                        "offering1":        co_intel.get("offering1", ""),
                        "painPoint2":       co_intel.get("painPoint2", ""),
                        "offering2":        co_intel.get("offering2", ""),
                        "suggestedHook":    co_intel.get("suggestedHook", ""),
                        "scoreReasoning":   co_intel.get("scoreReasoning", ""),
                    })
                    job_emit(job_id, "log",
                        msg=f"✓ {p.get('name', person['firstName'])} ({p.get('title','?')}): {best_email or 'no email'}",
                        level="ok")
                time.sleep(0.5)
            except Exception as e:
                job_emit(job_id, "log", msg=f"Enrich error for {person.get('firstName','?')}: {str(e)}", level="err")

    DATA["contacts"] = enriched
    with_email = sum(1 for c in enriched if c["email"])
    job_emit(job_id, "log", msg=f"Enriched {len(enriched)} contacts — {with_email} with email", level="ok")

    # Phase 4: Generate outreach
    job_emit(job_id, "log", msg="✍️ Generating personalized outreach sequences...", level="info")
    all_outreach = []
    batch_size   = 5
    batches      = [enriched[i:i+batch_size] for i in range(0, len(enriched), batch_size)]

    for i, batch in enumerate(batches):
        try:
            status, resp = claude_call(
                claude_key, outreach_prompt,
                f"Generate outreach for batch {i+1}/{len(batches)}. Use suggestedHook, recentNews, and buyingTriggers for personalization:\n{json.dumps(batch)}",
                use_search=False,
            )
            if status != 200 or "error" in resp:
                job_emit(job_id, "log", msg=f"Outreach batch {i+1} failed: {str(resp)[:150]}", level="err")
                continue
            parsed = extract_json(resp)
            if parsed and "outreach" in parsed:
                for o in parsed["outreach"]:
                    match = next((c for c in batch if c.get("fullName","").lower() == o.get("fullName","").lower()), None)
                    if match:
                        o.update({k: match[k] for k in [
                            "email","all_emails","phone","linkedin","city","state","country","timezone",
                            "tier","companyScore","techStackSignals","buyingTriggers",
                            "recentNews","painPoint1","offering1","painPoint2","offering2","suggestedHook"
                        ]})
                    all_outreach.append(o)
                    job_emit(job_id, "log", msg=f"📧 {o.get('fullName','?')} at {o.get('company','?')}", level="ok")
            else:
                job_emit(job_id, "log", msg=f"Outreach batch {i+1}: JSON parse failed", level="err")
        except Exception as e:
            job_emit(job_id, "log", msg=f"Outreach batch {i+1} error: {str(e)}", level="err")
        if i < len(batches) - 1:
            time.sleep(3)

    DATA["outreach"] = all_outreach
    master_rows      = build_master(DATA["contacts"], all_outreach)
    DATA["master"]   = master_rows

    job_emit(job_id, "log", msg=f"✅ {len(all_outreach)} outreach sequences ready.", level="ok")

    try:
        save_history_fn(agent_id, master_rows, DATA.get("intelligence", []), all_outreach)
        job_emit(job_id, "log", msg="💾 Run saved to history.", level="ok")
    except Exception as e:
        job_emit(job_id, "log", msg=f"History save failed: {str(e)}", level="warn")

    # Final Step: Sync to DB if in automated mode
    if cfg.get("operationalMode") == "all":
        from utils.db import sync_to_db
        job_emit(job_id, "log", msg="🔗 Automated Mode: Syncing final results to Supabase...", level="info")
        sync_to_db(master_rows, cfg, lambda m, level: job_emit(job_id, "log", msg=m, level=level))

    job_done(job_id, {"master": master_rows, "outreach": all_outreach})
