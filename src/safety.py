import re

# Plain rules first, a fire should not wait for an API quota
URGENT = re.compile(r"\bburn(ing|t)\b|\bsmok(e|ing)\b|\bspark(s|ing)?\b|\bshock\b|\bon fire\b|\bgas leak|\bjal(ne|ti| rah[ai]| ga[yi])|\bdhu?a+n?\b|\bcurrent (lag|maar)"
                    r"|जलने|जल रह|जल गय|धुआ|धुएँ|चिंगारी|करंट|आग (लग|निकल)", re.I)
STOP_CALLS = re.compile(r"\b(do not|don'?t|never|stop) call(ing)?( me)?( again| anymore| ever)*\s*([.!,]|$)|\b(call|phone) mat kar|(कॉल|फोन|फ़ोन) मत", re.I)


def check(words):
    if URGENT.search(words):
        return "urgent"
    if STOP_CALLS.search(words):
        return "stop_calls"
