# Snail Drift

When you run my app it collects data about your computer usage, namely start time. (It records whether you're active or idle every 5 seconds.) The app then runs statistical analyses on this data so that when there's a change in your activity, you can see that in the webpage. The purpose is to point out changes in your behavior that you might not notice. They might be insignificant or you might apply meaning to them. It's for people who are interested in their online activity and how they use a computer and curious about tracking their habits.

## Why I built it

The idea started because I just wanted to know about the different habits that I had on my computer and when those were changing, because I believe that, and there's evidence to show that any change, even in your small habits, can reflect your emotions and your general mental state.

## How it works

When the collector starts, it creates a folder in your computer where the data from your computer goes into, and then analyses are run when you open the web page. And if there's a change, then that change and what it is appears in a neutrally stated sentence on the web page. It's comparing your current activity to your past activity. The detector needs 10 weeks of data, comparing the last 4 weeks with the 6 weeks before them.

### The detection rules

The 4 detection rules are that: Start time is considered if the change is at least 20 minutes. And, the difference must be at least 2.5 the median absolute deviation. And that only occurs when you have enough valid weeks with at least 3 of the 4 current weeks being on the same side of the reference median. So these checks all occur for data in detect.py. And then the stats methods are in stat.py. I chose to do median absolute deviation instead of mean absolute deviation because I thought it was really important to give the user flexibility to not be on it for a day or to have an off day or two. And that would, especially if they're on a computer very much and they have an off day, that would be affected far more by the mean if I took the mean.

## Features I'm most proud of

- The idea: I definitely plan to work on this project a lot more. I think this idea is very implementable with methods taught in this class.
- How the files are set up: I think it allows for me to work on it and for other people to work on it more intentionally in the future so that they can do the stats part, they can do the stats testing parts, and they can put in their own methods of detection and also test those detections.
- The collection: I always wanted to do some SQL, so I was very excited to do some SQL. And it also keeps it on your computer, and additionally, allows anyone to run it privately.

## What the short-history bug taught me

The short history bug taught me how important it is to be intentional in the files that you create and the tests that you write, because I could trust that I was doing something wrong when it failed the tests, because I put intention into the tests. 

## Privacy and secrets

It does not store any data online. It creates a folder on your computer and it stores the data on your computer, and it does analysis from that data that's stored on your computer. There are no API keys or secrets, and the database files are in the .gitignore file.

## How I used AI

Claude assissted with the ideation. I spent time ideating, and this was before kind of the final project itself happened, when I was just privately trying to figure out a project where I could use a data collection system and do statistical analysis on it for something I actually care about. After compiling research, I had Claude compile that into a spec that I reviewed and edited. I fed the spec into Copilot, but I realized that the project scope was far too large for the time I had for the final project. So I asked Claude to create a mini spec to give to Copilot and I followed that for the project instead.

I wrote the stats part myself, the stats.py and the detect.py. I'm a stats major, so I thought this would be a good mix of Coding With AI and also doing the stats myself.

See `prompt_log.md` for the full process and prompts.

I kept it a pretty simple project because I want to be able to understand it at this small scale. I want to understand everything at this small scale before I use more AI to make it much bigger.

Stat.py and detect.py were crashing, which I fixed myself in the code. I was completely hands-on with stats.py and detect.py. The web page was built by Copilot. 

## With more time

With more time, I plan to implement everything in the full APP_spec and STATS_Spec, including more sophisticated statistical testing and more data collected from the computer.

---

## AI-generated documentation

*The sections below were written by Claude and checked by me.*

### Running it locally

Requirements: macOS, Python 3.12 or newer.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r docs/requirements.txt
pip install pyobjc-framework-Quartz   # needed for the collector only
```

Start the collector (records activity every 5 seconds; stop with Ctrl+C):

```bash
PYTHONPATH=src python -m drift.collector
```

In a second terminal, start the web page:

```bash
PYTHONPATH=src python -m drift.web
```

Open http://127.0.0.1:5000. Real data needs about 10 weeks before anything is detected. To try it now, click **Test data**, then **Generate** (for example, 12 weeks, 40 minutes of drift, 10 minutes of noise).

Data is stored in `~/Library/Application Support/Drift/` (`drift.db` for real data, `drift_test.db` for test data).

### Running the tests

```bash
pytest
```

GitHub Actions runs the same tests on every push (`.github/workflows/ci.yml`).

### Project files

| File | What it does |
|---|---|
| `src/drift/collector.py` | Records active/idle every 5 seconds into the database |
| `src/drift/db.py` | Creates the database and reads/writes events |
| `src/drift/metrics.py` | Turns events into daily start times and weekly medians |
| `src/drift/stats.py` | Median and MAD (written by me) |
| `src/drift/detect.py` | The four detection rules (written by me) |
| `src/drift/synthetic.py` | Generates fake activity with an optional drift for test data mode |
| `src/drift/web.py` | Flask web page (local only) |
| `src/drift/templates/index.html`, `static/` | Page layout, styling and the vendored Chart.js |
| `tests/` | Tests for stats, detection and metrics |
| `docs/` | Specs and requirements |
