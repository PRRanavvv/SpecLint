"""Word forms and hint lists.

Nothing here decides on its own what a spec is about. `clauses.py` reads structure first and
uses these lists to settle cases that structure leaves open, such as "report" (noun or verb).
"""

from __future__ import annotations

from functools import lru_cache
import re

VERBS = set(
    """
    accept access acknowledge activate add adjust alert allocate allow amend annotate answer appear apply approve archive
    arrange ask assign attach authenticate authorize authorise award ban begin block book borrow browse build buy calculate call
    cancel capture catalogue change charge chat check choose claim classify clear click close collect combine comment compare
    complete compose configure confirm connect consume contact contain control convert copy correct count create customize
    customise deactivate decide decline decrease define delete deliver demote deny deploy deposit describe detect determine
    disable disconnect discard dismiss display dispatch dispute donate download draft drag draw drop duplicate edit elect email
    enable encrypt end enforce enrol enroll ensure enter erase escalate estimate evaluate exceed exchange exclude execute expire
    explain export extend extract fail fetch file fill filter find finish fix flag follow forget format forward freeze generate
    get give grade grant group handle hide highlight hold identify ignore import include increase inform initiate insert
    inspect install invite issue join keep kick label last launch leave lend let limit link list load locate lock log lose mail
    maintain make manage mark match measure merge message migrate modify monitor move mute name navigate need notify number
    obtain offer open order override own park pass pause pay perform permit pick pin place play post preview prevent print
    process produce prompt promote provide publish purchase push query queue raise rank rate reach read reassign receive
    recommend reconnect record recover redeem redirect reduce refer refresh refund refuse register reject release reload remain
    remind remove rename render renew reopen reorder repeat replace reply report repost request require reschedule resend reserve
    reset resize resolve respond restart restore restrict resume retain retrieve retry return reuse review revoke reward rotate
    route run save scan schedule score search see select sell send separate set share ship show sign skip snooze sort specify
    split stand start state stay stop store stream submit subscribe suggest summarize summarise support suspend swap switch sync
    synchronize synchronise tag take terminate test tip toggle top trace track train transcribe transfer translate trigger turn
    type unassign unblock undo unfollow unfreeze uninstall unlink unlock unpublish unsubscribe update upgrade upload upvote use
    validate verify view visit void vote wait want warn watch withdraw work write zoom boot nuke roll plot revert scroll hand
    allocate archive bid book check close comment downgrade grow heat help listen look navigate opt participate react reach
    borrow hire page rent ring say recalculate reconcile regenerate remap rewrite tell text tap try unlist unmute unpin unshare vary weigh
    """.split()
)

# Verbs that are just as often nouns. Without a determiner after them they are read as nouns.
NOUN_VERBS = (
    """
    access alert answer award ban block book call cancel change charge chat check claim click comment contact control copy count
    display draft drop email end estimate exchange export file filter flag format grade grant group highlight hold import invite
    issue label last launch lead limit link list load lock log mail mark match measure message name number offer open order
    page pass pause pin place play post preview process produce purchase query queue rank rate reach record refund release report
    request reserve return review reward route sale scan schedule score search set share ship sign split stand
    state store stream support swap switch tag test tip top trace track train transfer trigger turn type update
    upgrade upload view visit vote wait 
    """.split()
)

IRREGULAR_PARTICIPLES = {
    "begin": "begun", "build": "built", "buy": "bought", "choose": "chosen", "draw": "drawn", "find": "found", "forget": "forgotten",
    "freeze": "frozen", "get": "received", "give": "given", "hide": "hidden", "hold": "held", "keep": "kept", "leave": "left",
    "lend": "lent", "let": "let", "lose": "lost", "make": "made", "override": "overridden", "pay": "paid", "put": "put",
    "read": "read", "resend": "resent", "reset": "reset", "run": "run", "see": "seen", "sell": "sold", "send": "sent",
    "set": "set", "show": "shown", "split": "split", "take": "taken", "undo": "undone", "unfreeze": "unfrozen",
    "withdraw": "withdrawn", "write": "written", "cut": "cut", "do": "done", "drive": "driven", "tell": "told", "swear": "sworn",
    "teach": "taught", "win": "won", "wear": "worn", "speak": "spoken", "spend": "spent", "throw": "thrown", "hear": "heard",
    "meet": "met", "feed": "fed", "lay": "laid", "bring": "brought", "catch": "caught", "bind": "bound", "steal": "stolen",
}
# Only for writing: "the shop is shut" and "the link is broken" describe a state, so they are not read as actions.
WRITTEN_ONLY = {"blow": "blown", "break": "broken", "grow": "grown", "hang": "hung", "shut": "shut", "tear": "torn", "wind": "wound"}
DOUBLES = set(
    """ban cancel chat control drag drop flag label log map pin plan refer rip scan ship skip snap stop submit swap tag tip top
    transfer travel trim clip flip wrap permit admit commit defer equip fit hug jot knit omit occur prefer rebut remit rub shop
    slot spot step strip zip unpin untag uncheck model signal""".split()
) - {"uncheck"}

