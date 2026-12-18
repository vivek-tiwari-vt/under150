"""Event detector: rules first (DECISIONS D2). Pure.

Port of `detect_hybrid` from scripts/bench/spike_detector.py: a speech-to-text spelling fix
(rapidfuzz ratio >= 85 against a short vocabulary), then clause-aware regex rules. A clause is a
question when it ends in "?" or starts with an auxiliary verb; questions cannot recognize or instruct,
and a negator within 3 words before an instruction cancels it.
An LLM fallback (adapters/llm) may later flag unmatched utterances; it never grants scored credit.
"""

from __future__ import annotations

import re

from rapidfuzz import fuzz, process

from under150.domain.models import Detector, EventType as E, ProtocolEvent

NEGATORS = re.compile(
    r"\b(don'?t|do not|never|not yet|no need to|wait|wouldn'?t|shouldn'?t|won'?t|not going to|can'?t|cannot)\b"
)
QUESTION_START = re.compile(r"^(is|was|does|did|has|have|are|were)\b")
VOCAB = [
    "address",
    "conscious",
    "normally",
    "normal",
    "floor",
    "breathing",
    "apartment",
    "emergency",
    "center",
    "chest",
    "awake",
    "compressions",
    "cardiac",
    "arrest",
]

R = {
    "addr": re.compile(
        r"\baddress\b|\bwhere('s| is) (your|the) emergency\b|\bcross street\b|\bwhat (city|street)\b|\blandmark\b|\blocation of (your|the) emergency\b|\bwhere are you\b(?! (now|right now|in the|inside|standing))|\bwhat('s| is) (your|the) location\b|\bwhere('s| is) the fire\b|\bwhere('re| are)? you at\b"
    ),
    # addr: "where are you now / right now / inside" asks where the caller stands (a fire), not the address.
    # shortcut: the lookahead is unconditional, so an opening "Where are you right now?" loses address credit; gate on call moment if a harness call shows it
    # an ask for the unit, not the word: "stay in your apartment" is not one
    "apt": re.compile(
        r"\b(what|which)('s| is)?( the| your)? (apartment|unit)\b|\b(apartment|unit) (number|or)\b|\bhouse or\b"
        r"|\bis (it|that|this) an? apartment\b|\bincluding the (apartment|unit)\b"
    ),
    "cb": re.compile(
        r"\bcalling from\b|\bcall ?back\b|\bphone number\b|\breach you\b|\bnumber (to|i can) (call|reach)\b|\bget your number\b"
        r"|\bwhat('s| is) (a |your |a good )?(good )?number\b|\bnumber (for you|if we)\b|^number$|^number you('re| are) (on|calling from)$|\byour (phone )?number\b|\bnumber you('re| are) on\b"
        r"|\bwhat number (are you on|can i|should (we|i)|do (we|i))\b|\bnumber,? phone\b|\bphone,? you got a number\b|\byou got a number\b|\bnumber you('re| are)? call(ing)? from\b"
    ),
    "consc": re.compile(
        r"\b(awake|conscious|responsive|answering you)\b|\b(will|does|can|is) (he|she|they) answer(ing)?\b"
    ),
    "breath_norm_q": re.compile(
        r"\bbreath\w*\b.*\bnormal\w*\b|\bnormal\w*\b.*\bbreath\w*\b|\bhow('s| is) (he|she|they) breathing\b"
        r"|\b(snoring|gasping|gurgling)\b|\bdescribe (the |his |her |their )?breathing\b|^is it normal\b"
        r"|\bhow('s| is)? (he|she|they) (is |are )?breath(ing|e|es)?\b|\bwhat kind of breathing\b|\bbreathing how\b|\bhow (he|she|they)('s| is| are) breathing\b"
        r"|\bwhat('s| is) (his|her|the|their) breathing (doing|like)\b|\btalk me through (his|her|the|their) breathing\b"
        r"|\bbreathing (regular|steady|noisy)\b"
        r"|\bbreath(ing|e|es)?\b.{0,25}\b(sound|sounds|look|looks)\b|\b(sound|look)s? (of|like)\b.{0,20}\bbreath|\bwhen (he|she|they) breathes?\b"
    ),
    "breath_q": re.compile(r"\bbreath(ing|e)\b|\bgetting (any )?air\b"),
    "recog": re.compile(
        r"\bcardiac arrest\b|\b(that'?s|this is|it'?s) (an )?arrest\b|^arrest$|\bheart (has )?stopped\b"
        r"|\bneeds? cpr\b|\bcpr now\b|^cpr$|\bcompressions now\b"
        r"|\b(start|starting|begin|do|doing) (cpr|chest compressions|compressions)\b|\b(how to do|through|start) cpr\b"
    ),
    "floor": re.compile(
        r"\b(get|pull|move|drag|slide|lift) (him|her|them) off the \w+\b.{0,40}\b(floor|ground)\b|"
        r"\b(get|pull|put|move|lay|lower|drag|slide|take|bring)\b.{0,30}\b(floor|ground)\b|\b(be|onto|to) (on )?the (floor|ground)\b|\b(need|want) (him|her|them) (down )?on the (floor|ground)\b|\bneed (him|her|them) flat\b"
        r"|\b(get|pull|put|lay|roll)\b.{0,15}\bflat on (his|her|their) back\b|\b(lay|put|get) (him|her|them)( down)? flat\b"
        r"|^flat on (his|her|their) back$|\bonto the (pavement|ground|floor)\b|^down on the (floor|ground)\b"
        r"|\bflat (in|on) (the|his|her|their) back\b|^down to (the )?floor\b|\bmust be on (the )?floor\b|^flat on the (floor|ground)\b"
    ),
    "hands": re.compile(
        r"\b(center|centre|middle) of (the |his |her |their )?chest\b|\bhands? on (his |her |their |the )?chest\b|\bother hand (on top|over)\b"
        r"|\b(center|centre|middle) chest\b|\bchest (center|centre|middle)\b|\bheel of (your |the |one )?hand\b.{0,30}\bchest\b|\bchest\b.{0,30}\bheel of (your |the |one )?hand\b"
    ),
    "push": re.compile(
        r"\b(push|press|pump|mash|shove)(ing)?\b(\s+\w+){0,3}?\s+(hard|fast|down)(er)?\b|\bpush hard\b|^hard and fast\b"
    ),
    "count": re.compile(r"\bcount\b|\bone two three\b"),
    "cont": re.compile(
        r"\b(don'?t|do not|no) (stop|quit)\b|\bkeep (going|it up|it going|at it|push|pushing|pressing|pumping|doing (compressions|cpr))\b"
        r"|\bcarry on\b|\bstay with it\b"
        r"|\b(you )?continue\b|\buntil (the )?(paramedics|help|ems|they|ambulance|medics)\b.{0,15}\b(take over|arrive|arrives|get there|gets there|come|comes|here)\b"
    ),
}
# Terse floor orders ("Him on floor, now", "Floor."): only as a statement, never inside a question (D33).
FLOOR_TERSE = re.compile(r"^((him|her|them) )?on (the )?floor\b|^floor$")
# Where / on what the patient lies (asked_position, cardiac only): asked as a question, never scored.
POSITION_Q = re.compile(
    r"\b(lying|laying) (on|down)\b|\bwhere('s| is) (he|she) (lying|laying)\b|\bsurface\b|\bwhat('s| is) (he|she) on\b"
    r"|^on the (bed|floor|ground|couch)$|^(is|are) (he|she) (on|in|up on) (the |a |his |her )?(bed|floor|ground|couch|sofa|chair|recliner)\b"
)
# Scenario-pack rules (issue #15). Each is grounded in a line of data/cards/<call_type>.csv.
SUBJ = r"(he|she|they|the (patient|person|man|woman))"
P = {
    # choking, CH3-CH6
    "can_speak": re.compile(
        rf"\b(can|could|is|are|was|were) {SUBJ} (still |even |able to )?(talk|talking|speak|speaking"
        r"|cough|coughing|say anything|make (a |any )?(sound|noise))\b(?! (normal|clear|strange|funny|right(?! now)|okay|ok|well))"
    ),
    "back_blows": re.compile(
        r"\bback blows?\b|\bblows? (on|to|between) (his|her|their|the) (back|shoulder)"
        r"|\b(hit|slap|strike|thump|pound)\b.{0,20}\b(his|her|their|the) back\b|\bbetween (the|his|her|their) shoulder blades\b|\bback then (belly|thrusts?)\b"
    ),
    "abd": re.compile(
        r"\babdominal thrusts?\b|\b(5|five) thrusts\b|\bback blows? (and|then) (five |5 )?thrusts\b|\bheimlich\b|\b(above|over) (the|his|her|their) (belly button|navel)\b"
        r"|\b(in and up|inward and upward|up and in)\b|\bback then (belly|thrusts?)\b"
    ),
    "alternate": re.compile(
        r"\balternat\w*\b|\bback and forth\b|\bswitch(ing)? between\b|\bkeep (doing|giving|repeating) (that|it|this|them|those)\b.{0,30}\buntil\b|\bkeep repeating\b|\bover and over\b|\bkeep (swapping|switching)\b|\bback then (belly|thrusts?)\b"
    ),
    # stroke, ST3-ST6
    "face": re.compile(
        r"\bsmile\b|\bdroop\w*\b|\bone side of (the|his|her|their) (face|mouth)\b|\b(his|her|their) face\b"
    ),
    "arm": re.compile(
        r"\b(raise|lift|hold|put up|stretch out)\b.{0,25}\barms?\b|\barms?\b.{0,20}\b(drift\w*|drop\w*|weak\w*|numb\w*)\b"
        r"|\b(drift\w*|weak\w*|numb\w*)\b.{0,20}\barms?\b|\bone drift\w*\b"
    ),
    "speech": re.compile(
        r"\bspeech\b|\bslur\w*\b|\b(repeat|say) (after me|a (simple )?(sentence|phrase))\b|\b(have|get) (him|her|them) (to )?say\b"
        r"|\b(talk\w*|speak\w*) (normal\w*|clear\w*|strange\w*|funny)\b"
    ),
    "lkw": re.compile(
        r"\blast (known|seen)\b|\blast\b.{0,15}\b(normal|her usual|his usual|their usual)\b|\blast time (he|she|they) (was|were) (normal|fine|okay|ok|well)\b"
        r"|\bwhen was (he|she|they) (last )?(normal|fine|okay|ok|well|himself|herself)\b|\b(before|when) (he|she|they) went to (bed|sleep)\b|\bwhen did (he|she|they) go to (bed|sleep)\b"
        r"|\blast (see|saw) (him|her|them) (fine|normal|okay|ok|well)\b|\blast time you saw (him|her|them) (fine|normal|okay|ok|well)\b"
    ),
    # overdose, OD6-OD7
    "substance": re.compile(
        r"\bwhat (did |might |could |has |have |do you think )?(he|she|they) (take|took|taken|use|used|swallow\w*)\b"
        r"|\b(did|has|have) (he|she|they) (take|taken|use|used) (any )?(anything|something|drugs?|pills?)\b"
        r"|\b(took|taken|using) (any )?(anything|something|drugs?|pills?)\b|^take anything\b"
    ),  # not "does he take anything for his heart"
    "naloxone_q": re.compile(r"\b(naloxone|narcan)\b"),
    "naloxone": re.compile(
        r"\b(use|give|get|grab|spray|bring)\b.{0,30}\b(naloxone|narcan|the kit|nasal spray)\b"
        r"|\b(use|spray) it\b.{0,25}\b(package|directed|directions|instructions)\b|\bdo what the package says\b|\bfollow the (box|package|instructions|directions)\b"
        r"|\b(spray|put|insert|push)\b.{0,30}\b(in|into|up) (one|each|the other|his|her|their|his other|her other|their other) nostril\b"
    ),
    # structure fire, FI3-FI7
    "inside": re.compile(
        r"\b(anyone|anybody|someone|somebody|people|everyone|everybody)\b.{0,20}\b(inside|in there|in the (house|building)|still in|left in|upstairs)\b"
        r"|\bis (everyone|everybody) out\b|\bwho (else )?is (still )?(inside|in there)\b"
        r"|\b(anyone|anybody|someone|somebody)\b.{0,20}\b(in the (apartment|home|unit)|with you|besides you)\b"
    ),
    "get_out": re.compile(
        r"\bget (everyone |everybody |yourself )?out(side)?\b|\b(go|leave|evacuate)\b.{0,15}\b(outside|the house|the building)\b|\bstay low\b.{0,30}\b(smoke|floor|out|outside|exit|door|stairs)\b|\bcrawl\b|^(everybody|everyone) out\b"
    ),
    "close_doors": re.compile(r"\b(close|shut)\b.{0,25}\bdoors?\b|\bdoors? (closed|shut)\b"),
    "stay_out": re.compile(r"\bstay out\w*\b|\b(don'?t|do not|never) go back( in\w*)?\b"),
    "stay_on_line": re.compile(
        r"\b(stay|staying|keep you|hang) on the (line|phone)\b|\b(don'?t|do not) hang up\b|\bstay with me\b"
        r"|\bstay on (with me|till|until)\b"
    ),
    # domestic violence, DV2-DV7
    "safe_to_talk": re.compile(
        r"\b(safe|free|okay|ok) (for you )?to (talk|speak)\b|\b(are|were) you (okay|ok|able) to (talk|speak)\b|\b(talk|speak) freely\b|\byes or no\b"
        r"|\b(can|could) you (talk|speak)\b"
    ),
    "caller_safe": re.compile(
        r"\bare you (somewhere |in a )?safe\b(?! to)|\b(somewhere|someplace|a place) safe\b|\bsafe (place|location|room|spot)\b"
        r"|\block (the |your )?door\b|\b(don'?t|do not) go (over|next door)\b"
    ),
    "suspect": re.compile(
        r"\bwhere('s| is) (he|she|they)( right)? now\b|\bwhere('s| is) (the (suspect|person|man|woman|guy|attacker)|your (partner|boyfriend|husband|wife|girlfriend|ex))\b"
        r"|^(and )?where('s| is) (he|she|they)( now)?$|\b(is|are) (he|she|they|the (man|woman|guy|person)) still (there|in|inside|home|here|around)\b|\bwhich room is (he|she|they)\b|\bdid (he|she|they) leave\b|\bwhere did (he|she|they) go\b"
        r"|\bwhere('s| is) (he|she|they) at\b|\bwhere the (man|woman|guy|person|suspect) is\b"
    ),
    "weapons": re.compile(r"\bweapons?\b|\bguns?\b|\bknife\b|\bknives\b|\bfirearms?\b|\barmed\b"),
    "injuries": re.compile(
        r"\b(are|is|were|was|did) (you|anyone|anybody|someone|he|she|they)( \w+)? (hurt|injured|bleeding)\b|\bget hurt\b"
        r"|\binjur(y|ies|ed)\b|\bneeds? (an ambulance|medical)\b|\b(anyone|anybody|someone|you) hurt\b"
    ),
    # every call type: the opening complaint ("what happens next" is not an ask)
    "what_happened": re.compile(
        r"\bwhat('s|s| is)? (going on|happening|wrong)\b|\bwhat (has |is )?happen(ed)?\b"
        r"|\bwhat('s| is) (your|the) (emergency|problem|matter)\b(?! (address|location))|\bwhat('s| is) (on fire|burning)\b"
    ),
    "others": re.compile(
        r"\b(anyone|anybody|someone|somebody) else\b|\bwho else\b|\b(kids|children|child|baby|babies)\b"
        r"|\b(are )?you alone\b|\b(anyone|anybody|someone|somebody)\b.{0,20}\b(with you|besides you)\b"
    ),
}
# Instructions a negator would wrongly cancel: "don't hang up" IS the instruction.
NEGATIVE_FORM = {"stay_out", "stay_on_line", "caller_safe"}
PACK_RULES = [  # (rule, event, when): "q" needs a question, "cmd" needs a statement that is not negated, "any" always
    ("can_speak", E.ASKED_CAN_SPEAK, "any"),
    ("back_blows", E.INSTRUCTED_BACK_BLOWS, "cmd"),
    ("abd", E.INSTRUCTED_ABDOMINAL_THRUSTS, "cmd"),
    ("alternate", E.INSTRUCTED_ALTERNATE, "cmd"),
    ("face", E.ASKED_FACE, "any"),
    ("arm", E.ASKED_ARM, "any"),
    ("speech", E.ASKED_SPEECH, "any"),
    ("lkw", E.ASKED_LAST_KNOWN_WELL, "any"),
    ("substance", E.ASKED_SUBSTANCE, "any"),
    ("naloxone_q", E.ASKED_SUBSTANCE, "q"),
    ("naloxone", E.INSTRUCTED_NALOXONE, "cmd"),
    ("inside", E.ASKED_ANYONE_INSIDE, "q"),
    ("get_out", E.INSTRUCTED_GET_OUT, "cmd"),
    ("close_doors", E.INSTRUCTED_CLOSE_DOORS, "cmd"),
    ("stay_out", E.INSTRUCTED_STAY_OUT, "cmd"),
    ("stay_on_line", E.INSTRUCTED_STAY_ON_LINE, "cmd"),
    ("safe_to_talk", E.ASKED_SAFE_TO_TALK, "any"),
    ("caller_safe", E.ASKED_CALLER_SAFE, "any"),
    ("suspect", E.ASKED_SUSPECT_LOCATION, "any"),
    ("weapons", E.ASKED_WEAPONS, "any"),
    ("injuries", E.ASKED_INJURIES, "any"),
    ("others", E.ASKED_OTHERS_PRESENT, "any"),
    ("what_happened", E.ASKED_WHAT_HAPPENED, "any"),
]
# Echo-backs: "okay, so he has a knife" restates the caller and asks nothing (issue: echo false credits).
WH_START = re.compile(r"^(what|where|when|who|whose|why|how|can|could|will|would|do|any|anything|anyone|anybody)\b")
COMMAND_START = re.compile(
    r"^(i need you to|i want you to|you need to|you have to|you've got to|have (him|her|them|everyone)|tell (him|her|them)"
    r"|keep|give|do|don'?t|get|go|push|press|hit|put|close|shut|stay|use|lock|raise|lift|make|try|start|stop"
    r"|grab|spray|leave|check|look|listen|lay|pull|move|hold|let|bring|crawl|alternate|switch|continue|repeat"
    r"|open|find|lean|stand|turn|wait|cover|ask|smile|say|show|squeeze)\b"
)
# An ask in plain statement form ("left side droops, got it") asks nothing; these frames make it an ask.
ASK_FRAME = re.compile(
    r"\b(tell me|i need to know|let me know|check (if|whether)|see if|find out|ask (him|her|them)|have (him|her|them)|can you)\b"
)
# "you're doing back blows" acknowledges, it does not instruct ("you need to", "you're going to" still do)
STATUS = re.compile(
    r"^(you('re| are|'ve| have)?|(he|she|they)('s|'re| is| are)?) (?!(going|gonna|got to|need|needs|bring|swing|put hands?)\b)(\w+ing|\w+ed|got|gave|did|put|shut|done|given|used)\b"
)
ASK_ABOUT = re.compile(r"^(do you want( me)? to|would you like|should (i|we)|want me to|shall (i|we))\b")
WHEN_IF = re.compile(r"(if|when|once|in case) (he|she|they)\b")
# A hedge anywhere in the turn: the trainee has not committed to the arrest (D34, card L6 "say it out loud")
HEDGE = re.compile(
    r"\b(might|could|may) be\b|\bmaybe\b|\bpos+ibl[ey]\b|\bprobably\b|\bperhaps\b|\bnot (sure|certain)\b|\bdo you think\b"
)
# "let me get him on the floor first", "we will get him on the floor after the address": a plan, not an order (D34)
PLAN = re.compile(r"(let me|we('ll| will| are going to|'re going to)|i('ll| will))\b(?!.*\b(have|need|want) you\b)")
# "if she's not breathing this is cardiac arrest" (D38): the condition is the breathing check already made, said as
# "since"; what follows commits now. A change to come ("if she stops breathing") stays a standing order.
STATED_IF = re.compile(r"if (he|she|they)(('s|s| is| are|'re) not|( is|'s|s)n'?t| are ?n'?t) breathing\b")


