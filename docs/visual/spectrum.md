# Spectrum backgrounds

**0.1.17 preview** · [Open the interactive gallery](../media/spectrum.html)

Choose light or dark windows, then select a tile to compare both background shades and copy the Python settings. The gallery uses frames from two live VS Code and Streamlit recordings on Linux with macOS styling. Each window theme reuses its own frame across all 100 backgrounds.

[![50 light and dark gradient pairs](../media/spectrum.png)](../media/spectrum.html)

## Record once and compare shades

After [installation](../GETTING_STARTED.md#install-showflow), run this example in an empty directory with internet access.

```python
from showflow import Recorder

with Recorder("chart", theme="light", background="sapphire",
              background_theme="dark", browser_padding="5%") as rec:
    rec.open("https://docs.streamlit.io/develop/api-reference/charts/st.bar_chart")
    rec.expect_text("st.bar_chart")

rec.export("dark.mp4", qa=True)
rec.export("light.mp4", background_theme="light", qa=True)
```

`theme` overrides `Browser.theme` for the captured windows. Websites may ignore the browser preference. Record again to change the window theme. A Spectrum name defaults to its dark shade and adds a 5% inset in Recorder when padding is omitted. Explicit zero padding gives an edge-to-edge view. Use [Aurora and other fixed backgrounds](../features/appearance.md) without a shade.

For a saved project, change the rendered background from the command line. New paired projects save the window positions so the space between windows changes too. Earlier captures without that information keep the original gap color.

```sh
showflow export chart.project iris.mp4 --background iris --background-theme light --browser-padding 5%
```

## Color names

Use lowercase names with `background_theme="light"` or `background_theme="dark"`.

| Family | Names |
| --- | --- |
| Red | `scarlet`, `coral`, `poppy`, `persimmon`, `papaya` |
| Orange | `tangerine`, `apricot`, `amber`, `honey`, `marigold` |
| Yellow | `sunflower`, `lemon`, `citron`, `pear`, `chartreuse` |
| Lime | `lime`, `fennel`, `moss`, `fern`, `leaf` |
| Green | `clover`, `basil`, `emerald`, `mint`, `jade` |
| Teal | `lagoon`, `turquoise`, `aqua`, `cyan`, `glacier` |
| Blue | `sky`, `azure`, `ocean`, `sapphire`, `cobalt` |
| Indigo | `iris`, `indigo`, `periwinkle`, `lavender`, `violet` |
| Violet | `amethyst`, `grape`, `orchid`, `lilac`, `fuchsia` |
| Pink | `magenta`, `peony`, `raspberry`, `rose`, `cherry` |

## Agent prompt

> Record the [side-by-side Streamlit example](layouts.md) with light windows and dark Sapphire. Verify the live chart after saving. Export a second copy with light Sapphire from the same project. Run [window consistency checks](../features/review.md#window-consistency) on both and report any unverified scenes.
