#!/usr/bin/env python3
"""Rebuilds the public list of paid training programs for licensed nurses (operating room or Periop 101, ICU, ER, labor and
delivery, dialysis) from the file NursingJobs.Now publishes: README.md, one page per specialty and per state, and the same
rows as data. Standard library only.

    LIST=rn-training python3 update.py

Which jobs train you, and for what, come from that file (https://nursingjobs.now/paid-training-jobs.json?kind=nurses). This
script only lays them out, and writes nothing when the file looks broken, so the last good list stays.
"""
import datetime as dt
import json
import os
import re
import sys
import urllib.request

SITE = "https://nursingjobs.now"
OWNER = "founden-bot"
ROOT = os.environ.get("ROOT", os.path.dirname(os.path.abspath(__file__)))
README_CHARS = 90_000  # an AI assistant reads the first 100,000 characters of a page and no more
FEWEST = 15         # fewer jobs than this is a broken file, not a list
LISTS = {"rn-training": {"repo": "RN-Specialty-Training-Programs-2027", "title": "Paid RN Training Programs: Periop 101, ICU, ER and More, 2027", "tag": "rn-training-list"}}
ME = LISTS["rn-training"]
# How a program is searched for, by the specialty the title names (its slug in the file).
PROGRAMS = {
    "or-nurse": ("Operating room (Periop 101)", "Operating room training puts a nurse without OR experience through a course, often AORN's Periop 101, and months beside a preceptor."),
    "icu-nurse": ("Intensive care (ICU)", ""), "er-nurse": ("Emergency (ER)", ""), "labor-and-delivery-nurse": ("Labor and delivery", ""),
    "telemetry-nurse": ("Telemetry and progressive care (PCU)", ""), "dialysis-nurse": ("Dialysis", ""), "pacu-nurse": ("Recovery room (PACU), before and after surgery", ""),
    "nicu-nurse": ("Newborn intensive care (NICU)", ""), "pediatric-nurse": ("Pediatrics", ""), "oncology-nurse": ("Oncology", ""), "cath-lab-nurse": ("Cath lab", ""),
}
OTHER = ("Other nursing work", "")
STATES = dict(p.split(":") for p in ("AL:Alabama,AK:Alaska,AZ:Arizona,AR:Arkansas,CA:California,CO:Colorado,CT:Connecticut,DE:Delaware,DC:District of Columbia,FL:Florida,GA:Georgia,HI:Hawaii,ID:Idaho,"
          "IL:Illinois,IN:Indiana,IA:Iowa,KS:Kansas,KY:Kentucky,LA:Louisiana,ME:Maine,MD:Maryland,MA:Massachusetts,MI:Michigan,MN:Minnesota,MS:Mississippi,MO:Missouri,MT:Montana,NE:Nebraska,"
          "NV:Nevada,NH:New Hampshire,NJ:New Jersey,NM:New Mexico,NY:New York,NC:North Carolina,ND:North Dakota,OH:Ohio,OK:Oklahoma,OR:Oregon,PA:Pennsylvania,RI:Rhode Island,SC:South Carolina,"
          "SD:South Dakota,TN:Tennessee,TX:Texas,UT:Utah,VT:Vermont,VA:Virginia,WA:Washington,WV:West Virginia,WI:Wisconsin,WY:Wyoming").split(","))


def text(value):
    """A title or a name as one plain table cell: no table, link, emphasis or template marks of its own."""
    value = re.sub(r"\s+", " ", str(value or "")).strip()
    value = value.replace("|", "/").replace("[", "(").replace("]", ")").replace("{", "(").replace("}", ")")
    value = value.replace("<", "").replace(">", "").replace("`", "'").replace("\u2014", "-").replace("\u2013", "-")
    return re.sub(r"([*_~#\\])", r"\\\1", value)


def day(iso, year=False):
    d = dt.date.fromisoformat(iso[:10])
    return f"{d.strftime('%b')} {d.day}" + (f", {d.year}" if year or abs((dt.date.today() - d).days) > 300 else "")


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def link(url):
    return f"{url if url.startswith('http') else SITE + url}{'&' if '?' in url else '?'}utm_source=github&utm_medium={ME['tag']}"