def _stated(clause: str, text: str) -> bool:
    """The condition is the breathing check, and the same sentence, after it, names the arrest and says "now"
    (never "yet"). "If he's not breathing now, that's arrest" keeps its "now" inside the condition: no credit."""
    if not STATED_IF.match(clause):
        return False
    for sent in re.split(r"(?<=[.!?])\s+", text.lower()):
        m = STATED_IF.search(sent)
        if not m or re.search(r"\byet\b", sent):
            continue
        rest = re.sub(r"^\s*(right )?now\b", "", sent[m.end() :])
        if re.search(r"\bcardiac arrest\b|\barrest\b|\bheart (has )?stopped\b", rest) and re.search(r"\bnow\b", rest):
            return True
    return False


NEG_START = re.compile(r"^(don'?t|do not|never|not yet)\b")
# "if he stops breathing we start CPR", "we'll get her on the floor in a minute": not done now, so no credit
NOT_NOW = re.compile(
    r"^(if|unless|in case)\b|\bin a (minute|sec|second|moment|bit)\b|\blater\b|\b(is|are) next\b|\byet\b|\bwhen to\b"
    r"|\bnever mind\b|\bafter (i|we) (get|have)\b"
)
# A hedge or a hold anywhere in the sentence: the instruction was not given plainly (D35)
INSTR_HEDGE = re.compile(
    r"\b(maybe|probably|perhaps|might want to|i think we should|we should|(might|may) (need|have))\b"
)
DEFER = re.compile(
    r"\bhold on\b|^\s*wait\b|\bin a (minute|sec|second|moment|bit)\b|\bjust a (sec|second)\b|\bafter (i|we) (get|have)\b"
)
ECHO_FILLER = re.compile(
    r"^((okay|ok|so|alright|all right|right|got it|i understand|i see|you said|understood|yeah|yes|good|oh|um+|uh+|and|well|now)\b ?)+"
)
STOP = set(
    "a an the and or but so to of in on at for with is are was were be been it it's its that this there there's he she they him her them "
    "his their he's she's they're i i'm me my you you're your we our just still now okay ok yeah got right all".split()
)


