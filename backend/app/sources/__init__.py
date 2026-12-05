from . import ats, boards

# name -> (fetch function, needs API key env var or None)
SOURCES = {
    "Greenhouse": (ats.greenhouse, None),
    "Lever": (ats.lever, None),
    "Ashby": (ats.ashby, None),
    "SmartRecruiters": (ats.smartrecruiters, None),
    "Workday": (ats.workday, None),
    "RemoteOK": (boards.remoteok, None),
    "Remotive": (boards.remotive, None),
    "WeWorkRemotely": (boards.weworkremotely, None),
    "Himalayas": (boards.himalayas, None),
    "Jobicy": (boards.jobicy, None),
    "Adzuna": (boards.adzuna, "ADZUNA_APP_ID / ADZUNA_APP_KEY"),
    "JSearch": (boards.jsearch, "RAPIDAPI_KEY"),
}
