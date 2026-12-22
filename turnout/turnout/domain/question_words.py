"""Word lists Ask reads questions with: filler words, negations and everyday English words.

These are plain sets so anyone can read them and add a word. They answer three questions:
* Is a word filler that never changes the meaning? (STOP_WORDS)
* Does a word turn the question around? (NEGATIONS)
* Is a word ordinary English, so it must never be taken as a misspelled name? (COMMON_WORDS)
* Is the question an order ("book Daniel", "delete Maya")? (ACTION_WORDS: Ask only looks up)
* Does a word describe an age ("under 18", "minors")? (AGE_WORDS)
"""

from __future__ import annotations

import re


def _words(text: str) -> frozenset[str]:
    """A set of words from text written one after another (easier to read than quotes)."""
    return frozenset(text.split())


# Filler: these words never change what a question asks, so they are always "used".
# "or" is deliberately missing: Ask cannot answer "this OR that", so it must say so.
STOP_WORDS = _words(
    """
    a an the is are am was were be been being do does did done have has had having who whom
    whose what which when where how can could would will should shall might must please i me
    my mine we us our ours you your it its they them their there here this that these those
    of in on at for to from by with about into as and any all some anyone someone somebody
    anybody everyone everybody people person list show tell give see get got want like just
    also currently now right still so far yet ever much many one ones lot up out then than
    let lets know find date dates day days time times go going anything everything something
    anyone kindly hey hi hello ok okay thanks thank you but else really currently please
    """
)

# Words that turn a question around ("who can NOT drive"). Contractions are spelled out
# first, so "can't" arrives here as "cannot" and "isn't" as "is not".
NEGATIONS = frozenset({"not", "cannot", "no", "never", "without", "nobody", "none"})

# After these words a name is likely ("hours FOR Danl", "when does Dante ..."), so only
# here (or with a capital letter, or 's) may an unknown word be read as a misspelled name.
NAME_SLOT_WORDS = frozenset({"for", "did", "does", "is", "about", "has", "was", "of", "by"})

# Contractions spelled out before reading, so negations are always seen.
CONTRACTIONS = {
    "can't": "cannot",
    "won't": "will not",
    "shan't": "shall not",
    "n't": " not",  # isn't, doesn't, didn't, aren't, wasn't, haven't, hasn't, don't
}

# Ordinary English words. A word on this list is never guessed to be a misspelled name or
# skill, which is what stopped "close" being read as Chloe and "more" as Moreau.
COMMON_WORDS = _words(
    """
    able about above across act add added after again against age ago ahead air all almost
    alone along already always among amount another answer anything april area around arrive
    art ask asked august away back bad base be bear became because become bed before began
    begin behind believe bell below best better between big bill bit black blue board body
    book both bottom box boy break bring brought build bus busy but buy call came car care
    carry case cause center certain change check child children city class clean clear close
    closed closing cold cole color come coming common complete could country course cover
    covered cut dark data date dear decide deep did different do does dog done door down
    draw drop during each early earth easy eat end enough even evening every example eye
    face fact fall family far fast father feel feet few field fill final fine fire first
    fish five fly follow food foot form four fox free friend front frost full game gave
    general girl give go gone good got grace great green ground group grow had half hand
    happen happy hard has have head hear heard help her here high him his hold home hope
    horse hot hour hours house how idea important inch into island job june keep kind king
    knew know land large last late later lead learn least leave left less letter life light
    like line list little live long look lost lot love low made main make man many map mark
    marsh may mean men might mile mind minute miss money month moon more morning most mother
    move much music must name near need never new next night no north note nothing notice
    now number of off often old olive once only open order other our out over own page paper
    park part party pass past pay people person picture piece place plan plant play point
    poor possible power probably problem pull put question quick quickly quite rain ran
    rather reach read ready real really record red remember rest right river road rock room
    rose round rule run said same saw say school sea second see seem seen self send sense
    sent set several shall she ship short should show side sign simple since sing sit six
    size sleep slow small snow so some something song soon sound south space speak special
    spell stand star start state stay step still stop story street strong study such sun
    sure table take talk teach team tell ten than that their them then there these thing
    think third those though thought three through time tired today together told too took
    top total toward town tree true try turn two under until up upon us use usual very voice
    wait walk wall want war warm was watch water way weather week weight well went were west
    what wheel when where which while white who whole why wide will wind window wish with
    without woman women wonder wood word work world would write wrong year yes yet young
    """
)


