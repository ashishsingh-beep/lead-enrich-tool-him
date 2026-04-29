"""Search worker — Phase 1: Apollo search + company grouping."""
import time
from utils.apollo import apollo_search
from agents import AGENTS


SENIORITY_RANK = {
    "founder": 1, "c_suite": 2, "owner": 2, "partner": 3,
    "vp": 4, "director": 5, "manager": 6, "senior": 7, "entry": 8
}


def build_size_ranges(smin, smax):
    sizes = []
    for lo, hi in [(1,50),(51,200),(201,500),(501,1000),(1001,5000),(5001,10000),(10001,50000)]:
        if smin <= hi and smax >= lo:
            sizes.append(f"{lo},{hi}")
    return sizes


def search_worker(job_id, cfg, job_emit, job_done, DATA):
    apollo_key = cfg.get("apolloKey", "")
    agent_id   = cfg.get("agent", "wm")
    agent_cfg  = AGENTS[agent_id]

    industries      = cfg.get("industries", agent_cfg["industries"])
    roles           = [r.strip() for r in cfg.get("roles", agent_cfg.get("roles","CTO,CIO")).split(",")]
    max_co          = int(cfg.get("maxCompanies", 10))
    locations       = cfg.get("locations", [])   # list of Apollo city strings from frontend
    smin            = int(cfg.get("sizeMin", agent_cfg.get("sizeMin", 100)))
    smax            = int(cfg.get("sizeMax", agent_cfg.get("sizeMax", 5000)))

    # Advanced filters
    exclude_kw      = cfg.get("excludeKeywords", "")
    tech_uids       = cfg.get("techUids", "")
    person_kw       = cfg.get("personKeywords", "")
    funding_stages  = cfg.get("fundingStages", [])  # list
    revenue_range   = cfg.get("revenueRange", "")

    if not locations:
        locations = ["United States"]  # fallback

    sizes = build_size_ranges(smin, smax)

    job_emit(job_id, "log", msg=f"🔍 Starting Apollo search — {agent_cfg['name']}", level="info")
    job_emit(job_id, "log", msg=f"📍 Locations: {', '.join(locations[:5])}{'...' if len(locations)>5 else ''}", level="info")
    job_emit(job_id, "log", msg=f"🏭 Industries: {industries[:80]}...", level="info")
    job_emit(job_id, "log", msg=f"👥 Roles: {', '.join(roles[:3])} + {max(0,len(roles)-3)} more", level="info")
    if exclude_kw:
        job_emit(job_id, "log", msg=f"🚫 Excluding: {exclude_kw}", level="info")
    if funding_stages:
        job_emit(job_id, "log", msg=f"💰 Funding stages: {', '.join(funding_stages)}", level="info")

    all_people = []
    pg = 1
    while True:
        try:
            status, data = apollo_search(
                apollo_key, roles, sizes, locations, industries,
                exclude_keywords=exclude_kw,
                tech_uids=tech_uids,
                person_keywords=person_kw,
                funding_stages=funding_stages if funding_stages else None,
                revenue_range=revenue_range if revenue_range else None,
                page=pg
            )
            if status == 401:
                job_emit(job_id, "log", msg="Apollo API key invalid (401). Check your key.", level="err")
                job_done(job_id, {"intelligence": [], "companies": []})
                return
            if status == 422:
                job_emit(job_id, "log", msg=f"Apollo search params rejected (422): {str(data)[:200]}", level="err")
                job_done(job_id, {"intelligence": [], "companies": []})
                return
            if status != 200 or "error" in data:
                job_emit(job_id, "log", msg=f"Apollo error {status}: {str(data)[:200]}", level="err")
                break

            people = data.get("people", [])
            total  = data.get("total_entries", 0)
            job_emit(job_id, "log", msg=f"Page {pg}: {len(people)} contacts (pool: {total:,})", level="ok")
            all_people.extend(people)

            unique_cos = len(set(
                (p.get("organization") or {}).get("name", "").lower()
                for p in all_people
                if (p.get("organization") or {}).get("name")
            ))
            if unique_cos >= max_co or len(people) < 100:
                break
            pg += 1
            time.sleep(1)
        except Exception as e:
            job_emit(job_id, "log", msg=f"Apollo request error: {str(e)}", level="err")
            break

    # Group by company
    grouped = {}
    for p in all_people:
        org  = p.get("organization") or {}
        name = org.get("name", "")
        if not name:
            continue
        key = name.lower()
        if key not in grouped:
            grouped[key] = {"org": org, "people": []}
        grouped[key]["people"].append(p)

    companies = []
    for key, grp in list(grouped.items())[:max_co]:
        grp["people"].sort(key=lambda x: SENIORITY_RANK.get(x.get("seniority", ""), 9))
        kept = grp["people"][:4]
        companies.append({
            "companyName": grp["org"].get("name", ""),
            "domain": grp["org"].get("website_url") or grp["org"].get("primary_domain", ""),
            "industry": grp["org"].get("industry", ""),
            "size": grp["org"].get("estimated_num_employees", ""),
            "people": [
                {"id": p.get("id",""), "firstName": p.get("first_name",""),
                 "lastName": p.get("last_name",""), "title": p.get("title",""),
                 "seniority": p.get("seniority","")}
                for p in kept
            ]
        })

    DATA["companies"] = companies
    DATA["config"]    = cfg
    DATA["agent"]     = agent_id

    job_emit(job_id, "log", msg=f"✅ Found {len(companies)} unique companies", level="ok")

    if not companies:
        job_emit(job_id, "log", msg="No companies found. Try broadening filters.", level="err")
        job_done(job_id, {"intelligence": [], "companies": []})
        return

    return companies  # hand off to research_worker
