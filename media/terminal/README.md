# Terminal recording

`demo.gif` at the top of the main README is a real run of two commands from a
fresh checkout. No model, account or network is involved.

```sh
python3 -B examples/rounding.py
python3 examples/comparison/demo.py
```

Pauses longer than two seconds are cut to two. The comparison demo took 2 to
11 seconds in our runs, so the GIF can be shorter than a live run. The output
is unchanged.

## Record it again

You need [asciinema](https://asciinema.org) 2.4 and
[agg](https://github.com/asciinema/agg) 1.5.

```sh
asciinema rec --overwrite -q --cols 78 --rows 32 -i 2 \
  -c media/terminal/record.sh media/terminal/demo.cast
agg --idle-time-limit 2 --last-frame-duration 6 --font-size 16 \
  --theme github-light media/terminal/demo.cast media/terminal/demo.gif
```

`record.sh` types each command, then runs it. Keep the GIF under 1 MB.
