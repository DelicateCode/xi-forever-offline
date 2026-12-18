"""Every launcher song (.mp3 in assets\\press) has its .wav twin (2026-12-17: A Starlight to Remember shipped without
one, so it stayed silent on PCs whose Windows cannot play MP3; make_wav_songs.py makes the twins).
python dev/launcher-tests/test_song_twins.py"""
import os
import unittest

PRESS = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "assets", "press"))


class Twins(unittest.TestCase):
    def test_every_song_has_a_wav_twin(self):
        songs = [n for n in os.listdir(PRESS) if n.lower().endswith(".mp3")]
        self.assertTrue(songs)
        missing = [n for n in songs if not os.path.isfile(os.path.join(PRESS, os.path.splitext(n)[0] + ".wav"))]
        self.assertEqual(missing, [], "run: python make_wav_songs.py")


if __name__ == "__main__":
    unittest.main()