# Verbs that describe a situation instead of doing something to an object.
STATIVE = set(
    """appear be become belong contain cost equal exceed exist fail gain get have include know last lose match mean need own
    reach receive remain require see seem stay support want work expire end leave respond happen depend load decline close show
    arrive bounce pass run go""".split()
)
# What things do on their own: "the lamp glows", "payments settle overnight".
HAPPENS = set(
    """ascend beep blink boil brake brighten buzz charge chime circle climb cool crawl decrease descend dim disappear drain drift drip drop dry evaporate fade fall flash flicker float flow fly fold freeze glow
    grow halt heat hover hum idle increase land lapse melt move overheat park pulse reappear reboot recede reload renew reset restart retract return reverse ring rise rotate settle shine sink sleep slide slow
    spin start stop swing sync tilt travel turn unfold vanish vibrate wake whistle wilt accelerate decelerate synchronize synchronise open close lock unlock run crash change end begin finish""".split()
)
# Things that people do to something, but that a page or a list also does by itself: "the total updates".
CHANGES_ITSELF = HAPPENS | {"load", "refresh", "save", "scale", "shift", "sort", "submit", "switch", "update"}
# Verbs whose text after them describes the subject: "should feel modern".
COPULAR = {"feel", "seem", "remain", "stay", "become", "sound", "appear", "look"}
INTRANSITIVE = set(
    """browse chat check click comment donate enrol enroll expire fail leave log login navigate pay play register reply respond
    scroll search sign start stop subscribe travel unsubscribe vote wait work zoom arrive apply participate go act proceed""".split()
)
READ_ONLY = set(
    """view see read browse search filter sort list find open display show preview compare track monitor look check watch
    toggle switch collapse expand hide zoom scroll navigate play listen visit see inspect highlight""".split()
)

PEOPLE = set(
    """admin administrator adult agent analyst applicant approver architect assistant attendee auditor author beneficiary borrower
    boss buyer candidate caregiver cashier chef child client clerk clinician coach colleague contact contractor cook courier
    crew customer dentist developer director dispatcher doctor donor driver editor employee employer engineer everybody everyone
    anybody anyone expert family farmer friend guardian guest guide homie host individual instructor invitee judge landlord lawyer lead
    leader learner lecturer librarian manager member mentor merchant moderator neighbour neighbor nobody nurse officer operator organiser
    organizer owner parent participant partner passenger patient payer payee peer people person personnel pharmacist physician pilot planner
    player principal professor provider publisher pupil reader receptionist recipient registrar representative requester resident
    reviewer rider secretary seller sender shopper someone staff steward student subscriber supervisor supplier support surgeon
    teacher team teammate technician tenant tester therapist trainer traveller traveler treasurer trustee tutor uploader user
    hr accountant consultant relative spouse sibling intern paramedic scientist president chief captain attendant
    vendor veterinarian viewer visitor volunteer voter winner worker writer whoever stakeholder""".split()
)
NOT_PEOPLE = set(
    """order folder printer scanner server reminder number letter offer paper filter calendar counter timer header footer banner
    transfer register container controller sensor monitor error color colour floor door factor vector power tower layer marker
    pointer browser computer router adapter newsletter parameter character cover paper poster sticker trigger cluster parser
    loader spinner slider picker answer quarter semester weather water summer winter tier barrier identifier provider-id motor
    author-id mirror indicator processor calculator generator simulator refrigerator tracker locker drawer buffer center centre
    chapter charter voucher other another customer-id bumper freezer cooler heater boiler tracker launcher helper chat-bot
    detector projector charger speaker amplifier transmitter transponder conveyor elevator escalator compressor ventilator
    regulator resistor capacitor breaker washer dryer dishwasher toaster blender mixer sprinkler beeper buzzer breathalyzer
    defibrillator humidifier purifier inverter alternator receiver rotor reactor tractor trailer camcorder
    playlist checklist wishlist shortlist watchlist waitlist allowlist blocklist denylist whitelist blacklist pricelist roster ledger binder
    wrapper divider shutter ladder scooter helicopter mower hoover cooker dimmer hammer shelter ticker""".split()
)
SYSTEM_NOUNS = set(
    """system app application platform site website service server api backend frontend software product tool bot page screen form
    feature dashboard device database job webhook integration portal checkout module program engine thermostat scanner""".split()
)
BROAD_PEOPLE = {"user", "anyone", "anybody", "everyone", "everybody", "person", "people", "visitor", "guest", "someone"}

