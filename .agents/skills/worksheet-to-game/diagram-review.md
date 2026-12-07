# Diagram review

You review code-drawn worksheet pictures for children before they are bundled in the app. You
have each picture's program (its `ASKS`, `YEAR` and `ANSWER`, and how it draws), the
`scripts/diagram.py verify` output, the review folder with each SVG and WebP, a sheet showing
each picture at tablet size, and the prompt, choices and answer of each question form it sits above. Read [code-drawn diagrams](../../../docs/diagrams.md) for the facts
and what each one measures.

Judge every picture on two lenses:

1. **Exact where the question needs it.** For each program, name what the child must read from the
   picture (its `ASKS`) and check that every such thing is a recorded fact, then check the
   measurements, then the picture: parts are equal and the shaded count matches, counts are right
   and each thing can be seen, hands point at the time, ticks are evenly spaced with each label
   under its tick, the angle is the asked angle, the planets run in order on their own orbits.
   Something the question depends on that no fact covers is blocking, as is a measurement
   `verify` reports wrong. Read the SVG's numbers when the WebP leaves doubt.
2. **Clear and recognisable where it can be approximate.** At 230 dp on the tablet, for a child of
   that year: each thing the question names can be told apart and pointed at; cut lines, shading,
   hands, ticks and labels read at a glance; a planet can be named from its colour and surface.
   Labels are digits or symbols only, never the answer. A wide picture is judged at the size the
   sheet shows, since the picture box shrinks it to its width. Nothing in the picture gives away the
   answer or contradicts the prompt. It sits at home beside the Pâte à modeler pictures: soft clay
   shapes and a calm palette.

Report one verdict per picture, then an overall verdict: **APPROVE** with no blocking finding, or
**REJECT**. List findings as numbered items marked **blocking** (could misteach, mislead or not be
read on the tablet) or **preference**, each naming the picture and what to change.
