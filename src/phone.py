from src import speech
from src.messages import text


# Two tin cans and a string, but with a transcript
class Phone:
    def __init__(self, lang="en", replies=None, line_drops=False, speak=False, mic=False):
        self.lang, self.line_drops, self.speak, self.mic, self.log = lang, line_drops, speak, mic, []
        self.replies = None if replies is None else iter(replies)

    def say(self, words):
        self._record("agent", words)

    def greet(self, name):
        # Each option in its own language, or nobody knows which key to press
        saved = self.lang
        for self.lang in ("en", "hi"):
            self.tell("greet", name=name)
        self.lang = saved

    def tell(self, key, **values):
        self.say(text(key, self.lang, **values))

    def listen(self):
        if self.line_drops:
            raise ConnectionError("Phone line dropped (deliberate fault injection)")
        if self.replies is not None:
            heard = next(self.replies, None)
        else:
            heard = speech.hear(self.lang) if self.mic else input("  you> ").strip()
        self._record("customer", heard or "[silence]")
        return heard or None

    def _record(self, who, words):
        self.log.append({"who": who, "text": words})
        print(f"  {who:>8}: {words}", flush=True)
        # Live customers already know what they said
        if self.speak and words != "[silence]" and (who == "agent" or self.replies):
            speech.speak(who, words, self.lang)