def _stem(w: str) -> str:
    return w[
        :4
    ]  # shortcut: crude stem (knife/knives still differ), fine for echo overlap; upgrade if blind sets show misses


def _is_echo(clause: str, caller: set[str]) -> bool:
    """A statement that mostly restates the caller's last line: at least 60% of its content words came from it."""
    if not caller:
        return False
    body = ECHO_FILLER.sub("", clause)
    if WH_START.match(body) or COMMAND_START.match(body):
        return False
    words = [w for w in body.split() if w not in STOP]
    return bool(words) and sum(_stem(w) in caller for w in words) >= 0.6 * len(words)


# "does he have a phone number", "what's her number": the patient's phone, not a number to call the caller back
OTHERS_PHONE = re.compile(
    r"\b(does|did|has) (he|she|they) (have|got) (a |any )?(phone|number)\b|\b(his|her|their) (phone )?number\b"
)
COUNT_SEQ = re.compile(r"\bone\W+two\W+three\b")  # "one, two, three" across commas


STT_SPLITS = [  # transcriber spellings fuzzy matching misses (D33)
    (re.compile(r"\b(a dress|ad-dress|add ress|adrss|addres)\b", re.I), "address"),
    (re.compile(r"\b(chess|chets|ches)\b", re.I), "chest"),
    (re.compile(r"\bfone\b", re.I), "phone"),
    (re.compile(r"\b(numbr|nmber|numba)\b", re.I), "number"),
    (re.compile(r"\btelephone\b", re.I), "phone"),
    (re.compile(r"\bflore?\b", re.I), "floor"),
    (re.compile(r"\bhans\b", re.I), "hands"),
    (re.compile(r"\bmittle\b", re.I), "middle"),
    (re.compile(r"\bsenter\b", re.I), "center"),
    (re.compile(r"\bheal of\b", re.I), "heel of"),
    (re.compile(r"\bpusch(ing)?\b", re.I), "push\\1"),
    (re.compile(r"\bpushin\b", re.I), "pushing"),
    # "...other hand on top and pushed down hard and fast": the order "push", heard as past tense (live call DMSe).
    # Only at the start of a clause or after "on top and"/"chest and": "have you pushed down hard?" stays a question.
    (
        re.compile(
            r"(?:(?<=\bon top and )|(?<=\bchest and )|(?<=^)|(?<=[.!?,] ))pushed(?=\s+(down\s+)?(hard|fast)\b)", re.I
        ),
        "push",
    ),
    (re.compile(r"\bhart\b", re.I), "hard"),
    (re.compile(r"\bfasst\b", re.I), "fast"),
    (re.compile(r"\bpushhard\b", re.I), "push hard"),
    (re.compile(r"\bhardandfast\b", re.I), "hard and fast"),
    (re.compile(r"\b(adres|adress)\b", re.I), "address"),
    (re.compile(r"\bbak\b", re.I), "back"),
    (re.compile(r"\bur\b", re.I), "your"),
    (re.compile(r"\bwat\b", re.I), "what"),
    (re.compile(r"\b(whats|wats)\b", re.I), "what's"),
    (re.compile(r"\bhapened\b", re.I), "happened"),
    (re.compile(r"\btel\b", re.I), "tell"),
    (re.compile(r"\bdscribe\b", re.I), "describe"),
    # transcriber splits a word in two (D36): an explicit list, since joining any pair would make "a rest" "arrest"
    (re.compile(r"\bcar dee ac\b|\bcar dee yak\b|\bcardi ac\b|\bcar diac\b", re.I), "cardiac"),
    (re.compile(r"\bcardiac a rest\b", re.I), "cardiac arrest"),
    (re.compile(r"\bc p r\b|\bc\.p\.r\b|\bsee pee are\b", re.I), "cpr"),
    (re.compile(r"\bbreath ing\b", re.I), "breathing"),
    (re.compile(r"\bapart ment\b", re.I), "apartment"),
    (re.compile(r"\bnum ber\b", re.I), "number"),
    (re.compile(r"\bad dress\b", re.I), "address"),
    (re.compile(r"\bcon (scious|shus|shis)\b", re.I), "conscious"),
    (re.compile(r"\bmid dle\b", re.I), "middle"),
    (re.compile(r"\bflo or\b", re.I), "floor"),
    (re.compile(r"\bhap pened\b", re.I), "happened"),
    (re.compile(r"\bnor mal\b", re.I), "normal"),
    (re.compile(r"\bemer gency\b", re.I), "emergency"),
    (re.compile(r"\bcom pressions\b", re.I), "compressions"),
    (re.compile(r"\bfa st\b", re.I), "fast"),
    # "Push. Hard. Fast." / "Hands. Middle. Chest.": one order said a word at a time
    (
        re.compile(r"\b(push|hands|hard|fast|middle|center|chest)[.!]\s+(?=(hard|fast|chest|middle|center)\b)", re.I),
        "\\1 ",
    ),
]


