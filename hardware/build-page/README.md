# The build page

`index.html` is the whole page: where every part and wire goes, the power steps and the parts checklist. Edit it by hand. These help with the rest:

- `uv run check.py`: finds overlaps, wrong totals, broken links and missing letters, tries the ticks and the keyboard, and takes pictures. Run it after every change.
- `draw.py`: redraws the robot from the [3D model](../model/). Run it from there: `uv run ../build-page/draw.py`
- `uv run fonts.py Inter.ttf SpaceGrotesk.ttf`: puts letters the page didn't use before into its fonts
