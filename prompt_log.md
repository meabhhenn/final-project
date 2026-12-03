# Prompt log: Snail Drift

## Tools and what I used them for

| Tool | Model | Where | Used for |
|---|---|---|---|
| Claude (claude.ai) | Claude Opus | Browser / desktop app | Ideation, research (with research sub-agents), specs, scoping, explaining concepts, reviewing my code (it pointed out bugs) |
| GitHub Copilot | GPT-6.2 Sol | VS Code agent mode | Project scaffold, database, collector, metrics, synthetic data, web page, CI, some tests |
| Me | — | VS Code | `stats.py`, `detect.py`, the short-history crash fix, edge-case decisions, README, reflection |

## Timeline

### Stage 1: Ideation and research (Nov 23–24, Claude)

**My reasoning:** I was hoping the research would inform and provide purpose and motivation for this app. I used agents because I wanted to keep what computers and Macs can track safely, separate from what (if we could track them) that information could mean. And I did it both ways: I did what an agent for each what we could track and what it would mean, and then an agent each for what would be meaningful to track and if we could track that. I hoped this would allow the best understanding of what would go into this app and whether it is meaningful.

My first prompt (verbatim):

> 1 agent that searches what implies that a person is not doing well; another agent that searches how/if possible to safely acquire that data from someone; eventually an app that's like you should do this or that; this is the idea; feedback and ask me ideas

Follow-up after Claude asked clarifying questions:

> checking in on themselves; anything --like i said -- search scientific papers that have data saying that this indicates a perosn is not doing well -- more specific the better and if we can get data for that great; everyone; goal is to notice patterns/changes that scientifically indicate somehting negative or unhealthy or is an indicator for somehting?

Pushing for more rigor:

> note we want strong research -- also assume user provides all permissions

Designing a two-step research process (one agent's output feeding the next):

> okay a new research doc considering the hypothetical : only laptop; some focus on mood for indicators; would going through all the FIRST possibile things you can access on a laptop and SECOND consider what they might mean, incluing if combined with other data source be a decent approach? if so -- send two agents non concurrently to execute with first agent data bieng basis for second


### Stage 2: Is this even useful? (Nov 24, Claude)

**My reasoning:** I was originally hoping that this would provide reason and meaning to mood changes and like significant behavior changes or mental state, but after the research, I realized there wasn't really evidence supporting that. However, eventaully I came to conclusion that it would still be meaningful to have that knowledge and to have an app that can track / compile that knowledge together to inform you of trends / data very neutrally. So I pivoted from this helper-notification app into a reporting app.

> next we need to refine app's goals; the application does indeed monitor/track and then i guesss it also does analysis and perhaps it makes recommendations -- if so we need to have research on what appropriate analysis is and also separately what that analysis can reasonably mean and lastly how to safely and neutrally and best unbiasly communicate recommendations. would this app even be useful; be realistic before i pour more engergy in

The research showed that an alert claiming to detect low mood would be right only about 1 in 150–500 times at real-world base rates. I then pasted in a critical review and asked Claude to add a pivot: the app should describe slow changes in work patterns and make no mood claims.

### Stage 3: Stats design and specs (Nov 30, Claude)

**My reasoning:** Since it was just a reporting app and it wasn't supposed to suggest anything, I wanted the words to be very unbiased. And I also wanted to be very intentional in the creation. So I used separate specs in intention to use separate agents, but I didn't use separate agents. Oops.

Asking how detection would actually work:

> is this that there are stat tests being done to show that there is a statistically significant change or like where the threshold how do the behind the scens work

Asking for a neutral spec for my coding agent:

> okayis this something i can document for my agent who creates teh app? i don't want explanations as to why but just categories - -none of ur bias

> neutral unbiased spiec for app? aske me as many detailed querstions as you can

I answered about 40 spec questions myself (platform, data collected, privacy, look and feel). Excerpt:

> 20. Detect from their activity clearly. 21. I think also detected from the activity of the user. 22. I feel like they can bullshit that, so it should be detected from the activity. [...] I think it should be more direct. That, like, you know, it says, "Oh, I didn't notice," but if you click that, it's still reading your reaction and saying, "Oh, you didn't notice." So it is subtle shift, but instead you could ask the user if they care.

Splitting the spec in two:

> Wait, hold on. I thought this should be separate from the stats collected. And this is like the app spec.

I then edited each spec to take out AI bias, as in when an AI-written spec has subtle instructions on how the agent building off a spec should build it -- so what remained was mostly information and no design suggestions.

### Stage 4: Fitting it to the assignment and scoping down (Nov 30, Claude + Copilot)

**My reasoning:** I asked Copilot to look at the first spec and to create based on it, and I realized it was far too much code than I could reasonably understand, than I could meaningfully build off of and test for this project. So I went way simpler. I thought it would be meaningful for the course's purpose to show that this was a change I actively made. So I did make a commit there with the very large SPEC.md.

My first Copilot prompt (drafted with Claude):

> Read docs/DRIFT_APP_SPEC.md and docs/DRIFT_SPEC.md. Build v1 of Drift for macOS as specified. Start with the project structure, the collector, storage, and test data mode, so detection can be checked on synthetic data before any UI. Ask me before deviating from the spec.

Copilot generated a large scaffold (SQLCipher, Keychain, input event taps). I committed it as-is ("Initial scaffold generated by Copilot from full spec (before scoping down)") and realized the scope was too big. 

Claude prompt:

> create a much much smaller version of this project that i can build up gruadually with more time.

Copilot prompt to restructure (drafted with Claude):

> The MVP has been scoped down. Re-read it and .github/copilot-instructions.md. Restructure the project to match section 2 exactly, deleting anything not listed. Create stats.py and detect.py as stubs only (signatures + docstrings + `raise NotImplementedError`). Write the tests from section 8 and the CI workflow. Don't build the web page yet. Stop when done and summarize what you deleted and created.

### Stage 5: Writing the stats myself (Nov 30)

**My reasoning:** I wrote stats.py and detect.py by hand because I wanted to have control over that part and show that I fully understood that. It was easier than I thought, and I think it was a good stats review and test case writing review.

### Stage 6: Web page, bug fix, tests (Nov 30 – Dec 2, Copilot + me)

**My reasoning:** Those tests caught something that I missed when I was writing stats, so thus it was really helpful to have written both of them because I knew what was going on in each, and it helped me catch the bug. After I caught the bug, I kind of worked out more of the logic behind the stats, so it puts me in a better place going forward to make more sophisticated statistical analyses.

Copilot prompt for the web page (drafted with Claude):

> stats.py and detect.py are done (written by me). Do not modify them. Build the Stage 1 web page from docs/MVP_SPEC.md section 7: 

Claude reviewed my code and found that `detect_change` crashed with an `IndexError` when there were fewer than 10 weeks, because my loops used fixed positions. I replaced the loops with list comprehensions and added an empty-list check to `median`. 

I added edge-case tests as well.

## Code I wrote or substantially modified

- `src/drift/stats.py`: `median`, `mad`, empty-list check
- `src/drift/detect.py`: all four detection rules, and the fix for short histories
- Edge-case decisions: how missing weeks are handled
