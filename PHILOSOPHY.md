# If nobody observes it, does it render? — an essay prompted by one Qt measurement

> This file is **not a feature spec and not an engineering manual**; it is not part of any
> acceptance criteria. It merely puts one "if it is invisible, don't paint it" behaviour in Symmix
> next to an old question in philosophy.
>
> The three engineering documents each cover one area, do not mix them up: [README](README.md)
> (what it is), [TROUBLESHOOTING](TROUBLESHOOTING.md) (why it was changed this way),
> [AGENTS](AGENTS.md) (what must be obeyed). This essay is only "thinking too much on the side".
>
> 中文版：[PHILOSOPHY.zh-CN.md](PHILOSOPHY.zh-CN.md)

## 1. Origin

After "Fullscreen photo viewing" (T55) was done, someone asked:

> In fullscreen, are the invisible spectrum bars, progress bar, and playhead still updating in the background?

On the surface this is a performance question ("is it burning CPU for nothing?"), but it is also an
ontological question: **does something that cannot be seen still exist? Is it still moving?**

## 2. Look at measurements, don't guess

Wrap the `paintEvent` of four widgets with counters, render offscreen, and observe each state for 2 seconds:

| State | Live visualizer repaints | Whole-track waveform | Photo wall repaints | `_on_poll` | Engine position |
|---|---|---|---|---|---|
| Normal window | 5 (1.0 ms each) | — | 7 (0.20 ms) | 18 | advancing |
| **Fullscreen photo** | **0** | **0** | 7 (0.27 ms, area 2.4× larger) | **18** | **advancing** |
| Back to normal | 6 | — | 7 | 18 | advancing |

One more decisive experiment: call `update()` on a widget 20 times in a row —

- **When visible**: it really enters `paintEvent` (Qt coalesces multiple requests in one frame;
  in practice 2 paints happened);
- **When hidden**: **0 times**.

One-line conclusion:

> **Data is still being computed; zero pixels are being painted.**

`update()` does not "paint"; it only marks the widget as "needs repaint". Whether a paint can
actually happen depends on visibility, whether the window is active, and whether the system gives
it a canvas. When a widget is hidden, that mark never gets a chance to be fulfilled.

## 3. The whole software industry has been slacking off for a long time

This is not a Qt quirk; it is how mature systems work by default:

- **Dirty flags**: if a value did not change, do not recompute;
- **Frustum / occlusion culling**: don't process triangles off-screen or hidden behind something;
- **Virtual lists**: a table with 10,000 rows only creates twenty row widgets;
- **Haskell thunks**: keep an expression unevaluated until its value is really needed;
- **Physics engine sleeping**: a pile of blocks that has fallen asleep does not enter the
  integration loop;
- **On-demand video decoding**: decode only the GOP that is currently displayed.

Wherever painting is more expensive than computing, a system eventually learns "don't paint if
nobody is looking".

## 4. But laziness is about painting, not computing

This is the key cut, and it is exactly Symmix's architecture:

| | During fullscreen |
|---|---|
| Engine (`engine.py`): decoding + audio thread | keeps running; music never stops |
| `_poll` (10 Hz): position / peaks / playhead / receipt timers / auto-next / auto photo change | none of them stop |
| `VizWidget._timer` (30 fps): `_tick` is still called | still called, but `update()` never reaches pixels |
| `paintEvent` | **0 times** |

So the first frame after pressing Esc is "now": what you see is not a replay and not "resuming
from a pause", but **a timeline that never stopped, merely had nobody to display it**.

Conversely, if you really designed "if it is not observed, do not compute", the cost would be
having to reconstruct the whole missing history when leaving fullscreen (re-decode, recompute
peaks, catch the playhead up). Engineering has a name for that: **statelessness without a cache**,
and it smells like a bug.

## 5. On the physics side, three things must be kept apart

People usually push this thought one step further, and end up at three different places. They are
not the same thing.

### 5.1 Quantum measurement: "no definite value before measurement" ≠ "does not exist when nobody looks"

Quantum mechanics says: some quantities **have no definite value until measured** (the state is a
superposition). It does not say "the moon does not exist when nobody looks at it" — the moon's
position, mass, and temperature are already pinned down by **decoherence** with the environment:
billions of photons and molecules are "observing" it all the time.

And remember the direction: Bell experiments rule out **hidden variables** ("there was a definite
value all along, we just didn't know it"), not existence itself. What is still unsettled is "why do
I see only this branch?" — Copenhagen, many worlds, Bohmian mechanics, and QBism each give
different answers; the discussion is not over.

### 5.2 Simulation argument: it asks "which machine", not "does that machine cut corners"

Bostrom's trilemma (we are almost certainly simulated / civilizations die out before doing it / we
have no interest in doing it) is about "are we running on someone else's hardware?". "Lazy
rendering" is about "does that hardware skip work?". These are two hypotheses; they can both be
true, or be unrelated.