IRREGULAR_PLURALS = {
    "children": "child", "men": "man", "women": "woman", "people": "people", "staff": "staff", "data": "data", "media": "media",
    "criteria": "criterion", "indices": "index", "matrices": "matrix", "feet": "foot", "mice": "mouse", "analyses": "analysis",
    "statuses": "status", "bonuses": "bonus", "buses": "bus", "viruses": "virus", "movies": "movie", "cookies": "cookie", "homies": "homie", "selfies": "selfie", "calories": "calorie",
    "shelves": "shelf", "leaves": "leave", "halves": "half", "lives": "life", "knives": "knife", "wives": "wife", "quizzes": "quiz",
    "criterion": "criterion", "ties": "tie", "pies": "pie", "series": "series", "species": "species",
}
SAME_IN_SINGULAR = set(
    """goods sales analytics settings statistics details credentials news series species status bonus virus campus census corpus
    access address business process progress success canvas atlas gas bus lens class pass basis analysis diagnosis emphasis thesis
    sms gps dns https css js aws ios os kudos economics logistics mathematics physics savings premises earnings always
    previous various this its us plus focus menus""".split()
) - {"menus"}

# Slang the first version understood, kept so informal specs still read correctly.
SLANG = {
    "homie": "member", "peer": "member", "teammate": "member", "crew": "team", "repo": "repository",
    "boot": "remove", "kick": "remove", "nuke": "delete",
}
SLANG_STATES = {"borked": "failed", "broken": "failed", "busted": "failed", "fried": "failed"}

# Claims nobody can test, unless a measurement comes with them.
MEASURED = re.compile(r"\b\d+(?:\.\d+)?\s*(?:ms|milliseconds?|s|secs?|seconds?|mins?|minutes?|hours?|days?|%|percent|clicks?|steps?|taps?)(?!\w)", re.I)
QUALITY = "fast|quick|easy|simple|intuitive|seamless|modern|smooth|responsive|reliable|secure|safe|robust|scalable|efficient|flexible|friendly|user-friendly|clean|nice|good|great|smart|convenient|powerful|performant|lightweight|appropriate|reasonable|relevant|normal|beautiful|elegant|sensible|suitable|timely"
VAGUE_PREDICATE = re.compile(
    rf"\b(?:be|is|are|feels?|looks?|seems?|stays?|remains?|loads?|works?|runs?|responds?|becomes?|make (?:it|this|them)|keep (?:it|this|them)|and|or|as|very|really|more|so|too|{QUALITY}),?\s+"
    rf"(?:(?:very|really|more|as|so|super|reasonably|fairly|pretty|and|or)\s+)*(?P<word>{QUALITY})(?=\s*(?:$|[.,;:!?)]|\b(?:and|or|to|for|enough|but|when|while|on|in|at|with|as|even)\b))",
    re.I,
)
VAGUE_MANNER = re.compile(
    r"(?<!/)\b(?P<word>quickly|easily|seamlessly|smoothly|efficiently|reliably|securely|intuitively|promptly|(?<!as )soon|eventually|maybe|probably|possibly|perhaps|hopefully|"
    r"periodically|occasionally|asap|as soon as possible|in a timely (?:manner|fashion)|(?:as|when|whenever|where|if) (?:needed|necessary|appropriate|possible)|"
    r"some time|a while|etc|and so on|(?:long|big|large|small|often|early|loud|bright|strong|clear) enough|(?:fast|quick)(?=\s*(?:$|[.;!?])))\b(?!/)",
    re.I,
)
VAGUE_BEFORE_NOUN = re.compile(r"\b(?P<word>reasonable|appropriate|user-friendly|intuitive|seamless|relevant|sensible|suitable|timely|modern)\s+[a-z]", re.I)

# Different verbs for the same change, so that "remove a file" and "delete a file" can be compared.
SAME_ACTION = {
    "erase": "delete", "discard": "delete", "purge": "delete", "nuke": "delete", "remove": "delete", "modify": "edit",
    "amend": "edit", "change": "edit", "update": "edit", "alter": "edit", "see": "view", "read": "view", "purchase": "buy",
    "retain": "keep", "store": "keep", "kick": "delete", "boot": "delete", "issue": "send", "hand over": "transfer", "authorise": "authorize",
}