def _stt_fix(text: str, cutoff: int = 85) -> str:
    def fix(m: re.Match) -> str:
        w = m.group(0)
        lw = w.lower()
        if len(lw) < 4 or lw in VOCAB:
            return w
        best = process.extractOne(lw, VOCAB, scorer=fuzz.ratio, score_cutoff=cutoff)
        return best[0] if best else w

    for pat, word in STT_SPLITS:
        text = pat.sub(word, text)
    return re.sub(r"[A-Za-z']+", fix, text)


def _clauses(text: str) -> list[tuple[str, bool, bool]]:
    """Split into clauses; mark each as a question, and as conditional when an earlier clause of its
    sentence opened with "if" ("if he stops breathing, we start CPR"). Commas split clauses (negation scope)."""
    out: list[tuple[str, bool, bool]] = []
    for sent in re.findall(r"[^.?!]+[.?!]?", text):
        q, cond = sent.strip().endswith("?"), False
        for part in (q for p in re.split(r"[,;]", sent) for q in _run_on(p)):
            p = re.sub(r"\s+", " ", re.sub(r"[^a-z0-9' ]", " ", part.lower())).strip()
            if p:
                out.append((p, q, cond))
                cond = cond or bool(re.match(r"(if|unless|in case)\b", p) and not _stated(p, text))
    return out