### 5.3 "Lazy rendering" has only metaphorical counterparts in physics

- **Feynman diagrams**: expand a term only when you need it — but that is people saving
  arithmetic, not the universe saving effort;
- **Wheeler–Feynman absorber theory**: radiation needs an "absorber" to exist — it sounds like
  "nobody looks, so it doesn't shine", but it is a mathematical framework about time symmetry,
  unrelated to an "observer";
- **One-electron universe** (Wheeler): all electrons are one electron moving back and forth in
  its own worldline — beautiful enough to give you goosebumps, but still not "the universe waits
  for you to open your eyes".

They are all good mathematics. None of them is evidence that the universe is lazy.

## 6. The hardest counter-evidence is "history"

The starlight you see overhead tonight left 13.8 billion years ago; the cosmic microwave
background is the afterglow from 380,000 years; isotopes in rock strata, supernova light curves,
impact craters on Mars — **all are receipts that things really happened when nobody was there.**

The universe did not stop; it even kept accounts. You could say those accounts were rendered just
now too (like "the world was created five minutes ago, fossils included"), but that sentence has a
huge cost: it trades all testability for untestability.

## 7. The sharpest cut: observational equivalence

Back to Haskell. Why can a thunk be lazy without changing the program's result? Because in pure
functions, **lazy evaluation and eager evaluation are observationally equivalent**.

Apply this to the universe and only two options remain:

1. **If "not rendered" and "rendered" are observationally equivalent** → you can never tell the
   difference → it is not a physical hypothesis, only a metaphysical attitude (you may hold it,
   but it makes no predictions and should not stop others from doing experiments);
2. **If they are distinguishable** → there must be traces (discretized lattice cutoffs, an energy
   ceiling, boundary conditions, some kind of "ledger") → **go measure it**. This is the only
   serious scientific route for "we are simulated" right now (for example, looking for lattice
   effects in cosmic-ray spectra).

So the most honest answer to "would the creator cut corners?" is:

> **Laziness is testable — provided you can point to the traces laziness leaves behind.
> If you cannot, it belongs in philosophy, not in physics.**

## 8. Three old gentlemen in the room

- **Berkeley**: *esse est percipi* — to be is to be perceived. This is the classical version of
  your intuition, and it has a well-known problem: if two tables look at each other, does the
  table exist?
- **Kant**: phenomenon ≠ thing-in-itself. The 10 Hz engine in Symmix is the thing-in-itself; what
  `paintEvent` draws is the phenomenon. You can never see the thing-in-itself, but that does not
  stop it from running all along.
- **Wittgenstein**: **"the invisible gear does not need to turn."** This sentence could almost be
  copied into Qt's implementation comments: an invisible gear that does not turn loses no
  observable behaviour.

## 9. Closing: if the universe has an author, what kind of engineer is he?

Two numbers in the measurements are telling:

- Computation: `_poll` at 10 Hz + each widget's 20–30 fps `_tick`, CPU time so low that it is
  below Windows' 15.6 ms timing granularity;
- Painting: one live-visualizer frame 0.9 ms, one fullscreen photo-wall frame 0.27 ms (with 2.4×
  the area).

**Computation is cheap; painting is expensive.** So what would a rational author choose?

> **Compute, do not cut corners; paint, save whenever possible.**

This is also the direction real software evolves: headless services, on-demand rendering,
staticization, on-demand decoding — defer everything until it is really going to be looked at.

So the most likely situation is: **the universe is computing, and has not dropped a single frame;
it just has no obligation to prepare pictures for places without eyes.** The frame you see when
you open your eyes fits seamlessly onto the previous one not because it is being computed just for
you, but because that timeline never stopped to wait for you.

## 10. Appendix: where this essay maps to the code

| Statement | Code | Related docs |
|---|---|---|
| "Hide it, don't stop it" | `MainWindow.enter_photo_fullscreen()` / `exit_photo_fullscreen()` | [AGENTS §8](AGENTS.md), [T55](TROUBLESHOOTING.md#t55) |
| "Data keeps being computed" | `MainWindow._on_poll` (10 Hz), `VizWidget._tick`, `WaveformBar._tick` | same |
| "Zero pixels painted" | Qt schedules no paint for hidden widgets (`paintEvent` measured 0 times) | §2 of this essay |
| "Don't stop timers to save CPU" | `assert win.viz._timer.isActive()` in `tests/test_image_fullscreen.py` | same |
| "The invisible gear does not need to turn" | docstring of `enter_photo_fullscreen()` | same |

One-sentence version:

> **Existence does not depend on being observed; only presentation does.**
