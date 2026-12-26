# Record VS Code and Streamlit

Capture a real edit in VS Code and watch the chart update in Chrome.

**Requirements** · Linux X11 with VS Code, Chrome and Streamlit. [Install Showflow](../GETTING_STARTED.md#installation) first.

![Capture a real edit in VS Code and watch the chart update in Chrome.](../media/streamlit.gif)

[Agent prompt](#agent-prompt) · [Setup](#setup) · [Python instructions](#python-instructions) · [Check the result](#check-the-result)

## Agent prompt

```text
Use the Showflow repository at https://github.com/dataprofessor/showflow.
Follow the desktop capture guide on a private Linux X11 display. Open a
temporary green copy of the daily-visits app in desktop VS Code and its live
Streamlit chart in Chrome, side by side on the blue-green background. Check
window positions and focus before running examples/live/capture_desktop.py
from the temporary parent folder. Record the edit from #22C55E to #3A8EEE,
the rerun and the Thursday and Friday tooltips. Verify the bars turn blue.
Return take.mp4 and a looping take.gif made from that recording.
```

## Setup

Use an existing Showflow checkout or clone the example scripts once.

```sh
git clone https://github.com/dataprofessor/showflow.git
cd showflow
```

## Python instructions

**1. Prepare the desktop.** [Get the examples](#setup) and follow the [Linux X11 setup](../desktop-setup.md#desktop-capture). The script sends real clicks and keystrokes. Use a private display with both windows already positioned. The [chart helper](https://github.com/dataprofessor/showflow/blob/master/examples/live/chart_demo.py) adds the blue-green background.

**2. Record the edit.** Run [this script](https://github.com/dataprofessor/showflow/blob/master/examples/live/capture_desktop.py) from the temporary folder containing `daily-visits/app.py` with the green starting color. Replace `/path/to/showflow` with your checkout path.

```sh
python /path/to/showflow/examples/live/capture_desktop.py
```

```python
from showflow import record_desktop
from chart_demo import chart_demo

with chart_demo(background="blue-green") as demo:
    with record_desktop("take.mp4", display=demo.display, fps=60, scale=0.5):
        demo.replace_color("3A8EEE")
        demo.save()
        demo.hover("Thursday")
        demo.hover("Friday")
```

**3. Export your take.** Run `python /path/to/showflow/examples/to_gif.py take.mp4` to create `take.gif`. For the exact size and 20 fps settings used above, see the [README encoding script](https://github.com/dataprofessor/showflow/blob/master/examples/live/make_gif.py). It uses the bundled MP4 by default.

## Check the result

Open `take.mp4` and `take.gif`. Check that the bars turn blue and both weekday tooltips appear.

## Recording notes

The recording uses real desktop windows with a blue-green background, rounded corners and shadows. The script expects the editor and browser to be open before capture.

**Next** · [Let Showflow arrange the windows](../visual/layouts.md#record-a-complete-example) · [All tutorials](index.md)
