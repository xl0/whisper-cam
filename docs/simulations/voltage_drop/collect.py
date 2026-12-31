"""Keeps what the plots need of `kp power`'s results: collect.py FOLDER_SMALL_BOARD FOLDER_ARRAY FOLDER_CARRIER -> drops.json"""
import json
import pathlib
import sys
import tomllib

HERE = pathlib.Path(__file__).resolve().parent
HARDWARE = HERE.parents[2] / "hardware"
FILES = dict(zip(("small board", "array", "carrier"),
                 (HARDWARE / "tile/tile.power.toml", HARDWARE / "array/array.power.toml", HERE / "carrier.power.toml")))
out = {}
for (board, toml), folder in zip(FILES.items(), sys.argv[1:]):
    paths = tomllib.loads(toml.read_text())["path"]
    out[board] = [dict(path=d["path"], case=d["case"], load=d["load"], volts=paths[d["path"]]["volts"], way=paths[d["path"]]["way"],
                       mV=round(d["mV"], 1), error=round(d["error_mV"], 1), limit=round(d["limit_mV"]),
                       nets={n: round(v, 1) for n, v in d["nets"].items()})
                  for d in json.loads((pathlib.Path(folder) / "power.json").read_text())["drops"]]
(HERE / "drops.json").write_text(json.dumps(out, indent=1) + "\n")
