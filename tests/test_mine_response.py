import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]

PROGRAM = r"""
#include <iostream>
#include <string>
#include "MineResponse.h"

int main(int argc, char **argv)
{
  StaticJsonDocument<1000> my;
  deserializeJson(my, "{\"device_name\":\"G1P5\",\"role\":\"player\",\"vibe\":\"3\"}");
  const char *reason = ApplyMineResponse(my, std::string(argv[1]));
  std::cout << (reason ? "rejected" : "applied") << " " << (my["role"] | "none") << " "
            << (my["vibe"] | "none");
}
"""


def arduinojson_include():
    candidates = [ROOT / ".pio/libdeps/ttgo-t8-v171/ArduinoJson/src"]
    if os.environ.get("ARDUINOJSON_INCLUDE"):
        candidates.insert(0, pathlib.Path(os.environ["ARDUINOJSON_INCLUDE"]))
    return next((path for path in candidates if (path / "ArduinoJson.h").exists()), None)


@unittest.skipUnless(
    arduinojson_include() and shutil.which("c++"),
    "needs c++ and ArduinoJson (run pio build first or set ARDUINOJSON_INCLUDE)",
)
class MineResponseTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        source = pathlib.Path(cls.tmp.name) / "main.cpp"
        source.write_text(PROGRAM, encoding="utf-8")
        cls.binary = source.with_suffix("")
        subprocess.run(
            [
                "c++", "-std=c++17", "-w",
                f"-I{arduinojson_include()}",
                f"-I{ROOT / 'lib/vendor/HAS2_Wifi'}",
                str(source), "-o", str(cls.binary),
            ],
            check=True,
        )

    def apply(self, body):
        return subprocess.run(
            [str(self.binary), body], check=True, capture_output=True, text=True
        ).stdout

    def test_bad_responses_keep_current_data(self):
        for body in (
            "",
            "{}",
            '{"error":"unreachable"}',
            '{"device_name":"G1P5","ro',
            '{"device_name":"","role":"tagger"}',
        ):
            with self.subTest(body=body):
                self.assertEqual(self.apply(body), "rejected player 3")

    def test_valid_response_replaces_current_data(self):
        self.assertEqual(
            self.apply('{"device_name":"G1P5","role":"revival"}'), "applied revival none"
        )


if __name__ == "__main__":
    unittest.main()
