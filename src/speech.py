import io
import time
import wave
from array import array

import edge_tts
import miniaudio
from groq import Groq

from src.config import env

VOICES = {
    "agent": {"en": "en-IN-NeerjaNeural", "hi": "hi-IN-SwaraNeural"},
    "customer": {"en": "en-IN-PrabhatNeural", "hi": "hi-IN-MadhurNeural"},
}

# Nobody says "fourteen dash sixteen" on the phone
SPOKEN = {"09-11": {"en": "9 to 11", "hi": "9 से 11"}, "11-13": {"en": "11 to 1", "hi": "11 से 1"},
          "14-16": {"en": "2 to 4", "hi": "2 से 4"}, "16-18": {"en": "4 to 6", "hi": "4 से 6"}}


RATE = 16000
QUIET = 500
KEY_WORDS = {"one": "1", "two": "2", "three": "3", "seven": "7", "ek": "1", "do": "2", "teen": "3", "एक": "1", "दो": "2", "तीन": "3"}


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


def as_key(words):
    bare = words.lower().strip(" .,!?।").removeprefix("press ").removesuffix(" दबाएँ")
    return bare if bare.isdigit() else KEY_WORDS.get(bare, words)


def transcribe(samples, lang):
    # Nobody said anything, and Whisper loves inventing words for silence
    if not samples or max(samples) < QUIET:
        return None
    clip = io.BytesIO()
    with wave.open(clip, "wb") as out:
        out.setparams((1, 2, RATE, 0, "NONE", ""))
        out.writeframes(samples.tobytes())
    heard = Groq(api_key=env("GROQ_API_KEY")).audio.transcriptions.create(
        file=("reply.wav", clip.getvalue()), model=env("WHISPER_MODEL", "whisper-large-v3-turbo"), language=lang)
    return as_key(heard.text.strip())


def hear(lang):
    samples = array("h")

    def keep():
        while True:
            samples.extend((yield))

    recorder = keep()
    next(recorder)
    with miniaudio.CaptureDevice(nchannels=1, sample_rate=RATE) as mic:
        mic.start(recorder)
        typed = input("  speak, then press Enter (or type)> ").strip()
    try:
        return typed or transcribe(samples, lang)
    except Exception as error:
        print(f"  (could not hear you: {type(error).__name__})")
        return input("  you> ").strip()
