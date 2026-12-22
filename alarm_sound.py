"""Alarme de Halo Dock, générée localement."""
import io
import math
import struct
import threading
import wave


class AlarmSound:
    def __init__(self):
        self.stop_event = None

    @staticmethod
    def chime():
        rate = 22050
        samples = bytearray()
        for frequency, duration in [(660, .24), (0, .06), (880, .28),
                                    (0, .06), (990, .42), (0, .12)]:
            count = int(rate * duration)
            for i in range(count):
                t = i / rate
                envelope = min(1, t / .012) * math.exp(-2.2 * t / duration)
                tone = (math.sin(2 * math.pi * frequency * t) +
                        .22 * math.sin(4 * math.pi * frequency * t)) if frequency else 0
                samples.extend(struct.pack("<h", int(24000 * envelope * tone)))
        output = io.BytesIO()
        with wave.open(output, "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(rate)
            wav.writeframes(samples)
        return output.getvalue()

    def start(self):
        self.stop()
        event = self.stop_event = threading.Event()
        def play():
            import winsound
            sound = self.chime()
            while not event.is_set():
                try:
                    winsound.PlaySound(sound, winsound.SND_MEMORY)
                except RuntimeError:
                    return
                if event.wait(.6):
                    return
        threading.Thread(target=play, daemon=True).start()

    def stop(self):
        if self.stop_event:
            self.stop_event.set()
            self.stop_event = None
            try:
                import winsound
                winsound.PlaySound(None, 0)
            except RuntimeError:
                pass