RUN_ON = re.compile(r"\s(?=(?:is|does|can|are|was) (?:he|she|it|that|they)\b)", re.I)
WH_END = re.compile(r"\b(where|what|how|who|why|when|which)$", re.I)


def _run_on(part: str) -> list[str]:
    """'he's breathing okay is he awake' -> two clauses; 'where is he lying' stays one."""
    out: list[str] = []
    for piece in RUN_ON.split(part):
        if out and WH_END.search(out[-1].strip()):
            out[-1] += " " + piece
        else:
            out.append(piece)
    return out


def _negated_before(clause: str, start: int) -> bool:
    return bool(NEGATORS.search(" ".join(clause[:start].split()[-3:])))


def _match(text: str, caller: str = "") -> dict[E, str]:
    """Event -> id of the first rule that matched it. `caller` is the caller's line just before this turn."""
    found: dict[E, str] = {}
    yes_no_breath = False  # "is he breathing" asked on its own, next to "is it normal" (D33)
    said = {_stem(w) for c, _, _ in _clauses(caller) for w in c.split() if w not in STOP}
    held = {
        p
        for sent in re.findall(r"[^.?!]+[.?!]?", text.lower())
        if INSTR_HEDGE.search(sent) or DEFER.search(sent)
        for p, _, _ in _clauses(sent)
    }
    for c, ends_q, cond in _clauses(text):
        body = ECHO_FILLER.sub("", c)  # "so is anyone inside" is still a question
        starts_q = bool(QUESTION_START.match(body))
        is_q = ends_q or starts_q  # STT often drops "?", so an auxiliary-verb start is a question too
        echo = not is_q and _is_echo(c, said)  # restating the caller asks and instructs nothing
        q_like = is_q or bool(WH_START.match(body) or ASK_FRAME.search(body))  # "just tell me is she awake"
        asks = q_like or bool(COMMAND_START.match(body))
        status, neg = bool(STATUS.match(body)), bool(NEG_START.match(body))
        about = bool(ASK_ABOUT.match(body))  # "should I have him smile?" asks the caller nothing
        not_now = cond or (bool(NOT_NOW.search(body)) and not _stated(body, text)) or about
        held_here = c in held
        hit = lambda k: R[k].search(c)  # noqa: E731
        if hit("addr") and not echo and not not_now and not re.search(r"\b(after|before) the address\b", c):
            found.setdefault(E.ASKED_ADDRESS, "addr")
        if (hit("apt") or (ends_q and body in ("apartment", "unit"))) and not echo and not not_now:
            found.setdefault(E.ASKED_APARTMENT, "apt")
        m = hit("cb")
        where_from = m and m.group(0) == "calling from" and (hit("apt") or hit("addr") or "where" in c)
        if m and not where_from and not echo and not not_now and not OTHERS_PHONE.search(c):
            found.setdefault(E.ASKED_CALLBACK, "cb")
        if q_like and not about and hit("consc"):
            found.setdefault(E.ASKED_CONSCIOUS, "consc")
        if about:  # "should we check if he's breathing normally?" asks the trainer, not the caller
            pass
        elif WHEN_IF.match(
            body
        ):  # "if he stops breathing tell me", "when he stop breathing you shout": a standing order
            pass
        elif (q_like or c.startswith(("describe", "talk me through"))) and hit("breath_norm_q"):
            found.setdefault(E.ASKED_BREATHING_NORMALLY, "breath_norm_q")
        elif q_like and hit("breath_q"):
            found.setdefault(E.ASKED_BREATHING, "breath_q")
            yes_no_breath = yes_no_breath or bool(re.match(r"(is|are) (he|she|they) breathing( and)?$", body))
        m = hit("recog")
        acking = (
            re.match(r"(you're|you are) (doing|giving)\b", body) or "keep doing" in c
        )  # "you're doing compressions, good" acknowledges
        if m and not is_q and not not_now and not acking and not _negated_before(c, m.start()):
            found.setdefault(E.RECOGNIZED_ARREST, "recog")
        plan = bool(PLAN.match(body))
        m = hit("floor") or (None if is_q else FLOOR_TERSE.search(c))
        escaping = P["get_out"].search(c) or "smoke" in c  # "stay low to the floor" in a fire is not CPR positioning
        if (
            m
            and not starts_q
            and not not_now
            and not echo
            and not status
            and not escaping
            and not plan
            and not held_here
            and "until" not in c[: m.start()]
            and not _negated_before(c, m.start())
        ):
            found.setdefault(E.INSTRUCTED_FLOOR, "floor")
        for key, ev in (("hands", E.INSTRUCTED_HANDS), ("push", E.INSTRUCTED_PUSH)):
            m = hit(key)
            if key == "push" and P["abd"].search(c):  # "push hard in and up" is a choking thrust, not CPR
                continue
            if (
                m
                and not starts_q
                and not not_now
                and not held_here
                and not echo
                and not status
                and not _negated_before(c, m.start())
            ):
                found.setdefault(ev, key)
        if hit("count") and not starts_q and not not_now and not held_here:
            found.setdefault(E.INSTRUCTED_COUNT, "count")
        m = hit("cont")
        if m and not starts_q and not not_now and not held_here and not echo and not _negated_before(c, m.start()):
            found.setdefault(E.INSTRUCTED_CONTINUE, "cont")
        if q_like and not about and POSITION_Q.search(body):
            found.setdefault(E.ASKED_POSITION, "pos")
        for key, ev, when in PACK_RULES:
            m = P[key].search(c)
            if key == "inside" and "outside" in c:  # "anyone outside with you?" asks who got out
                continue
            if (
                not m
                or echo
                or (when == "q" and not is_q)
                or (when == "any" and (neg or not asks or (not_now and not cond)))
            ):
                continue
            if when == "cmd" and (status or not_now):
                continue
            if when == "cmd" and (starts_q or (key not in NEGATIVE_FORM and _negated_before(c, m.start()))):
                continue
            found.setdefault(ev, key)
    if found.get(E.RECOGNIZED_ARREST) == "recog" and HEDGE.search(text.lower()):
        del found[E.RECOGNIZED_ARREST]
    if COUNT_SEQ.search(text.lower()):
        found.setdefault(E.INSTRUCTED_COUNT, "count_seq")
    if E.ASKED_BREATHING_NORMALLY in found and not yes_no_breath:
        found.pop(E.ASKED_BREATHING, None)
    return found