# An order instead of a question. Ask never changes anything: it says where the action is done.
# Each verb points to a kind of action; the services hold the sentence and the screen for each.
ACTION_WORDS = {
    "book": "book", "assign": "book", "put": "book", "sign": "book", "enroll": "book",
    "cancel": "cancel", "drop": "cancel", "unbook": "cancel",
    "delete": "remove", "remove": "remove", "archive": "remove", "erase": "remove",
    "add": "add", "create": "add", "make": "add",
    "edit": "edit", "change": "edit", "update": "edit", "rename": "edit", "fix": "edit",
    "close": "close", "import": "import", "upload": "import",
    "export": "export", "print": "export", "download": "export", "backup": "backup",
    "restore": "backup", "email": "message", "message": "message",
    "call": "message", "remind": "message", "contact": "message", "notify": "message",
    "approve": "approve", "undo": "undo",
}  # fmt: skip

# Words in front of an order that do not change it: "please book ...", "can you delete ...".
ACTION_LEAD = frozenset({"please", "can", "could", "would", "you", "i", "want", "to", "go",
                         "ahead", "and", "now", "lets", "let", "us", "need"})  # fmt: skip

# Age words: "under 18", "younger than 16", "over 65", "18 or older", "aged 16", "minors".
AGE_BELOW = frozenset({"under", "below", "younger"})
AGE_ABOVE = frozenset({"over", "above", "older"})
AGE_GROUPS = {"minor": (0, 17), "minors": (0, 17), "teen": (13, 19), "teens": (13, 19),
              "teenager": (13, 19), "teenagers": (13, 19), "adult": (18, 200),
              "adults": (18, 200), "kids": (0, 17), "youth": (0, 17)}  # fmt: skip

# Report groups: "hours by program", "hours per month".
GROUP_WORDS = {"program": "program", "programs": "program", "month": "month",
               "months": "month", "monthly": "month", "volunteer": "volunteer",
               "volunteers": "volunteer", "person": "volunteer", "people": "volunteer",
               "skill": "skill", "skills": "skill", "age": "age_band",
               "ages": "age_band"}  # fmt: skip


# Tense. A question in the past ("did", "been", "came") is never answered with shifts to come,
# and one about what is coming ("will") never with what already happened.
PAST_WORDS = _words(
    "did done was were been had worked came attended missed showed served logged ago went "
    "yesterday skipped turned volunteered"
)
FUTURE_WORDS = _words("will upcoming coming")

# A volunteer's words for themself; read as their own name when nothing else fits.
SELF_WORDS = _words("i me my myself mine")

# A whole question made only of these words is a greeting: Ask answers with examples.
GREETING_WORDS = _words(
    "hello hi hey thanks thank you help good morning afternoon evening there ok okay please "
    "cheers yo start hiya"
)

# Superlatives ("which program has the MOST hours") and what can be ranked.
MOST_WORDS = _words("most highest biggest best busiest oldest")
FEWEST_WORDS = _words("fewest least lowest worst quietest youngest")
RANK_MEASURES = {"hour": "hours", "hours": "hours", "open": "open", "help": "open",
                 "short": "open", "places": "open", "spots": "open", "spot": "open",
                 "attendance": "attendance", "attended": "attendance", "missed": "missed",
                 "noshows": "missed", "absences": "missed", "misses": "missed",
                 "shifts": "shifts"}  # fmt: skip
RANK_GROUPS = {"program": "program", "programs": "program", "day": "day", "days": "day",
               "weekday": "day", "who": "volunteer", "volunteer": "volunteer",
               "person": "volunteer", "shift": "shift"}  # fmt: skip

# Things Ask does not answer, with the reason it gives.
UNSUPPORTED = {
    "birthday": "Ask does not answer questions about birthdays.",
    "birthdays": "Ask does not answer questions about birthdays.",
    "salary": "Turnout does not keep pay.",
    "weather": "Turnout does not know the weather.",
}


def stem(word: str) -> str:
    """Crude stem: drive, drives, driver, drivers and driving all become 'driv'.

    The ending is cut until none is left, so "missed" and "miss" both end as "mis".
    """
    w = re.sub(r"[^a-z0-9]", "", word.lower())
    while True:
        for suffix in ("ing", "ers", "er", "ed", "es", "s", "e"):
            if w.endswith(suffix) and len(w) - len(suffix) >= 3:
                w = w[: -len(suffix)]
                break
        else:
            return w
