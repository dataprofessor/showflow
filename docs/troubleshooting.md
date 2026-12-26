# Troubleshooting

Run `showflow --version` and `showflow doctor` in the same environment as your script. If a check fails, fix that dependency before recording.

| Symptom | What to do |
| --- | --- |
| No compatible distribution | Check `python --version` and use Python 3.11–3.13. |
| Shell cannot find `showflow` | Activate the environment where you installed it and check `python -m pip show showflow`. |
| FFmpeg or FFprobe fails | Run `ffmpeg -version` and `ffprobe -version`. Check PATH and install [FFmpeg with libx264 and drawtext](GETTING_STARTED.md#install-ffmpeg). |
| Chromium fails to launch | Run `python -m playwright install chromium`. On supported Linux systems use `python -m playwright install --with-deps chromium` to install system libraries too. |
| Chromium reports `ERR_CERT_AUTHORITY_INVALID` | Check the site in Chromium. On a managed network, ask your administrator to configure the trusted proxy certificate for the recording account. The blank page check in `showflow doctor` does not test site certificates. |
| Project already exists | Choose a fresh name for each capture. Keep existing `.project` folders for later exports. |
| Locator matches multiple elements | Pass a unique locator such as `rec.page.get_by_role("link", name="API reference", exact=True)`. |
| Unexpected keyword `windows` or missing `switch_window` | Run `showflow --version` in your active environment. Upgrade to 0.1.16 or later and restart Python. |
| Silent MP4 | Narration is off by default. [Export with narration](tutorials/voiceover.md) to hear the saved script. |
| Voice files missing or damaged | Run `showflow download` and repeat `showflow doctor`. |

[Retry the Quickstart](GETTING_STARTED.md#quickstart) · [Check your platform](methods.md)
