"""NBA teams as ESPN abbreviates them, with Hebrew display names."""

TEAMS_HE = {
    "ATL": "אטלנטה",
    "BOS": "בוסטון",
    "BKN": "ברוקלין",
    "CHA": "שארלוט",
    "CHI": "שיקגו",
    "CLE": "קליבלנד",
    "DAL": "דאלאס",
    "DEN": "דנבר",
    "DET": "דטרויט",
    "GS": "גולדן סטייט",
    "HOU": "יוסטון",
    "IND": "אינדיאנה",
    "LAC": "קליפרס",
    "LAL": "לייקרס",
    "MEM": "ממפיס",
    "MIA": "מיאמי",
    "MIL": "מילווקי",
    "MIN": "מינסוטה",
    "NO": "ניו אורלינס",
    "NY": "ניקס",
    "OKC": "אוקלהומה סיטי",
    "ORL": "אורלנדו",
    "PHI": "פילדלפיה",
    "PHX": "פיניקס",
    "POR": "פורטלנד",
    "SAC": "סקרמנטו",
    "SA": "סן אנטוניו",
    "TOR": "טורונטו",
    "UTAH": "יוטה",
    "WSH": "וושינגטון",
}

TEAMS_EN = {
    "ATL": "Atlanta Hawks", "BOS": "Boston Celtics", "BKN": "Brooklyn Nets",
    "CHA": "Charlotte Hornets", "CHI": "Chicago Bulls", "CLE": "Cleveland Cavaliers",
    "DAL": "Dallas Mavericks", "DEN": "Denver Nuggets", "DET": "Detroit Pistons",
    "GS": "Golden State Warriors", "HOU": "Houston Rockets", "IND": "Indiana Pacers",
    "LAC": "LA Clippers", "LAL": "Los Angeles Lakers", "MEM": "Memphis Grizzlies",
    "MIA": "Miami Heat", "MIL": "Milwaukee Bucks", "MIN": "Minnesota Timberwolves",
    "NO": "New Orleans Pelicans", "NY": "New York Knicks", "OKC": "Oklahoma City Thunder",
    "ORL": "Orlando Magic", "PHI": "Philadelphia 76ers", "PHX": "Phoenix Suns",
    "POR": "Portland Trail Blazers", "SAC": "Sacramento Kings", "SA": "San Antonio Spurs",
    "TOR": "Toronto Raptors", "UTAH": "Utah Jazz", "WSH": "Washington Wizards",
}


def he(abbr: str) -> str:
    return TEAMS_HE.get(abbr, abbr)
