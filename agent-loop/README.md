# agent-loop: tools for checking the work

## port/
`OPENBLAS_NUM_THREADS=1 /usr/bin/python3 -B port/port.py` (numpy, under a minute). Acoustic model of
the path through plate, gasket, PCB hole and mic port: resonance and response change, with ranges.
Self-checks against a closed tube and ST's AN4427 table. Behind "The port through the board" in
`docs/microphones.md`; refit to the tile's measurements.