@lru_cache(maxsize=4096)
def singular(word: str) -> str:
    lowered = word.lower()
    if lowered in IRREGULAR_PLURALS:
        return IRREGULAR_PLURALS[lowered]
    if lowered in SAME_IN_SINGULAR or lowered.endswith(("ss", "us", "is", "'s")) or len(lowered) < 3 or lowered in {"has", "was", "yes"} or not lowered.endswith("s"):
        return word
    if lowered.endswith("ies"):
        return word[:-3] + "y"
    if lowered.endswith(("sses", "shes", "ches", "xes", "zzes")):
        return word[:-2]
    if lowered.endswith("oes") and lowered not in {"shoes", "toes"}:
        return word[:-2]
    return word[:-1]


def is_plural(word: str) -> bool:
    lowered = word.lower()
    return lowered in {"goods", "sales", "settings", "details", "people", "staff", "children", "men", "women"} or singular(lowered) != lowered


@lru_cache(maxsize=4096)
def participle(verb: str) -> str:
    head, _, rest = verb.partition(" ")
    if head in IRREGULAR_PARTICIPLES:
        form = IRREGULAR_PARTICIPLES[head]
    elif head in WRITTEN_ONLY:
        form = WRITTEN_ONLY[head]
    elif head in DOUBLES:
        form = f"{head}{head[-1]}ed"
    elif head.endswith("e"):
        form = f"{head}d"
    elif re.search(r"[^aeiou]y$", head):
        form = f"{head[:-1]}ied"
    else:
        form = f"{head}ed"
    return f"{form} {rest}".strip()


def present(verb: str) -> str:
    """"apply" -> "applies", "log out" -> "logs out"."""
    head, _, rest = verb.partition(" ")
    if head in {"have", "do", "go"}:
        form = {"have": "has", "do": "does", "go": "goes"}[head]
    elif re.search(r"(?:s|x|z|ch|sh|do)$", head):
        form = f"{head}es"
    elif re.search(r"[^aeiou]y$", head):
        form = f"{head[:-1]}ies"
    else:
        form = f"{head}s"
    return f"{form} {rest}".strip()


_BASE_BY_PARTICIPLE = {participle(verb): verb for verb in sorted((VERBS | set(IRREGULAR_PARTICIPLES)) - set(WRITTEN_ONLY)) if verb != "get"}


@lru_cache(maxsize=4096)
def base_of_participle(word: str) -> str | None:
    """"disputed" -> "dispute". None when the word is not a past participle."""
    word = word.lower()
    if word in _BASE_BY_PARTICIPLE:
        return _BASE_BY_PARTICIPLE[word]
    if not word.endswith("ed") or len(word) < 5 or word in {"need", "speed", "feed", "seed", "indeed", "hundred", "embed", "exceed"}:
        return None
    if word.endswith("ied"):
        return f"{word[:-3]}y"
    stem = word[:-2]
    if re.search(r"([bdfgklmnprtv])\1$", stem) and not stem.endswith("ll"):
        return stem[:-1]
    if re.search(r"(?:[aiou]t[ae]?|[aiu]t|[iy]z|[aeiou]s|[aiu]c|[aiou]v|[lr]v|[nr]s|[dn]g|[aeiou]g|[iu]r|[bcgpt]l|ut|ak|ok|ik|um|im|in)$", stem) and stem not in {"visit", "edit", "limit", "audit", "submit"}:
        return f"{stem}e"
    return stem


@lru_cache(maxsize=4096)
def base_of_present(word: str) -> str | None:
    """"emails" -> "email", for third-person verbs in the hint list."""
    word = word.lower()
    if word == "has":
        return "have"
    for candidate in (word[:-1] if word.endswith("s") else "", word[:-2] if word.endswith("es") else "", f"{word[:-3]}y" if word.endswith("ies") else ""):
        if candidate and candidate in VERBS | STATIVE:
            return candidate
    return None


def base_of_gerund(word: str) -> str:
    stem = word.lower()[:-3]
    for candidate in (stem, f"{stem}e", stem[:-1]):
        if candidate in VERBS:
            return candidate
    return stem


def is_person(noun: str | None) -> bool:
    if not noun:
        return False
    noun = singular(noun.lower())
    if noun in PEOPLE:
        return True
    if noun in NOT_PEOPLE or noun in SYSTEM_NOUNS or noun.endswith("meter"):
        return False
    return len(noun) > 4 and bool(re.search(r"(?:er|or|ist|ian|eer|ee|man|woman)$", noun)) and noun not in {"committee", "coffee", "degree"}
