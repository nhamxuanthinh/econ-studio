import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from analyze_extract import yid_of  # noqa: E402


def test_yid_of_links():
    for link in ("https://www.youtube.com/watch?v=u-I1LGCszS0", "https://youtu.be/u-I1LGCszS0?t=3",
                 "https://www.youtube.com/shorts/u-I1LGCszS0", "u-I1LGCszS0",
                 "https://www.youtube.com/watch?v=u-I1LGCszS0&list=PL123"):
        assert yid_of(link) == "u-I1LGCszS0"
