from src.messages import text


# Two tin cans and a string, but with a transcript
class Phone:
    def __init__(self, lang="en", replies=None, line_drops=False):
        self.lang, self.line_drops, self.log = lang, line_drops, []
        self.replies = None if replies is None else iter(replies)

    def say(self, words):
        self._record("agent", words)

    def tell(self, key, **values):
        self.say(text(key, self.lang, **values))

    def listen(self):
        if self.line_drops:
            raise ConnectionError("Phone line dropped (deliberate fault injection)")
        heard = input("  you> ").strip() if self.replies is None else next(self.replies, None)
        self._record("customer", heard or "[silence]")
        return heard or None

    def _record(self, who, words):
        self.log.append({"who": who, "text": words})
        print(f"  {who:>8}: {words}")