def main():
    source = os.environ.get("SOURCE") or f"{SITE}/paid-training-jobs.json?kind=nurses"
    if source.startswith("http"):
        req = urllib.request.Request(source, headers={"User-Agent": "nursingjobsnow-public-list/1.0", "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=120) as r:
            doc = json.load(r)
    else:
        with open(source) as f:
            doc = json.load(f)
    # The file holds every trainee job filed under nursing: this list is for people who are, or are about to be, licensed.
    licensed = re.compile(r"\b(RNs?|LPNs?|LVNs?|nurses?)\b", re.I)
    aide = {"certified-nursing-assistant", "patient-care-technician", "home-health-aide", "caregiver"}
    jobs = [j for j in {j["url"]: j for j in doc["jobs"]}.values() if licensed.search(j["title"]) and (j.get("trained_for") or {}).get("slug") not in aide]
    if len(jobs) < FEWEST:
        sys.exit(f"{len(jobs)} training jobs read: keeping the last list")
    read = day(doc["read"], year=True)
    programs, states = {}, {}
    for j in jobs:
        own = (j.get("trained_for") or {}).get("slug")
        programs.setdefault(own if own in PROGRAMS else "other", []).append(j)
        for code in j["states"]:
            if code in STATES:
                states.setdefault(STATES[code], []).append(j)
    ranked = sorted(programs.items(), key=lambda x: (x[0] == "other", -len(x[1])))
    note = f"\"Posted on\" is the day the job went up, never a last day to apply. Every job here was open when we last read it, on {read}."
    ask = ("Ask each employer: how long the training lasts, what you are paid during it, whether you sign to stay for some years and what you owe if you leave early, "
           "how much bedside experience it wants first (some want a year or more in another unit, some take new graduates), and which shift you work afterwards.")

    def rows(some):
        out = ["| Employer | Program or job | Where | Pay in the posting | Posted on |", "|---|---|---|---|---|"]
        for j in some:
            out.append(f"| {text(j['employer'])} | [{text(j['title'])}]({link(j['url'])}) | {text(j['where'])} | {text(j['pay'])} | {day(j['posted'])} |")
        return out

    written = {}

    def page(path, title, description, lines):
        head = ["---", f"title: {json.dumps(title)}", f"description: {json.dumps(description)}", "---", "", f"# {title}", ""]
        written[path] = "\n".join(head + lines + [""])

    # Experienced-RN fellowships & transition programs (verified full-posting reviews, separate from new-grad residencies).
    exp_openings = []
    exp_checked = read
    exp_source = os.environ.get("SPECIALTY_SOURCE") or f"{SITE}/specialty-training-jobs.json"
    try:
        if exp_source.startswith("http"):
            req2 = urllib.request.Request(exp_source, headers={"User-Agent": "nursingjobsnow-public-list/1.0", "Accept": "application/json"})
            with urllib.request.urlopen(req2, timeout=60) as r2:
                exp_doc = json.load(r2)
        else:
            with open(exp_source) as f2:
                exp_doc = json.load(f2)
        exp_openings = [o for o in exp_doc.get("openings", []) if o.get("track") in ("fellowship", "on_the_job", "confirm")]
        if exp_doc.get("checked_at"):
            exp_checked = day(exp_doc["checked_at"], year=True)
    except Exception:
        exp_openings = []

    if exp_openings:
        exp_link = lambda u: f"{u}{'&' if '?' in u else '?'}utm_source=github&utm_medium=rn-specialty-switch"
        exp_rows = ["| Employer | Fellowship or transition program | Specialty | Prior RN experience | Where | Apply / Checklist |", "|---|---|---|---|---|---|"]
        for o in exp_openings:
            action = f"[Before you apply]({exp_link(o['checklist_url'])})" if o.get("checklist_url") else f"[Review & apply]({exp_link(o['url'])})"
            exp_rows.append(
                f"| {text(o['employer'])} | [{text(o['title'])}]({exp_link(o['url'])}) | {text(o['specialty'])} | {text(o['prior_experience'])} | {text(o['where'])} | {action} |"
            )
        page(
            "experienced-rn-fellowships.md",
            "Experienced RN Fellowships and Specialty Transition Programs (2027)",
            f"{len(exp_openings)} verified paid nursing fellowships and transition programs that explicitly train experienced RNs moving into ICU, ED, OR, L&D, pediatrics or stepdown without prior specialty experience.",
            [
                f"**{len(exp_openings)} verified openings reviewed from full employer postings. Checked {exp_checked}.**",
                "",
                "Already licensed with bedside or clinic experience and ineligible for a new-grad nurse residency, yet missing the specialty experience standard ads require? Each opening below was reviewed from its complete employer description to confirm whether experienced switchers are accepted and trained into the new unit.",
                "",
                f"[Filter by target specialty, state and prior-experience bar on NursingJobs.Now]({exp_link(SITE + '/specialty-training-jobs-for-experienced-nurses')})",
                "",
                *exp_rows,
                "",
                ask,
                "",
                f"[All paid RN training programs](README.md) · [New RN jobs by email, three times a week]({link('/job-alerts?alert=registered-nurse%2Frole')})",
            ],
        )
        written["data/experienced-fellowships.json"] = json.dumps(
            {
                "source": "NursingJobs.Now (https://nursingjobs.now/specialty-training-jobs-for-experienced-nurses)",
                "license": "CC BY 4.0",
                "checked": exp_checked,
                "count": len(exp_openings),
                "openings": [
                    {
                        "employer": o["employer"],
                        "title": o["title"],
                        "specialty": o["specialty"],
                        "track": o["track"],
                        "prior_experience": o["prior_experience"],
                        "where": o["where"],
                        "pay": o.get("pay"),
                        "evidence": o.get("evidence"),
                        "url": exp_link(o["url"]),
                        "checklist_url": exp_link(o["checklist_url"]) if o.get("checklist_url") else None,
                    }
                    for o in exp_openings
                ],
            },
            indent=1,
            ensure_ascii=False,
        ) + "\n"

    more = [f"[All training programs for nurses](../README.md) · [New RN jobs by email, three times a week]({link('/job-alerts?alert=registered-nurse%2Frole')})"]
    said = lambda n: f"{n} open job{'' if n == 1 else 's'}"
    for key, some in ranked:
        name, about = PROGRAMS.get(key, OTHER)
        if key != "other":
            page(f"programs/{key}.md", f"{name} Training Programs for Nurses (2027)", f"{said(len(some))} that train a licensed nurse for {name}, with the place and the pay each posting states. Updated every day.",
                 [f"**{said(len(some))} whose title says the employer trains you. Updated {read}.**{' ' + about if about else ''}", "", note, "", *rows(some), "", ask, "", f"[What this work pays, state by state]({link('/salaries/' + key)}) · " + more[0]])
    for name, some in sorted(states.items()):
        page(f"states/{slug(name)}.md", f"Paid Nurse Training Programs in {name} (2027)", f"{said(len(some))} in {name} that train a licensed nurse for a specialty, with the pay each posting states. Updated every day.",
             [f"**{said(len(some))} in {name} whose title says the employer trains you. Updated {read}.**", "", note, "", *rows(some), "", ask, "",
              f"[All registered nurse jobs in {name}](https://github.com/{OWNER}/Registered-Nurse-Jobs-2027/blob/main/states/{slug(name)}.md) · " + more[0]])

    employers = {j["employer"] for j in jobs}
    exp_callout = (
        [f"**Already an experienced nurse switching specialties (ineligible for new-grad residencies)?** See [{len(exp_openings)} verified experienced-RN fellowships and transition programs](experienced-rn-fellowships.md) or [filter by specialty and prior experience on NursingJobs.Now]({SITE}/specialty-training-jobs-for-experienced-nurses?utm_source=github&utm_medium=rn-specialty-switch).", ""]
        if exp_openings else
        [f"**Already an experienced nurse switching specialties?** [Compare verified experienced-RN fellowships and transition programs]({SITE}/specialty-training-jobs-for-experienced-nurses?utm_source=github&utm_medium=rn-specialty-switch).", ""]
    )
    front = [
        f"# {ME['title']}", "", "Open jobs that train a licensed nurse for a new specialty while paying them: operating room programs (Periop 101), critical care, emergency, labor and delivery, dialysis and more.", "",
        *exp_callout,
        f"**{len(jobs)} open jobs at {len(employers)} employers in {len(states)} states say in their title that they train you. Updated {read}.**", "",
        f"[NursingJobs.Now]({link('/')}) reads the employers' own job sites every night, and this list follows once a day. A job leaves it when the employer takes it down.", "", f"> {note}", "", ask, "",
        "## By specialty", "", ", ".join(f"[{PROGRAMS[k][0]}](programs/{k}.md) ({len(v)})" for k, v in ranked if k != "other"), "",
        "## By state", "", ", ".join(f"[{n}](states/{slug(n)}.md) ({len(v)})" for n, v in sorted(states.items())), ""]
    end = [
        "## Not finding your city?", "",
        "Many hospitals train nurses in groups that start on set dates, and do not always say so in a job title. Ask the nurse recruiter for \"Periop 101\", \"critical care fellowship\" or \"transition to specialty\", and when the next group starts.", "",
        "## More for nurses changing units", "",
        f"- [Every open job with paid training for nurses, with filters]({link('/paid-training-healthcare-jobs/nurses')})", f"- [Which specialties pay the most]({link('/highest-paying-nursing-specialties')})",
        f"- Practice before the interview: [telemetry, ACLS, stroke scale and more]({link('/nursing-exam-prep')})", f"- [What a contract can make a nurse pay back, state by state](https://github.com/{OWNER}/us-nurse-contract-laws)",
        f"- [New RN jobs by email, three times a week]({link('/job-alerts?alert=registered-nurse%2Frole')})", "",
        "## Other lists", "", f"- [Registered nurse jobs by state](https://github.com/{OWNER}/Registered-Nurse-Jobs-2027)", f"- New graduate? [New grad nurse jobs and residencies](https://github.com/{OWNER}/2027-New-Grad-Nurse-Jobs)",
        f"- [Paid CNA training by state](https://github.com/{OWNER}/Paid-CNA-Training-by-State-2027)", f"- [LPN and LVN jobs by state](https://github.com/{OWNER}/LPN-LVN-Jobs-2027)", "",
        "The same list as data: [data/programs.json](data/programs.json), free to reuse with credit (CC BY 4.0). Does your hospital train nurses and is missing here? Write to hello@nursingjobs.now.", ""]

    def tables(n):
        out = []
        for key, some in ranked:
            name, about = PROGRAMS.get(key, OTHER)
            rest = f"[All {len(some)}](programs/{key}.md)" if len(some) > n and key != "other" else ""
            out += [f"## {name}", "", *([about, ""] if about else []), *rows(some[:n]), "", *([rest, ""] if rest else [])]
        return out
    room = README_CHARS - len("\n".join(front + end)) - 1_000
    each = max((n for n in range(1, max(map(len, programs.values())) + 1) if len("\n".join(tables(n))) <= room), default=1)
    written["README.md"] = "\n".join(front + tables(each) + end)
    if len(written["README.md"]) > README_CHARS:
        sys.exit(f"the front page is {len(written['README.md'])} characters")

    written["data/programs.json"] = json.dumps({"source": "NursingJobs.Now (https://nursingjobs.now)", "license": "CC BY 4.0", "updated": doc["read"], "note": note,
        "jobs": [{"title": j["title"], "employer": j["employer"], "where": j["where"], "states": j["states"], "pay": j["pay"], "trains_for": (j.get("trained_for") or {}).get("name"), "posted_on": j["posted"], "url": link(j["url"])} for j in jobs]},
        indent=1, ensure_ascii=False) + "\n"
    pages = f"https://{OWNER}.github.io/{ME['repo']}/"
    written["data/pages.txt"] = "\n".join([pages] + sorted(pages + p[:-3] + ".html" for p in written if p.endswith(".md") and p != "README.md")) + "\n"
    # A page that no longer has a job would show closed jobs as open.
    for folder in ("programs", "states"):
        old = os.path.join(ROOT, folder)
        for name in os.listdir(old) if os.path.isdir(old) else []:
            if name.endswith(".md") and f"{folder}/{name}" not in written:
                os.remove(os.path.join(old, name))
    for path, body in written.items():
        full = os.path.join(ROOT, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(body)
    print(f"{len(jobs)} training jobs, {len(employers)} employers, {len(states)} states, {len(programs)} kinds, front page {len(written['README.md'])} characters")


if __name__ == "__main__":
    main()
