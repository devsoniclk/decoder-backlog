# decoder-backlog

Will your quantum error correction decoder keep up with your quantum computer?

A fault-tolerant machine produces a round of syndrome data every microsecond or so. Each T gate needs a decoded answer before the program can continue. If the decoder is even slightly slower than the machine, every wait creates more data to decode before the next wait, and runtime grows exponentially. This is the backlog problem (Terhal, Rev. Mod. Phys. 87, 307, 2015).

decoder-backlog simulates it round by round, with heavy-tailed decode times, reaction latency and parallel window decoders (Skoric et al., Nat. Commun. 14, 7040, 2023; Tan et al., PRX Quantum 4, 040344, 2023), and tells you how fast your decoder has to be.

```
decoder-backlog run --cycle 1 --decode 0.9 --latency 10 --layers 1000
decoder-backlog sweep --values 0.5,0.9,1.0,1.05,1.2      # find the cliff
decoder-backlog size --max-slowdown 1.5 --decoders 4      # required decode time per round
decoder-backlog run --decode 0.9 --sigma 1.0              # tail latency hurts even below the cliff
```

## Install

```bash
pip install "git+https://github.com/devsoniclk/decoder-backlog.git"
```

## Limits

The program model is a chain of sequential T layers separated by a fixed number of rounds; real compilers overlap work. Parallel efficiency is one number. Treat outputs as engineering bounds and calibrate with your decoder's measured per-round time distribution.

## Related work

NVIDIA's CUDA-Q QEC playback emulator studies decoder backlog on real hardware and transports, and SWIPER-SIM (arXiv 2412.05115) simulates program-level reaction time. decoder-backlog is a small, hardware-free planning tool for sizing decoders before you build them.

MIT licensed. No dependencies.

## Tests

```bash
python3 -m unittest discover -s tests
```
