import time

import edge_tts
import miniaudio

VOICES = {
    "agent": {"en": "en-IN-NeerjaNeural", "hi": "hi-IN-SwaraNeural"},
    "customer": {"en": "en-IN-PrabhatNeural", "hi": "hi-IN-MadhurNeural"},
}

# Nobody says "fourteen dash sixteen" on the phone
SPOKEN = {"09-11": {"en": "9 to 11", "hi": "9 से 11"}, "11-13": {"en": "11 to 1", "hi": "11 से 1"},
          "14-16": {"en": "2 to 4", "hi": "2 से 4"}, "16-18": {"en": "4 to 6", "hi": "4 से 6"}}


def spoken(words, lang):
    for slot, names in SPOKEN.items():
        words = words.replace(slot, names[lang])
    return words


def speak(who, words, lang):
    try:
        chunks = edge_tts.Communicate(spoken(words, lang), VOICES[who][lang]).stream_sync()
        audio = b"".join(c["data"] for c in chunks if c["type"] == "audio")
        with miniaudio.PlaybackDevice() as speaker:
            speaker.start(miniaudio.stream_memory(audio))
            time.sleep(miniaudio.decode(audio).duration + 0.3)
    except Exception as error:
        # Lost its voice, not its job
        print(f"  (no sound: {type(error).__name__})")