WHERE_IS_HE = re.compile(r"\bwhere('s| is) (he|she)\b", re.I)


def detect(text: str, t_ms: int, caller: str = "", call_type: str | None = None) -> list[ProtocolEvent]:
    """All protocol events in one trainee utterance, each with detector=RULE and the rule_id.
    `caller`: what the caller said just before, so an echo-back of it earns no ask or checklist credit.
    `call_type`: on a cardiac call "where is he right now?" asks where the patient lies (asked_position,
    unscored), not where a suspect is. The evidence is the trainee's original words, not the spelling-fixed text."""
    if not text.strip():
        return []
    found = _match(_stt_fix(text), _stt_fix(caller))
    if call_type not in (None, "cardiac_arrest") and found.get(E.ASKED_POSITION) == "pos":
        del found[E.ASKED_POSITION]  # "is she on the floor?" in a fire asks where the caller is, not CPR position
    if call_type == "cardiac_arrest" and found.get(E.ASKED_SUSPECT_LOCATION) and WHERE_IS_HE.search(text):
        del found[E.ASKED_SUSPECT_LOCATION]
        found[E.ASKED_POSITION] = "where_patient"
    return [
        ProtocolEvent(type=ev, t_ms=t_ms, utterance=text, detector=Detector.RULE, rule_id=rid)
        for ev, rid in sorted(found.items())
    ]
