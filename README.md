# Visibility-aware camera planning for construction incidents

**[Play the four comparisons](https://jamjamsusu.github.io/incident-visibility/)** · [Inspect 204 cases](https://jamjamsusu.github.io/incident-visibility/#cases) · [Get the data](https://jamjamsusu.github.io/incident-visibility/#files) · [Read the illustrated guide](Guide_to_Data_and_Video.pdf)

A formwork panel hides the hand it is about to pinch. Both cameras show the worker and the panel. At the same instant, the left camera sees 18 pixels of the glove and the right sees 151. Which camera could we have chosen **before** the two surfaces met?

[![The same scripted motion under Policy D and V2. The panel conceals the left glove in the first view.](comparison.jpg)](https://jamjamsusu.github.io/incident-visibility/)

I’m **Jaemin Jeong**. I developed the camera planner and the software that measures visibility in scripted Blender scenes. This project connects coded construction incident reports to three things a camera can frame together — the worker, the relevant body part and a small patch of the object.

## Watch the same motion from two positions

[Video S2](https://jamjamsusu.github.io/incident-visibility/Policy_D_vs_V2.mp4) shows Policy D on the left and the revised planner (V2) on the right. [Video S1](https://jamjamsusu.github.io/incident-visibility/Video_S1.mp4) shows the V2 renders alone. Both films use the same four examples, selected after analysis from the initial comparison. Each scene lasts eight seconds at 24 fps. The encounter occurs at frame 97, four seconds into the scene.

| Case | Inspect at | What changes with the camera | Local pair visible, D → V2 |
| --- | --- | --- | --- |
| [C04-01](https://jamjamsusu.github.io/incident-visibility/?case=C04-01) | 00:04 | The panel hides the glove from D. | 0 → 7.75 s |
| [C06-03](https://jamjamsusu.github.io/incident-visibility/?case=C06-03) | 00:12 | D sees slightly less than half the patch on the bar. | 7.875 → 8 s |
| [C09-07](https://jamjamsusu.github.io/incident-visibility/?case=C09-07) | 00:20 | D sees 53 glove pixels, below the 64-pixel minimum. | 3.125 → 8 s |
| [C03-10](https://jamjamsusu.github.io/incident-visibility/?case=C03-10) | 00:28 | Both pass at the encounter. V2 loses five seconds of local visibility. | 8 → 3 s |

The two local targets are the designated body region and a 10 cm surface patch. Each must retain at least 64 visible pixels and half its isolated projection, with the isolated mask clear of the image border. These checks use 640 × 360 masks. The table sums qualifying samples at 8 Hz. The additional evaluation below uses a separate measure for the full worker at 24 Hz.

## How the planner works

The case-specific interaction graph identifies the body region, object patch and landmarks. The planner uses three approach poses. To predict occlusion, it makes a temporary copy of the last pose and translates the object until the two landmarks meet. The worker, surroundings and object orientation stay fixed.

```text
targets  ← body region and object patch from the interaction graph
approach ← scene poses at 2.00, 2.75 and 3.25 seconds
proxy    ← align the two landmarks in a copy of the last approach pose

for each of 276 candidate cameras:
    measure visible pixels, isolated pixels and border contact in the four poses
    score the weaker target, worker framing and visibility during approach
    check minimum head and torso visibility in all three approach poses
choose the first highest-scoring camera among those meeting the minimum
if none meet it, choose the first highest-scoring camera overall
evaluate the chosen view at frame 97 only after selection
```

[planner.py](planner.py) implements the V2 scoring and selection step given precomputed counts. The completed encounter and its measured masks are withheld from camera selection.

## What held up on additional cases?

The initial 100 scenes comprised 10 development and 90 comparison cases. The redesign was retrospective. We then fixed the method and evaluated it on 104 eligible cases from 286 additional reports.

| Outcome on the 104 additional cases | Comparator | V2 |
| --- | ---: | ---: |
| Both local targets pass at frame 97, primary comparison | Policy C · 56/104 | 100/104 |
| Both pass at frame 97, simple margin control | 97/104 | 100/104 |
| Worker and local pair visible together, post hoc mean | 3.46 s | 4.45 s |
| Whole object also required, post hoc mean | 1.97 s | 2.28 s |

The difference from the simple margin rule at frame 97 was inconclusive (exact paired *p* = 0.453). Over eight seconds, V2 gained a mean **0.99 s** of simultaneous worker and local visibility compared with that rule (95% CI 0.62–1.37 s, Holm-adjusted *p* < 0.001). Requiring the whole object reduced the gain to 0.30 s (95% CI −0.15–0.77 s). Gains use unrounded paired measurements. These are geometric outcomes. Viewer comprehension and training effectiveness remain untested.

## Run the checks

Download [planner.py](planner.py), [reproduce.py](reproduce.py) and Data S1–S4 into the same directory, or clone the repository. Keep the ZIP files intact. Use Python 3.9 or later with the standard library.

```sh
python3 reproduce.py
python3 planner.py Data_S1.zip C04-01
```

The first command recomputes the frame-97 counts, paired test and mean durations from stored measurements and checks the regeneration log. The second replays the first example from the search masks. It should return 231 eligible cameras and candidate 202 (zero-based). Replace C04-01 with another initial case code to inspect a different scene. The [PDF](Guide_to_Data_and_Video.pdf) and [Word](Guide_to_Data_and_Video.docx) guides explain the files and metrics.

| Original data | Contents |
| --- | --- |
| [Data S1](Data_S1.zip) | Initial cases, camera choices and sampled visibility |
| [Data S2](Data_S2.zip) | Screening and fixed-planner comparisons |
| [Data S3](Data_S3.zip) | All 192 frames per view for the paired duration analysis |
| [Data S4](Data_S4.csv) | Recorded scene, camera and frame-97 checks on the original system |

For browsing, [cases.csv](cases.csv) lists 204 coded cases. [initial_views.csv](initial_views.csv) provides five policy measurements per initial case. [additional_views.csv](additional_views.csv) gives the simple margin and V2 views for each additional case, with Policy C’s encounter result repeated on both rows. The `px` and `iso` suffixes denote visible and isolated pixel counts. The `verified` column in the case list counts camera frames checked on the original system.

The public films cover only the four illustrated cases. The full render library, source narratives, incident identifiers and 3D assets are excluded. The checks operate on recorded measurements. Rendering the original scenes requires separate assets and software.

## Research credit

*Visibility-aware camera planning for 3D construction incident videos using case-specific interaction graphs*  
**Sejun Jang** (Kunsan National University) and **Jaemin Jeong** (University of Toronto, corresponding author)

- **Sejun Jang** supervised the study and reviewed and edited the manuscript.
- **Jaemin Jeong** conceived the study, designed the method, wrote the software, curated and analyzed the data, validated the results, produced the visualizations and wrote the first draft.
